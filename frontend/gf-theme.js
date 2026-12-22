/*
 * GastroFlow · Tema visual común de las 7 pantallas (mismo look que la landing).
 * Se carga justo después de https://cdn.tailwindcss.com y de /brand.js (marca de la instalación).
 *   - Paleta: papel crema, tinta cálida, color de marca (naranja GastroFlow o el del cliente), verde.
 *   - "slate"/"gray"/"orange" se reemplazan por la paleta de la marca: las pantallas cambian sin tocar sus clases.
 *   - Tipografía: Bricolage Grotesque (títulos), Plus Jakarta Sans (texto), JetBrains Mono (cifras).
 *   - Sucursal: cada petición a /api lleva el encabezado X-Branch con la sucursal elegida en este equipo.
 */
(function () {
  var BRAND = window.GF_BRAND || {};
  window.GF_BRAND = BRAND;

  // Avisos en vivo: cada instalación usa su propio prefijo de canales (demo-, alm-, …)
  window.GF_CONFIG = window.GF_CONFIG || {
    ntfy: BRAND.ntfy || 'https://ntfy.smartopsia.com',
    prefix: BRAND.ntfyPrefix || 'demo-'
  };

  // ------------------------------------------------------------------ Sucursal
  var PAGE = (location.pathname.replace(/^\/|\.html$/g, '').split('/').pop() || 'index').toLowerCase();
  var PAGE_KIND = { cliente: 'menu', menu: 'menu', pos: 'pos', kds: 'kds', cocina: 'catalogo', cashier: 'caja', caja: 'caja',
    catalogo: 'catalogo', staff: 'staff', alerts: 'avisos' }[PAGE] || PAGE;
  // Pantallas donde el dueño puede ver "Todas las sucursales"
  var ALLOW_ALL = { caja: 1, catalogo: 1, staff: 1, avisos: 1 };
  var params = new URLSearchParams(location.search);
  var fromUrl = params.get('suc') || params.get('branch');
  var stored = null;
  try { stored = localStorage.getItem('gf_branch'); } catch (e) {}
  if (fromUrl) { try { localStorage.setItem('gf_branch', fromUrl); } catch (e) {} }
  var current = fromUrl || stored || (PAGE_KIND === 'staff' ? 'ALL' : '');
  if (current === 'ALL' && !ALLOW_ALL[PAGE_KIND]) current = '';
  window.GF_BRANCH = current; // '' = sucursal principal (la decide el servidor)

  // Todas las llamadas a la API del mismo sitio llevan la sucursal
  var nativeFetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    try {
      var url = typeof input === 'string' ? input : (input && input.url) || '';
      var sameApi = url.indexOf('/api/') !== -1 && (url.charAt(0) === '/' || url.indexOf(location.origin) === 0);
      if (sameApi && window.GF_BRANCH) {
        init = init || {};
        var h = new Headers(init.headers || (typeof input !== 'string' && input.headers) || {});
        if (!h.has('X-Branch')) h.set('X-Branch', window.GF_BRANCH);
        init.headers = h;
      }
    } catch (e) {}
    return nativeFetch(input, init);
  };

  window.gfSetBranch = function (code) {
    try { localStorage.setItem('gf_branch', code || ''); } catch (e) {}
    var u = new URL(location.href);
    u.searchParams.delete('suc'); u.searchParams.delete('branch');
    if (PAGE_KIND === 'menu' && code) u.searchParams.set('suc', code); // el QR de mesa conserva su sucursal
    location.href = u.toString();
  };

  // Orden de categorías de la carta (el de la marca; las demás, alfabético al final)
  window.gfSortCategories = function (cats) {
    var order = (BRAND.categoryOrder || []).map(function (c) { return String(c).toLowerCase(); });
    return cats.slice().sort(function (a, b) {
      if (a === 'ALL') return -1; if (b === 'ALL') return 1;
      var ia = order.indexOf(String(a).toLowerCase()), ib = order.indexOf(String(b).toLowerCase());
      if (ia === -1) ia = 999; if (ib === -1) ib = 999;
      return ia - ib || String(a).localeCompare(String(b), 'es');
    });
  };

  // ------------------------------------------------------------------ Colores
  var warm = {
    50: '#f8f3ec', 100: '#f1eae0', 200: '#e6dccf', 300: '#d3c6b6', 400: '#a89a8a',
    500: '#7d7064', 600: '#5f544a', 700: '#463b31', 800: '#2f2720', 900: '#17130f', 950: '#0d0b09'
  };
  var C = BRAND.colors || {};
  var brandScale = C.brand || {
    50: '#fff4ec', 100: '#ffe6d4', 200: '#ffc9a3', 300: '#ffab78', 400: '#ff8a4c',
    500: '#f0641e', 600: '#d4520f', 700: '#a83f0b', 800: '#7f300a', 900: '#5c2408'
  };
  var accent = C.accent || { 50: '#eaf6ef', 100: '#cfeadb', 500: '#1f8a5b', 600: '#17734b', 700: '#115a3a' };
  var paper = C.paper || '#fbf7f1';
  var ink = C.ink || '#17130f';
  var colors = {
    slate: warm,
    gray: warm,
    ink: { DEFAULT: ink, 800: '#231d17', 700: '#2f2720', 600: '#463b31' },
    paper: paper,
    brand: brandScale,
    accent: accent,
    herb: { 50: accent[50], 500: accent[500], 600: accent[600] }
  };
  if (C.brand) colors.orange = brandScale; // las pantallas usan orange-50/100/200 en detalles

  window.tailwind = window.tailwind || {};
  window.tailwind.config = {
    theme: {
      extend: {
        colors: colors,
        fontFamily: {
          sans: ['Plus Jakarta Sans', 'system-ui', 'sans-serif'],
          display: ['Bricolage Grotesque', 'Plus Jakarta Sans', 'sans-serif'],
          outfit: ['Bricolage Grotesque', 'Plus Jakarta Sans', 'sans-serif'],
          mono: ['JetBrains Mono', 'ui-monospace', 'monospace']
        },
        boxShadow: {
          card: '0 1px 2px rgba(23,19,15,.04), 0 6px 20px -8px rgba(23,19,15,.10)',
          float: '0 16px 32px -14px ' + (C.shadow || 'rgba(240,100,30,.55)'),
          urgent: '0 0 0 2px rgba(217,68,43,.35), 0 12px 28px -12px rgba(217,68,43,.55)'
        },
        borderRadius: { '4xl': '2rem' }
      }
    }
  };

  var font = document.createElement('link');
  font.rel = 'stylesheet';
  font.href = 'https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,600;12..96,700;12..96,800&display=swap';
  document.head.appendChild(font);

  var b500 = brandScale[500];
  var css = document.createElement('style');
  css.id = 'gf-theme-base';
  css.textContent = [
    'body{background-color:' + paper + ' !important;color:' + ink + ' !important;font-family:"Plus Jakarta Sans",system-ui,sans-serif !important;-webkit-font-smoothing:antialiased;}',
    '.font-outfit,.font-display{letter-spacing:-0.02em;}',
    '.font-mono{font-variant-numeric:tabular-nums;}',
    '::selection{background:' + b500 + ';color:#fff;}',
    '*{-webkit-tap-highlight-color:transparent;}',
    'button,a,[role="button"],select,input,textarea{transition-property:color,background-color,border-color,box-shadow,transform,opacity;transition-duration:.15s;}',
    'button:focus-visible,a:focus-visible,[role="button"]:focus-visible,select:focus-visible,input:focus-visible,textarea:focus-visible{outline:2px solid ' + b500 + ';outline-offset:2px;}',
    'button:disabled{cursor:not-allowed;opacity:.55;}',
    '::-webkit-scrollbar{width:8px;height:8px;}::-webkit-scrollbar-track{background:transparent;}',
    '::-webkit-scrollbar-thumb{background:#d3c6b6;border-radius:8px;}::-webkit-scrollbar-thumb:hover{background:#a89a8a;}',
    '.gf-branch{display:inline-flex;align-items:center;gap:6px;min-height:32px;padding:0 10px;border-radius:999px;border:1px solid ' + brandScale[200] + ';background:' + brandScale[50] + ';color:' + brandScale[700] + ';font:700 12px/1 "Plus Jakarta Sans",sans-serif;white-space:nowrap;cursor:pointer;}',
    '.gf-branch:hover{background:' + brandScale[100] + ';}',
    '.gf-ref{position:fixed;right:12px;bottom:12px;z-index:60;padding:6px 10px;border-radius:999px;background:rgba(255,255,255,.92);border:1px solid #e6dccf;color:#5f544a;font:600 11px/1.2 "Plus Jakarta Sans",sans-serif;box-shadow:0 4px 14px -8px rgba(0,0,0,.3);}',
    '@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms !important;animation-iteration-count:1 !important;transition-duration:.01ms !important;}}'
  ].join('\n');
  document.head.appendChild(css);

  // ------------------------------------------------------------------ Marca y selector
  if (BRAND.name) {
    document.title = document.title.replace(/GastroFlow|Gastro\s?Flow/g, BRAND.name).replace(/^Gastro\s?/, BRAND.short + ' · ');
  }

  function applyBrandName() {
    if (!BRAND.short) return;
    var h1 = document.querySelector('header h1');
    if (!h1) return;
    // "Gastro<span>POS</span>" → "A La Mexicana <span>POS</span>"
    for (var i = 0; i < h1.childNodes.length; i++) {
      var n = h1.childNodes[i];
      if (n.nodeType === 3 && /Gastro/.test(n.textContent)) {
        n.textContent = n.textContent.replace(/Gastro\s*/, BRAND.short + ' ');
        // En el menú del comensal "Flow" sobra: queda solo la marca del restaurante.
        var next = n.nextSibling && n.nextSibling.nodeType === 3 ? n.nextSibling.nextSibling : n.nextSibling;
        if (next && next.nodeType === 1 && /^Flow$/.test(next.textContent.trim())) next.remove();
        break;
      }
    }
    var search = document.getElementById('client-search');
    if (search && BRAND.searchHint) search.placeholder = BRAND.searchHint;
  }

  function esc(t) { return String(t == null ? '' : t).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }

  function mountBranchPicker(branches) {
    window.GF_BRANCHES = branches;
    var codes = branches.map(function (b) { return b.code; });
    if (window.GF_BRANCH && window.GF_BRANCH !== 'ALL' && codes.indexOf(window.GF_BRANCH) === -1) {
      return window.gfSetBranch(codes[0] || ''); // sucursal guardada que ya no existe
    }
    if (branches.length < 2) return; // una sola sucursal: nada que elegir
    var cur = branches.filter(function (b) { return b.code === window.GF_BRANCH; })[0];
    var label = window.GF_BRANCH === 'ALL' ? 'Todas las sucursales' : (cur ? cur.short_name : branches[0].short_name);
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'gf-branch';
    btn.setAttribute('aria-label', 'Sucursal: ' + label + '. Cambiar sucursal');
    btn.innerHTML = '<i data-lucide="map-pin" style="width:14px;height:14px"></i><span>' + esc(label) + '</span>' +
      (PAGE_KIND === 'menu' ? '' : '<i data-lucide="chevron-down" style="width:14px;height:14px;opacity:.7"></i>');
    if (PAGE_KIND !== 'menu') btn.onclick = pickBranch; // el comensal no cambia de sucursal: viene en su QR
    var h1 = document.querySelector('header h1');
    var slot = document.getElementById('gf-branch-slot');
    if (slot) slot.appendChild(btn);
    else if (h1 && h1.parentElement) { btn.style.marginTop = '4px'; h1.parentElement.appendChild(btn); }
    else { btn.style.cssText += 'position:fixed;top:10px;right:10px;z-index:60;'; document.body.appendChild(btn); }
    if (window.lucide) window.lucide.createIcons();
  }

  async function pickBranch() {
    var list = window.GF_BRANCHES || [];
    var options = list.map(function (b) {
      return { value: b.code, label: b.short_name, icon: 'map-pin', hint: b.address || '' };
    });
    if (ALLOW_ALL[PAGE_KIND]) options.push({ value: 'ALL', label: 'Todas las sucursales', icon: 'layers', hint: 'Vista del dueño: suma las sucursales' });
    if (!window.GastroNotify || !window.GastroNotify.choose) return;
    var v = await window.GastroNotify.choose({ title: 'Sucursal', message: '¿Qué sucursal manejas en este equipo?', icon: 'map-pin', options: options });
    if (v && v !== window.GF_BRANCH) window.gfSetBranch(v);
  }

  function mountReferenceNote() {
    if (!BRAND.referencePrices || (PAGE_KIND !== 'menu' && PAGE_KIND !== 'pos')) return;
    var n = document.createElement('div');
    n.className = 'gf-ref';
    n.textContent = 'Precios de referencia';
    n.title = 'Los precios de esta demostración son aproximados; se ajustan a la carta vigente.';
    document.body.appendChild(n);
  }

  document.addEventListener('DOMContentLoaded', function () {
    applyBrandName();
    mountReferenceNote();
    nativeFetch('/api/v1/branches', { headers: { 'X-Branch': '' } })
      .then(function (r) { return r.ok ? r.json() : []; })
      .then(mountBranchPicker)
      .catch(function () {});
  });
})();
