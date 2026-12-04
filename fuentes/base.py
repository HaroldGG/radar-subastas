"""
Piezas comunes para todos los conectores de fuentes.

Un "conector" es un archivo en esta carpeta (/fuentes) que define una variable
llamada FUENTE con un objeto que hereda de la clase Fuente (ver _plantilla.py).
El robot (robot/ejecutar.py) encuentra solos todos los conectores: para agregar
una empresa nueva basta con crear un archivo nuevo aquí.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, timezone

import requests

# Hora de Colombia (UTC-5, sin horario de verano)
ZONA_CO = timezone(timedelta(hours=-5))

# Categorías estándar que entiende la app
CATEGORIAS = {
    "carro": "Carro",
    "moto": "Moto",
    "inmueble": "Inmueble",
    "lote_terreno": "Lote / terreno",
    "mercancia": "Mercancía",
    "joyas": "Joyas",
    "maquinaria": "Maquinaria",
    "otro": "Otro",
}

TIPOS_FUENTE = ("gubernamental", "bancaria", "privada")

# Identificación honesta del robot ante los sitios
USER_AGENT = (
    "Mozilla/5.0 (compatible; RadarSubastas/1.0; consulta diaria de informacion "
    "publica; +https://github.com/HaroldGG/radar-subastas)"
)


@dataclass
class Lote:
    """Formato estándar de un lote. Todos los conectores devuelven esto."""

    fuente: str                 # id del conector, ej. "el_martillo"
    id: str                     # id único dentro de la fuente
    entidad: str                # entidad vendedora (DIAN, SAE, Banco Popular...)
    numero_lote: str
    titulo: str
    categoria: str              # una de las llaves de CATEGORIAS
    ciudad: str
    enlace: str                 # página oficial del lote
    precio_base: float | None = None
    deposito_pct: float | None = None
    deposito_valor: float | None = None
    fecha_apertura: str | None = None   # ISO 8601 con zona horaria
    fecha_cierre: str | None = None     # ISO 8601 con zona horaria
    foto: str | None = None             # URL o ruta relativa a la app
    departamento: str = ""
    descripcion: str = ""
    tipo_venta: str = ""        # ej. "Subasta virtual", "Venta directa"
    comision_pct: float | None = None
    # Cobros que se suman al valor adjudicado (porcentajes). None = la fuente no lo dice.
    # Llaves: comision_pct, iva_comision_pct, iva_venta_pct, impuesto_remate_pct, segun_descripcion
    recargos: dict = field(default_factory=dict)
    estado: str = "abierto"     # abierto / cerrado / retirado
    visto_primera_vez: str | None = None  # lo llena el robot
    extra: dict = field(default_factory=dict)
    # Bytes de la foto cuando la fuente la entrega incrustada (no se guarda en JSON)
    foto_bytes: bytes | None = field(default=None, repr=False)

    def a_dict(self) -> dict:
        d = asdict(self)
        d.pop("foto_bytes", None)
        return d


class Fuente:
    """Clase base de un conector. Ver _plantilla.py para un ejemplo comentado."""

    id: str = ""                 # corto, sin espacios: "el_martillo"
    nombre: str = ""             # nombre para mostrar
    url: str = ""                # página oficial
    tipo: str = "privada"        # gubernamental / bancaria / privada
    modos: tuple = ("aprender", "normal")
    descripcion: str = ""
    pausa_segundos: float = 2.0  # pausa respetuosa entre páginas
    plazo_saldo: str = ""        # plazo para pagar el saldo si ganas, ej. "4 días hábiles"

    def __init__(self) -> None:
        self.sesion = requests.Session()
        self.sesion.headers["User-Agent"] = USER_AGENT
        self.sesion.headers["Accept-Language"] = "es-CO,es;q=0.9"
        # Avisos no graves de la última consulta (se muestran en la pantalla Fuentes)
        self.advertencias: list[str] = []

    def pausa(self) -> None:
        time.sleep(self.pausa_segundos)

    def obtener_lotes(self) -> list[Lote]:
        """Debe devolver la lista de lotes disponibles hoy. Si algo falla,
        lanzar una excepción: el robot la atrapa y marca la fuente con error."""
        raise NotImplementedError

    def info(self) -> dict:
        return {
            "id": self.id,
            "nombre": self.nombre,
            "url": self.url,
            "tipo": self.tipo,
            "modos": list(self.modos),
            "descripcion": self.descripcion,
            "plazo_saldo": self.plazo_saldo,
        }


def fecha_co(texto: str | None) -> str | None:
    """Convierte '2026-12-09 10:30:00' (hora Colombia) a ISO 8601 con zona."""
    if not texto:
        return None
    texto = texto.strip()
    for formato in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto, formato).replace(tzinfo=ZONA_CO).isoformat()
        except ValueError:
            continue
    return None


def ahora_co() -> datetime:
    return datetime.now(ZONA_CO).replace(microsecond=0)
