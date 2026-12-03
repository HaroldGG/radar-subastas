# PROGRESO – Radar de Subastas

> Leer este archivo al empezar cada sesión.

## Estado actual: Fase 1 construida — falta publicarla (ver "Pendiente")

## Hecho
- **Prueba de acceso a El Martillo (2026-12-03)**
  - Desde el entorno en la nube: responde bien (HTTP 200). Al principio el entorno de
    Claude bloqueaba el sitio; se creó un entorno "radar-subastas" que permite solo
    los sitios oficiales (El Martillo, Superbid, CISA) y la página de GitHub Pages.
  - robots.txt de El Martillo: `Disallow:` vacío → permite todo.
  - No se encontraron términos que prohíban la consulta automatizada (revisadas
    "Cómo funciona", "Cómo participar" y condiciones de un lote).
  - Desde GitHub Actions: **pendiente** (no se pudo subir el código, ver abajo). El
    flujo `robot.yml` ya incluye un paso de "Prueba de acceso" que lo comprueba.
- **Conector El Martillo** (`fuentes/el_martillo.py`)
  - El sitio pide los lotes a un servicio interno que responde JSON (POST al portlet
    `ZonaPublicaPublicacionLotes`). Lo usamos directamente: no hace falta Playwright.
  - Secciones: 914 virtuales, 913 presenciales, 918 sobre cerrado, Directa, Inmuebles,
    Remates. 8 lotes por página, pausa de 2 s entre páginas.
  - Primera consulta real: 233 lotes (226 virtuales, 2 ventas directas, 5 inmuebles).
    166 son de la DIAN (en su mayoría joyas).
  - Fotos: vienen incrustadas (base64) → el robot guarda miniaturas de 480 px en
    `docs/data/fotos/` y las borra cuando el lote sale.
  - Enlace oficial: `.../web/zona-comercial/detalle-virtuales?estateId=<id>` (probado).
  - El robot NO usa la petición `cmd=Visitas` del sitio (no altera sus contadores).
- **Robot** (`robot/ejecutar.py`): carga solo todos los conectores de `/fuentes`,
  marca NUEVO, pasa al historial los lotes cerrados o retirados, y si una fuente
  falla conserva el último dato bueno y registra el error.
- **GitHub Actions**: `robot.yml` (diario 6:00 a. m. Colombia = 11:00 UTC, y manual)
  y `publicar.yml` (publica `docs/` en GitHub Pages).
- **App PWA** (`docs/`): modos, filtros, orden, tarjetas con foto/NUEVO/cuenta
  regresiva, botón a la página oficial, banner antiestafa, pantalla Fuentes, pantalla
  "Mis datos" con exportar/importar respaldo. Funciona sin conexión (service worker).

## Pendiente
1. **Acceso de Claude al repositorio en GitHub** (el push fue rechazado: falta
   instalar la app de Claude en GitHub). Sin esto no se puede subir nada.
2. Llevar el trabajo a la rama `main` (los horarios automáticos de GitHub solo
   corren en `main`) — requiere el visto bueno del dueño.
3. En GitHub: Settings → Pages → Source: **GitHub Actions** (paso manual, una vez).
4. Ejecutar el robot una vez desde Actions y confirmar que El Martillo no bloquea a
   GitHub (regla 4).
5. Fase 2 y Fase 3 (ver el pedido original).

## Decisiones
- Datos en `docs/data/*.json` dentro del repositorio (público). Nada personal ahí.
- Datos personales: solo `localStorage` del celular (llave `radar-subastas.v1`).
- Modos: "Aprender" = mercancía, joyas, otro, motos, tope $2.000.000 (editable);
  "Normal" = carros, motos, inmuebles, lotes, maquinaria, sin tope. El filtro de
  categoría permite ver cualquier categoría aunque sea del otro modo.
- Lotes sin depósito o sin precio conocido NO se esconden con los filtros de dinero
  (se muestran como "No informado" / "A convenir"; no se inventa nada).
- Ventas directas con precio $5 en el sitio = precio "a convenir" (se guarda vacío).
- "Pedir consulta nueva al robot": la app abre la página del robot en GitHub para
  tocar "Run workflow". No se pone ninguna clave en la app porque el repositorio y la
  app son públicos (cualquiera podría usarla). El robot se niega a correr más de 2
  veces al día.
- NUEVO = no estaba en la consulta anterior del robot.
