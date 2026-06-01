from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum

class CategoriaAviso(str, Enum):
    TRABAJOS = "trabajos"
    ALQUILER = "alquiler"
    TERRENOS = "terrenos"
    INMUEBLES = "inmuebles"
    SERVICIOS = "servicios"
    OTROS = "otros"

class MetadataTrabajo(BaseModel):
    puesto_oficial: Optional[str] = Field(None)
    modalidad: Optional[str] = Field(None)
    horario_detalle: Optional[str] = Field(None)
    frecuencia_pago: Optional[str] = Field(None)
    sueldo: Optional[str] = Field(None)
    experiencia_requerida: Optional[bool] = Field(None)
    genero_objetivo: Optional[str] = Field(None)
    edad_requerida: Optional[str] = Field(None)
    perfil_familiar: Optional[str] = Field(None)
    beneficios_ofrecidos: List[str] = Field(default_factory=list)
    requisitos_extras: List[str] = Field(default_factory=list)

class MetadataAlquiler(BaseModel):
    tipo_propiedad: Optional[str] = Field(None)
    precio_mensual: Optional[str] = Field(None)
    nro_habitaciones: Optional[int] = Field(None)
    nro_banos: Optional[int] = Field(None)
    acepta_mascotas: Optional[bool] = Field(None)
    perfil_inquilino: Optional[str] = Field(None)
    servicios_incluidos: List[str] = Field(default_factory=list)
    garantia: Optional[str] = Field(None)

class MetadataTerreno(BaseModel):
    tipo_terreno: Optional[str] = Field(None)
    area_m2: Optional[float] = Field(None)
    precio_total: Optional[str] = Field(None)
    trato_directo: Optional[bool] = Field(None)
    servicios_disponibles: List[str] = Field(default_factory=list)

class MetadataInmueble(BaseModel):
    tipo_inmueble: Optional[str] = Field(None)
    precio: Optional[str] = Field(None)
    nro_habitaciones: Optional[int] = Field(None)
    nro_banos: Optional[int] = Field(None)
    nro_cocheras: Optional[int] = Field(None)
    area_m2: Optional[float] = Field(None)

class MetadataOtros(BaseModel):
    detalles_adicionales: List[str] = Field(default_factory=list)

class ReestructuracionItem(BaseModel):
    titulo_oficial: str = Field(description="Título corto y estandarizado extraído de la descripción")
    metadata_trabajo: Optional[MetadataTrabajo] = None
    metadata_alquiler: Optional[MetadataAlquiler] = None
    metadata_terreno: Optional[MetadataTerreno] = None
    metadata_inmueble: Optional[MetadataInmueble] = None
    metadata_otros: Optional[MetadataOtros] = None