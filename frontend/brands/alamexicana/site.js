/*
 * A La Mexicana · página pública (propuesta) — script común de las 4 páginas.
 * Datos en vivo desde GastroFlow: /api/v1/branches y /api/v1/products?all_prices=true.
 * Se carga en <head> justo después de Tailwind CDN.
 */
(function () {
  var B = window.GF_BRAND || {};
  var C = B.colors || {};
  window.tailwind = window.tailwind || {};
  window.tailwind.config = {
    theme: {
      extend: {
        colors: {
          chile: C.brand || {},
          hoja: C.accent || {},
          maiz: { DEFAULT: C.paper || '#faf7f2', 100: '#f4ede2', 200: '#eadfcd' },
          carbon: { DEFAULT: C.ink || '#1f1d1b', 600: '#4a4541', 500: '#6b645d', 400: '#948b82' }
        },
        fontFamily: {
          serif: ['Playfair Display', 'Georgia', 'serif'],
          sans: ['Plus Jakarta Sans', 'system-ui', 'sans-serif']
        },
        boxShadow: {
          tarjeta: '0 1px 2px rgba(31,29,27,.05), 0 10px 30px -14px rgba(31,29,27,.18)',
          boton: '0 14px 26px -12px rgba(200,62,43,.55)'
        }
      }
    }
  };
})();

