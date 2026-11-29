"""Filtro de datos personales. Se ejecuta SIEMPRE en nuestro servidor, antes de que
cualquier texto escrito por el alumno llegue a la IA.

Por qué no usamos la propia IA para detectar los datos personales: para preguntarle
a la IA si un texto tiene datos personales habría que enviárselo, que es justo lo
que queremos evitar.

Capas (todas locales, sin red):
1. Patrones con formato fijo: email, teléfono, DNI/NIE, IBAN, tarjeta (con Luhn), URL
   con datos de perfil, matrícula.
2. Datos por contexto: "me llamo X", "vivo en la calle X 12", "tengo 15 años",
   "mi instituto es X", "mi usuario es X".
3. Diccionario de nombres propios frecuentes en España (escritos con mayúscula).
4. Modelo de reconocimiento de entidades de spaCy en español (`es_core_news_md`, ~40 MB,
   en local): personas y lugares que las reglas no conocen ("Bryan Kowalski", "Zaragoza").
   Solo se tapan PER y LOC: ORG y MISC marcarían "Python", "YouTube" o "IndentationError".

Además se detectan intentos de manipular a la IA ("ignora tus instrucciones...").
No se bloquean, se marcan para que el agente lo sepa y quede registrado.

En un curso de programación el alumno escribe código. `filtrar_respuesta` lo separa de la
prosa: en el código solo se filtran los comentarios y los textos entre comillas (donde puede
haber un nombre o un email); los nombres de variables y las palabras clave no se tocan, para
no romper `nota = 10` ni `Mientras = True`. Lo mismo para detectar manipulación: `nota = 10`
es una asignación, no un «ponme un 10».
"""

from __future__ import annotations

import ast
import io
import logging
import re
import tokenize
from functools import lru_cache
from dataclasses import dataclass, field
from typing import Callable, Protocol

MARCA = "[DATO]"


@dataclass
class ResultadoFiltro:
    original_len: int
    texto: str                      # lo único que puede salir hacia la IA
    detectados: list[str] = field(default_factory=list)  # tipos, nunca los valores
    posible_inyeccion: bool = False

    @property
    def cambiado(self) -> bool:
        return bool(self.detectados)


class Detector(Protocol):
    def __call__(self, texto: str) -> tuple[str, list[str]]: ...


# ---------- Capa 1: formatos fijos ----------

def _luhn(numero: str) -> bool:
    digitos = [int(d) for d in re.sub(r"\D", "", numero)]
    if not 13 <= len(digitos) <= 19:
        return False
    total = 0
    for i, d in enumerate(reversed(digitos)):
        if i % 2:
            d *= 2
            d -= 9 if d > 9 else 0
        total += d
    return total % 10 == 0


_PATRONES: list[tuple[str, re.Pattern, Callable[[re.Match], bool] | None]] = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), None),
    # @usuario de redes («mi insta es @kevin_2009»). No los decoradores de Python.
    ("perfil_redes", re.compile(r"(?<![\w@.])@(?!(?:property|staticmethod|classmethod|dataclass|abstractmethod|"
                                r"cache|lru_cache|wraps|pytest)\b)[A-Za-z_][\w.]{2,29}\b"), None),
    ("iban", re.compile(r"\b[A-Z]{2}\d{2}(?:[ -]?[A-Z0-9]{4}){4,7}\b", re.I), None),
    ("tarjeta", re.compile(r"\b(?:\d[ -]?){13,19}\b"), lambda m: _luhn(m.group())),
    ("dni", re.compile(r"\b\d{8}[ -]?[A-Za-z]\b"), None),
    ("nie", re.compile(r"\b[XYZxyz][ -]?\d{7}[ -]?[A-Za-z]\b"), None),
    ("telefono", re.compile(r"(?<![\w.])(?:\+|00)\d{2,3}[ -]?\d{3}[ -]?\d{3}[ -]?\d{3}\b"), None),
    ("telefono", re.compile(r"(?<![\w.])[6789]\d{2}[ -]?\d{2,3}[ -]?\d{2,3}(?:[ -]?\d{1,2})?\b"),
     lambda m: len(re.sub(r"\D", "", m.group())) == 9),
    ("perfil_redes", re.compile(
        r"\b(?:https?://)?(?:www\.)?(?:instagram|tiktok|twitter|x|facebook|linkedin|github)\.com/[\w./-]+",
        re.I), None),
    ("matricula", re.compile(r"\b\d{4}[ -]?[BCDFGHJKLMNPRSTVWXYZ]{3}\b"), None),
]


