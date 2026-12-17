(function () {
  const { api, shell, formModal, toast, esc, fmt, estado, confirmar } = Arena;
  shell({ active: 'deportes', title: 'Deportes', crumb: 'Catálogos' });
  const el = document.getElementById('content');
  el.innerHTML = `<div class="toolbar"><input class="input search" type="search" placeholder="Buscar deporte…" aria-label="Buscar"><span class="spacer"></span><button class="btn btn-primary" id="nuevo">+ Nuevo deporte</button></div><section class="card" id="tabla"></section>`;
  const tabla = document.getElementById('tabla'); const q = el.querySelector('.search');
  let datos = [];
  const campos = [{ name: 'nombre', label: 'Nombre', required: true }, { name: 'descripcion', label: 'Descripción', type: 'textarea' }];
  function render() {
    const f = q.value.toLowerCase(); const rows = datos.filter((d) => d.nombre.toLowerCase().includes(f));
    if (!rows.length) return estado.vacio(tabla, datos.length ? 'Sin coincidencias' : 'Aún no hay deportes', datos.length ? '' : 'Cree el primero con “Nuevo deporte”.');
    tabla.innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Nombre</th><th>Descripción</th><th>Creado</th><th></th></tr></thead><tbody>${rows.map((d) =>
      `<tr><td><strong>${esc(d.nombre)}</strong></td><td class="muted">${esc(d.descripcion) || '—'}</td><td>${fmt.fecha(d.fecha_creacion)}</td><td class="num"><button class="btn btn-ghost btn-sm" data-edit="${d.id}">Editar</button> <button class="btn btn-danger btn-sm" data-del="${d.id}">Eliminar</button></td></tr>`).join('')}</tbody></table></div>`;
  }
  async function cargar() { estado.cargando(tabla); try { datos = (await api('/api/deportes/')).items; render(); } catch (e) { estado.error(tabla, e); } }
  q.addEventListener('input', render);
  document.getElementById('nuevo').addEventListener('click', () => formModal({ title: 'Nuevo deporte', fields: campos, onSubmit: async (d) => { await api('/api/deportes/', { method: 'POST', body: d }); toast('Deporte creado'); cargar(); } }));
  tabla.addEventListener('click', async (ev) => {
    const ed = ev.target.closest('[data-edit]'); const del = ev.target.closest('[data-del]');
    if (ed) { const d = datos.find((x) => x.id == ed.dataset.edit); formModal({ title: 'Editar deporte', fields: campos, initial: d, onSubmit: async (b) => { await api(`/api/deportes/${d.id}/`, { method: 'PATCH', body: b }); toast('Deporte actualizado'); cargar(); } }); }
    if (del && await confirmar('¿Eliminar este deporte?')) { try { await api(`/api/deportes/${del.dataset.del}/`, { method: 'DELETE' }); toast('Deporte eliminado'); cargar(); } catch (e) { toast(e.message, 'err'); } }
  });
  cargar();
})();
