/*
 * GastroFlow · Barra de demo
 * Barra flotante para moverse entre los 7 módulos durante una presentación.
 * Cada módulo se abre en su propia pestaña con nombre fijo (gf-<id>), así que
 * volver a dar clic reutiliza la pestaña en lugar de abrir otra.
 * Las pantallas comparten el mismo localStorage, por eso el flujo
 * Menú QR → Comandero → Cocina → Caja funciona entre pestañas.
 */
(function () {
  if (window.__gfDemoBar) return;
  window.__gfDemoBar = true;

  var MODS = [
    { id: 'cliente',  path: '/cliente',  name: 'Menú QR',        hint: 'El cliente pide',          color: '#f0641e', ico: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h-3zM18 18h3v3h-3z' },
    { id: 'pos',      path: '/pos',      name: 'Comandero',      hint: 'Mesero valida y envía',    color: '#3b82f6', ico: 'M7 2h10a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zM11 18h2' },
    { id: 'kds',      path: '/kds',      name: 'Cocina KDS',     hint: 'Cocina prepara',           color: '#1f8a5b', ico: 'M6 13.87A4 4 0 0 1 7.41 6a5.11 5.11 0 0 1 1.05-1.54 5 5 0 0 1 7.08 0A5.11 5.11 0 0 1 16.59 6 4 4 0 0 1 18 13.87V21H6zM6 17h12' },
    { id: 'cashier',  path: '/cashier',  name: 'Caja',           hint: 'Cobra y corta turno',      color: '#6366f1', ico: 'M2 5h20v14H2zM2 10h20' },
    { id: 'catalogo', path: '/catalogo', name: 'Recetas y costos', hint: 'Costo y margen',         color: '#a855f7', ico: 'M12 3v18M5 7l-3 7a4 4 0 0 0 6 0zM19 7l-3 7a4 4 0 0 0 6 0zM5 7h14' },
    { id: 'staff',    path: '/staff',    name: 'Personal',       hint: 'Roles y PIN',              color: '#e11d48', ico: 'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75' },
    { id: 'alerts',   path: '/alerts',   name: 'Avisos',         hint: 'Notificaciones al equipo', color: '#e8a317', ico: 'M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a1.94 1.94 0 0 0 3.4 0' }
  ];

  var here = location.pathname.replace(/\.html$/, '').replace(/\/$/, '') || '/';
  var current = MODS.filter(function (m) { return m.path === here; })[0];
  if (current) { try { window.name = 'gf-' + current.id; } catch (e) {} }

  function svg(d, c) {
    return '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="' + (c || 'currentColor') + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="' + d + '"/></svg>';
  }

  var css = '' +
    '#gfdb{position:fixed;left:14px;bottom:64px;z-index:2147483000;font-family:"Plus Jakarta Sans",system-ui,sans-serif}' +
    '#gfdb *{box-sizing:border-box}' +
    '#gfdb .gfdb-pill{display:flex;align-items:center;gap:8px;background:#17130f;color:#fff;border:1px solid rgba(255,255,255,.14);border-radius:999px;padding:7px 12px 7px 7px;box-shadow:0 14px 30px -10px rgba(0,0,0,.5);cursor:pointer;font-size:12px;font-weight:700;line-height:1}' +
    '#gfdb .gfdb-dot{width:26px;height:26px;border-radius:999px;background:#f0641e;display:flex;align-items:center;justify-content:center}' +
    '#gfdb .gfdb-sub{color:rgba(255,255,255,.55);font-weight:600}' +
    '#gfdb .gfdb-panel{position:absolute;left:0;bottom:48px;width:280px;background:#17130f;color:#fff;border:1px solid rgba(255,255,255,.12);border-radius:20px;padding:10px;box-shadow:0 30px 60px -20px rgba(0,0,0,.6);display:none}' +
    '#gfdb.open .gfdb-panel{display:block;animation:gfdbIn .18s ease-out}' +
    '@keyframes gfdbIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}' +
    '#gfdb .gfdb-h{display:flex;justify-content:space-between;align-items:center;padding:4px 6px 8px;font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:rgba(255,255,255,.45);font-family:"JetBrains Mono",monospace;font-weight:700}' +
    '#gfdb a.gfdb-i{display:flex;align-items:center;gap:10px;padding:8px;border-radius:12px;color:#fff;text-decoration:none}' +
    '#gfdb a.gfdb-i:hover{background:rgba(255,255,255,.07)}' +
    '#gfdb a.gfdb-i.cur{background:rgba(255,255,255,.1)}' +
    '#gfdb .gfdb-ic{width:30px;height:30px;border-radius:10px;display:flex;align-items:center;justify-content:center;flex-shrink:0}' +
    '#gfdb .gfdb-n{font-size:13px;font-weight:700;display:block}' +
    '#gfdb .gfdb-d{font-size:11px;color:rgba(255,255,255,.5);display:block}' +
    '#gfdb .gfdb-num{margin-left:auto;font:700 10px "JetBrains Mono",monospace;color:rgba(255,255,255,.35)}' +
    '#gfdb .gfdb-f{display:flex;gap:6px;margin-top:8px;padding-top:8px;border-top:1px solid rgba(255,255,255,.08)}' +
    '#gfdb .gfdb-b{flex:1;text-align:center;padding:9px 6px;border-radius:12px;font-size:11px;font-weight:700;color:#fff;background:rgba(255,255,255,.08);border:0;cursor:pointer;text-decoration:none}' +
    '#gfdb .gfdb-b:hover{background:rgba(255,255,255,.15)}' +
    '@media print{#gfdb{display:none!important}}';

  function build() {
    var st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
    var root = document.createElement('div'); root.id = 'gfdb';
    var items = MODS.map(function (m, i) {
      return '<a class="gfdb-i' + (current && current.id === m.id ? ' cur' : '') + '" href="' + m.path + '" target="gf-' + m.id + '">' +
        '<span class="gfdb-ic" style="background:' + m.color + '22">' + svg(m.ico, m.color) + '</span>' +
        '<span><span class="gfdb-n">' + m.name + '</span><span class="gfdb-d">' + m.hint + '</span></span>' +
        '<span class="gfdb-num">' + (i < 4 ? (i + 1) : '') + '</span></a>';
    }).join('');
    root.innerHTML =
      '<div class="gfdb-panel" role="menu">' +
        '<div class="gfdb-h"><span>Demo en vivo · módulos</span><span>1→4 flujo</span></div>' + items +
        '<div class="gfdb-f">' +
          '<a class="gfdb-b" href="/" target="gf-landing">← GastroFlow</a>' +
          '<button class="gfdb-b" type="button" id="gfdb-reset">Reiniciar demo</button>' +
        '</div>' +
      '</div>' +
      '<div class="gfdb-pill" id="gfdb-pill" role="button" aria-haspopup="true" tabindex="0">' +
        '<span class="gfdb-dot">' + svg('M4 6h16M4 12h16M4 18h16', '#fff') + '</span>' +
        '<span>Demo</span><span class="gfdb-sub">' + (current ? current.name : 'GastroFlow') + '</span>' +
      '</div>';
    document.body.appendChild(root);

    var pill = document.getElementById('gfdb-pill');
    pill.addEventListener('click', function (e) { e.stopPropagation(); root.classList.toggle('open'); });
    pill.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); root.classList.toggle('open'); } });
    document.addEventListener('click', function (e) { if (!root.contains(e.target)) root.classList.remove('open'); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') root.classList.remove('open'); });

    document.getElementById('gfdb-reset').addEventListener('click', function () {
      if (!confirm('¿Reiniciar la demo? Se borran los pedidos de prueba guardados en este navegador.')) return;
      try {
        Object.keys(localStorage).forEach(function (k) { if (/^(gastro_|restaurant_)/.test(k)) localStorage.removeItem(k); });
      } catch (e) {}
      location.reload();
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', build); else build();
})();
