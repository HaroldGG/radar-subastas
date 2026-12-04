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
from urllib.parse import quote

from .base import Fuente, Lote, fecha_co

BASE = "https://www.elmartillo.com.co"
SERVICIO = (
    BASE + "/inicio?p_p_id=ZonaPublicaPublicacionLotes&p_p_lifecycle=2"
    "&p_p_state=normal&p_p_mode=view&p_p_cacheability=cacheLevelPage"
)
PREFIJO = "_ZonaPublicaPublicacionLotes_"

# sección -> (nombre legible, ruta de detalle, auctionTypeName que exige el enlace)
# (2026-12-04: sin el parámetro auctionTypeName el detalle muestra "Se ha producido un error")
SECCIONES = {
    "914": ("Subasta virtual", "detalle-virtuales", "Venta Virtual"),
    "913": ("Subasta presencial", "detalle-presenciales", "Venta Presencial"),
    "918": ("Sobre cerrado", "detalle-sobre-cerrado", "Sobre Cerrado"),
    "Directa": ("Venta directa", "detalle-directas", "Venda Directa"),  # así, con "Venda", lo escribe el sitio
    "Inmuebles": ("Inmueble (venta)", "detalle-inmuebles", "Inmueble"),
    "Remates": ("Remate judicial", "detalle-remate-judicial", "Remate Judicial"),
}
TEXTO_ERROR_DETALLE = "Se ha producido un error"
MAX_DESCRIPCION = 2500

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


def _pct(texto: str) -> float:
    return float(texto.replace(",", "."))


def _recargos(descripcion: str, comision_campo, iva_comision_campo) -> dict:
    """Lee de la descripción del lote los cobros que se suman al valor adjudicado.
    Solo usa lo que el texto o los campos del sitio dicen; lo que no aparece queda en None."""
    t = re.sub(r"\s+", " ", descripcion or "")
    r = {"comision_pct": None, "iva_comision_pct": None, "iva_venta_pct": None,
         "impuesto_remate_pct": None, "segun_descripcion": False}
    m = (re.search(r"comisi[oó]n del\s*(\d+(?:[.,]\d+)?)\s*%", t, re.I)
         or re.search(r"(\d+(?:[.,]\d+)?)\s*%\s*(?:sobre el valor adjudicado\s*)?por\s*concepto\s*de\s*comisi", t, re.I))
    if m:
        r["comision_pct"] = _pct(m.group(1))
        r["segun_descripcion"] = True
    elif _numero(comision_campo):
        r["comision_pct"] = float(comision_campo)
    if r["comision_pct"] is not None:
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*%\s*(?:de|por concepto de)?\s*IVA\s*sobre (?:el valor de )?la comisi", t, re.I) \
            or re.search(r"IVA\s*del\s*(\d+(?:[.,]\d+)?)\s*%\s*sobre (?:el valor de )?(?:la|esta) comisi", t, re.I)
        r["iva_comision_pct"] = _pct(m.group(1)) if m else (_numero(iva_comision_campo) or None)
    m = re.search(r"IVA\s*del\s*(\d+(?:[.,]\d+)?)\s*%\s*sobre (?:el valor (?:de )?adjudica|la venta)", t, re.I) \
        or re.search(r"recargo del\s*(\d+(?:[.,]\d+)?)\s*%\s*del IVA sobre el valor adjudicado", t, re.I)
    if m:
        r["iva_venta_pct"] = _pct(m.group(1))
        r["segun_descripcion"] = True
    m = re.search(r"impuesto de remate del\s*(\d+(?:[.,]\d+)?)\s*%", t, re.I)
    if m:
        r["impuesto_remate_pct"] = _pct(m.group(1))
        r["segun_descripcion"] = True
    return r


class ElMartillo(Fuente):
    id = "el_martillo"
    nombre = "El Martillo del Banco Popular"
    url = BASE
    tipo = "bancaria"
    modos = ("aprender", "normal")
    plazo_saldo = "4 días hábiles"
    descripcion = (
        "Martillo del Banco Popular. Vende bienes de la DIAN, SAE, Banco Popular, "
        "entidades públicas y empresas: joyas, vehículos, chatarra, inmuebles y más. "
        "El saldo se paga en 4 días hábiles; comisión usual 2,5 % + IVA. Algunos lotes (p. ej. DIAN) suman impuesto de remate e IVA sobre el valor."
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
        for seccion, (tipo_venta, ruta, tipo_enlace) in SECCIONES.items():
            for it in self._seccion(seccion):
                lote = self._convertir(seccion, tipo_venta, ruta, tipo_enlace, it)
                if lote and lote.id not in vistos:
                    vistos.add(lote.id)
                    lotes.append(lote)
        if not lotes:
            raise RuntimeError("El Martillo no devolvió ningún lote (¿cambió el sitio?)")
        self._verificar_enlaces(lotes)
        return lotes

    def _verificar_enlaces(self, lotes: list[Lote]) -> None:
        """Abre el enlace oficial de un lote por cada tipo de venta para confirmar
        que la página de detalle carga (si no, la app lo avisa)."""
        probados = set()
        for lote in lotes:
            if lote.tipo_venta in probados:
                continue
            probados.add(lote.tipo_venta)
            try:
                r = self.sesion.get(lote.enlace, timeout=90)
                if r.status_code != 200 or TEXTO_ERROR_DETALLE in r.text:
                    self.advertencias.append(
                        f"El enlace oficial de los lotes de tipo '{lote.tipo_venta}' no abre bien. "
                        "Si pasa, busca el lote por su número en el sitio oficial.")
            except Exception as e:
                self.advertencias.append(f"No se pudo verificar el enlace oficial ({type(e).__name__}).")
            self.pausa()

    def _convertir(self, seccion, tipo_venta, ruta, tipo_enlace, it) -> Lote | None:
        if it.get("id") is None:
            return None
        enlace = f"{BASE}/web/zona-comercial/{ruta}?estateId={it['id']}&auctionTypeName={quote(tipo_enlace)}"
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
                descripcion=(it.get("description") or "")[:MAX_DESCRIPCION],
                tipo_venta=tipo_venta,
                recargos=_recargos(it.get("description"), None, None),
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
            descripcion=(it.get("description") or "")[:MAX_DESCRIPCION],
            tipo_venta=tipo_venta,
            comision_pct=_numero(it.get("comission")),
            recargos=_recargos(it.get("description"), it.get("comission"), it.get("taxComission")),
            estado="retirado" if it.get("retiredAuction") else "abierto",
            extra={k: v for k, v in extra.items() if v not in (None, "")},
            foto_bytes=_foto(it.get("lotImage")),
        )


FUENTE = ElMartillo()
