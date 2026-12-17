/* Módulo Reportes y estadísticas (ARENA). Muestra las métricas agregadas que
   calcula /api/reportes/; no recalcula nada en el navegador. */
(function () {
  const { api, shell, esc, fmt, estado } = Arena;
  shell({ active: 'reportes', title: 'Reportes y estadísticas', crumb: 'Módulos' });

  const css = document.createElement('style');
  css.textContent = `
    .rep-kpis { grid-template-columns: repeat(4, minmax(0, 1fr)); }
    .rep-sub { color: var(--c-gris); font-size: 12px; }
    .rep-bars { list-style: none; margin: 0; padding: 0; }
    .rep-bar { display: grid; grid-template-columns: 110px 1fr 44px; align-items: center; gap: 10px; padding: 7px 0; }
    .rep-bar-label { font-size: 14px; }
    .rep-track { height: 10px; background: #EEF1F4; border-radius: 999px; overflow: hidden; }
    .rep-fill { height: 100%; border-radius: 999px; min-width: 0; }
    .rep-val { text-align: right; font-weight: 700; font-variant-numeric: tabular-nums; }
    .rep-meter { height: 6px; background: #EEF1F4; border-radius: 999px; overflow: hidden; margin-top: 10px; }
    .rep-meter > span { display: block; height: 100%; background: var(--c-lima); }
    .rep-foot { margin-top: 12px; font-size: 12px; }
    .rep-table th, .rep-table td { padding-left: 10px; padding-right: 10px; }
    .rep-table th { letter-spacing: .03em; }
    .rep-table td.num { white-space: nowrap; }
    .rep-table td:first-child { min-width: 170px; }
    .rep-small { font-size: 12px; }
    @media (max-width: 1000px) { .rep-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); } }`;
  document.head.appendChild(css);

  const COLOR_ESTADO = { programado: 'var(--c-info)', en_curso: 'var(--c-lima)', finalizado: 'var(--c-ok)', cancelado: 'var(--c-gris)' };
  const COLOR_GRAV = { leve: 'var(--c-gris)', media: '#D9A21B', grave: 'var(--c-err)' };

  const el = document.getElementById('content');
  el.innerHTML = `
    <div class="toolbar">
      <select class="input" id="f-evento" style="max-width:320px" aria-label="Filtrar reporte por evento"><option value="">Todos los eventos</option></select>
      <span class="spacer"></span>
      <a class="btn btn-ghost" id="csv" href="/api/reportes/csv/" download>⇩ Descargar CSV</a>
      <button class="btn btn-primary" id="actualizar" type="button">Actualizar</button>
    </div>
    <div id="aviso"></div>
    <div class="grid rep-kpis" id="kpis" aria-live="polite"></div>
    <div class="grid grid-2" style="margin-top:16px">
      <section class="card"><div class="card-h"><h2>Encuentros por estado</h2></div><div class="card-b" id="g-encuentros"></div></section>
      <section class="card"><div class="card-h"><h2>Incidencias abiertas por gravedad</h2></div><div class="card-b" id="g-gravedad"></div></section>
    </div>
    <section class="card" style="margin-top:16px"><div class="card-h"><h2>Estadísticas por evento</h2></div><div id="tabla"></div></section>
    <div class="muted rep-foot" id="generado"></div>`;

  const $ = (id) => document.getElementById(id);
  const fEvento = $('f-evento');

  function kpi(label, valor, sub, meter) {
    return `<div class="card kpi"><div class="kpi-label">${esc(label)}</div><div class="kpi-value">${valor}</div>
      ${sub ? `<div class="rep-sub">${sub}</div>` : ''}
      ${meter !== undefined ? `<div class="rep-meter" aria-hidden="true"><span style="width:${Math.min(100, meter)}%"></span></div>` : '<div class="kpi-bar"></div>'}</div>`;
  }

  function barras(lista, clave, colores, unidad) {
    const max = Math.max(0, ...lista.map((x) => x.total));
    const total = lista.reduce((s, x) => s + x.total, 0);
    if (!total) return `<div class="empty" style="padding:20px"><strong>Sin registros</strong>No hay ${unidad} para este filtro.</div>`;
    return `<ul class="rep-bars">${lista.map((x) => `<li class="rep-bar">
        <span class="rep-bar-label">${esc(x.label)}</span>
        <span class="rep-track" aria-hidden="true"><span class="rep-fill" style="display:block;width:${max ? (x.total * 100) / max : 0}%;background:${colores[x[clave]] || 'var(--c-petroleo)'}"></span></span>
        <span class="rep-val" aria-label="${esc(x.label)}: ${x.total}">${fmt.num(x.total)}</span></li>`).join('')}</ul>`;
  }

  function tablaEventos(filas) {
    if (!filas.length) return estado.vacio($('tabla'), 'Sin eventos', 'No hay eventos registrados para este filtro.');
    $('tabla').innerHTML = `<div class="table-wrap"><table class="table rep-table"><thead><tr>
      <th>Evento</th><th class="num">Inscritos</th><th class="num">Acreditados</th><th class="num">Check-ins</th>
      <th class="num">Tasa</th><th class="num">Encuentros</th><th class="num">Incid. abiertas</th><th class="num">Sanciones</th>
      </tr></thead><tbody>${filas.map((f) => `<tr>
        <td><strong>${esc(f.evento)}</strong><div class="muted rep-small">${esc(f.deporte)} · ${fmt.fecha(f.fecha)}</div></td>
        <td class="num">${fmt.num(f.inscritos)}</td><td class="num">${fmt.num(f.acreditaciones)}</td><td class="num">${fmt.num(f.checkins)}</td>
        <td class="num">${f.inscritos ? `${fmt.num(f.tasa_checkin)} %` : '<span class="muted" title="Sin inscritos">0 %</span>'}</td>
        <td class="num">${fmt.num(f.encuentros)}<div class="muted rep-small">${fmt.num(f.encuentros_finalizados)} finalizados</div></td>
        <td class="num">${f.incidencias_abiertas ? `<span class="badge badge-warn">${fmt.num(f.incidencias_abiertas)}</span>` : '0'}</td>
        <td class="num">${fmt.num(f.sanciones)}</td></tr>`).join('')}</tbody></table></div>`;
  }

  async function cargar() {
    const id = fEvento.value;
    const qs = id ? `?evento_id=${encodeURIComponent(id)}` : '';
    history.replaceState(null, '', qs || location.pathname);
    $('csv').href = `/api/reportes/csv/${qs}`;
    $('aviso').innerHTML = '';
    $('kpis').innerHTML = '';
    ['g-encuentros', 'g-gravedad', 'tabla'].forEach((x) => estado.cargando($(x)));
    try {
      const d = (await api(`/api/reportes/${qs}`)).item;
      const t = d.totales;
      if (Object.values(t).every((v) => v === 0)) {
        $('aviso').innerHTML = '<div class="alert alert-info">Sin registros para este filtro: todas las métricas están en cero.</div>';
      }
      $('kpis').innerHTML =
        kpi('Eventos', fmt.num(t.eventos), d.filtro.evento ? esc(d.filtro.evento) : 'todos los eventos') +
        kpi('Inscripciones', fmt.num(t.inscripciones), `${fmt.num(t.participantes)} participantes distintos`) +
        kpi('Acreditaciones emitidas', fmt.num(t.acreditaciones), `${fmt.num(t.checkins)} con check-in`) +
        kpi('Tasa de check-in', `${fmt.num(t.tasa_checkin)} %`, t.inscripciones ? `${fmt.num(t.checkins)} de ${fmt.num(t.inscripciones)} inscritos` : 'sin inscritos', t.tasa_checkin) +
        kpi('Check-ins registrados', fmt.num(t.checkins), 'asistencia confirmada') +
        kpi('Encuentros', fmt.num(t.encuentros), 'todos los estados') +
        kpi('Incidencias abiertas', fmt.num(t.incidencias_abiertas), `${fmt.num(t.incidencias_resueltas)} ${t.incidencias_resueltas === 1 ? 'resuelta' : 'resueltas'}`) +
        kpi('Sanciones abiertas', fmt.num(t.sanciones_abiertas), 'a participantes o equipos');
      $('g-encuentros').innerHTML = barras(d.encuentros_por_estado, 'estado', COLOR_ESTADO, 'encuentros');
      $('g-gravedad').innerHTML = barras(d.incidencias_abiertas_por_gravedad, 'gravedad', COLOR_GRAV, 'incidencias abiertas');
      tablaEventos(d.por_evento);
      $('generado').textContent = `Generado: ${fmt.fecha(d.generado)} · datos agregados en el nivel de negocio a partir de PostgreSQL.`;
    } catch (e) {
      ['g-encuentros', 'g-gravedad'].forEach((x) => { $(x).innerHTML = ''; });
      estado.error($('tabla'), e);
      $('aviso').innerHTML = `<div class="alert alert-err">${esc(e.message)}</div>`;
    }
  }

  fEvento.addEventListener('change', cargar);
  $('actualizar').addEventListener('click', cargar);
  api('/api/eventos/').then((r) => {
    fEvento.insertAdjacentHTML('beforeend', r.items.map((e) => `<option value="${e.id}">${esc(e.nombre)}</option>`).join(''));
    const pre = new URLSearchParams(location.search).get('evento_id');
    if (pre) fEvento.value = pre;
  }).catch(() => { /* el filtro queda en «Todos» y cargar() mostrará el error real si lo hay */ }).finally(cargar);
})();
