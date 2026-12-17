/* ARENA — shell y helpers compartidos (navegación, API con CSRF, UI).
   Solo los edita la base (Manuel). Los módulos usan window.Arena. */
(function () {
  'use strict';

  const NAV = [
    { group: 'General', items: [
      { id: 'inicio', label: 'Inicio', href: '/', ico: '◧' },
    ]},
    { group: 'Catálogos', items: [
      { id: 'deportes', label: 'Deportes', href: '/catalogos/deportes/', ico: '◆' },
      { id: 'eventos', label: 'Eventos', href: '/catalogos/eventos/', ico: '▣' },
      { id: 'participantes', label: 'Participantes', href: '/catalogos/participantes/', ico: '◉' },
      { id: 'inscripciones', label: 'Inscripciones', href: '/catalogos/inscripciones/', ico: '✚' },
    ]},
    { group: 'Módulos', items: [
      { id: 'sedes', label: 'Sedes', href: '/modules/sedes/', ico: '⌂' },
      { id: 'equipos', label: 'Equipos', href: '/modules/equipos/', ico: '⚑' },
      { id: 'calendario', label: 'Calendario', href: '/modules/calendario/', ico: '▦' },
      { id: 'checkin', label: 'Check-in', href: '/modules/checkin/', ico: '✓' },
      { id: 'sanciones', label: 'Sanciones', href: '/modules/sanciones/', ico: '⚠' },
      { id: 'reportes', label: 'Reportes', href: '/modules/reportes/', ico: '▤' },
    ]},
  ];

  const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  function getCookie(name) {
    const m = document.cookie.match('(^|;)\\s*' + name + '=([^;]*)');
    return m ? decodeURIComponent(m[2]) : null;
  }

  let csrfPromise = null;
  async function csrfToken() {
    const c = getCookie('csrftoken');
    if (c) return c;
    if (!csrfPromise) {
      csrfPromise = fetch('/api/csrf/', { credentials: 'same-origin' })
        .then((r) => r.json()).then((d) => d.csrfToken)
        .finally(() => { csrfPromise = null; });
    }
    return csrfPromise;
  }

  class ApiError extends Error {
    constructor(message, status, fields) { super(message); this.status = status; this.fields = fields || {}; }
  }

  /** api('/api/deportes/', {method:'POST', body:{...}}) -> JSON | null (204) */
  async function api(path, opts = {}) {
    const method = (opts.method || 'GET').toUpperCase();
    const headers = { Accept: 'application/json' };
    let body;
    if (opts.body !== undefined) { headers['Content-Type'] = 'application/json'; body = JSON.stringify(opts.body); }
    if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) headers['X-CSRFToken'] = await csrfToken();
    let res;
    try {
      res = await fetch(path, { method, headers, body, credentials: 'same-origin' });
    } catch (e) {
      throw new ApiError('No se pudo contactar al servidor de negocio (error de red).', 0);
    }
    if (res.status === 204) return null;
    let data = null;
    try { data = await res.json(); } catch (e) { /* respuesta no JSON */ }
    if (!res.ok) {
      const msg = (data && data.error) || (res.status === 403 ? 'Petición rechazada (CSRF o permisos).' :
        res.status >= 502 ? 'El nivel de negocio no está disponible.' : `Error HTTP ${res.status}`);
      throw new ApiError(msg, res.status, data && data.fields);
    }
    return data;
  }

  function toast(msg, kind) {
    let box = document.querySelector('.toasts');
    if (!box) { box = document.createElement('div'); box.className = 'toasts'; box.setAttribute('role', 'status'); document.body.appendChild(box); }
    const t = document.createElement('div');
    t.className = 'toast' + (kind === 'err' ? ' err' : '');
    t.textContent = msg;
    box.appendChild(t);
    setTimeout(() => t.remove(), 4200);
  }

  const fmt = {
    fecha(iso) { if (!iso) return '—'; const d = new Date(iso); return isNaN(d) ? iso : d.toLocaleString('es-EC', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'America/Guayaquil' }); },
    dia(iso) { if (!iso) return '—'; const d = new Date(iso + (iso.length === 10 ? 'T00:00:00' : '')); return isNaN(d) ? iso : d.toLocaleDateString('es-EC', { dateStyle: 'medium' }); },
    num(n) { return new Intl.NumberFormat('es-EC').format(n ?? 0); },
  };

  /** Monta sidebar + topbar alrededor de <main id="content">. */
  function shell({ active, title, crumb }) {
    const content = document.getElementById('content');
    const layout = document.createElement('div');
    layout.className = 'layout';
    const navHtml = NAV.map((g) => `<div class="nav-group"><div class="nav-title">${g.group}</div>${g.items.map((i) =>
      `<a class="nav-link" href="${i.href}" ${i.id === active ? 'aria-current="page"' : ''}><span class="nav-ico" aria-hidden="true">${i.ico}</span>${i.label}</a>`).join('')}</div>`).join('');
    layout.innerHTML = `
      <nav class="sidebar" aria-label="Navegación principal">
        <a class="brand" href="/"><span class="brand-mark">A</span><span><span class="brand-name">ARENA</span><span class="brand-sub">Gestión de eventos deportivos</span></span></a>
        ${navHtml}
        <div class="sidebar-foot"><span class="status-dot" id="api-dot"></span><span id="api-status">Comprobando API…</span></div>
      </nav>
      <div class="main">
        <header class="topbar">
          <button class="btn btn-ghost btn-sm menu-btn" type="button" aria-label="Abrir menú">☰</button>
          <div><div class="crumb">${esc(crumb || 'ARENA')}</div><h1>${esc(title)}</h1></div>
          <div class="spacer"></div>
          <div id="topbar-actions"></div>
        </header>
      </div>`;
    document.body.prepend(layout);
    layout.querySelector('.main').appendChild(content);
    content.classList.add('content');
    const sb = layout.querySelector('.sidebar');
    layout.querySelector('.menu-btn').addEventListener('click', () => sb.classList.toggle('open'));
    document.title = `${title} · ARENA`;
    checkHealth();
  }

  async function checkHealth() {
    const dot = document.getElementById('api-dot'); const txt = document.getElementById('api-status');
    try {
      await api('/api/health/db/');
      dot.className = 'status-dot ok'; txt.textContent = 'API y base de datos en línea';
    } catch (e) {
      dot.className = 'status-dot err'; txt.textContent = e.status === 503 ? 'API en línea · BD no disponible' : 'API no disponible';
    }
  }

  /** Modal de formulario. fields: [{name,label,type,required,options:[{value,label}]}] */
  function formModal({ title, fields, submitLabel, onSubmit, initial }) {
    const bg = document.createElement('div');
    bg.className = 'modal-bg open';
    const id = 'm' + Math.random().toString(36).slice(2, 8);
    bg.innerHTML = `<div class="modal" role="dialog" aria-modal="true" aria-labelledby="${id}">
      <form novalidate>
        <div class="modal-h"><h3 id="${id}">${esc(title)}</h3><button type="button" class="btn btn-ghost btn-sm" data-close aria-label="Cerrar">✕</button></div>
        <div class="modal-b"><div class="alert alert-err" hidden></div>${fields.map((f) => fieldHtml(f, (initial || {})[f.name])).join('')}</div>
        <div class="modal-f"><button type="button" class="btn btn-ghost" data-close>Cancelar</button><button type="submit" class="btn btn-primary">${esc(submitLabel || 'Guardar')}</button></div>
      </form></div>`;
    document.body.appendChild(bg);
    const form = bg.querySelector('form');
    const close = () => bg.remove();
    bg.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', close));
    bg.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
    const first = form.querySelector('input,select,textarea'); if (first) first.focus();
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const data = {};
      fields.forEach((f) => { const el = form.elements[f.name]; data[f.name] = f.type === 'checkbox' ? el.checked : el.value.trim(); });
      form.querySelectorAll('.err').forEach((n) => n.remove());
      const alertBox = form.querySelector('.alert'); alertBox.hidden = true;
      const btn = form.querySelector('[type=submit]'); btn.disabled = true;
      try { await onSubmit(data); close(); } catch (err) {
        alertBox.textContent = err.message; alertBox.hidden = false;
        Object.entries(err.fields || {}).forEach(([k, v]) => {
          const el = form.elements[k]; if (el) { const d = document.createElement('div'); d.className = 'err'; d.textContent = Array.isArray(v) ? v.join(' ') : v; el.after(d); }
        });
      } finally { btn.disabled = false; }
    });
  }

  function fieldHtml(f, value) {
    const req = f.required ? 'required' : '';
    const v = value ?? '';
    let input;
    if (f.type === 'select') {
      input = `<select class="input" id="f-${f.name}" name="${f.name}" ${req}><option value="">Seleccione…</option>${(f.options || []).map((o) =>
        `<option value="${esc(o.value)}" ${String(o.value) === String(v) ? 'selected' : ''}>${esc(o.label)}</option>`).join('')}</select>`;
    } else if (f.type === 'textarea') {
      input = `<textarea class="input" id="f-${f.name}" name="${f.name}" rows="3" ${req}>${esc(v)}</textarea>`;
    } else if (f.type === 'checkbox') {
      input = `<input type="checkbox" id="f-${f.name}" name="${f.name}" ${v ? 'checked' : ''}>`;
    } else {
      input = `<input class="input" id="f-${f.name}" name="${f.name}" type="${f.type || 'text'}" value="${esc(v)}" ${req} ${f.min !== undefined ? `min="${f.min}"` : ''}>`;
    }
    return `<div class="field"><label for="f-${f.name}">${esc(f.label)}${f.required ? ' *' : ''}</label>${input}</div>`;
  }

  async function confirmar(mensaje) { return window.confirm(mensaje); }

  /** Estados de carga / vacío / error para un contenedor. */
  const estado = {
    cargando(el) { el.innerHTML = '<div class="empty">Cargando…</div>'; },
    vacio(el, titulo, texto) { el.innerHTML = `<div class="empty"><strong>${esc(titulo)}</strong>${esc(texto || '')}</div>`; },
    error(el, err) { el.innerHTML = `<div class="card-b"><div class="alert alert-err">${esc(err.message || err)}</div></div>`; },
  };

  /** Página de módulo pendiente: consulta la API real; nunca inventa datos. */
  async function moduloPendiente(modulo, descripcion) {
    const el = document.getElementById('content');
    el.innerHTML = `<div class="card"><div class="card-b" id="mod-body"><div class="empty">Comprobando módulo…</div></div></div>`;
    const body = document.getElementById('mod-body');
    try {
      await api(`/api/${modulo}/`);
      body.innerHTML = `<div class="alert alert-info">La API de este módulo responde, pero su interfaz aún no se ha publicado.</div>`;
    } catch (e) {
      if (e.status === 404) {
        body.innerHTML = `<div class="empty"><strong>Módulo pendiente de integración</strong>${esc(descripcion)}<br><span class="badge badge-neutral" style="margin-top:10px">/api/${esc(modulo)}/ aún no implementado</span></div>`;
      } else { estado.error(body, e); }
    }
  }

  window.Arena = { api, ApiError, shell, toast, fmt, esc, formModal, confirmar, estado, moduloPendiente, NAV };
})();
