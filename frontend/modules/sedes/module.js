/* Módulo Sedes — lista con búsqueda/filtro, detalle, alta, edición, activación y eliminación.
   Toda regla de negocio vive en el Service; aquí solo se presenta y se llama a /api/sedes/. */
(function () {
  const { api, shell, formModal, toast, esc, fmt, estado, confirmar } = Arena;
  shell({ active: 'sedes', title: 'Sedes', crumb: 'Módulos' });
  const el = document.getElementById('content');
  const params = new URLSearchParams(location.search);
  const campos = [
    { name: 'nombre', label: 'Nombre', required: true },
    { name: 'ciudad', label: 'Ciudad', required: true },
    { name: 'direccion', label: 'Dirección', required: true },
    { name: 'capacidad', label: 'Capacidad (personas)', type: 'number', min: 1, required: true },
    { name: 'activa', label: 'Sede activa', type: 'checkbox' },
  ];
  const badge = (s) => `<span class="badge ${s.activa ? 'badge-ok' : 'badge-neutral'}">${s.activa ? 'Activa' : 'Inactiva'}</span>`;

  function editar(s, despues) {
    formModal({ title: `Editar sede`, fields: campos, initial: s, onSubmit: async (d) => {
      await api(`/api/sedes/${s.id}/`, { method: 'PATCH', body: d }); toast('Sede actualizada'); despues();
    } });
  }
  async function alternar(s, despues) {
    const accion = s.activa ? 'desactivar' : 'activar';
    if (!await confirmar(`¿Desea ${accion} la sede «${s.nombre}»?`)) return;
    try { await api(`/api/sedes/${s.id}/estado/`, { method: 'POST', body: { activa: !s.activa } }); toast(`Sede ${s.activa ? 'desactivada' : 'activada'}`); despues(); }
    catch (e) { toast(e.message, 'err'); }
  }
  async function eliminar(s, despues) {
    if (!await confirmar(`¿Eliminar definitivamente la sede «${s.nombre}»? Esta acción no se puede deshacer.`)) return;
    try { await api(`/api/sedes/${s.id}/`, { method: 'DELETE' }); toast('Sede eliminada'); despues(); }
    catch (e) { toast(e.message, 'err'); }
  }

  /* ------------------------------ Detalle ------------------------------ */
  async function detalle(id) {
    el.innerHTML = '<div class="toolbar"><a class="btn btn-ghost" href="/modules/sedes/">← Volver a sedes</a></div><section class="card" id="det"></section>';
    const box = document.getElementById('det');
    estado.cargando(box);
    let s;
    try { s = (await api(`/api/sedes/${encodeURIComponent(id)}/`)).item; } catch (e) { return estado.error(box, e); }
    document.querySelector('.topbar h1').textContent = s.nombre;
    const recargar = () => detalle(id);
    box.innerHTML = `
      <div class="card-h"><h2>${esc(s.nombre)}</h2>${badge(s)}<span style="flex:1"></span>
        <button class="btn btn-ghost btn-sm" data-a="editar">Editar</button>
        <button class="btn btn-ghost btn-sm" data-a="estado">${s.activa ? 'Desactivar' : 'Activar'}</button>
        <button class="btn btn-danger btn-sm" data-a="eliminar" ${s.total_encuentros ? 'disabled title="Tiene encuentros asociados"' : ''}>Eliminar</button></div>
      <div class="card-b grid grid-4">
        <div><div class="kpi-label">Ciudad</div><strong>${esc(s.ciudad)}</strong></div>
        <div><div class="kpi-label">Dirección</div><strong>${esc(s.direccion)}</strong></div>
        <div><div class="kpi-label">Capacidad</div><strong>${fmt.num(s.capacidad)} personas</strong></div>
        <div><div class="kpi-label">Encuentros registrados</div><strong>${fmt.num(s.total_encuentros)}</strong></div>
      </div>
      <div class="card-h" style="border-top:1px solid var(--c-borde)"><h2>Próximos encuentros</h2></div>
      <div id="prox"></div>`;
    const prox = document.getElementById('prox');
    if (!s.proximos_encuentros.length) estado.vacio(prox, 'Sin encuentros programados', 'Los encuentros se programan desde el módulo Calendario.');
    else prox.innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Encuentro</th><th>Evento</th><th>Inicio</th><th>Estado</th></tr></thead><tbody>${s.proximos_encuentros.map((e) =>
      `<tr><td>${esc(e.etiqueta)}</td><td>${esc(e.evento)}</td><td>${fmt.fecha(e.inicio)}</td><td><span class="badge badge-info">${esc(e.estado.replace('_', ' '))}</span></td></tr>`).join('')}</tbody></table></div>`;
    box.querySelector('[data-a=editar]').addEventListener('click', () => editar(s, recargar));
    box.querySelector('[data-a=estado]').addEventListener('click', () => alternar(s, recargar));
    box.querySelector('[data-a=eliminar]').addEventListener('click', () => eliminar(s, () => { location.href = '/modules/sedes/'; }));
  }

  /* ------------------------------- Lista ------------------------------- */
  function lista() {
    el.innerHTML = `
      <div class="toolbar">
        <input class="input search" type="search" id="q" placeholder="Buscar por nombre o ciudad…" aria-label="Buscar sede">
        <select class="input" id="f-activa" style="max-width:180px" aria-label="Filtrar por estado">
          <option value="">Todos los estados</option><option value="true">Activas</option><option value="false">Inactivas</option></select>
        <span class="spacer"></span><button class="btn btn-primary" id="nuevo">+ Nueva sede</button></div>
      <div class="grid grid-4" id="kpis" style="margin-bottom:16px"></div>
      <section class="card" id="tabla"></section>`;
    const tabla = document.getElementById('tabla'); const q = document.getElementById('q'); const fAct = document.getElementById('f-activa');
    let datos = []; let timer;
    async function cargar() {
      estado.cargando(tabla);
      const p = new URLSearchParams(); if (q.value.trim()) p.set('q', q.value.trim()); if (fAct.value) p.set('activa', fAct.value);
      try { datos = (await api('/api/sedes/' + (p.toString() ? '?' + p : ''))).items; } catch (e) { document.getElementById('kpis').innerHTML = ''; return estado.error(tabla, e); }
      const activas = datos.filter((s) => s.activa);
      const kpi = (l, v) => `<div class="card kpi"><div class="kpi-label">${l}</div><div class="kpi-value">${v}</div><div class="kpi-bar"></div></div>`;
      document.getElementById('kpis').innerHTML = kpi('Sedes listadas', fmt.num(datos.length)) + kpi('Activas', fmt.num(activas.length)) +
        kpi('Aforo activo total', fmt.num(activas.reduce((a, s) => a + s.capacidad, 0))) + kpi('Con encuentros', fmt.num(datos.filter((s) => s.total_encuentros).length));
      if (!datos.length) return estado.vacio(tabla, (q.value || fAct.value) ? 'Ninguna sede coincide con el filtro' : 'Aún no hay sedes registradas', (q.value || fAct.value) ? '' : 'Registre la primera con «Nueva sede».');
      tabla.innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Sede</th><th>Ciudad</th><th>Dirección</th><th class="num">Capacidad</th><th>Estado</th><th class="num">Encuentros</th><th></th></tr></thead><tbody>${datos.map((s) => `
        <tr><td><a href="?id=${s.id}"><strong>${esc(s.nombre)}</strong></a></td><td>${esc(s.ciudad)}</td><td class="muted">${esc(s.direccion)}</td>
        <td class="num">${fmt.num(s.capacidad)}</td><td>${badge(s)}</td><td class="num">${fmt.num(s.total_encuentros)}</td>
        <td class="num" style="white-space:nowrap"><button class="btn btn-ghost btn-sm" data-edit="${s.id}">Editar</button>
          <button class="btn btn-ghost btn-sm" data-estado="${s.id}">${s.activa ? 'Desactivar' : 'Activar'}</button>
          <button class="btn btn-danger btn-sm" data-del="${s.id}" ${s.total_encuentros ? 'disabled title="Tiene encuentros asociados"' : ''}>Eliminar</button></td></tr>`).join('')}</tbody></table></div>`;
    }
    q.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(cargar, 250); });
    fAct.addEventListener('change', cargar);
    document.getElementById('nuevo').addEventListener('click', () => formModal({ title: 'Nueva sede', fields: campos, initial: { activa: true },
      onSubmit: async (d) => { await api('/api/sedes/', { method: 'POST', body: d }); toast('Sede registrada'); cargar(); } }));
    tabla.addEventListener('click', (ev) => {
      const b = ev.target.closest('button'); if (!b) return;
      const s = datos.find((x) => String(x.id) === (b.dataset.edit || b.dataset.estado || b.dataset.del));
      if (!s) return;
      if (b.dataset.edit) editar(s, cargar); else if (b.dataset.estado) alternar(s, cargar); else eliminar(s, cargar);
    });
    cargar();
  }

  if (params.get('id')) detalle(params.get('id')); else lista();
})();
