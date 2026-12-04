"""
Robot de Radar de Subastas.

Uso:
  python -m robot.ejecutar                 # consulta todas las fuentes y guarda
  python -m robot.ejecutar --manual        # igual, pero respeta el tope diario
  python -m robot.ejecutar --solo el_martillo --sin-guardar   # prueba un conector

Guarda en docs/data/ (lo que lee la app):
  lotes.json     -> lotes abiertos de todas las fuentes
  historial.json -> lotes que ya cerraron o desaparecieron
  estado.json    -> estado de cada fuente y hora de la última consulta
  fotos/         -> miniaturas de las fotos (cuando la fuente las incrusta)
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import sys
import traceback
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from fuentes import cargar_fuentes  # noqa: E402
from fuentes.base import ahora_co, Lote  # noqa: E402

MAX_EJECUCIONES_DIA = 2
MAX_HISTORIAL = 20000

# Fuentes que aún no tienen conector: se muestran en la app solo con su enlace.
PROXIMAMENTE = [
    {"id": "superbid", "nombre": "Superbid Colombia", "url": "https://www.superbid.com.co",
     "tipo": "privada", "nota": "Conector previsto para la Fase 2."},
    {"id": "cisa", "nombre": "CISA – Inmuebles del Estado", "url": "https://inmuebles.cisa.gov.co/PortalComercializacion",
     "tipo": "gubernamental", "nota": "Conector previsto para la Fase 2."},
]


def leer_json(ruta: Path, defecto):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def escribir_json(ruta: Path, datos) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, ruta)


def clave(l: dict) -> str:
    return f"{l['fuente']}:{l['id']}"


def ya_cerro(l: dict, ahora: datetime) -> bool:
    c = l.get("fecha_cierre")
    if not c:
        return False
    try:
        return datetime.fromisoformat(c) < ahora
    except ValueError:
        return False


def guardar_foto(lote: Lote, carpeta_datos: Path) -> str | None:
    """Guarda una miniatura (máx. 480 px) y devuelve la ruta relativa para la app."""
    if not lote.foto_bytes:
        return lote.foto
    nombre = re.sub(r"[^A-Za-z0-9_-]", "_", lote.id) + ".jpg"
    ruta = carpeta_datos / "fotos" / lote.fuente / nombre
    if not ruta.exists():
        try:
            from PIL import Image
            img = Image.open(io.BytesIO(lote.foto_bytes))
            img = img.convert("RGB")
            img.thumbnail((480, 480))
            ruta.parent.mkdir(parents=True, exist_ok=True)
            img.save(ruta, "JPEG", quality=70, optimize=True, progressive=True)
        except Exception as e:  # foto dañada: seguimos sin foto
            print(f"   (foto omitida para {lote.id}: {e})")
            return None
    return f"data/fotos/{lote.fuente}/{nombre}"


def formato_pesos(v) -> str:
    return "—" if v is None else "$" + f"{v:,.0f}".replace(",", ".")


def main() -> int:
    ap = argparse.ArgumentParser(description="Robot de Radar de Subastas")
    ap.add_argument("--solo", help="id de una sola fuente para probar")
    ap.add_argument("--sin-guardar", action="store_true", help="solo muestra ejemplos")
    ap.add_argument("--manual", action="store_true", help="ejecución pedida a mano (aplica tope diario)")
    ap.add_argument("--datos", default=str(RAIZ / "docs" / "data"))
    args = ap.parse_args()

    datos = Path(args.datos)
    ahora = ahora_co()
    hoy = ahora.date().isoformat()

    estado = leer_json(datos / "estado.json", {})
    ejecuciones = estado.get("ejecuciones", {})
    if args.manual and not args.sin_guardar and ejecuciones.get(hoy, 0) >= MAX_EJECUCIONES_DIA:
        print(f"Hoy ({hoy}) el robot ya consultó {ejecuciones[hoy]} veces. "
              f"Para respetar los sitios, el máximo es {MAX_EJECUCIONES_DIA} al día. No se consulta.")
        return 0

    anteriores = leer_json(datos / "lotes.json", {}).get("lotes", [])
    previos = {clave(l): l for l in anteriores}
    historial = leer_json(datos / "historial.json", {}).get("lotes", [])
    en_historial = {clave(l): i for i, l in enumerate(historial)}
    estado_fuentes = {f["id"]: f for f in estado.get("fuentes", [])}

    fuentes = cargar_fuentes()
    if args.solo:
        fuentes = [f for f in fuentes if f.id == args.solo]
        if not fuentes:
            print(f"No existe la fuente '{args.solo}'")
            return 1

    nuevos_lotes: list[dict] = []
    salieron: list[dict] = []
    info_fuentes = []
    resumen = []

    for fuente in fuentes:
        print(f"→ Consultando {fuente.nombre} ...")
        info = {**fuente.info(), **{k: v for k, v in estado_fuentes.get(fuente.id, {}).items()
                                     if k in ("ultima_ok", "cantidad")}}
        info["ultimo_intento"] = ahora.isoformat()
        tenia_datos = bool(info.get("ultima_ok"))
        try:
            lotes = fuente.obtener_lotes()
        except Exception as e:
            traceback.print_exc()
            info["error"] = f"{type(e).__name__}: {e}"[:300]
            info["ok"] = False
            # Conservamos los últimos datos buenos de esta fuente
            conservados = [dict(l, nuevo=False) for l in anteriores if l["fuente"] == fuente.id]
            nuevos_lotes.extend(conservados)
            print(f"   ✗ Error. Se conservan {len(conservados)} lotes del último dato bueno.")
            resumen.append(f"- ❌ {fuente.nombre}: {info['error']}")
            info_fuentes.append(info)
            continue

        print(f"   ✓ {len(lotes)} lotes recibidos")
        for a in fuente.advertencias:
            print(f"   ⚠ {a}")
        if args.sin_guardar:
            for l in lotes[:: max(1, len(lotes) // 6)][:6]:
                print(f"   · [{l.categoria}] {l.titulo} | {l.entidad} | {l.ciudad} | base {formato_pesos(l.precio_base)}"
                      f" | depósito {formato_pesos(l.deposito_valor)} | cierre {l.fecha_cierre} | {l.enlace}"
                      f" | foto {'sí' if l.foto_bytes or l.foto else 'no'}")
            continue

        actuales = set()
        for lote in lotes:
            d = lote.a_dict()
            d["foto"] = guardar_foto(lote, datos)
            k = clave(d)
            if ya_cerro(d, ahora):
                d["estado"] = "cerrado"
                salieron.append(d)
                continue
            actuales.add(k)
            previo = previos.get(k)
            d["visto_primera_vez"] = (previo or {}).get("visto_primera_vez") or ahora.isoformat()
            d["nuevo"] = previo is None and tenia_datos
            nuevos_lotes.append(d)

        for k, l in previos.items():
            if l["fuente"] == fuente.id and k not in actuales:
                l = dict(l)
                l["estado"] = "cerrado" if ya_cerro(l, ahora) or not l.get("fecha_cierre") else "retirado"
                salieron.append(l)

        info.update(ok=True, error=None, ultima_ok=ahora.isoformat(), cantidad=len(actuales),
                    advertencia=" ".join(fuente.advertencias) or None)
        info_fuentes.append(info)
        resumen.append(f"- ✅ {fuente.nombre}: {len(actuales)} lotes abiertos, "
                       f"{sum(1 for l in nuevos_lotes if l['fuente'] == fuente.id and l.get('nuevo'))} nuevos")

    if args.sin_guardar:
        return 0

    # Fuentes que no se consultaron en esta corrida (--solo): se dejan como estaban
    consultadas = {f.id for f in fuentes}
    for l in anteriores:
        if l["fuente"] not in consultadas:
            nuevos_lotes.append(l)
    for fid, f in estado_fuentes.items():
        if fid not in consultadas:
            info_fuentes.append(f)

    # Historial: lotes que cerraron o desaparecieron (sin foto, para no llenar el repositorio)
    for l in salieron:
        l = {k: v for k, v in l.items() if k not in ("foto", "nuevo")}
        l["fecha_salida"] = ahora.isoformat()
        k = clave(l)
        if k in en_historial:
            historial[en_historial[k]] = {**historial[en_historial[k]], **l,
                                          "fecha_salida": historial[en_historial[k]].get("fecha_salida")}
        else:
            en_historial[k] = len(historial)
            historial.append(l)
    historial = historial[-MAX_HISTORIAL:]

    # Borrar miniaturas de lotes que ya no están abiertos
    usadas = {l.get("foto") for l in nuevos_lotes if l.get("foto")}
    carpeta_fotos = datos / "fotos"
    if carpeta_fotos.exists():
        for f in carpeta_fotos.rglob("*.jpg"):
            if f"data/{f.relative_to(datos).as_posix()}" not in usadas:
                f.unlink()

    nuevos_lotes.sort(key=lambda l: (l.get("fecha_cierre") or "9999", l["fuente"], l["id"]))
    ejecuciones[hoy] = ejecuciones.get(hoy, 0) + 1
    ejecuciones = dict(sorted(ejecuciones.items())[-14:])

    escribir_json(datos / "lotes.json", {"generado": ahora.isoformat(), "lotes": nuevos_lotes})
    escribir_json(datos / "historial.json", {"generado": ahora.isoformat(), "lotes": historial})
    escribir_json(datos / "estado.json", {
        "actualizado": ahora.isoformat(),
        "ejecuciones": ejecuciones,
        "max_ejecuciones_dia": MAX_EJECUCIONES_DIA,
        "fuentes": sorted(info_fuentes, key=lambda f: f["nombre"]),
        "proximamente": PROXIMAMENTE,
    })

    texto = (f"## Radar de Subastas – consulta del {ahora.strftime('%Y-%m-%d %H:%M')} (hora Colombia)\n"
             + "\n".join(resumen)
             + f"\n\nTotal abiertos: {len(nuevos_lotes)} · Pasaron al historial: {len(salieron)}\n")
    print(texto)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
