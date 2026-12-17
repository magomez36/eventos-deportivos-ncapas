/* Módulo Calendario: agenda de encuentros agrupada por día. Todo el negocio vive en /api/calendario/. */
(function () {
  const { api, shell, formModal, toast, esc, fmt, estado, confirmar } = Arena;
  shell({ active: 'calendario', title: 'Calendario de encuentros', crumb: 'Módulos' });
  const BADGE = { programado: 'badge-info', en_curso: 'badge-warn', finalizado: 'badge-ok', cancelado: 'badge-neutral' };
  const el = document.getElementById('content');
  el.innerHTML = `
    <div class="toolbar">
      <select class="input" id="f-ev" style="max-width:260px" aria-label="Filtrar por evento"><option value="">Todos los eventos</option></select>
      <select class="input" id="f-est" style="max-width:170px" aria-label="Filtrar por estado"><option value="">Todos los estados</option>
        <option value="programado">Programado</option><option value="en_curso">En curso</option><option value="finalizado">Finalizado</option><option value="cancelado">Cancelado</option></select>
      <label class="muted" for="f-desde">Desde</label><input class="input" type="date" id="f-desde" style="max-width:160px">
      <label class="muted" for="f-hasta">Hasta</label><input class="input" type="date" id="f-hasta" style="max-width:160px">
      <button class="btn btn-ghost" id="limpiar">Limpiar</button>
      <span class="spacer"></span>
      <button class="btn btn-primary" id="nuevo">+ Nuevo encuentro</button>
    </div>
    <div id="agenda"></div>`;
  const agenda = document.getElementById('agenda');
  const $ = (id) => document.getElementById(id);
  let cat = { eventos: [], sedes: [], equipos: [] };
  let datos = [];

  const aLocal = (iso) => (iso || '').slice(0, 16); // el API entrega hora de America/Guayaquil
  const hora = (iso) => (iso || '').slice(11, 16);
  const dia = (iso) => (iso || '').slice(0, 10);

  async function cargar() {
    estado.cargando(agenda);
    const q = new URLSearchParams();
    if ($('f-ev').value) q.set('evento_id', $('f-ev').value);
    if ($('f-est').value) q.set('estado', $('f-est').value);
    if ($('f-desde').value) q.set('desde', $('f-desde').value);
    if ($('f-hasta').value) q.set('hasta', $('f-hasta').value);
    try {
      datos = (await api('/api/calendario/' + (q.toString() ? '?' + q : ''))).items;
      if (!datos.length) return estado.vacio(agenda, 'Sin encuentros', 'No hay encuentros con esos filtros. Programe uno nuevo.');
      const grupos = {};
      datos.forEach((e) => { (grupos[dia(e.inicio)] = grupos[dia(e.inicio)] || []).push(e); });
      agenda.innerHTML = Object.keys(grupos).sort().map((d) => `
        <section class="card" style="margin-bottom:16px">
          <div class="card-h"><h2 style="font-size:1rem;margin:0;text-transform:capitalize">${esc(new Date(d + 'T12:00:00').toLocaleDateString('es-EC', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }))}</h2></div>
          <div class="table-wrap"><table class="table"><thead><tr><th>Horario</th><th>Encuentro</th><th>Evento</th><th>Sede</th><th>Marcador</th><th>Estado</th><th></th></tr></thead><tbody>
          ${grupos[d].map(fila).join('')}</tbody></table></div></section>`).join('');
    } catch (e) { estado.error(agenda, e); }
  }

  function fila(e) {
    const marc = e.marcador_local === null ? '—' : `${e.marcador_local} - ${e.marcador_visitante}`;
    const acc = [];
    if (e.estado === 'programado') acc.push(`<button class="btn btn-ghost btn-sm" data-a="iniciar" data-id="${e.id}">Iniciar</button>`);
    if (e.estado === 'en_curso') acc.push(`<button class="btn btn-ghost btn-sm" data-a="finalizar" data-id="${e.id}">Finalizar</button>`);
    if (e.estado === 'finalizado') acc.push(`<button class="btn btn-ghost btn-sm" data-a="marcador" data-id="${e.id}">Marcador</button>`);
    if (e.estado === 'programado' || e.estado === 'en_curso') acc.push(`<button class="btn btn-ghost btn-sm" data-a="cancelar" data-id="${e.id}">Cancelar</button>`);
    if (e.estado === 'cancelado') acc.push(`<button class="btn btn-ghost btn-sm" data-a="reprogramar" data-id="${e.id}">Reprogramar</button>`);
    if (e.estado !== 'finalizado') acc.push(`<button class="btn btn-ghost btn-sm" data-a="editar" data-id="${e.id}">Editar</button>`);
    if (e.estado === 'programado' || e.estado === 'cancelado') acc.push(`<button class="btn btn-danger btn-sm" data-a="eliminar" data-id="${e.id}">Eliminar</button>`);
    return `<tr><td>${hora(e.inicio)} – ${hora(e.fin)}</td><td><strong>${esc(e.equipo_local)}</strong> vs <strong>${esc(e.equipo_visitante)}</strong></td>
      <td>${esc(e.evento)}<div class="muted">${esc(e.deporte)}</div></td><td>${esc(e.sede)}</td><td>${marc}</td>
      <td><span class="badge ${BADGE[e.estado] || 'badge-neutral'}">${esc(e.estado_etiqueta)}</span></td><td class="num" style="white-space:nowrap">${acc.join(' ')}</td></tr>`;
  }

  function campos() {
    const eq = cat.equipos.map((q) => ({ value: q.id, label: `${q.nombre} (${q.deporte})` }));
    return [
      { name: 'evento_id', label: 'Evento', type: 'select', required: true, options: cat.eventos.map((v) => ({ value: v.id, label: `${v.nombre} · ${v.deporte}` })) },
      { name: 'sede_id', label: 'Sede (activas)', type: 'select', required: true, options: cat.sedes.map((s) => ({ value: s.id, label: `${s.nombre} · ${s.ciudad}` })) },
      { name: 'equipo_local_id', label: 'Equipo local', type: 'select', required: true, options: eq },
      { name: 'equipo_visitante_id', label: 'Equipo visitante', type: 'select', required: true, options: eq },
      { name: 'inicio', label: 'Inicio', type: 'datetime-local', required: true },
      { name: 'fin', label: 'Fin', type: 'datetime-local', required: true },
    ];
  }
  const cuerpo = (d) => ({ evento_id: d.evento_id, sede_id: d.sede_id, equipo_local_id: d.equipo_local_id,
    equipo_visitante_id: d.equipo_visitante_id, inicio: d.inicio, fin: d.fin });
  const patch = (id, body, msg) => api(`/api/calendario/${id}/`, { method: 'PATCH', body }).then(() => { toast(msg); cargar(); });
  const hallar = (id) => datos.find((x) => String(x.id) === String(id));

  $('nuevo').addEventListener('click', () => formModal({
    title: 'Nuevo encuentro', submitLabel: 'Programar', fields: campos(),
    onSubmit: async (d) => { await api('/api/calendario/', { method: 'POST', body: cuerpo(d) }); toast('Encuentro programado'); cargar(); },
  }));

  agenda.addEventListener('click', async (ev) => {
    const b = ev.target.closest('[data-a]'); if (!b) return;
    const e = hallar(b.dataset.id); const id = b.dataset.id;
    const falla = (x) => toast(x.message, 'err');
    try {
      switch (b.dataset.a) {
        case 'iniciar': await patch(id, { estado: 'en_curso' }, 'Encuentro en curso'); break;
        case 'cancelar': if (await confirmar('¿Cancelar este encuentro? Liberará la sede y los equipos.')) await patch(id, { estado: 'cancelado' }, 'Encuentro cancelado'); break;
        case 'reprogramar': await patch(id, { estado: 'programado' }, 'Encuentro reprogramado'); break;
        case 'eliminar': if (await confirmar('¿Eliminar este encuentro definitivamente?')) { await api(`/api/calendario/${id}/`, { method: 'DELETE' }); toast('Encuentro eliminado'); cargar(); } break;
        case 'editar': formModal({ title: 'Editar encuentro', fields: campos(), initial: { ...e, inicio: aLocal(e.inicio), fin: aLocal(e.fin) },
          onSubmit: async (d) => { await api(`/api/calendario/${id}/`, { method: 'PATCH', body: cuerpo(d) }); toast('Encuentro actualizado'); cargar(); } }); break;
        case 'finalizar': case 'marcador': {
          const fin = b.dataset.a === 'finalizar';
          formModal({ title: `${fin ? 'Finalizar' : 'Corregir marcador'}: ${e.equipo_local} vs ${e.equipo_visitante}`, submitLabel: 'Guardar',
            initial: { marcador_local: e.marcador_local ?? 0, marcador_visitante: e.marcador_visitante ?? 0 },
            fields: [{ name: 'marcador_local', label: `Goles/puntos ${e.equipo_local}`, type: 'number', required: true, min: 0 },
              { name: 'marcador_visitante', label: `Goles/puntos ${e.equipo_visitante}`, type: 'number', required: true, min: 0 }],
            onSubmit: async (d) => { await api(`/api/calendario/${id}/`, { method: 'PATCH', body: { ...(fin ? { estado: 'finalizado' } : {}), marcador_local: d.marcador_local, marcador_visitante: d.marcador_visitante } }); toast('Marcador guardado'); cargar(); } });
          break; }
      }
    } catch (x) { falla(x); }
  });

  ['f-ev', 'f-est', 'f-desde', 'f-hasta'].forEach((i) => $(i).addEventListener('change', cargar));
  $('limpiar').addEventListener('click', () => { ['f-ev', 'f-est', 'f-desde', 'f-hasta'].forEach((i) => { $(i).value = ''; }); cargar(); });

  api('/api/calendario/catalogos/').then((c) => {
    cat = c;
    $('f-ev').insertAdjacentHTML('beforeend', c.eventos.map((v) => `<option value="${v.id}">${esc(v.nombre)}</option>`).join(''));
    cargar();
  }).catch((e) => estado.error(agenda, e));
})();
