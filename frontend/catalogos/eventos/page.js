(function () {
  const { api, shell, formModal, toast, esc, fmt, estado, confirmar } = Arena;
  shell({ active: 'eventos', title: 'Eventos', crumb: 'Catálogos' });
  const el = document.getElementById('content');
  el.innerHTML = `<div class="toolbar"><input class="input search" type="search" placeholder="Buscar evento…" aria-label="Buscar">
    <select class="input" id="f-dep" style="max-width:200px" aria-label="Filtrar por deporte"><option value="">Todos los deportes</option></select>
    <select class="input" id="f-cuando" style="max-width:170px" aria-label="Filtrar por fecha"><option value="">Todas las fechas</option><option value="futuros">Próximos</option><option value="pasados">Pasados</option></select>
    <span class="spacer"></span><button class="btn btn-primary" id="nuevo">+ Nuevo evento</button></div><section class="card" id="tabla"></section>`;
  const tabla = document.getElementById('tabla'); const q = el.querySelector('.search');
  const fDep = document.getElementById('f-dep'); const fCuando = document.getElementById('f-cuando');
  let datos = []; let deportes = [];
  const toLocalInput = (iso) => iso ? iso.slice(0, 16) : '';
  const campos = () => [{ name: 'nombre', label: 'Nombre', required: true },
    { name: 'deporte_id', label: 'Deporte', type: 'select', required: true, options: deportes.map((d) => ({ value: d.id, label: d.nombre })) },
    { name: 'fecha', label: 'Fecha y hora (America/Guayaquil)', type: 'datetime-local', required: true },
    { name: 'lugar', label: 'Lugar', required: true }, { name: 'descripcion', label: 'Descripción', type: 'textarea' }];
  function render() {
    const f = q.value.toLowerCase(); const rows = datos.filter((e) => e.nombre.toLowerCase().includes(f));
    if (!rows.length) return estado.vacio(tabla, datos.length ? 'Sin coincidencias' : 'No hay eventos para este filtro', '');
    const ahora = Date.now();
    tabla.innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Evento</th><th>Deporte</th><th>Fecha</th><th>Lugar</th><th class="num">Inscritos</th><th>Estado</th><th></th></tr></thead><tbody>${rows.map((e) => {
      const fut = new Date(e.fecha).getTime() >= ahora;
      return `<tr><td><strong>${esc(e.nombre)}</strong></td><td>${esc(e.deporte)}</td><td>${fmt.fecha(e.fecha)}</td><td>${esc(e.lugar)}</td><td class="num">${e.total_participantes}</td><td><span class="badge ${fut ? 'badge-info' : 'badge-neutral'}">${fut ? 'Próximo' : 'Realizado'}</span></td>
      <td class="num"><a class="btn btn-ghost btn-sm" href="/catalogos/inscripciones/?evento_id=${e.id}">Inscritos</a> <button class="btn btn-ghost btn-sm" data-edit="${e.id}">Editar</button> <button class="btn btn-danger btn-sm" data-del="${e.id}">Eliminar</button></td></tr>`; }).join('')}</tbody></table></div>`;
  }
  async function cargar() {
    estado.cargando(tabla);
    const params = new URLSearchParams(); if (fDep.value) params.set('deporte_id', fDep.value); else if (fCuando.value) params.set('cuando', fCuando.value);
    try { datos = (await api('/api/eventos/' + (params.toString() ? '?' + params : ''))).items; render(); } catch (e) { estado.error(tabla, e); }
  }
  q.addEventListener('input', render); fDep.addEventListener('change', cargar); fCuando.addEventListener('change', cargar);
  document.getElementById('nuevo').addEventListener('click', () => formModal({ title: 'Nuevo evento', fields: campos(), onSubmit: async (d) => { await api('/api/eventos/', { method: 'POST', body: d }); toast('Evento creado'); cargar(); } }));
  tabla.addEventListener('click', async (ev) => {
    const ed = ev.target.closest('[data-edit]'); const del = ev.target.closest('[data-del]');
    if (ed) { const e = datos.find((x) => x.id == ed.dataset.edit); formModal({ title: 'Editar evento', fields: campos(), initial: { ...e, fecha: toLocalInput(e.fecha) }, onSubmit: async (b) => { await api(`/api/eventos/${e.id}/`, { method: 'PATCH', body: b }); toast('Evento actualizado'); cargar(); } }); }
    if (del && await confirmar('¿Eliminar este evento?')) { try { await api(`/api/eventos/${del.dataset.del}/`, { method: 'DELETE' }); toast('Evento eliminado'); cargar(); } catch (e) { toast(e.message, 'err'); } }
  });
  api('/api/deportes/').then((r) => { deportes = r.items; fDep.insertAdjacentHTML('beforeend', deportes.map((d) => `<option value="${d.id}">${esc(d.nombre)}</option>`).join('')); }).catch(() => {});
  cargar();
})();