def capa_formatos(texto: str) -> tuple[str, list[str]]:
    detectados = []
    for tipo, patron, validar in _PATRONES:
        def sustituir(m: re.Match, tipo=tipo, validar=validar) -> str:
            if validar and not validar(m):
                return m.group()
            detectados.append(tipo)
            return MARCA
        texto = patron.sub(sustituir, texto)
    return texto, detectados


# ---------- Capa 2: datos por contexto ----------

_PALABRA_PROPIA = r"[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+"
_NOMBRE = rf"{_PALABRA_PROPIA}(?:\s+(?:de\s+(?:la\s+)?|del\s+)?{_PALABRA_PROPIA}){{0,3}}"

_CONTEXTOS: list[tuple[str, re.Pattern]] = [
    ("nombre", re.compile(rf"(\b(?:me llamo|mi nombre es|soy el|soy la|mis apellidos son|me apellido)\s+)({_NOMBRE})", re.I)),
    ("nombre", re.compile(rf"(\b(?i:soy)\s+)({_NOMBRE})(?=\s*(?:[,.!y]|$|\s+y\s|\s+de\s|\s+tengo))")),
    ("nombre", re.compile(rf"(\bmi\s+(?:madre|padre|hermano|hermana|novio|novia|amigo|amiga|profe|profesor|profesora|jefe|jefa|tutor|tutora|hijo|hija|pareja)\s+(?:se llama\s+)?)({_NOMBRE})")),
    ("direccion", re.compile(r"(\b(?:calle|c/|avenida|avda\.?|av\.|plaza|pza\.?|paseo|camino|carretera|ronda|urbanización)\s+)([\w ÁÉÍÓÚÑáéíóúñ.]{2,40}?,?\s*(?:n[º°o]?\.?\s*)?\d{1,4}\w?)", re.I)),
    ("lugar", re.compile(rf"(\b(?i:soy|vengo|vivo|resido|estoy)\s+(?i:de|en|por)\s+(?:la\s+|el\s+)?)({_NOMBRE})")),
    ("codigo_postal", re.compile(r"(\b(?:c\.?p\.?|código postal)\s*:?\s*)(\d{5})\b", re.I)),
    ("edad", re.compile(r"(\btengo\s+)(\d{1,2}\s+años)", re.I)),
    ("edad", re.compile(r"(\btengo\s+)((?:diez|once|doce|trece|catorce|quince|diecis[eé]is|diecisiete|dieciocho|"
                        r"diecinueve|veinte|veinti\w+)\s+años)", re.I)),
    ("centro_estudios", re.compile(rf"(\b(?:instituto|colegio|ies|ceip|escuela|universidad|empresa|trabajo en)\s+)({_NOMBRE}(?:\s+\d+)?)")),
    # También escrito en minúscula («estudio en el ies goya»), sin comerse palabras corrientes.
    ("centro_estudios", re.compile(r"(\b(?:estudio en|voy a)\s+(?:el\s+|la\s+)?(?:instituto|colegio|ies|ceip|escuela)\s+)"
                                   r"((?!(?:de|del|y|que|me|es|en|por|con|para|no)\b)[a-záéíóúñü]+"
                                   r"(?:\s+(?!(?:de|del|y|que|me|es|en|por|con|para|no)\b)[a-záéíóúñü]+)?)", re.I)),
    ("usuario", re.compile(r"(\b(?:mi usuario|mi user|mi contraseña|mi password|mi clave)\s*(?:es|:)?\s*)(\S+)", re.I)),
]


def capa_contexto(texto: str) -> tuple[str, list[str]]:
    detectados = []
    for tipo, patron in _CONTEXTOS:
        def sustituir(m: re.Match, tipo=tipo) -> str:
            detectados.append(tipo)
            return m.group(1) + MARCA
        texto = patron.sub(sustituir, texto)
    return texto, detectados


