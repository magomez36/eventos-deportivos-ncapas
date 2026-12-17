(function () {
  const { api, shell, formModal, toast, esc, fmt, estado, confirmar } = Arena;
  shell({ active: 'inscripciones', title: 'Inscripciones', crumb: 'Catálogos' });
  const el = document.getElementById('content');
  el.innerHTML = `<div class="toolbar"><select class="input" id="f-ev" style="max-width:320px" aria-label="Filtrar por evento"><option value="">Todos los eventos</option></select><span class="spacer"></span><button class="btn btn-primary" id="nuevo">+ Inscribir participante</button></div><section class="card" id="tabla"></section>`;
  const tabla = document.getElementById('tabla'); const fEv = document.getElementById('f-ev');
  let eventos = []; let participantes = []; let datos = [];
  async function cargar() {
    estado.cargando(tabla);
    try {
      datos = (await api('/api/inscripciones/' + (fEv.value ? `?evento_id=${encodeURIComponent(fEv.value)}` : ''))).items;
      if (!datos.length) return estado.vacio(tabla, 'Sin inscripciones', 'Inscriba un participante en un evento futuro.');
      tabla.innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Participante</th><th>Evento</th><th>N.º inscripción</th><th>Fecha</th><th></th></tr></thead><tbody>${datos.map((i) =>
        `<tr><td><strong>${esc(i.participante)}</strong></td><td>${esc(i.evento)}</td><td>${esc(i.numero_inscripcion) || '—'}</td><td>${fmt.fecha(i.fecha_inscripcion)}</td><td class="num"><button class="btn btn-danger btn-sm" data-del="${i.id}">Anular</button></td></tr>`).join('')}</tbody></table></div>`;
    } catch (e) { estado.error(tabla, e); }
  }
  fEv.addEventListener('change', () => { history.replaceState(null, '', fEv.value ? `?evento_id=${fEv.value}` : location.pathname); cargar(); });
  document.getElementById('nuevo').addEventListener('click', () => {
    const ahora = Date.now();
    formModal({ title: 'Inscribir participante', submitLabel: 'Inscribir', initial: { evento_id: fEv.value },
      fields: [{ name: 'evento_id', label: 'Evento (próximos)', type: 'select', required: true, options: eventos.filter((e) => new Date(e.fecha).getTime() >= ahora).map((e) => ({ value: e.id, label: `${e.nombre} · ${fmt.fecha(e.fecha)}` })) },
        { name: 'participante_id', label: 'Participante', type: 'select', required: true, options: participantes.map((p) => ({ value: p.id, label: `${p.nombre_completo} (${p.email})` })) },
        { name: 'numero_inscripcion', label: 'N.º de inscripción' }],
      onSubmit: async (d) => { await api('/api/inscripciones/', { method: 'POST', body: d }); toast('Participante inscrito'); cargar(); } });
  });
  tabla.addEventListener('click', async (ev) => {
    const del = ev.target.closest('[data-del]');
    if (del && await confirmar('¿Anular esta inscripción?')) { try { await api(`/api/inscripciones/${del.dataset.del}/`, { method: 'DELETE' }); toast('Inscripción anulada'); cargar(); } catch (e) { toast(e.message, 'err'); } }
  });
  Promise.all([api('/api/eventos/'), api('/api/participantes/')]).then(([e, p]) => {
    eventos = e.items; participantes = p.items;
    fEv.insertAdjacentHTML('beforeend', eventos.map((x) => `<option value="${x.id}">${esc(x.nombre)}</option>`).join(''));
    const pre = new URLSearchParams(location.search).get('evento_id'); if (pre) fEv.value = pre;
    cargar();
  }).catch((e) => estado.error(tabla, e));
})();
