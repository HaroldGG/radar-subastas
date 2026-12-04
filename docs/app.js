/* Radar de Subastas – app (Fase 1)
 * Lee los JSON que genera el robot (data/) y guarda TODO lo personal
 * únicamente en el almacenamiento local de este celular (localStorage).
 * La app nunca puja, paga ni inicia sesión: solo enlaza a la página oficial. */
'use strict';

const URL_ROBOT = 'https://github.com/HaroldGG/radar-subastas/actions/workflows/robot.yml';
const LLAVE = 'radar-subastas.v1';
const POR_PAGINA = 30;

const CATEGORIAS = {
  carro: { nombre: 'Carro', icono: '🚗' },
  moto: { nombre: 'Moto', icono: '🏍️' },
  inmueble: { nombre: 'Inmueble', icono: '🏠' },
  lote_terreno: { nombre: 'Lote / terreno', icono: '🌄' },
  mercancia: { nombre: 'Mercancía', icono: '📦' },
  joyas: { nombre: 'Joyas', icono: '💍' },
  maquinaria: { nombre: 'Maquinaria', icono: '🚜' },
  otro: { nombre: 'Otro', icono: '🏷️' },
};
const MODOS = {
  aprender: { nombre: 'Poco riesgo / Aprender', categorias: ['mercancia', 'joyas', 'otro', 'moto'] },
  normal: { nombre: 'Normal', categorias: ['carro', 'moto', 'inmueble', 'lote_terreno', 'maquinaria'] },
};
const TIPOS_FUENTE = { gubernamental: 'Gubernamental', bancaria: 'Bancaria', privada: 'Privada' };

/* ---------- Datos personales (solo en este celular) ---------- */
const DEFECTO = {
  version: 1,
  modo: 'aprender',
  topeAprender: 2000000,
  filtros: { aprender: null, normal: null },
  favoritos: [],   // Fase 2
  bitacora: [],    // Fase 3
  notas: {},       // Fase 3
  preciosMercado: {}, // Fase 3
};
function cargarMisDatos() {
  try {
    const d = JSON.parse(localStorage.getItem(LLAVE) || 'null');
    return Object.assign(structuredClone(DEFECTO), d || {});
  } catch { return structuredClone(DEFECTO); }
}
let mis = cargarMisDatos();
function guardarMisDatos() { localStorage.setItem(LLAVE, JSON.stringify(mis)); }

function filtrosPorDefecto(modo) {
  return {
    precio: modo === 'aprender' ? mis.topeAprender : null,
    deposito: null, categoria: '', ciudad: '', entidad: '', dias: '', texto: '', orden: 'cierre',
  };
}
function filtrosActuales() {
  if (!mis.filtros[mis.modo]) mis.filtros[mis.modo] = filtrosPorDefecto(mis.modo);
  return mis.filtros[mis.modo];
}

