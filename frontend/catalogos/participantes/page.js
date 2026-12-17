(function () {
  const { api, shell, formModal, toast, esc, estado, confirmar } = Arena;
  shell({ active: 'participantes', title: 'Participantes', crumb: 'Catálogos' });
  const el = document.getElementById('content');
  el.innerHTML = `<div class="toolbar"><input class="input search" type="search" placeholder="Buscar por nombre o email…" aria-label="Buscar"><span class="spacer"></span><button class="btn btn-primary" id="nuevo">+ Nuevo participante</button></div><section class="card" id="tabla"></section>`;
  const tabla = document.getElementById('tabla'); const q = el.querySelector('.search');
  let datos = [];
  const campos = [{ name: 'nombre', label: 'Nombre', required: true }, { name: 'apellido', label: 'Apellido', required: true },
    { name: 'email', label: 'Email', type: 'email', required: true }, { name: 'telefono', label: 'Teléfono' }];
  function render() {
    const f = q.value.toLowerCase(); const rows = datos.filter((p) => (p.nombre_completo + ' ' + p.email).toLowerCase().includes(f));
    if (!rows.length) return estado.vacio(tabla, datos.length ? 'Sin coincidencias' : 'Aún no hay participantes', '');
    tabla.innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Nombre</th><th>Email</th><th>Teléfono</th><th></th></tr></thead><tbody>${rows.map((p) =>
      `<tr><td><strong>${esc(p.nombre_completo)}</strong></td><td>${esc(p.email)}</td><td class="muted">${esc(p.telefono) || '—'}</td><td class="num"><button class="btn btn-ghost btn-sm" data-edit="${p.id}">Editar</button> <button class="btn btn-danger btn-sm" data-del="${p.id}">Eliminar</button></td></tr>`).join('')}</tbody></table></div>`;
  }
  async function cargar() { estado.cargando(tabla); try { datos = (await api('/api/participantes/')).items; render(); } catch (e) { estado.error(tabla, e); } }
  q.addEventListener('input', render);
  document.getElementById('nuevo').addEventListener('click', () => formModal({ title: 'Nuevo participante', fields: campos, onSubmit: async (d) => { await api('/api/participantes/', { method: 'POST', body: d }); toast('Participante creado'); cargar(); } }));
  tabla.addEventListener('click', async (ev) => {
    const ed = ev.target.closest('[data-edit]'); const del = ev.target.closest('[data-del]');
    if (ed) { const p = datos.find((x) => x.id == ed.dataset.edit); formModal({ title: 'Editar participante', fields: campos, initial: p, onSubmit: async (b) => { await api(`/api/participantes/${p.id}/`, { method: 'PATCH', body: b }); toast('Participante actualizado'); cargar(); } }); }
    if (del && await confirmar('¿Eliminar este participante y sus inscripciones?')) { try { await api(`/api/participantes/${del.dataset.del}/`, { method: 'DELETE' }); toast('Participante eliminado'); cargar(); } catch (e) { toast(e.message, 'err'); } }
  });
  cargar();
})();
