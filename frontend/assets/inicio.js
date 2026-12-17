/* Inicio: indicadores reales desde la API de catálogos. */
(async function () {
  const { api, shell, fmt, esc, estado } = Arena;
  shell({ active: 'inicio', title: 'Panel general', crumb: 'ARENA' });
  const el = document.getElementById('content');
  el.innerHTML = `
    <div class="grid grid-4" id="kpis"></div>
    <div class="grid grid-2" style="margin-top:16px">
      <section class="card"><div class="card-h"><h2>Próximos eventos</h2><span class="spacer" style="flex:1"></span><a class="btn btn-ghost btn-sm" href="/catalogos/eventos/">Ver todos</a></div><div id="proximos"></div></section>
      <section class="card"><div class="card-h"><h2>Estado de los niveles</h2></div><div class="card-b" id="niveles"></div></section>
    </div>`;
  const kpis = document.getElementById('kpis');
  const prox = document.getElementById('proximos');
  estado.cargando(prox);
  try {
    const [dep, ev, par, ins] = await Promise.all(['deportes', 'eventos', 'participantes', 'inscripciones'].map((r) => api(`/api/${r}/`)));
    const card = (label, n, href) => `<a class="card kpi" href="${href}" style="text-decoration:none;color:inherit"><div class="kpi-label">${label}</div><div class="kpi-value">${fmt.num(n)}</div><div class="kpi-bar"></div></a>`;
    kpis.innerHTML = card('Deportes', dep.items.length, '/catalogos/deportes/') + card('Eventos', ev.items.length, '/catalogos/eventos/') +
      card('Participantes', par.items.length, '/catalogos/participantes/') + card('Inscripciones', ins.items.length, '/catalogos/inscripciones/');
    const ahora = Date.now();
    const futuros = ev.items.filter((e) => new Date(e.fecha).getTime() >= ahora).sort((a, b) => new Date(a.fecha) - new Date(b.fecha)).slice(0, 5);
    if (!futuros.length) estado.vacio(prox, 'Sin eventos próximos', 'Cree un evento desde Catálogos › Eventos.');
    else prox.innerHTML = `<div class="table-wrap"><table class="table"><thead><tr><th>Evento</th><th>Deporte</th><th>Fecha</th><th class="num">Inscritos</th></tr></thead><tbody>${futuros.map((e) =>
      `<tr><td>${esc(e.nombre)}</td><td>${esc(e.deporte)}</td><td>${fmt.fecha(e.fecha)}</td><td class="num">${e.total_participantes}</td></tr>`).join('')}</tbody></table></div>`;
  } catch (e) { kpis.innerHTML = ''; estado.error(prox, e); }

  const niveles = document.getElementById('niveles');
  const fila = (n, ok, det) => `<div style="display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid #EEF1F4"><span class="status-dot ${ok ? 'ok' : 'err'}"></span><strong style="width:120px">${n}</strong><span class="muted">${esc(det)}</span></div>`;
  let negocio = false, datos = false, detDatos = 'Sin respuesta';
  try { await api('/api/health/'); negocio = true; } catch (e) { /* sin negocio */ }
  try { const r = await api('/api/health/db/'); datos = true; detDatos = `Conectada (${r.database})`; } catch (e) { detDatos = e.message; }
  niveles.innerHTML = fila('Presentación', true, 'Nginx sirve esta interfaz') +
    fila('Negocio', negocio, negocio ? 'Django API responde vía /api/' : 'No responde a través del proxy') +
    fila('Datos', datos, detDatos);
})();
