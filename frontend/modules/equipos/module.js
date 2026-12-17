/* Módulo Equipos (GuiaEstudiante): CRUD con filtro por deporte, búsqueda, detalle y borrado protegido.
   Reglas en EquipoService; esta vista solo consume /api/equipos/ y /api/deportes/. */
(function () {
  const { api, shell, formModal, toast, esc, fmt, estado, confirmar } = Arena;
  shell({ active: 'equipos', title: 'Equipos', crumb: 'Módulos' });
  const el = document.getElementById('content');
  const params = new URLSearchParams(location.search);
  const hoy = new Date().toLocaleDateString('en-CA', { timeZone: 'America/Guayaquil' });
  let deportes = [];
  const campos = () => [
    { name: 'nombre', label: 'Nombre del equipo', required: true },
    { name: 'deporte_id', label: 'Deporte', type: 'select', required: true, options: deportes.map((d) => ({ value: d.id, label: d.nombre })) },
    { name: 'ciudad', label: 'Ciudad', required: true },
    { name: 'fecha_fundacion', label: 'Fecha de fundación (opcional, no futura)', type: 'date' },
  ];
  const conHistorial = (e) => e.total_encuentros + e.total_incidencias > 0;

  async function cargarDeportes() { if (!deportes.length) deportes = (await api('/api/deportes/')).items; return deportes; }
  function bloquearFechaFutura() { const f = document.querySelector('input[name=fecha_fundacion]'); if (f) f.max = hoy; }

  async function editar(e, despues) {
    try { await cargarDeportes(); } catch (err) { return toast(err.message, 'err'); }
    formModal({ title: 'Editar equipo', fields: campos(), initial: { ...e, fecha_fundacion: e.fecha_fundacion || '' },
      onSubmit: async (d) => { await api(`/api/equipos/${e.id}/`, { method: 'PATCH', body: d }); toast('Equipo actualizado'); despues(); } });
    bloquearFechaFutura();
  }
  async function eliminar(e, despues) {
    if (!await confirmar(`¿Eliminar definitivamente el equipo «${e.nombre}»?`)) return;
    try { await api(`/api/equipos/${e.id}/`, { method: 'DELETE' }); toast('Equipo eliminado'); despues(); }
    catch (err) { toast(err.message, 'err'); }
  }

  /* ------------------------------ Detalle ------------------------------ */
  async function detalle(id) {
    el.innerHTML = '<div class="toolbar"><a class="btn btn-ghost" href="/modules/equipos/">← Volver a equipos</a></div><section class="card" id="det"></section>';
    const box = document.getElementById('det');
    estado.cargando(box);
    let e;
    try { e = (await api(`/api/equipos/${encodeURIComponent(id)}/`)).item; } catch (err) { return estado.error(box, err); }
    document.querySelector('.topbar h1').textContent = e.nombre;
    box.innerHTML = `
      <div class="card-h"><h2>${esc(e.nombre)}</h2><span class="badge badge-info">${esc(e.deporte)}</span><span style="flex:1"></span>
        <button class="btn btn-ghost btn-sm" data-a="editar">Editar</button>
        <button class="btn btn-danger btn-sm" data-a="eliminar" ${conHistorial(e) ? 'disabled title="Tiene historial"' : ''}>Eliminar</button></div>
      <div class="card-b grid grid-4">
        <div><div class="kpi-label">Ciudad</div><strong>${esc(e.ciudad)}</strong></div>
        <div><div class="kpi-label">Fundación</div><strong>${e.fecha_fundacion ? fmt.dia(e.fecha_fundacion) : '—'}</strong></div>
        <div><div class="kpi-label">Encuentros</div><strong>${fmt.num(e.total_encuentros)}</strong></div>
        <div><div class="kpi-label">Incidencias / sanciones</div><strong>${fmt.num(e.total_incidencias)}</strong></div>
      </div>
      <div class="card-h" style="border-top:1px solid var(--c-borde)"><h2>Últimos encuentros</h2></div><div id="hist"></div>`;
    const hist = document.getElementById('hist');
    if (!e.ultimos_encuentros.length) estado.vacio(hist, 'Sin encuentros registrados', 'Los encuentros se programan desde el módulo Calendario.');
    else hist.innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Rival</th><th>Condición</th><th>Evento</th><th>Sede</th><th>Inicio</th><th>Marcador</th></tr></thead><tbody>${e.ultimos_encuentros.map((x) =>
      `<tr><td>${esc(x.rival)}</td><td>${x.condicion === 'local' ? 'Local' : 'Visitante'}</td><td>${esc(x.evento)}</td><td>${esc(x.sede)}</td><td>${fmt.fecha(x.inicio)}</td><td>${esc(x.marcador || '—')}</td></tr>`).join('')}</tbody></table></div>`;
    box.querySelector('[data-a=editar]').addEventListener('click', () => editar(e, () => detalle(id)));
    box.querySelector('[data-a=eliminar]').addEventListener('click', () => eliminar(e, () => { location.href = '/modules/equipos/'; }));
  }

  /* ------------------------------- Lista ------------------------------- */
  function lista() {
    el.innerHTML = `
      <div class="toolbar">
        <input class="input search" type="search" id="q" placeholder="Buscar por nombre o ciudad…" aria-label="Buscar equipo">
        <select class="input" id="f-dep" style="max-width:200px" aria-label="Filtrar por deporte"><option value="">Todos los deportes</option></select>
        <span class="spacer"></span><button class="btn btn-primary" id="nuevo">+ Nuevo equipo</button></div>
      <section class="card" id="tabla"></section>`;
    const tabla = document.getElementById('tabla'); const q = document.getElementById('q'); const fDep = document.getElementById('f-dep');
    let datos = []; let timer;
    async function cargar() {
      estado.cargando(tabla);
      const p = new URLSearchParams(); if (q.value.trim()) p.set('q', q.value.trim()); if (fDep.value) p.set('deporte_id', fDep.value);
      try { datos = (await api('/api/equipos/' + (p.toString() ? '?' + p : ''))).items; } catch (e) { return estado.error(tabla, e); }
      if (!datos.length) return estado.vacio(tabla, (q.value || fDep.value) ? 'Ningún equipo coincide con el filtro' : 'Aún no hay equipos registrados', (q.value || fDep.value) ? '' : 'Registre el primero con «Nuevo equipo».');
      tabla.innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Equipo</th><th>Deporte</th><th>Ciudad</th><th>Fundación</th><th class="num">Encuentros</th><th></th></tr></thead><tbody>${datos.map((e) => `
        <tr><td><a href="?id=${e.id}"><strong>${esc(e.nombre)}</strong></a></td><td><span class="badge badge-info">${esc(e.deporte)}</span></td><td>${esc(e.ciudad)}</td>
        <td>${e.fecha_fundacion ? fmt.dia(e.fecha_fundacion) : '<span class="muted">—</span>'}</td><td class="num">${fmt.num(e.total_encuentros)}</td>
        <td class="num" style="white-space:nowrap"><button class="btn btn-ghost btn-sm" data-edit="${e.id}">Editar</button>
          <button class="btn btn-danger btn-sm" data-del="${e.id}" ${conHistorial(e) ? 'disabled title="Tiene historial de encuentros o sanciones"' : ''}>Eliminar</button></td></tr>`).join('')}</tbody></table></div>`;
    }
    q.addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(cargar, 250); });
    fDep.addEventListener('change', cargar);
    document.getElementById('nuevo').addEventListener('click', async () => {
      try { await cargarDeportes(); } catch (err) { return toast(err.message, 'err'); }
      if (!deportes.length) return toast('Primero registre un deporte en Catálogos › Deportes', 'err');
      formModal({ title: 'Nuevo equipo', fields: campos(), initial: { deporte_id: fDep.value },
        onSubmit: async (d) => { await api('/api/equipos/', { method: 'POST', body: d }); toast('Equipo registrado'); cargar(); } });
      bloquearFechaFutura();
    });
    tabla.addEventListener('click', (ev) => {
      const b = ev.target.closest('button'); if (!b) return;
      const e = datos.find((x) => String(x.id) === (b.dataset.edit || b.dataset.del));
      if (!e) return;
      if (b.dataset.edit) editar(e, cargar); else eliminar(e, cargar);
    });
    cargarDeportes().then((ds) => { fDep.insertAdjacentHTML('beforeend', ds.map((d) => `<option value="${d.id}">${esc(d.nombre)}</option>`).join('')); }).catch(() => {});
    cargar();
  }

  if (params.get('id')) detalle(params.get('id')); else lista();
})();
