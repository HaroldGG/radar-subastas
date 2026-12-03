# Radar de Subastas

App para el celular que reúne lotes de subastas **oficiales** de Colombia, los filtra por
presupuesto y lleva a la página oficial para ver más y pujar. La app **nunca** puja, paga ni
inicia sesión.

- `fuentes/` – un archivo por empresa de subastas (ver `_plantilla.py` para agregar una).
- `robot/` – el robot que consulta las fuentes una vez al día (GitHub Actions).
- `docs/` – la app (PWA) que se publica en GitHub Pages; `docs/data/` son los datos del robot.
- `PROGRESO.md` – lo hecho, lo pendiente y las decisiones.
