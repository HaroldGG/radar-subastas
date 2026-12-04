# PROGRESO – Radar de Subastas

> Leer este archivo al empezar cada sesión.

## Estado actual: Fase 1 publicada + costo real y comparador de mercado (adelantados por pedido del dueño)

## Hecho
- **Prueba de acceso a El Martillo (2026-12-03)**
  - Desde el entorno en la nube: responde bien (HTTP 200). Al principio el entorno de
    Claude bloqueaba el sitio; se creó un entorno "radar-subastas" que permite solo
    los sitios oficiales (El Martillo, Superbid, CISA) y la página de GitHub Pages.
  - robots.txt de El Martillo: `Disallow:` vacío → permite todo.
  - No se encontraron términos que prohíban la consulta automatizada (revisadas
    "Cómo funciona", "Cómo participar" y condiciones de un lote).
  - Desde GitHub Actions (2026-12-04): **funciona**. El robot corrió en la rama de
    trabajo, El Martillo respondió bien y se obtuvieron 234 lotes.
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
1. Visto bueno del dueño a la Fase 1 → luego Fase 2 y Fase 3 (ver el pedido original).

## Cambios del 2026-12-04 (comentarios del dueño)
- **Enlaces oficiales rotos:** El Martillo ahora exige el parámetro `auctionTypeName`
  en el enlace del detalle (sin él muestra "Se ha producido un error"). Corregido en el
  conector y, para los datos ya guardados, también en la app. El robot ahora abre un
  enlace por tipo de venta en cada consulta y avisa en "Fuentes" si dejan de abrir.
- **Costo real (adelanto de la Fase 2):** el conector lee de la descripción oficial de
  cada lote los recargos: comisión, IVA sobre la comisión, IVA sobre el valor adjudicado
  e impuesto de remate. Ejemplo real: lotes de la DIAN = +5 % remate + 19 % IVA +
  2,4 % comisión + 19 % IVA de la comisión ≈ **+26,86 %** sobre lo adjudicado.
  La app muestra el costo real en cada tarjeta y una calculadora con tu oferta, gastos
  extra editables, depósito, saldo y alerta contra "Mi capital disponible".
  La descripción guardada se amplió a 2.500 caracteres (antes 600) para no perder recargos.
- **Comparador de mercado (adelanto de la Fase 3):** escribes el precio de algo similar y
  la app calcula el margen en verde (≥ 15 %), amarillo (0–15 %) o rojo (pérdida). Trae
  enlaces de búsqueda a Mercado Libre, Fasecolda (vehículos) y Finca Raíz (inmuebles).
  No se buscan precios automáticamente: serían adivinanzas y podrían engañar.
- Los datos con recargos llegan en la consulta automática del día siguiente (6:00 a. m.);
  no se consultó el sitio una tercera vez el mismo día.

## Publicación (2026-12-04)
- App en línea: https://haroldgg.github.io/radar-subastas/ (GitHub Pages, origen "GitHub Actions").
- A Claude no se le permite escribir en `main`: cada cambio va en una solicitud de
  cambios (pull request) que el dueño aprueba desde el celular ("Merge pull request").
- La primera publicación falló con versiones viejas de las acciones; se actualizó a
  checkout v7, setup-python v7, configure-pages v6, upload-pages-artifact v5, deploy-pages v5.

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