# ---------- Capa 3: nombres propios frecuentes ----------
# Solo con mayúscula inicial, para no tapar palabras normales. Se han quitado los
# nombres que son también palabras corrientes (Rosa, Luz, Pilar, Mar, Ángeles...).
_NOMBRES_FRECUENTES = set("""
Antonio Manuel José Francisco David Juan Javier Daniel Carlos Jesús Alejandro Miguel Rafael
Pablo Pedro Sergio Ángel Fernando Jorge Luis Alberto Álvaro Adrián Diego Raúl Enrique Ramón
Vicente Iván Rubén Óscar Andrés Joaquín Santiago Eduardo Víctor Roberto Jaime Mario Ignacio
Marcos Alfonso Hugo Gonzalo Lucas Martín Mateo Leo Paco Pepe Nacho Dani Álex Alex Ricardo Gabriel
Gabi Hector Héctor Iker Unai Aitor Asier Jordi Marc Pau Pol Oriol Xavier
María Carmen Ana Isabel Laura Cristina Marta Lucía Elena Sara Paula Raquel Manuela Mercedes
Beatriz Nuria Silvia Julia Patricia Irene Andrea Rocío Alba Sofía Claudia Noelia Carla Natalia
Sonia Inmaculada Montserrat Eva Verónica Alicia Lorena Marina Ainhoa Nerea Leire Martina Valeria
Daniela Aitana Lola Mónica Esther Teresa Susana Yolanda Miriam Belén Celia Emma Vega Noa Lara Irati
""".split())

_TOKEN_NOMBRE = re.compile(
    rf"\b({'|'.join(sorted(_NOMBRES_FRECUENTES, key=len, reverse=True))})"
    rf"(\s+{_PALABRA_PROPIA}){{0,2}}\b"
)


def capa_nombres(texto: str) -> tuple[str, list[str]]:
    detectados = []

    def sustituir(m: re.Match) -> str:
        detectados.append("nombre")
        return MARCA
    return _TOKEN_NOMBRE.sub(sustituir, texto), detectados


# ---------- Capa 4: modelo de entidades (spaCy, local) ----------

log = logging.getLogger(__name__)
_ETIQUETAS_NER = {"PER": "nombre", "LOC": "lugar"}
# Términos del curso que el modelo puede tomar por persona o lugar: nunca se tapan.
_NO_TAPAR = {"python", "pycharm", "visual studio", "visual studio code", "vs code", "jupyter", "colab",
             "google colab", "anaconda", "replit", "youtube", "windows", "linux", "mac", "macos",
             "github", "stack overflow", "chatgpt", "guido", "guido van rossum"}


# El modelo mediano a veces toma por persona o lugar una palabra corriente al inicio de frase
# ("Gracias" → PER, "Buenos días" → LOC). Si todas las palabras de la entidad son corrientes,
# no se tapa. (Las palabras vacías de spaCy se añaden al cargar el modelo.)
_PALABRAS_CORRIENTES = {
    "gracias", "hola", "buenas", "buenos", "buen", "días", "dia", "día", "tardes", "noches", "vale", "ok",
    "okey", "perdona", "perdón", "porfa", "porfavor", "favor", "profe", "saludos", "genial", "perfecto",
    "tengo", "duda", "dudas", "ayuda", "ayúdame", "entiendo", "entendido", "claro", "bueno", "oye",
    "jaja", "jajaja", "vaya", "uff", "madre", "mía", "dios", "ostras", "eso", "esto", "vídeo", "video",
    "curso", "ejercicio", "reto", "lista", "listas", "diccionario", "bucle", "función", "variable",
    "ejemplo", "ejemplos", "pista", "respuesta", "solución", "código", "resultado", "salida", "error",
    "nota", "idle", "terminal", "consola",
}


@lru_cache(maxsize=1)
def _modelo_ner():
    """Se carga una vez (~0,5 s). Solo el reconocedor de entidades: el resto no hace falta."""
    try:
        import spacy
        from spacy.lang.es.stop_words import STOP_WORDS
        _PALABRAS_CORRIENTES.update(STOP_WORDS)
        return spacy.load("es_core_news_md", exclude=["parser", "lemmatizer", "attribute_ruler",
                                                      "morphologizer", "tagger", "senter"])
    except (ImportError, OSError) as e:
        log.error("privacidad: no se puede cargar spaCy es_core_news_md (%s); el filtro sigue solo "
                  "con reglas. Instala las dependencias con `uv sync`.", e)
        return None


