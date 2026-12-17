/* Módulo Sanciones e incidencias (ARENA). Solo presenta y llama a /api/sanciones/;
   las reglas (destinatario único, inscripción, deporte) viven en el Service. */
(function () {
  const { api, shell, formModal, toast, esc, fmt, estado, confirmar } = Arena;
  shell({ active: 'sanciones', title: 'Sanciones e incidencias', crumb: 'Módulos' });

  const css = document.createElement('style');
  css.textContent = `
    .san-desc { max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; display: block;
      background: none; border: 0; padding: 0; font: inherit; color: var(--c-petroleo); cursor: pointer; text-align: left; }
    .san-desc:hover { text-decoration: underline; }
    .san-small { font-size: 12px; }
    .san-acc { white-space: nowrap; }
    .san-dl { display: grid; grid-template-columns: 130px 1fr; gap: 8px 14px; margin: 0; }
    .san-dl dt { color: var(--c-gris); font-size: 13px; }
    .san-dl dd { margin: 0; }
    .san-hint { font-size: 12px; margin-top: 4px; }
    .sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
    .san-filtros .input { max-width: 175px; }
    .san-filtros #f-evento { max-width: 240px; }
    @media (max-width: 760px) { .san-filtros .input, .san-filtros #f-evento { max-width: none; flex: 1 1 140px; } }`;
  document.head.appendChild(css);

  const GRAV_BADGE = { leve: 'badge-neutral', media: 'badge-warn', grave: 'badge-err' };
  const ESTADO_BADGE = { abierta: 'badge-warn', resuelta: 'badge-ok' };
  const URL = '/api/sanciones/';

  const el = document.getElementById('content');
  el.innerHTML = `
    <div class="grid grid-4" id="kpis" aria-live="polite"></div>
    <div class="toolbar san-filtros" style="margin-top:16px">
      <select class="input" id="f-evento" aria-label="Filtrar por evento"><option value="">Todos los eventos</option></select>
      <select class="input" id="f-tipo" aria-label="Filtrar por tipo"><option value="">Todos los tipos</option></select>
      <select class="input" id="f-gravedad" aria-label="Filtrar por gravedad"><option value="">Todas las gravedades</option></select>
      <select class="input" id="f-estado" aria-label="Filtrar por estado"><option value="">Todos los estados</option></select>
    </div>
    <section class="card" id="tabla"></section>`;

  document.getElementById('topbar-actions').innerHTML = '<button class="btn btn-primary" id="nuevo" type="button">+ Registrar incidencia</button>';
  const tabla = document.getElementById('tabla');
  const kpis = document.getElementById('kpis');
  const filtros = { evento_id: 'f-evento', tipo: 'f-tipo', gravedad: 'f-gravedad', estado: 'f-estado' };
  const $ = (id) => document.getElementById(id);
  let opciones = { tipos: [], gravedades: [], estados: [] };
  let eventos = [];
  let datos = [];

  const optionsHtml = (list) => list.map((o) => `<option value="${esc(o.value)}">${esc(o.label)}</option>`).join('');
  const badge = (cls, txt) => `<span class="badge ${cls}">${esc(txt)}</span>`;
  const destinatarioHtml = (i) => i.destinatario
    ? `${esc(i.destinatario)}<div class="muted san-small">${i.destinatario_tipo === 'equipo' ? 'Equipo' : 'Participante'}</div>`
    : '<span class="muted">General</span>';

  function renderKpis() {
    const abiertas = datos.filter((i) => i.estado === 'abierta');
    const card = (label, n, nota) => `<div class="card kpi"><div class="kpi-label">${label}</div><div class="kpi-value">${fmt.num(n)}</div><div class="muted" style="font-size:12px">${nota}</div></div>`;
    kpis.innerHTML = card('Abiertas', abiertas.length, 'según filtros actuales') +
      card('Graves abiertas', abiertas.filter((i) => i.gravedad === 'grave').length, 'requieren atención') +
      card('Sanciones abiertas', abiertas.filter((i) => i.tipo === 'sancion').length, 'a participantes o equipos') +
      card('Resueltas', datos.length - abiertas.length, 'historial conservado');
  }

  function render() {
    renderKpis();
    if (!datos.length) {
      const hayFiltro = Object.values(filtros).some((id) => $(id).value);
      return estado.vacio(tabla, hayFiltro ? 'Sin resultados para estos filtros' : 'Aún no hay incidencias registradas',
        hayFiltro ? 'Ajuste o limpie los filtros.' : 'Use «Registrar incidencia» para crear la primera.');
    }
    tabla.innerHTML = `<div class="table-wrap"><table class="table"><thead><tr>
      <th>Evento</th><th>Tipo y gravedad</th><th>Destinatario</th><th>Descripción</th><th>Estado</th><th><span class="sr-only">Acciones</span></th>
      </tr></thead><tbody>${datos.map((i) => `<tr>
        <td><strong>${esc(i.evento)}</strong><div class="muted san-small">${esc(i.deporte)}</div></td>
        <td>${i.tipo === 'sancion' ? '<strong>Sanción</strong>' : 'Incidencia'}<div>${badge(GRAV_BADGE[i.gravedad] || 'badge-neutral', i.gravedad_label)}</div></td>
        <td>${destinatarioHtml(i)}</td>
        <td><button type="button" class="san-desc" data-ver="${i.id}" title="Ver detalle: ${esc(i.descripcion)}">${esc(i.descripcion)}</button>
          <div class="muted san-small">#${i.id} · ${fmt.fecha(i.fecha_creacion)}</div></td>
        <td>${badge(ESTADO_BADGE[i.estado] || 'badge-neutral', i.estado_label)}</td>
        <td class="num san-acc">
          ${i.estado === 'abierta'
            ? `<button class="btn btn-ghost btn-sm" data-edit="${i.id}">Editar</button> <button class="btn btn-primary btn-sm" data-resolver="${i.id}">Resolver</button>`
            : `<button class="btn btn-ghost btn-sm" data-reabrir="${i.id}">Reabrir</button>`}
        </td></tr>`).join('')}</tbody></table></div>`;
  }

  async function cargar() {
    estado.cargando(tabla);
    const params = new URLSearchParams();
    Object.entries(filtros).forEach(([k, id]) => { if ($(id).value) params.set(k, $(id).value); });
    const qs = params.toString();
    history.replaceState(null, '', qs ? `?${qs}` : location.pathname);
    try { datos = (await api(URL + (qs ? `?${qs}` : ''))).items; render(); } catch (e) { kpis.innerHTML = ''; estado.error(tabla, e); }
  }

  // ---------- formulario (alta / edición) ----------
  async function cargarDestinatarios(form, eventoId, valor) {
    const sel = form.elements.destinatario;
    const hint = form.querySelector('.san-hint');
    if (!eventoId) {
      sel.innerHTML = '<option value="">Seleccione primero un evento</option>';
      hint.textContent = '';
      return;
    }
    sel.disabled = true;
    sel.innerHTML = '<option value="">Cargando destinatarios…</option>';
    try {
      const o = (await api(`${URL}opciones/?evento_id=${encodeURIComponent(eventoId)}`)).item;
      const parts = o.participantes.map((p) => `<option value="participante:${p.id}">${esc(p.nombre)}</option>`).join('');
      const eqs = o.equipos.map((e) => `<option value="equipo:${e.id}">${esc(e.nombre)}</option>`).join('');
      sel.innerHTML = '<option value="">— Ninguno (incidencia general) —</option>' +
        `<optgroup label="Participantes inscritos">${parts || '<option disabled>Sin participantes inscritos</option>'}</optgroup>` +
        `<optgroup label="Equipos de ${esc(o.evento.deporte)}">${eqs || '<option disabled>Sin equipos de este deporte</option>'}</optgroup>`;
      hint.textContent = `Solo se listan inscritos en «${o.evento.nombre}» y equipos de ${o.evento.deporte}.`;
      sel.value = valor || '';
    } catch (e) {
      sel.innerHTML = '<option value="">No se pudieron cargar los destinatarios</option>';
      hint.textContent = e.message;
    } finally { sel.disabled = false; }
  }

  function abrirFormulario(inc) {
    const editar = Boolean(inc);
    const initial = editar ? {
      evento_id: inc.evento_id, tipo: inc.tipo, gravedad: inc.gravedad, descripcion: inc.descripcion,
    } : { evento_id: $('f-evento').value, tipo: 'incidencia', gravedad: 'leve' };
    formModal({
      title: editar ? `Editar ${inc.tipo_label.toLowerCase()} #${inc.id}` : 'Registrar incidencia o sanción',
      submitLabel: editar ? 'Guardar cambios' : 'Registrar',
      initial,
      fields: [
        { name: 'evento_id', label: 'Evento', type: 'select', required: true, options: eventos.map((e) => ({ value: e.id, label: `${e.nombre} · ${e.deporte}` })) },
        { name: 'tipo', label: 'Tipo', type: 'select', required: true, options: opciones.tipos },
        { name: 'gravedad', label: 'Gravedad', type: 'select', required: true, options: opciones.gravedades },
        { name: 'destinatario', label: 'Destinatario (obligatorio en sanciones)', type: 'select', options: [] },
        { name: 'descripcion', label: 'Descripción', type: 'textarea', required: true },
      ],
      onSubmit: async (d) => {
        const [destTipo, destId] = (d.destinatario || '').split(':');
        const body = {
          evento_id: d.evento_id, tipo: d.tipo, gravedad: d.gravedad, descripcion: d.descripcion,
          participante_id: destTipo === 'participante' ? Number(destId) : null,
          equipo_id: destTipo === 'equipo' ? Number(destId) : null,
        };
        if (editar) { await api(`${URL}${inc.id}/`, { method: 'PATCH', body }); toast('Cambios guardados'); }
        else { const r = await api(URL, { method: 'POST', body }); toast(`${r.item.tipo_label} registrada`); }
        cargar();
      },
    });
    const modales = document.querySelectorAll('.modal-bg');
    const form = modales[modales.length - 1].querySelector('form');
    const hint = document.createElement('div');
    hint.className = 'muted san-hint';
    form.elements.destinatario.after(hint);
    const valorDest = editar && inc.destinatario_tipo ? `${inc.destinatario_tipo}:${inc.participante_id || inc.equipo_id}` : '';
    form.elements.evento_id.addEventListener('change', (ev) => cargarDestinatarios(form, ev.target.value, ''));
    cargarDestinatarios(form, form.elements.evento_id.value, valorDest);
  }

  // ---------- detalle ----------
  async function verDetalle(id) {
    let i;
    try { i = (await api(`${URL}${id}/`)).item; } catch (e) { return toast(e.message, 'err'); }
    const bg = document.createElement('div');
    bg.className = 'modal-bg open';
    bg.innerHTML = `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="det-h">
      <div class="modal-h"><h3 id="det-h">${esc(i.tipo_label)} #${i.id}</h3><button type="button" class="btn btn-ghost btn-sm" data-close aria-label="Cerrar">✕</button></div>
      <div class="modal-b"><dl class="san-dl">
        <dt>Evento</dt><dd><strong>${esc(i.evento)}</strong> · ${esc(i.deporte)}</dd>
        <dt>Tipo</dt><dd>${esc(i.tipo_label)}</dd>
        <dt>Gravedad</dt><dd>${badge(GRAV_BADGE[i.gravedad], i.gravedad_label)}</dd>
        <dt>Estado</dt><dd>${badge(ESTADO_BADGE[i.estado], i.estado_label)}</dd>
        <dt>Destinatario</dt><dd>${i.destinatario ? `${esc(i.destinatario)} <span class="muted">(${i.destinatario_tipo})</span>` : '<span class="muted">General, sin destinatario</span>'}</dd>
        <dt>Registrada</dt><dd>${fmt.fecha(i.fecha_creacion)}</dd>
        <dt>Descripción</dt><dd style="white-space:pre-wrap">${esc(i.descripcion)}</dd>
      </dl></div>
      <div class="modal-f"><button type="button" class="btn btn-ghost" data-close>Cerrar</button></div></div>`;
    document.body.appendChild(bg);
    const close = () => bg.remove();
    bg.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', close));
    bg.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
    bg.addEventListener('click', (e) => { if (e.target === bg) close(); });
    bg.querySelector('[data-close]').focus();
  }

  async function cambiarEstado(id, accion, pregunta, ok) {
    if (!(await confirmar(pregunta))) return;
    try { await api(`${URL}${id}/${accion}/`, { method: 'POST' }); toast(ok); cargar(); } catch (e) { toast(e.message, 'err'); }
  }

  tabla.addEventListener('click', (ev) => {
    const b = ev.target.closest('button');
    if (!b) return;
    if (b.dataset.ver) verDetalle(b.dataset.ver);
    if (b.dataset.edit) abrirFormulario(datos.find((x) => String(x.id) === b.dataset.edit));
    if (b.dataset.resolver) cambiarEstado(b.dataset.resolver, 'resolver', '¿Marcar esta incidencia como resuelta?', 'Incidencia resuelta');
    if (b.dataset.reabrir) cambiarEstado(b.dataset.reabrir, 'reabrir', '¿Reabrir esta incidencia?', 'Incidencia reabierta');
  });
  $('nuevo').addEventListener('click', () => {
    if (!eventos.length) return toast('Primero debe existir al menos un evento (Catálogos › Eventos).', 'err');
    abrirFormulario(null);
  });
  Object.values(filtros).forEach((id) => $(id).addEventListener('change', cargar));

  // ---------- arranque ----------
  estado.cargando(tabla);
  Promise.all([api(`${URL}opciones/`), api('/api/eventos/')]).then(([o, ev]) => {
    opciones = o.item;
    eventos = ev.items;
    $('f-evento').insertAdjacentHTML('beforeend', eventos.map((e) => `<option value="${e.id}">${esc(e.nombre)}</option>`).join(''));
    $('f-tipo').insertAdjacentHTML('beforeend', optionsHtml(opciones.tipos));
    $('f-gravedad').insertAdjacentHTML('beforeend', optionsHtml(opciones.gravedades));
    $('f-estado').insertAdjacentHTML('beforeend', optionsHtml(opciones.estados));
    const pre = new URLSearchParams(location.search);
    Object.entries(filtros).forEach(([k, id]) => { if (pre.get(k)) $(id).value = pre.get(k); });
    cargar();
  }).catch((e) => estado.error(tabla, e));
})();