/* ---------- Utilidades ---------- */
const $ = (s) => document.querySelector(s);
const fmtNum = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 0 });
const pesos = (v) => (v == null || isNaN(v) ? '—' : '$' + fmtNum.format(Math.round(v)));
const fmtFecha = new Intl.DateTimeFormat('es-CO', { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit', timeZone: 'America/Bogota' });
const fecha = (iso) => (iso ? fmtFecha.format(new Date(iso)) : '—');
const leerPesos = (t) => { const n = parseInt(String(t || '').replace(/\D/g, ''), 10); return isNaN(n) ? null : n; };
function esc(t) {
  return String(t ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
const enlaceSeguro = (u) => (/^https:\/\//i.test(u || '') ? u : '#');
const quitarTildes = (t) => String(t || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

function avisar(texto, ms = 3000) {
  const a = $('#aviso'); a.textContent = texto; a.hidden = false;
  clearTimeout(avisar.t); avisar.t = setTimeout(() => (a.hidden = true), ms);
}

function cuentaRegresiva(iso) {
  if (!iso) return { texto: 'Sin fecha de cierre (venta abierta)', clase: '' };
  const ms = new Date(iso) - Date.now();
  if (ms <= 0) return { texto: 'Cerrado o por confirmar', clase: 'cerrado' };
  const min = Math.floor(ms / 60000), h = Math.floor(min / 60), d = Math.floor(h / 24);
  let t;
  if (d >= 1) t = `${d} d ${h % 24} h`;
  else if (h >= 1) t = `${h} h ${min % 60} min`;
  else t = `${min} min`;
  return { texto: `⏳ Cierra en ${t}`, clase: ms < 86400000 ? 'urgente' : '' };
}

/* ---------- Estado de la app ---------- */
let lotes = [];
let estado = null;
let mostrados = POR_PAGINA;
let listaFiltrada = [];

async function cargarDatos(manual = false) {
  const btn = $('#btn-actualizar');
  btn.classList.add('girando'); btn.disabled = true;
  try {
    const t = Date.now();
    const [rl, re] = await Promise.all([
      fetch(`data/lotes.json?t=${t}`, { cache: 'no-store' }),
      fetch(`data/estado.json?t=${t}`, { cache: 'no-store' }),
    ]);
    if (!rl.ok || !re.ok) throw new Error('respuesta ' + rl.status + '/' + re.status);
    const dl = await rl.json();
    estado = await re.json();
    lotes = (dl.lotes || []).filter((l) => l.estado !== 'cerrado');
    if (manual) avisar('Datos actualizados ✔ Última consulta del robot: ' + fecha(estado.actualizado));
  } catch (e) {
    console.error(e);
    avisar('No hay conexión o no se pudo leer los datos. Intenta de nuevo más tarde.', 4500);
  } finally {
    btn.classList.remove('girando'); btn.disabled = false;
  }
  pintarTodo();
}

/* ---------- Filtros ---------- */
function lotesDelModo() {
  const fuentesModo = new Set((estado?.fuentes || []).filter((f) => (f.modos || []).includes(mis.modo)).map((f) => f.id));
  return lotes.filter((l) => fuentesModo.size === 0 || fuentesModo.has(l.fuente));
}

function opciones(select, valores, actual, textoTodos) {
  select.innerHTML = `<option value="">${esc(textoTodos)}</option>` +
    valores.map(([v, t]) => `<option value="${esc(v)}">${esc(t)}</option>`).join('');
  select.value = valores.some(([v]) => v === actual) ? actual : '';
}

function pintarFiltros() {
  const f = filtrosActuales();
  $('#f-precio').value = f.precio ? fmtNum.format(f.precio) : '';
  $('#f-deposito').value = f.deposito ? fmtNum.format(f.deposito) : '';
  $('#f-dias').value = f.dias || '';
  $('#f-texto').value = f.texto || '';
  $('#f-orden').value = f.orden || 'cierre';

  const base = lotesDelModo();
  const catsModo = MODOS[mis.modo].categorias;
  const cats = Object.keys(CATEGORIAS).map((c) => {
    const n = base.filter((l) => l.categoria === c).length;
    return [c, `${CATEGORIAS[c].icono} ${CATEGORIAS[c].nombre} (${n})${catsModo.includes(c) ? '' : ' · otro modo'}`];
  });
  opciones($('#f-categoria'), cats, f.categoria, `Todas las del modo (${catsModo.map((c) => CATEGORIAS[c].nombre).join(', ')})`);

  const contar = (campo) => {
    const m = new Map();
    base.forEach((l) => { const v = (l[campo] || '').trim(); if (v) m.set(v, (m.get(v) || 0) + 1); });
    return [...m.entries()].sort((a, b) => a[0].localeCompare(b[0], 'es')).map(([v, n]) => [v, `${v} (${n})`]);
  };
  opciones($('#f-ciudad'), contar('ciudad'), f.ciudad, 'Todas las ciudades');
  opciones($('#f-entidad'), contar('entidad'), f.entidad, 'Todas las entidades');
}

function leerFiltros() {
  const f = filtrosActuales();
  f.precio = leerPesos($('#f-precio').value);
  f.deposito = leerPesos($('#f-deposito').value);
  f.categoria = $('#f-categoria').value;
  f.ciudad = $('#f-ciudad').value;
  f.entidad = $('#f-entidad').value;
  f.dias = $('#f-dias').value;
  f.texto = $('#f-texto').value.trim();
  f.orden = $('#f-orden').value;
  guardarMisDatos();
}

function aplicarFiltros() {
  const f = filtrosActuales();
  const ahora = Date.now();
  const catsModo = MODOS[mis.modo].categorias;
  const palabras = quitarTildes(f.texto).split(/\s+/).filter(Boolean);
  let r = lotesDelModo().filter((l) => {
    if (l.estado === 'retirado') return false;
    if (f.categoria ? l.categoria !== f.categoria : !catsModo.includes(l.categoria)) return false;
    if (f.precio != null && l.precio_base != null && l.precio_base > f.precio) return false;
    if (f.deposito != null && l.deposito_valor != null && l.deposito_valor > f.deposito) return false;
    if (f.ciudad && l.ciudad !== f.ciudad) return false;
    if (f.entidad && l.entidad !== f.entidad) return false;
    if (f.dias) {
      if (!l.fecha_cierre) return false;
      const ms = new Date(l.fecha_cierre) - ahora;
      if (ms < 0 || ms > Number(f.dias) * 86400000) return false;
    }
    if (palabras.length) {
      const txt = quitarTildes([l.titulo, l.descripcion, l.ciudad, l.entidad].join(' '));
      if (!palabras.every((p) => txt.includes(p))) return false;
    }
    return true;
  });
  const cierre = (l) => (l.fecha_cierre ? new Date(l.fecha_cierre).getTime() : Infinity);
  const precio = (l) => (l.precio_base == null ? Infinity : l.precio_base);
  const ordenes = {
    cierre: (a, b) => cierre(a) - cierre(b),
    'precio-asc': (a, b) => precio(a) - precio(b),
    'precio-desc': (a, b) => (b.precio_base ?? -1) - (a.precio_base ?? -1),
    novedad: (a, b) => (b.nuevo - a.nuevo) || String(b.visto_primera_vez).localeCompare(String(a.visto_primera_vez)),
  };
  r.sort(ordenes[f.orden] || ordenes.cierre);

  const partes = [];
  if (f.precio != null) partes.push('≤ ' + pesos(f.precio));
  if (f.deposito != null) partes.push('depósito ≤ ' + pesos(f.deposito));
  if (f.categoria) partes.push(CATEGORIAS[f.categoria]?.nombre);
  if (f.ciudad) partes.push(f.ciudad);
  if (f.entidad) partes.push(f.entidad);
  if (f.dias) partes.push(`cierra en ≤ ${f.dias} d`);
  if (f.texto) partes.push(`"${f.texto}"`);
  $('#resumen-filtros').textContent = partes.length ? '· ' + partes.join(' · ') : '';
  return r;
}

/* ---------- Pintar ---------- */
function tarjeta(l) {
  const cat = CATEGORIAS[l.categoria] || CATEGORIAS.otro;
  const cuenta = cuentaRegresiva(l.fecha_cierre);
  const dep = l.deposito_valor != null
    ? `${pesos(l.deposito_valor)}${l.deposito_pct ? ` <small style="display:inline;text-transform:none">(${String(l.deposito_pct).replace('.', ',')} %)</small>` : ''}`
    : 'No informado';
  const foto = l.foto
    ? `<img src="${esc(l.foto)}" alt="" loading="lazy" onerror="this.replaceWith(document.createTextNode('${cat.icono}'))">`
    : cat.icono;
  const extra = l.extra || {};
  const detalles = [
    l.tipo_venta && `<p><b>Tipo de venta:</b> ${esc(l.tipo_venta)}</p>`,
    l.numero_lote && `<p><b>N.º de lote:</b> ${esc(l.numero_lote)}</p>`,
    l.fecha_apertura && `<p><b>Apertura de ofertas:</b> ${fecha(l.fecha_apertura)}</p>`,
    l.fecha_cierre && `<p><b>Cierre de ofertas:</b> ${fecha(l.fecha_cierre)}</p>`,
    l.comision_pct && `<p><b>Comisión:</b> ${String(l.comision_pct).replace('.', ',')} % + IVA sobre el valor adjudicado</p>`,
    extra.horario_exhibicion && `<p><b>Exhibición:</b> ${esc(extra.horario_exhibicion)}${extra.direccion_exhibicion ? ' – ' + esc(extra.direccion_exhibicion) : ''}</p>`,
    extra.groundArea && `<p><b>Área de terreno:</b> ${esc(extra.groundArea)}</p>`,
    extra.buildingArea && `<p><b>Área construida:</b> ${esc(extra.buildingArea)}</p>`,
    l.descripcion && `<p>${esc(l.descripcion)}${l.descripcion.length >= 600 ? '…' : ''}</p>`,
    `<p><b>Visto por primera vez:</b> ${fecha(l.visto_primera_vez)}</p>`,
  ].filter(Boolean).join('');
  return `
  <article class="lote">
    <div class="lote-foto${l.foto ? '' : ' sin-foto'}">${foto}
      <div class="etiquetas">
        ${l.nuevo ? '<span class="etiqueta nuevo">NUEVO</span>' : ''}
        <span class="etiqueta">${cat.icono} ${esc(cat.nombre)}</span>
      </div>
    </div>
    <div class="lote-cuerpo">
      <h3 class="lote-titulo">${esc(l.titulo)}</h3>
      <p class="lote-meta">🏛️ ${esc(l.entidad || '—')} · 📍 ${esc(l.ciudad || '—')}${l.departamento && l.departamento !== l.ciudad ? ', ' + esc(l.departamento) : ''}</p>
      <div class="cifras">
        <div class="cifra"><small>Precio base</small><b>${l.precio_base != null ? pesos(l.precio_base) : 'A convenir'}</b></div>
        <div class="cifra"><small>Depósito</small><b>${dep}</b></div>
      </div>
      <p class="cuenta ${cuenta.clase}" data-cierre="${esc(l.fecha_cierre || '')}">${cuenta.texto}</p>
      <details><summary>Ver detalles</summary>${detalles}</details>
      <a class="btn-oficial" href="${esc(enlaceSeguro(l.enlace))}" target="_blank" rel="noopener noreferrer">Ver en la página oficial ↗</a>
    </div>
  </article>`;
}

function pintarLista() {
  const lista = $('#lista');
  const visibles = listaFiltrada.slice(0, mostrados);
  if (!lotes.length) {
    lista.innerHTML = '<div class="vacio">Todavía no hay datos. Toca <b>⟳ Actualizar</b> en un momento.</div>';
  } else if (!listaFiltrada.length) {
    lista.innerHTML = `<div class="vacio">No hay lotes con estos filtros.<br><br>Prueba subir el presupuesto, cambiar de modo o tocar <b>Limpiar filtros</b>.</div>`;
  } else {
    lista.innerHTML = visibles.map(tarjeta).join('');
  }
  const nuevos = listaFiltrada.filter((l) => l.nuevo).length;
  $('#conteo').textContent = listaFiltrada.length
    ? `${listaFiltrada.length} lote${listaFiltrada.length === 1 ? '' : 's'}${nuevos ? ` · ${nuevos} nuevo${nuevos === 1 ? '' : 's'}` : ''}`
    : '';
  $('#btn-mas').hidden = listaFiltrada.length <= mostrados;
}

function pintarEstado() {
  if (!estado) { $('#info-consulta').textContent = 'Sin datos del robot todavía.'; return; }
  const horas = (Date.now() - new Date(estado.actualizado)) / 3600000;
  $('#info-consulta').innerHTML = `🤖 Última consulta del robot: <b>${fecha(estado.actualizado)}</b>` +
    (horas > 36 ? ' <span class="error">(hace más de un día)</span>' : '');
  $('#avisos-fuentes').innerHTML = (estado.fuentes || []).filter((f) => f.ok === false).map((f) =>
    `<div class="aviso-fuente">⚠️ No se pudo actualizar <b>${esc(f.nombre)}</b>. ` +
    (f.ultima_ok ? `Se muestran los datos del ${fecha(f.ultima_ok)} (último dato bueno).` : 'Aún no hay datos de esta fuente.') +
    '</div>').join('');
}

function pintarFuentes() {
  const cont = $('#lista-fuentes');
  const activas = (estado?.fuentes || []).map((f) => `
    <div class="tarjeta-simple">
      <h3>${esc(f.nombre)}</h3>
      <span class="chip">${esc(TIPOS_FUENTE[f.tipo] || f.tipo)}</span>
      ${(f.modos || []).map((m) => `<span class="chip">${esc(MODOS[m]?.nombre || m)}</span>`).join('')}
      <p class="fuente-estado">${f.ok === false
        ? `<span class="error">✗ Error en la última consulta</span> (${fecha(f.ultimo_intento)}).<br>Último dato bueno: ${f.ultima_ok ? fecha(f.ultima_ok) : 'ninguno'}`
        : `<span class="ok">✓ Actualizada</span> ${fecha(f.ultima_ok)} · ${f.cantidad ?? 0} lotes abiertos`}</p>
      <p class="ayuda">${esc(f.descripcion || '')}</p>
      <a class="btn-secundario" href="${esc(enlaceSeguro(f.url))}" target="_blank" rel="noopener noreferrer">Abrir sitio oficial ↗</a>
    </div>`).join('');
  const prox = (estado?.proximamente || []).map((f) => `
    <div class="tarjeta-simple">
      <h3>${esc(f.nombre)}</h3>
      <span class="chip">${esc(TIPOS_FUENTE[f.tipo] || f.tipo)}</span>
      <p class="fuente-estado"><span class="pendiente">◷ Próximamente</span> · ${esc(f.nota || '')}</p>
      <a class="btn-secundario" href="${esc(enlaceSeguro(f.url))}" target="_blank" rel="noopener noreferrer">Abrir sitio oficial ↗</a>
    </div>`).join('');
  cont.innerHTML = activas + prox || '<p class="ayuda">Sin información de fuentes todavía.</p>';
}

function pintarModo() {
  document.querySelectorAll('.modos button').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.modo === mis.modo)));
}

function pintarTodo() {
  pintarModo();
  pintarEstado();
  pintarFiltros();
  listaFiltrada = aplicarFiltros();
  mostrados = POR_PAGINA;
  pintarLista();
  pintarFuentes();
}

function refiltrar() {
  leerFiltros();
  listaFiltrada = aplicarFiltros();
  mostrados = POR_PAGINA;
  pintarLista();
}

/* ---------- Eventos ---------- */
function formatearCampoPesos(input) {
  input.addEventListener('input', () => {
    const n = leerPesos(input.value);
    input.value = n == null ? '' : fmtNum.format(n);
  });
}

function iniciar() {
  ['#f-precio', '#f-deposito', '#a-tope-aprender'].forEach((s) => formatearCampoPesos($(s)));
  let espera;
  ['#f-precio', '#f-deposito', '#f-texto'].forEach((s) => $(s).addEventListener('input', () => { clearTimeout(espera); espera = setTimeout(refiltrar, 350); }));
  ['#f-categoria', '#f-ciudad', '#f-entidad', '#f-dias', '#f-orden'].forEach((s) => $(s).addEventListener('change', refiltrar));

  $('#btn-limpiar').addEventListener('click', () => {
    mis.filtros[mis.modo] = filtrosPorDefecto(mis.modo); guardarMisDatos(); pintarTodo();
  });
  $('#btn-mas').addEventListener('click', () => { mostrados += POR_PAGINA; pintarLista(); });
  $('#btn-actualizar').addEventListener('click', () => cargarDatos(true));

  document.querySelectorAll('.modos button').forEach((b) => b.addEventListener('click', () => {
    mis.modo = b.dataset.modo; guardarMisDatos(); pintarTodo(); window.scrollTo({ top: 0 });
  }));

  document.querySelectorAll('.barra-inferior button').forEach((b) => b.addEventListener('click', () => {
    document.querySelectorAll('.barra-inferior button').forEach((x) => x.classList.toggle('activa', x === b));
    document.querySelectorAll('.pantalla').forEach((p) => p.classList.toggle('activa', p.id === 'pantalla-' + b.dataset.pantalla));
    window.scrollTo({ top: 0 });
  }));

  // Ajustes
  $('#a-tope-aprender').value = fmtNum.format(mis.topeAprender);
  $('#a-tope-aprender').addEventListener('change', () => {
    const n = leerPesos($('#a-tope-aprender').value);
    if (n) {
      mis.topeAprender = n;
      if (mis.filtros.aprender) mis.filtros.aprender.precio = n;
      guardarMisDatos(); pintarTodo(); avisar('Presupuesto guardado en este celular ✔');
    }
  });
  $('#link-robot').href = URL_ROBOT;

  $('#btn-exportar').addEventListener('click', () => {
    const blob = new Blob([JSON.stringify({ app: 'radar-subastas', exportado: new Date().toISOString(), datos: mis }, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `radar-subastas-respaldo-${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    avisar('Respaldo descargado. Guárdalo en un lugar seguro.');
  });
  $('#in-importar').addEventListener('change', async (ev) => {
    const archivo = ev.target.files[0];
    if (!archivo) return;
    try {
      const j = JSON.parse(await archivo.text());
      if (j.app !== 'radar-subastas' || typeof j.datos !== 'object') throw new Error('formato');
      if (!confirm('¿Reemplazar tus datos actuales por los del respaldo?')) return;
      mis = Object.assign(structuredClone(DEFECTO), j.datos);
      guardarMisDatos();
      $('#a-tope-aprender').value = fmtNum.format(mis.topeAprender);
      pintarTodo(); avisar('Respaldo importado ✔');
    } catch { avisar('Ese archivo no es un respaldo válido de Radar de Subastas.', 4000); }
    ev.target.value = '';
  });
  $('#btn-borrar').addEventListener('click', () => {
    if (!confirm('¿Borrar todos tus datos de este celular? (Exporta un respaldo antes si los quieres conservar)')) return;
    localStorage.removeItem(LLAVE); mis = cargarMisDatos();
    $('#a-tope-aprender').value = fmtNum.format(mis.topeAprender);
    pintarTodo(); avisar('Datos borrados de este celular.');
  });

  // Cuentas regresivas en vivo
  setInterval(() => {
    document.querySelectorAll('[data-cierre]').forEach((el) => {
      const c = cuentaRegresiva(el.dataset.cierre || null);
      el.textContent = c.texto; el.className = 'cuenta ' + c.clase;
    });
  }, 30000);

  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
  cargarDatos();
}

iniciar();
