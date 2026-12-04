"""
PLANTILLA PARA UN CONECTOR NUEVO
================================
Pasos para agregar una empresa de subastas:

1. Copia este archivo con un nombre nuevo SIN guion bajo al inicio,
   por ejemplo:  fuentes/superbid.py
   (los archivos que empiezan por "_" se ignoran; por eso esta plantilla no corre).
2. Antes de programar, revisa en el sitio real:
   - https://SITIO/robots.txt y los términos de uso: si prohíben la extracción
     automática, NO hagas el conector; agrega solo el enlace en la app.
   - Cómo cargan los lotes (en el navegador: Herramientas de desarrollador >
     Red). Si hay un JSON o API interna, úsala (más estable que el HTML).
3. Llena los datos de la clase y la función obtener_lotes().
4. Prueba:  python -m robot.ejecutar --solo superbid --sin-guardar
   y revisa que los ejemplos que imprime coincidan con la página real.
5. Listo: el robot y la app lo incluyen solos (pantalla "Fuentes").

Reglas:
- Usa self.sesion (ya trae un User-Agent honesto) y self.pausa() entre páginas.
- Nunca inicies sesión, pujes ni envíes formularios que cambien algo en el sitio.
- Si algo falla, lanza una excepción: el robot marcará la fuente con error y
  conservará los últimos datos buenos, sin afectar a las demás fuentes.
- No inventes datos: si un campo no existe en la fuente, déjalo en None.
"""
from __future__ import annotations

from .base import Fuente, Lote, fecha_co


class MiFuente(Fuente):
    id = "mi_fuente"                    # corto, único, sin espacios
    nombre = "Nombre visible de la empresa"
    url = "https://www.ejemplo.com.co"  # página oficial
    tipo = "privada"                    # gubernamental / bancaria / privada
    modos = ("aprender", "normal")      # en qué modos de la app aparece
    descripcion = "Una frase que explique qué vende y cómo funciona."
    pausa_segundos = 2.0
    plazo_saldo = ""                    # ej. "4 días hábiles" (plazo para pagar si ganas)

    def obtener_lotes(self) -> list[Lote]:
        lotes = []
        pagina = 1
        while True:
            r = self.sesion.get(f"{self.url}/api/lotes", params={"page": pagina}, timeout=60)
            r.raise_for_status()
            datos = r.json()
            for item in datos.get("items", []):
                lotes.append(Lote(
                    fuente=self.id,
                    id=str(item["id"]),
                    entidad=item.get("vendedor") or "",
                    numero_lote=str(item.get("numero") or ""),
                    titulo=item.get("titulo") or "",
                    categoria="otro",  # carro, moto, inmueble, lote_terreno, mercancia, joyas, maquinaria, otro
                    ciudad=item.get("ciudad") or "",
                    enlace=f"{self.url}/lote/{item['id']}",
                    precio_base=item.get("precio"),
                    deposito_pct=None,
                    deposito_valor=None,
                    fecha_apertura=fecha_co(item.get("inicio")),   # "AAAA-MM-DD HH:MM:SS" hora Colombia
                    fecha_cierre=fecha_co(item.get("cierre")),
                    foto=item.get("foto_url"),                     # URL de la foto, si existe
                    # Porcentajes que se suman al valor adjudicado (None si la fuente no lo dice)
                    recargos={"comision_pct": None, "iva_comision_pct": None,
                              "iva_venta_pct": None, "impuesto_remate_pct": None},
                ))
            if not datos.get("hay_mas"):
                break
            pagina += 1
            self.pausa()
        return lotes


FUENTE = MiFuente()