window.ALM = (function () {
  var B = window.GF_BRAND || {};
  var STORE = 'alm_sucursal';
  var state = { branches: [], products: [], branch: null };
  var DAYS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];

  function esc(t) { return String(t == null ? '' : t).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function money(n) { return n == null ? '—' : '$' + Number(n).toLocaleString('es-MX', { maximumFractionDigits: 0 }); }

  // ---- Fotografías ilustrativas (licencia libre; créditos en platillos/creditos.json) ----
  var FOTOS = '/frontend/brands/alamexicana/platillos/';
  // Platillo -> foto, solo cuando la imagen sí corresponde a ese platillo
  var DISH_PHOTOS = [
    [/^desayuno completo #1$/i, 'desayuno'], [/^hot cakes sencillos$/i, 'hotcakes'], [/^waffles california$/i, 'waffles'],
    [/^omelette con queso$/i, 'omelette'], [/^chilaquiles rojos/i, 'chilaquiles'], [/^tacos dorados$/i, 'dorados'],
    [/^caldo de res$/i, 'caldo'], [/^pozole$/i, 'pozole'], [/^enchiladas rojas/i, 'enchiladas'], [/^tacos de birria$/i, 'tacobirria'],
    [/^pechuga asada$/i, 'pechuga'], [/^boneless/i, 'boneless'], [/^pasta en crema ajo parmesano/i, 'pasta'],
    [/^cheesecake/i, 'cheesecake'], [/^café de olla$/i, 'cafe']
  ];
  // Categoría -> foto de encabezado
  var CAT_PHOTOS = {
    'Desayunos': 'mesa', 'Desayunos completos': 'desayuno', 'Hot cakes': 'hotcakes', 'Waffles': 'waffles', 'Omelettes': 'omelette',
    'Chilaquiles': 'chilaquiles', 'Antojitos mexicanos': 'sopes', 'Combos A la Mexicana': 'tacobirria', 'Caldos': 'pozole', 'Enchiladas': 'enchiladas',
    'Comidas': 'carne', 'Pechugas': 'pechuga', 'Pastas fetuccini': 'pasta', 'Boneless': 'boneless', 'Menú saludable': 'ensalada',
    'Postres': 'cheesecake', 'Entradas y botanas': 'totopos', 'Tacos por pieza': 'tacosres', 'Bebidas': 'chocolate'
  };
  // Altura del encuadre en las franjas anchas (por defecto, al centro)
  var CAT_POS = { 'Desayunos': '72%', 'Desayunos completos': '74%', 'Omelettes': '76%', 'Enchiladas': '80%', 'Antojitos mexicanos': '58%', 'Tacos por pieza': '62%', 'Bebidas': '40%' };
  function catPos(cat) { return 'center ' + (CAT_POS[cat] || '50%'); }
  function photoUrl(key, small) { return key ? FOTOS + key + (small ? '-s' : '') + '.jpg' : ''; }
  function dishPhoto(p, small) {
    var hit = DISH_PHOTOS.filter(function (r) { return r[0].test(p.name); })[0];
    return hit ? photoUrl(hit[1], small) : '';
  }
  function catPhoto(cat, small) { return photoUrl(CAT_PHOTOS[cat], small); }

  // Créditos: se piden solo al abrir la sección del pie de página
  async function loadCredits(el) {
    if (!el.open || el.dataset.ok) return;
    el.dataset.ok = '1';
    var ul = el.querySelector('ul');
    try {
      var list = await getJSON(FOTOS + 'creditos.json');
      ul.innerHTML = list.map(function (c) {
        return '<li><a class="underline" target="_blank" rel="noopener" href="' + esc(c.origen) + '">' + esc(c.titulo) + '</a>, ' + esc(c.autor) +
          ' (<a class="underline" target="_blank" rel="noopener" href="' + esc(c.licencia_url) + '">' + esc(c.licencia) + '</a>), ' + esc(c.cambios) + '</li>';
      }).join('');
    } catch (e) { el.dataset.ok = ''; ul.innerHTML = '<li>No se pudieron cargar los créditos.</li>'; }
  }

  async function getJSON(url) {
    var r = await fetch(url, { headers: { 'X-Branch': '' } });
    if (!r.ok) throw new Error(url + ' ' + r.status);
    return r.json();
  }

  async function load(withProducts) {
    state.branches = await getJSON('/api/v1/branches');
    var saved = null; try { saved = localStorage.getItem(STORE); } catch (e) {}
    var q = new URLSearchParams(location.search).get('suc');
    state.branch = state.branches.filter(function (b) { return b.code === (q || saved); })[0] || state.branches[0];
    if (withProducts) state.products = (await getJSON('/api/v1/products?all_prices=true')).filter(function (p) { return p.is_active !== false; });
    return state;
  }

  function setBranch(code) {
    state.branch = state.branches.filter(function (b) { return b.code === code; })[0] || state.branch;
    try { localStorage.setItem(STORE, state.branch.code); } catch (e) {}
    document.querySelectorAll('[data-suc]').forEach(function (el) {
      var on = el.getAttribute('data-suc') === state.branch.code;
      el.setAttribute('aria-pressed', on ? 'true' : 'false');
      el.classList.toggle('bg-carbon', on); el.classList.toggle('text-white', on);
      el.classList.toggle('text-carbon-600', !on);
    });
    document.dispatchEvent(new CustomEvent('alm:sucursal', { detail: state.branch }));
    renderMobileBar();
  }

  function priceOf(p, code) {
    var bp = p.branch_prices && p.branch_prices[code || state.branch.code];
    if (bp && bp.available === false) return { price: null, available: false };
    return { price: bp && bp.price != null ? bp.price : Number(p.price), available: true };
  }

  function isOpen(b, now) {
    now = now || new Date();
    var hm = now.getHours() * 60 + now.getMinutes();
    var o = b.open_time.split(':'), c = b.close_time.split(':');
    return hm >= (+o[0]) * 60 + (+o[1]) && hm < (+c[0]) * 60 + (+c[1]);
  }

  function hour12(t) {
    var p = t.split(':'), h = +p[0], m = p[1];
    return (h % 12 || 12) + (m !== '00' ? ':' + m : '') + (h < 12 ? ' a.m.' : ' p.m.');
  }

  function waLink(text) {
    // Demostración: los mensajes llegan al número de prueba, no a la sucursal
    var n = B.demoWhatsapp || (state.branch && state.branch.whatsapp) || '';
    return 'https://wa.me/' + n + '?text=' + encodeURIComponent(text);
  }

  function mapsLink(b) { return b.map_url || ('https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent('A La Mexicana ' + b.address + ' Mexicali')); }
  function wazeLink(b) { return 'https://waze.com/ul?q=' + encodeURIComponent(b.address + ', Mexicali, B.C.') + '&navigate=yes'; }

  function branchToggle(extraClass) {
    return '<div class="inline-flex p-1 rounded-full bg-white border border-maiz-200 shadow-sm ' + (extraClass || '') + '" role="group" aria-label="Sucursal">' +
      state.branches.map(function (b) {
        var on = state.branch && b.code === state.branch.code;
        return '<button type="button" data-suc="' + esc(b.code) + '" aria-pressed="' + on + '" onclick="ALM.setBranch(\'' + esc(b.code) + '\')" ' +
          'class="min-h-[40px] px-4 rounded-full text-sm font-bold ' + (on ? 'bg-carbon text-white' : 'text-carbon-600 hover:text-carbon') + '">' + esc(b.short_name) + '</button>';
      }).join('') + '</div>';
  }

  function header(active) {
    var links = [['/', 'Inicio'], ['/carta', 'Carta'], ['/eventos', 'Buffet y eventos'], ['/sucursales', 'Sucursales']];
    return '' +
      '<div class="bg-carbon text-white/85 text-[12px] leading-snug">' +
      '  <div class="max-w-6xl mx-auto px-4 py-2 flex items-center justify-between gap-3">' +
      '    <span><b class="text-white">Propuesta<span class="hidden sm:inline"> de sitio para A La Mexicana</span></b><span class="hidden sm:inline"> · demostración preparada con GastroFlow</span> · No es el sitio oficial</span>' +
      '    <a href="/sistema" class="shrink-0 font-bold text-chile-200 hover:text-white underline underline-offset-2">Ver <span class="hidden sm:inline">cómo funciona </span>el sistema →</a>' +
      '  </div>' +
      '</div>' +
      '<header class="sticky top-0 z-40 bg-maiz/90 backdrop-blur border-b border-maiz-200">' +
      '  <div class="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between gap-4">' +
      '    <a href="/" class="flex items-center gap-2.5" aria-label="A La Mexicana, inicio">' +
      '      <span class="w-10 h-10 rounded-full bg-chile-500 text-white grid place-items-center font-serif font-black text-lg shadow-boton">M</span>' +
      '      <span class="leading-tight"><span class="block font-serif text-xl font-extrabold text-carbon">A La Mexicana</span>' +
      '      <span class="block text-[11px] text-carbon-500 font-semibold tracking-wide">Restaurante · Mexicali</span></span>' +
      '    </a>' +
      '    <nav class="hidden md:flex items-center gap-1" aria-label="Principal">' +
      links.map(function (l) {
        var on = l[0] === active;
        return '<a href="' + l[0] + '" class="px-3 py-2 rounded-full text-sm font-bold ' + (on ? 'text-chile-600 bg-chile-50' : 'text-carbon-600 hover:text-carbon') + '"' + (on ? ' aria-current="page"' : '') + '>' + l[1] + '</a>';
      }).join('') +
      '    </nav>' +
      '    <a href="/carta" class="hidden sm:inline-flex min-h-[44px] items-center gap-2 px-5 rounded-full bg-chile-500 hover:bg-chile-600 text-white text-sm font-bold shadow-boton"><i data-lucide="utensils" class="w-4 h-4"></i>Ver la carta</a>' +
      '    <button type="button" class="md:hidden w-11 h-11 grid place-items-center rounded-full border border-maiz-200 bg-white" aria-label="Abrir menú" onclick="document.getElementById(\'alm-mnav\').classList.toggle(\'hidden\')"><i data-lucide="menu" class="w-5 h-5"></i></button>' +
      '  </div>' +
      '  <nav id="alm-mnav" class="hidden md:hidden border-t border-maiz-200 bg-maiz" aria-label="Principal móvil">' +
      links.map(function (l) { return '<a href="' + l[0] + '" class="block px-5 py-3.5 font-bold text-carbon border-b border-maiz-200">' + l[1] + '</a>'; }).join('') +
      '  </nav>' +
      '</header>';
  }

  // Lucide ya no trae logotipos de marcas: van dibujados aquí
  var SOCIAL_SVG = {
    facebook: '<svg viewBox="0 0 24 24" class="w-5 h-5" aria-hidden="true"><path d="M14 8h3V4h-3c-2.8 0-5 2.2-5 5v2H6v4h3v7h4v-7h3l1-4h-4V9c0-.6.4-1 1-1z" fill="currentColor"/></svg>',
    instagram: '<svg viewBox="0 0 24 24" class="w-5 h-5" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/></g><circle cx="17.3" cy="6.7" r="1.2" fill="currentColor"/></svg>'
  };

  function footer() {
    var r = B.social || {};
    return '' +
      '<footer class="mt-14 md:mt-20 bg-carbon text-white/80 pb-24 md:pb-0">' +
      '  <div class="max-w-6xl mx-auto px-4 py-10 md:py-12 grid gap-7 md:gap-10 md:grid-cols-4">' +
      '    <div class="md:col-span-2">' +
      '      <p class="font-serif text-2xl font-extrabold text-white">A La Mexicana</p>' +
      '      <p class="mt-2 text-sm max-w-sm">Desayunos y comida mexicana preparada al momento, en porciones generosas. Dos casas en Mexicali, la misma tradición.</p>' +
      '      <div class="mt-4 flex gap-2">' +
      [['facebook', r.facebook, 'Facebook'], ['instagram', r.instagram, 'Instagram'], ['music-2', r.tiktok, 'TikTok']].filter(function (x) { return x[1]; }).map(function (x) {
        return '<a href="' + esc(x[1]) + '" target="_blank" rel="noopener" aria-label="' + x[2] + '" class="w-11 h-11 rounded-full bg-white/10 hover:bg-white/20 grid place-items-center">' + (SOCIAL_SVG[x[0]] || '<i data-lucide="' + x[0] + '" class="w-5 h-5"></i>') + '</a>';
      }).join('') +
      '      </div>' +
      '    </div>' +
      state.branches.map(function (b) {
        return '<div><p class="font-bold text-white">' + esc(b.short_name) + '</p><p class="mt-1 text-sm">' + esc(b.address) + '<br>' + esc(b.neighborhood || '') + '</p>' +
          '<p class="mt-1 text-sm">' + esc(b.hours_label || '') + '</p><a class="mt-1 inline-block text-sm font-bold text-chile-200 hover:text-white" href="tel:' + esc((b.phone || '').replace(/\s/g, '')) + '">' + esc(b.phone || '') + '</a></div>';
      }).join('') +
      '  </div>' +
      '  <div class="border-t border-white/10">' +
      '    <div class="max-w-6xl mx-auto px-4 py-5 text-xs text-white/60 flex flex-wrap gap-x-6 gap-y-2 justify-between">' +
      '      <span>No se permite el ingreso con alimentos o bebidas externos.</span>' +
      '      <span>Precios de referencia para la demostración. Sitio de propuesta hecho con GastroFlow.</span>' +
      '      <details class="w-full" ontoggle="ALM.loadCredits(this)"><summary class="cursor-pointer py-2">Fotografías ilustrativas, no son del restaurante. Ver créditos</summary>' +
      '        <ul class="mt-2 space-y-1.5 break-words"></ul></details>' +
      '    </div>' +
      '  </div>' +
      '</footer>';
  }

  function renderMobileBar() {
    var bar = document.getElementById('alm-mbar');
    if (!bar || !state.branch) return;
    var b = state.branch;
    bar.innerHTML = '' +
      '<a href="tel:' + esc((b.phone || '').replace(/\s/g, '')) + '" class="flex-1 min-h-[48px] text-[15px] rounded-2xl bg-chile-500 text-white font-bold flex items-center justify-center gap-2"><i data-lucide="phone" class="w-5 h-5"></i>Llamar<span class="sr-only"> a ' + esc(b.short_name) + '</span></a>' +
      '<a href="' + esc(mapsLink(b)) + '" target="_blank" rel="noopener" class="flex-1 min-h-[48px] text-[15px] rounded-2xl bg-white border border-maiz-200 text-carbon font-bold flex items-center justify-center gap-2"><i data-lucide="navigation" class="w-5 h-5"></i>Cómo llegar</a>';
    if (window.lucide) window.lucide.createIcons();
  }

  function mountShell(active) {
    var top = document.getElementById('alm-header');
    top.style.display = 'contents'; // sin caja propia, para que el encabezado quede fijo en toda la página
    top.innerHTML = header(active);
    document.getElementById('alm-footer').innerHTML = footer();
    var bar = document.createElement('div');
    bar.id = 'alm-mbar';
    bar.className = 'md:hidden fixed bottom-0 inset-x-0 z-40 px-3 pt-2 flex gap-2 bg-maiz/95 backdrop-blur border-t border-maiz-200';
    bar.style.paddingBottom = 'max(.5rem, env(safe-area-inset-bottom))';
    document.body.appendChild(bar);
    renderMobileBar();
    if (window.lucide) window.lucide.createIcons();
  }

  // Buffet: sábados y domingos en Las Américas
  function buffetNotice(now) {
    now = now || new Date();
    var d = now.getDay();
    var ame = state.branches.filter(function (b) { return b.features && b.features.buffet; })[0];
    if (!ame) return null;
    if (d === 6 || d === 0) return { title: '¡Hoy hay buffet en ' + ame.short_name + '!', text: 'Desayuno y comida mexicana, todo el día. ' + (ame.features.buffet_dias || '') };
    if (d === 5) return { title: 'Mañana empieza el buffet de fin de semana', text: ame.short_name + ' · ' + (ame.features.buffet_dias || 'Sábado y domingo') };
    return null;
  }

  return {
    state: state, load: load, setBranch: setBranch, priceOf: priceOf, isOpen: isOpen, hour12: hour12,
    waLink: waLink, mapsLink: mapsLink, wazeLink: wazeLink, branchToggle: branchToggle, mountShell: mountShell,
    dishPhoto: dishPhoto, catPhoto: catPhoto, catPos: catPos, photoUrl: photoUrl, loadCredits: loadCredits,
    buffetNotice: buffetNotice, esc: esc, money: money, DAYS: DAYS
  };
})();
