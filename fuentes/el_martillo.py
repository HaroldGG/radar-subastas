"""
Conector: El Martillo del Banco Popular (https://www.elmartillo.com.co)

Cómo carga la información (revisado el 2026-12-03):
- robots.txt permite todo ("Disallow:" vacío).
- La página de inicio pide los lotes con una petición POST a un servicio interno
  que responde JSON (portlet "ZonaPublicaPublicacionLotes"). Leemos ese mismo
  JSON: es más estable que leer el HTML y no hace falta un navegador.
- Secciones (parámetro "cmd"): 914 = ventas virtuales, 913 = presenciales,
  918 = sobre cerrado, Directa = ventas directas, Inmuebles, Remates = remates
  judiciales. Cada página trae 8 lotes y dice cuántas páginas hay (totalPages).
- Las fotos vienen incrustadas en el JSON (base64). El robot guarda una miniatura.
- El detalle oficial de un lote abre con .../detalle-virtuales?estateId=<id>.
- IMPORTANTE: el sitio cuenta "visitas" con otra petición (cmd=Visitas). El
  robot NUNCA la usa, para no alterar las estadísticas del sitio.
"""
from __future__ import annotations

import base64
import re

from .base import Fuente, Lote, fecha_co

BASE = "https://www.elmartillo.com.co"
SERVICIO = (
    BASE + "/inicio?p_p_id=ZonaPublicaPublicacionLotes&p_p_lifecycle=2"
    "&p_p_state=normal&p_p_mode=view&p_p_cacheability=cacheLevelPage"
)
PREFIJO = "_ZonaPublicaPublicacionLotes_"

# sección -> (nombre legible, ruta de detalle)
SECCIONES = {
    "914": ("Subasta virtual", "detalle-virtuales"),
    "913": ("Subasta presencial", "detalle-presenciales"),
    "918": ("Sobre cerrado", "detalle-sobre-cerrado"),
    "Directa": ("Venta directa", "detalle-directas"),
    "Inmuebles": ("Inmueble (venta)", "detalle-inmuebles"),
    "Remates": ("Remate judicial", "detalle-remate-judicial"),
}

MAX_PAGINAS = 80  # tope de seguridad (hoy hay ~29 páginas de virtuales)


def _entidad(vendedor: str) -> str:
    """Nombres cortos y reconocibles para las entidades más comunes."""
    v = (vendedor or "").strip().rstrip("-").strip()
    bajo = v.lower()
    if "impue" in bajo and ("direcci" in bajo or "unidad administrativa" in bajo):
        return "DIAN"
    if "sociedad de activos especiales" in bajo or bajo.startswith("sae"):
        return "SAE"
    if bajo.startswith("banco popular"):
        return "Banco Popular"
    return v


def _categoria(familia: str, categoria: str, texto: str = "") -> str:
    f = (familia or "").lower()
    c = (categoria or "").lower()
    t = (texto or "").lower()
    if "moto" in c:
        return "moto"
    if "veh" in f:
        return "carro"
    if "joya" in c:
        return "joyas"
    if "inmueble" in f or c in ("lote", "casalote", "finca", "casa", "apartamento", "local comercial", "bodega", "oficina"):
        if c in ("lote",) or "terreno" in c:
            return "lote_terreno"
        return "inmueble"
    if "maquinaria" in f or "maquinaria" in c or "equipos industriales" in t or "válvulas" in t:
        return "maquinaria"
    if f or c:
        return "mercancia"
    return "otro"


def _titulo(descripcion: str, categoria: str) -> str:
    d = re.sub(r"\s+", " ", descripcion or "").strip()
    d = re.sub(r"^(un lote compuesto por:?|un lote de|un lote con|lote de)\s*", "", d, flags=re.I)
    d = d[:1].upper() + d[1:]
    if len(d) > 90:
        d = d[:90].rsplit(" ", 1)[0].rstrip(",;:.") + "…"
    if categoria and not d.lower().startswith(categoria.lower()):
        return f"{categoria}: {d}" if d else categoria
    return d or categoria


def _numero(v) -> float | None:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def _foto(imagenes) -> bytes | None:
    if not imagenes:
        return None
    try:
        return base64.b64decode(imagenes[0].get("image") or "")
    except Exception:
        return None


