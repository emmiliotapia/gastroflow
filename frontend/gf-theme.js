/*
 * GastroFlow · Tema visual común de las 7 pantallas (mismo look que la landing).
 * Se carga justo después de https://cdn.tailwindcss.com.
 *   - Paleta: papel crema, tinta cálida, naranja GastroFlow, verde hierba.
 *   - "slate" se reemplaza por neutros cálidos: todas las pantallas cambian sin tocar sus clases.
 *   - Tipografía: Bricolage Grotesque (títulos, clase font-outfit/font-display),
 *     Plus Jakarta Sans (texto), JetBrains Mono (cifras).
 *   - Reglas táctiles: foco visible con teclado, botones cómodos, sin resaltado azul al tocar.
 */
(function () {
  // Configuración de avisos en vivo. prefix 'demo-' = canales de demostración (no suenan en clientes reales).
  window.GF_CONFIG = window.GF_CONFIG || { ntfy: 'https://ntfy.smartopsia.com', prefix: 'demo-' };

  var warm = {
    50: '#f8f3ec', 100: '#f1eae0', 200: '#e6dccf', 300: '#d3c6b6', 400: '#a89a8a',
    500: '#7d7064', 600: '#5f544a', 700: '#463b31', 800: '#2f2720', 900: '#17130f', 950: '#0d0b09'
  };

  window.tailwind = window.tailwind || {};
  window.tailwind.config = {
    theme: {
      extend: {
        colors: {
          slate: warm,
          gray: warm,
          ink: { DEFAULT: '#17130f', 800: '#231d17', 700: '#2f2720', 600: '#463b31' },
          paper: '#fbf7f1',
          brand: {
            50: '#fff4ec', 100: '#ffe6d4', 200: '#ffc9a3', 300: '#ffab78', 400: '#ff8a4c',
            500: '#f0641e', 600: '#d4520f', 700: '#a83f0b', 800: '#7f300a', 900: '#5c2408'
          },
          accent: { 50: '#eaf6ef', 100: '#cfeadb', 500: '#1f8a5b', 600: '#17734b', 700: '#115a3a' },
          herb: { 50: '#eaf6ef', 500: '#1f8a5b', 600: '#17734b' }
        },
        fontFamily: {
          sans: ['Plus Jakarta Sans', 'system-ui', 'sans-serif'],
          display: ['Bricolage Grotesque', 'Plus Jakarta Sans', 'sans-serif'],
          outfit: ['Bricolage Grotesque', 'Plus Jakarta Sans', 'sans-serif'],
          mono: ['JetBrains Mono', 'ui-monospace', 'monospace']
        },
        boxShadow: {
          card: '0 1px 2px rgba(23,19,15,.04), 0 6px 20px -8px rgba(23,19,15,.10)',
          float: '0 16px 32px -14px rgba(240,100,30,.55)',
          urgent: '0 0 0 2px rgba(217,68,43,.35), 0 12px 28px -12px rgba(217,68,43,.55)'
        },
        borderRadius: { '4xl': '2rem' }
      }
    }
  };

  // Tipografía de títulos (las pantallas ya cargan Plus Jakarta Sans y JetBrains Mono)
  var font = document.createElement('link');
  font.rel = 'stylesheet';
  font.href = 'https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,600;12..96,700;12..96,800&display=swap';
  document.head.appendChild(font);

  var css = document.createElement('style');
  css.id = 'gf-theme-base';
  css.textContent = [
    'body{background-color:#fbf7f1 !important;color:#17130f !important;font-family:"Plus Jakarta Sans",system-ui,sans-serif !important;-webkit-font-smoothing:antialiased;}',
    '.font-outfit,.font-display{letter-spacing:-0.02em;}',
    '.font-mono{font-variant-numeric:tabular-nums;}',
    '::selection{background:#f0641e;color:#fff;}',
    '*{-webkit-tap-highlight-color:transparent;}',
    'button,a,[role="button"],select,input,textarea{transition-property:color,background-color,border-color,box-shadow,transform,opacity;transition-duration:.15s;}',
    'button:focus-visible,a:focus-visible,[role="button"]:focus-visible,select:focus-visible,input:focus-visible,textarea:focus-visible{outline:2px solid #f0641e;outline-offset:2px;}',
    'button:disabled{cursor:not-allowed;opacity:.55;}',
    '::-webkit-scrollbar{width:8px;height:8px;}::-webkit-scrollbar-track{background:transparent;}',
    '::-webkit-scrollbar-thumb{background:#d3c6b6;border-radius:8px;}::-webkit-scrollbar-thumb:hover{background:#a89a8a;}',
    '@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms !important;animation-iteration-count:1 !important;transition-duration:.01ms !important;}}'
  ].join('\n');
  document.head.appendChild(css);
})();
