/* Módulo Check-in: acreditar inscripciones existentes y registrar asistencia (hora del servidor). */
(function () {
  const { api, shell, toast, esc, fmt, estado } = Arena;
  shell({ active: 'checkin', title: 'Acreditación y check-in', crumb: 'Módulos' });
  const el = document.getElementById('content');
  el.innerHTML = `
    <div class="toolbar">
      <select class="input" id="f-ev" style="max-width:300px" aria-label="Evento"><option value="">Seleccione un evento…</option></select>
      <input class="input search" id="f-q" type="search" placeholder="Buscar por código o participante" aria-label="Buscar" style="max-width:280px">
      <select class="input" id="f-est" style="max-width:170px" aria-label="Estado"><option value="">Todos</option><option value="pendiente">Pendiente</option><option value="registrado">Asistió</option></select>
    </div>
    <div class="grid grid-2" id="kpis" style="margin-bottom:16px"></div>
    <section class="card" style="margin-bottom:16px"><div class="card-h"><h2 style="font-size:1rem;margin:0">Inscritos sin acreditar</h2></div><div id="sin"></div></section>
    <section class="card"><div class="card-h"><h2 style="font-size:1rem;margin:0">Acreditaciones</h2></div><div id="acr"></div></section>`;
  const $ = (id) => document.getElementById(id);
  let timer;

  async function cargar() {
    const ev = $('f-ev').value;
    if (!ev) { $('kpis').innerHTML = ''; estado.vacio($('sin'), 'Elija un evento', 'Seleccione un evento para ver sus inscripciones.'); estado.vacio($('acr'), 'Elija un evento', ''); return; }
    estado.cargando($('sin')); estado.cargando($('acr'));
    const q = new URLSearchParams({ evento_id: ev });
    if ($('f-q').value.trim()) q.set('q', $('f-q').value.trim());
    if ($('f-est').value) q.set('estado', $('f-est').value);
    try {
      const [ins, todas, lista] = await Promise.all([
        api(`/api/inscripciones/?evento_id=${encodeURIComponent(ev)}`),
        api(`/api/checkin/?evento_id=${encodeURIComponent(ev)}`),
        api('/api/checkin/?' + q)]);
      const acreditadas = new Set(todas.items.map((a) => a.inscripcion_id));
      const sin = ins.items.filter((i) => !acreditadas.has(i.id));
      const asist = todas.items.filter((a) => a.estado === 'registrado').length;
      $('kpis').innerHTML = `<div class="kpi"><div class="kpi-label">Acreditados</div><div class="kpi-value">${fmt.num(todas.items.length)} <span class="muted">/ ${fmt.num(ins.items.length)} inscritos</span></div></div>
        <div class="kpi"><div class="kpi-label">Asistieron</div><div class="kpi-value">${fmt.num(asist)}</div></div>`;
      if (!sin.length) estado.vacio($('sin'), 'Todo al día', ins.items.length ? 'Todas las inscripciones ya tienen acreditación.' : 'Este evento no tiene inscripciones.');
      else $('sin').innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Participante</th><th>N.º inscripción</th><th></th></tr></thead><tbody>${sin.map((i) =>
        `<tr><td><strong>${esc(i.participante)}</strong></td><td>${esc(i.numero_inscripcion) || '—'}</td><td class="num"><button class="btn btn-primary btn-sm" data-acr="${i.id}">Emitir acreditación</button></td></tr>`).join('')}</tbody></table></div>`;
      if (!lista.items.length) estado.vacio($('acr'), 'Sin acreditaciones', 'Ninguna acreditación coincide con la búsqueda.');
      else $('acr').innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Código</th><th>Participante</th><th>Estado</th><th>Check-in</th><th></th></tr></thead><tbody>${lista.items.map((a) =>
        `<tr><td><code>${esc(a.codigo)}</code></td><td>${esc(a.participante)}</td><td><span class="badge ${a.estado === 'registrado' ? 'badge-ok' : 'badge-warn'}">${a.estado === 'registrado' ? 'Asistió' : 'Pendiente'}</span></td>
        <td>${a.fecha_checkin ? fmt.fecha(a.fecha_checkin) : '—'}</td><td class="num">${a.estado === 'pendiente' ? `<button class="btn btn-primary btn-sm" data-reg="${a.id}">Registrar asistencia</button>` : ''}</td></tr>`).join('')}</tbody></table></div>`;
    } catch (e) { estado.error($('sin'), e); estado.error($('acr'), e); }
  }

  el.addEventListener('click', async (e) => {
    const a = e.target.closest('[data-acr]'); const r = e.target.closest('[data-reg]');
    const btn = a || r; if (!btn) return;
    btn.disabled = true;
    try {
      if (a) { const d = await api('/api/checkin/', { method: 'POST', body: { inscripcion_id: Number(a.dataset.acr) } }); toast(`Acreditación ${d.item.codigo} emitida`); }
      else { const d = await api(`/api/checkin/${r.dataset.reg}/registrar/`, { method: 'POST' }); toast(`Asistencia registrada: ${d.item.participante}`); }
    } catch (x) { toast(x.message, 'err'); }
    cargar();
  });
  $('f-ev').addEventListener('change', cargar);
  $('f-est').addEventListener('change', cargar);
  $('f-q').addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(cargar, 300); });

  api('/api/eventos/').then((d) => {
    $('f-ev').insertAdjacentHTML('beforeend', d.items.map((v) => `<option value="${v.id}">${esc(v.nombre)} · ${fmt.fecha(v.fecha)}</option>`).join(''));
    const pre = new URLSearchParams(location.search).get('evento_id'); if (pre) $('f-ev').value = pre;
    cargar();
  }).catch((e) => estado.error($('acr'), e));
})();
