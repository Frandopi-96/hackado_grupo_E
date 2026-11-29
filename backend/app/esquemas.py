"""Modelos de entrada y salida de la API (Pydantic)."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

# Opciones del formulario inicial (HU1). Ninguna es un dato personal.
Nivel = Literal["nunca", "algo", "otro_lenguaje"]
Interes = Literal["datos", "web", "automatizar", "ia"]
Objetivo = Literal["empleo", "mejorar_trabajo", "curiosidad"]
Disponibilidad = Literal[15, 30, 60]


class RegistroIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    apellidos: str = Field(min_length=1, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    es_menor: bool


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class BorrarCuentaIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class AlumnoOut(BaseModel):
    id: UUID
    nombre: str
    es_menor: bool


class PerfilIn(BaseModel):
    nivel: Nivel
    intereses: list[Interes] = Field(min_length=1, max_length=4)
    objetivo: Objetivo
    disponibilidad_min: Disponibilidad
    por_empresa: bool

    @field_validator("intereses")
    @classmethod
    def sin_repetidos(cls, v: list[str]) -> list[str]:
        if len(set(v)) != len(v):
            raise ValueError("Los intereses no pueden repetirse")
        return v


class PerfilOut(PerfilIn):
    pass


class ModuloCatalogo(BaseModel):
    id: int = Field(gt=0)
    titulo: str = Field(min_length=1)


class CursoCatalogo(BaseModel):
    id: str = Field(min_length=1)
    titulo: str = Field(min_length=1)
    descripcion: str = Field(min_length=1)
    modulos: list[ModuloCatalogo] = Field(min_length=1)


class CursoInscrito(CursoCatalogo):
    progreso: int = Field(ge=0, le=100)


class CursosOut(BaseModel):
    inscritos: list[CursoInscrito]
    disponibles: list[CursoCatalogo]


class InscripcionOut(BaseModel):
    curso_id: str


class VideoItinerario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    titulo: str
    tipo: Literal["recomendado", "opcional"]
    motivo: str = Field(default="", max_length=200)


class ModuloItinerario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: int = Field(gt=0)
    tipo: Literal["recomendado", "opcional"]
    motivo: str = Field(min_length=1, max_length=200)
    videos: list[VideoItinerario] = Field(default_factory=list)

    @field_validator("motivo")
    @classmethod
    def motivo_no_vacio(cls, valor: str) -> str:
        valor = valor.strip()
        if not valor:
            raise ValueError("El motivo no puede estar vacío")
        return valor


class SesionItinerario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dia: int = Field(gt=0)
    modulos: list[ModuloItinerario] = Field(min_length=1)


class ItinerarioGenerado(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sesiones: list[SesionItinerario] = Field(min_length=1)


class ModuloItinerarioOut(ModuloItinerario):
    titulo: str


class SesionItinerarioOut(BaseModel):
    dia: int
    modulos: list[ModuloItinerarioOut]


class ItinerarioOut(BaseModel):
    curso_id: str
    sesiones: list[SesionItinerarioOut]