class ElMartillo(Fuente):
    id = "el_martillo"
    nombre = "El Martillo del Banco Popular"
    url = BASE
    tipo = "bancaria"
    modos = ("aprender", "normal")
    descripcion = (
        "Martillo del Banco Popular. Vende bienes de la DIAN, SAE, Banco Popular, "
        "entidades públicas y empresas: joyas, vehículos, chatarra, inmuebles y más. "
        "El saldo se paga en 4 días hábiles; comisión usual 2,5 % + IVA sobre la adjudicación."
    )

    def _pagina(self, seccion: str, pagina: int) -> dict:
        r = self.sesion.post(
            SERVICIO,
            data={
                PREFIJO + "cmd": seccion,
                PREFIJO + "seleccionBE": seccion,
                PREFIJO + "pageToLoadBE": pagina,
            },
            timeout=90,
        )
        r.raise_for_status()
        datos = r.json()
        estado = (datos.get("msgRsHdr") or {}).get("status") or {}
        if str(estado.get("statusCode", 200)) not in ("200", "204"):
            raise RuntimeError(f"El Martillo respondió estado {estado}")
        return datos.get("payload") or {}

    def _seccion(self, seccion: str) -> list[dict]:
        items, pagina = [], 0
        while pagina < MAX_PAGINAS:
            payload = self._pagina(seccion, pagina)
            nuevos = payload.get("items") or []
            items.extend(nuevos)
            pagina += 1
            self.pausa()
            if not nuevos or pagina >= int(payload.get("totalPages") or 0):
                break
        return items

    def obtener_lotes(self) -> list[Lote]:
        lotes: list[Lote] = []
        vistos = set()
        for seccion, (tipo_venta, ruta) in SECCIONES.items():
            for it in self._seccion(seccion):
                lote = self._convertir(seccion, tipo_venta, ruta, it)
                if lote and lote.id not in vistos:
                    vistos.add(lote.id)
                    lotes.append(lote)
        if not lotes:
            raise RuntimeError("El Martillo no devolvió ningún lote (¿cambió el sitio?)")
        return lotes

    def _convertir(self, seccion, tipo_venta, ruta, it) -> Lote | None:
        if it.get("id") is None:
            return None
        enlace = f"{BASE}/web/zona-comercial/{ruta}?estateId={it['id']}"
        if seccion in ("Directa", "Inmuebles", "Remates"):
            texto = it.get("title") or it.get("type") or tipo_venta
            ciudad = (it.get("cityName") or "").title()
            titulo = f"{texto} en {ciudad}" if seccion == "Inmuebles" and ciudad else texto
            familia = "Inmuebles" if seccion == "Inmuebles" else ""
            cat = _categoria(familia, it.get("type") or "", texto)
            if seccion == "Remates" and cat in ("mercancia", "otro"):
                cat = "otro"
            precio = _numero(it.get("baseValue"))
            if precio is not None and precio < 1000:
                precio = None  # el sitio pone $5 cuando el precio es "a convenir"
            extra = {k: it.get(k) for k in ("groundArea", "buildingArea", "address", "visits") if it.get(k)}
            imgs = it.get("estateImage") or it.get("directSaleImages") or it.get("judicialAuctionImages")
            return Lote(
                fuente=self.id,
                id=f"{seccion}-{it['id']}",
                entidad=_entidad(it.get("sellerName") or "Banco Popular"),
                numero_lote=str(it.get("stockNumber") or it.get("id")),
                titulo=_titulo(titulo, ""),
                categoria=cat,
                ciudad=ciudad,
                departamento=(it.get("stateName") or "").title(),
                enlace=enlace,
                precio_base=precio,
                fecha_cierre=fecha_co(it.get("auctionDate")),
                descripcion=(it.get("description") or "")[:600],
                tipo_venta=tipo_venta,
                extra=extra,
                foto_bytes=_foto(imgs),
            )

        precio = _numero(it.get("baseValue"))
        deposito = _numero(it.get("depositValue"))
        cierre = it.get("endDate") or it.get("eventStartDate")
        extra = {
            "visitas": it.get("visits"),
            "familia": it.get("familyName"),
            "subcategoria": it.get("categoryName"),
            "direccion_exhibicion": it.get("cellarAddress"),
            "horario_exhibicion": it.get("exhibitionHour"),
        }
        if _numero(it.get("assignedValue")):
            extra["valor_adjudicado"] = float(it["assignedValue"])
        if it.get("offersNumber"):
            extra["numero_ofertas"] = it.get("offersNumber")
        if it.get("retiredAuction"):
            extra["retirado"] = True
        return Lote(
            fuente=self.id,
            id=f"{seccion}-{it['id']}",
            entidad=_entidad(it.get("sellerName")),
            numero_lote=str(it.get("lotCode") or ""),
            titulo=_titulo(it.get("description") or "", it.get("categoryName") or ""),
            categoria=_categoria(it.get("familyName"), it.get("categoryName"), it.get("description")),
            ciudad=(it.get("cellarCityName") or "").title(),
            departamento=(it.get("cellarStateName") or "").title(),
            enlace=enlace,
            precio_base=precio,
            deposito_valor=deposito,
            deposito_pct=round(deposito / precio * 100, 1) if precio and deposito else None,
            fecha_apertura=fecha_co(it.get("startDate")),
            fecha_cierre=fecha_co(cierre),
            descripcion=(it.get("description") or "")[:600],
            tipo_venta=tipo_venta,
            comision_pct=_numero(it.get("comission")),
            estado="retirado" if it.get("retiredAuction") else "abierto",
            extra={k: v for k, v in extra.items() if v not in (None, "")},
            foto_bytes=_foto(it.get("lotImage")),
        )


FUENTE = ElMartillo()