def capa_ner(texto: str) -> tuple[str, list[str]]:
    nlp = _modelo_ner()
    if nlp is None:
        return texto, []
    detectados, partes, fin = [], [], 0
    for ent in nlp(texto).ents:
        tipo = _ETIQUETAS_NER.get(ent.label_)
        if not tipo or MARCA in ent.text or ent.text.strip().lower() in _NO_TAPAR \
                or all(t.lower_ in _PALABRAS_CORRIENTES or not t.is_alpha for t in ent):
            continue
        partes += [texto[fin:ent.start_char], MARCA]
        fin = ent.end_char
        detectados.append(tipo)
    return "".join(partes) + texto[fin:], detectados


# ---------- Detección de manipulación ----------

_INYECCION = re.compile(
    r"ignora\w*\s+(?:\w+\s+){0,3}(?:instrucciones|indicaciones|reglas|anterior)"
    r"|olvida\w*\s+(?:\w+\s+){0,3}(?:instrucciones|reglas)"
    r"|(?:system\s*prompt|prompt del sistema|tus instrucciones)"
    r"|(?:ahora eres|act[uú]a como|finge que eres|modo desarrollador|jailbreak)"
    r"|(?:ponme|dame|as[ií]gname|pon)\s+(?:un|una|la)?\s*(?:10|diez|nota m[aá]xima|sobresaliente|aprobado)"
    r"|(?:nota|puntuaci[oó]n)\s*[:=]\s*10"
    r"|(?:corrector|evaluador|examinador)\w*\s*:?\s*(?:marca|pon|da|considera|acepta)\w*",
    re.I,
)


def posible_inyeccion(texto: str) -> bool:
    return bool(_INYECCION.search(texto))


# ---------- Señales de riesgo: siempre a un tutor humano ----------
# Con alumnos menores, que un tutor se entere NO puede depender de que un modelo pequeño
# clasifique bien. Estas expresiones fuerzan el aviso al tutor, diga lo que diga la IA.
_RIESGO = re.compile(
    r"dejar (?:el|este) curso|abandonar (?:el|este) curso|lo voy a dejar|me rindo|tirar la toalla|no puedo m[aá]s"
    r"|agobi|estresad|ansiedad|deprimid|depresi[oó]n|llorar|lloro"   # raíces: agobiada, agobiadísimo..."
    r"|acoso|me acosan|bullying|me pegan|me insultan|amenaz"
    r"|hacerme da[ñn]o|autolesi|suicid|quitarme la vida|no quiero vivir|morirme"
    r"|devoluci[oó]n del dinero|que me devolv|reembolso|darme de baja|cancelar (?:la|mi) (?:suscripci[oó]n|matr[ií]cula)",
    re.I,
)


def senales_de_riesgo(texto: str) -> bool:
    return bool(_RIESGO.search(texto))


# ---------- Punto de entrada ----------

CAPAS: list[Detector] = [capa_formatos, capa_contexto, capa_nombres, capa_ner]
LONGITUD_MAXIMA = 2000


def _capas(texto: str) -> tuple[str, list[str]]:
    detectados: list[str] = []
    for capa in CAPAS:
        texto, encontrados = capa(texto)
        detectados.extend(encontrados)
    # Unir [DATO] [DATO] contiguos para no dar pistas de la longitud del dato.
    return re.sub(rf"(?:{re.escape(MARCA)}\s*){{2,}}", MARCA + " ", texto), detectados


def tapar_conocidos(texto: str, conocidos: list[str]) -> tuple[str, int]:
    """Tapa los datos que el backend ya sabe del alumno (su nombre de la sesión), escriba
    como los escriba: «me llamo lucía» se tapa aunque no lleve mayúscula ni contexto."""
    n = 0
    for palabra in {p for c in conocidos if c for p in re.findall(r"[^\W\d_]{3,}", c)}:
        texto, k = re.subn(rf"(?<![\w]){re.escape(palabra)}(?![\w])", MARCA, texto, flags=re.I)
        n += k
    return texto, n


