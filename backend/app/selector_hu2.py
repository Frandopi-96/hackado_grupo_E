"""Planificador local de HU2 a partir de las variantes ya aprobadas en la demo.

No hace llamadas externas ni pretende sustituir al Selector de IA previsto para
una fase posterior. Conserva los motivos y el orden de frontend/js/hu2/datos-demo.js.
"""


class SelectorLocal:
    def generar(self, perfil: dict, curso: dict) -> dict:
        # El catálogo inicial solo incluye este curso y los cuatro módulos existentes.
        if curso["id"] != "python" or [m["id"] for m in curso["modulos"]] != [1, 2, 3, 4]:
            raise ValueError("No existe una variante local para este curso")
        nivel = perfil["nivel"]
        if nivel == "nunca":
            sesiones = [
                (1, [(1, "recomendado", "Empieza por los fundamentos si nunca has programado.")]),
                (2, [(2, "recomendado", "Practica las decisiones y los bucles desde cero.")]),
                (3, [(3, "recomendado", "Aprende a organizar los datos antes de avanzar.")]),
                (4, [(4, "recomendado", "Aplica lo aprendido con funciones y ficheros.")]),
            ]
        elif nivel == "otro_lenguaje":
            sesiones = [
                (1, [
                    (1, "opcional", "La introducción puede servirte de repaso."),
                    (2, "opcional", "Ya conoces estos conceptos en otro lenguaje."),
                ]),
                (2, [
                    (3, "recomendado", "Compara las estructuras de datos propias de Python."),
                    (4, "recomendado", "Aprende la sintaxis de funciones y ficheros en Python."),
                ]),
            ]
        elif nivel == "algo":
            sesiones = [
                (1, [
                    (1, "opcional", "Puedes repasar la base si ya has programado algo."),
                    (2, "recomendado", "Refuerza el control de flujo en Python."),
                ]),
                (2, [(3, "recomendado", "Consolida el uso de listas y diccionarios.")]),
                (3, [(4, "recomendado", "Practica funciones y trabajo con ficheros.")]),
            ]
        else:
            raise ValueError("Nivel no reconocido")
        return {"sesiones": [
            {"dia": dia, "modulos": [
                {"id": modulo_id, "tipo": tipo, "motivo": motivo}
                for modulo_id, tipo, motivo in modulos
            ]}
            for dia, modulos in sesiones
        ]}