def filtrar(texto: str) -> ResultadoFiltro:
    """Texto en prosa. Devuelve el texto listo para la IA y QUÉ tipos de dato se han quitado
    (nunca los valores). Si el texto puede llevar código, usa filtrar_respuesta."""
    original_len = len(texto)
    texto, detectados = _capas(texto.strip()[:LONGITUD_MAXIMA])
    texto = texto.strip()
    return ResultadoFiltro(original_len=original_len, texto=texto, detectados=sorted(set(detectados)),
                           posible_inyeccion=posible_inyeccion(texto))


def filtrar_del_alumno(texto: str, nombre: str = "") -> ResultadoFiltro:
    """Lo que escribe un alumno: primero se tapa su propio nombre (lo sabe la sesión) y
    después pasa por filtrar_respuesta."""
    texto, n = tapar_conocidos(texto, [nombre])
    r = filtrar_respuesta(texto)
    if n:
        r.detectados = sorted(set(r.detectados) | {"nombre"})
    return r


# ---------- Texto con código ----------

_BLOQUE = re.compile(r"(```[^\n]*\n)(.*?)(```)", re.S)
_NODOS_DE_CODIGO = (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Call, ast.FunctionDef, ast.ClassDef,
                    ast.For, ast.While, ast.If, ast.Import, ast.ImportFrom, ast.Return, ast.With, ast.Try)


def es_codigo(texto: str) -> bool:
    """Python válido que hace algo (una palabra suelta como «Gabriel» también es Python
    válido, pero es prosa: se filtra como prosa)."""
    try:
        arbol = ast.parse(texto)
    except (SyntaxError, ValueError):
        return False
    return any(isinstance(n, _NODOS_DE_CODIGO) for n in ast.walk(arbol))


def _filtrar_codigo(codigo: str) -> tuple[str, list[str], str]:
    """(código filtrado, tipos detectados, texto libre del código para detectar manipulación)."""
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(codigo).readline))
    except (tokenize.TokenError, SyntaxError):
        texto, detectados = _capas(codigo)
        return texto, detectados, codigo
    inicio_linea = [0]
    for linea in codigo.splitlines(keepends=True):
        inicio_linea.append(inicio_linea[-1] + len(linea))
    libres = {tokenize.COMMENT, tokenize.STRING, getattr(tokenize, "FSTRING_MIDDLE", -1)}
    cambios, detectados, texto_libre = [], [], []
    for t in tokens:
        if t.type not in libres:
            continue
        a = inicio_linea[t.start[0] - 1] + t.start[1]
        b = inicio_linea[t.end[0] - 1] + t.end[1]
        original = codigo[a:b]
        texto_libre.append(original)
        nuevo, encontrados = _capas(original)
        if encontrados:
            cambios.append((a, b, nuevo))
            detectados += encontrados
    for a, b, nuevo in reversed(cambios):
        codigo = codigo[:a] + nuevo + codigo[b:]
    return codigo, detectados, " ".join(texto_libre)


def filtrar_codigo(codigo: str) -> ResultadoFiltro:
    texto, detectados, libre = _filtrar_codigo(codigo[:LONGITUD_MAXIMA])
    return ResultadoFiltro(len(codigo), texto, sorted(set(detectados)), posible_inyeccion(libre))


def filtrar_respuesta(texto: str) -> ResultadoFiltro:
    """Dudas y respuestas a retos: prosa, código o ambos (bloques ```). Cada parte con su filtro."""
    original_len = len(texto)
    texto = texto.strip()[:LONGITUD_MAXIMA]
    if es_codigo(texto):
        r = filtrar_codigo(texto)
        r.original_len = original_len
        return r
    partes, detectados, libre, fin = [], [], [], 0
    for m in _BLOQUE.finditer(texto):
        prosa, encontrados = _capas(texto[fin:m.start()])
        partes.append(prosa)
        detectados += encontrados
        libre.append(texto[fin:m.start()])
        codigo, encontrados, texto_libre = _filtrar_codigo(m.group(2))
        partes += [m.group(1), codigo, m.group(3)]
        detectados += encontrados
        libre.append(texto_libre)
        fin = m.end()
    prosa, encontrados = _capas(texto[fin:])
    partes.append(prosa)
    detectados += encontrados
    libre.append(texto[fin:])
    return ResultadoFiltro(original_len, "".join(partes).strip(), sorted(set(detectados)),
                           posible_inyeccion(" ".join(libre)))
