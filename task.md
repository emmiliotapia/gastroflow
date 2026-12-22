# Roadmap de Tareas - Casino ERP (`task.md`)

## Fase 1: Cimientos y Base de Datos (Core Backend)
- [x] Configurar estructura inicial del repositorio y archivos de control.
- [x] Diseñar el modelo de base de datos relacional (Ingredientes, Subrecetas, Productos AyB).
- [x] Diseñar el modelo de Máquinas, Usuarios, Roles y PINs.
- [x] Habilitar extensión `pgvector` en PostgreSQL (`CREATE EXTENSION IF NOT EXISTS vector;`) y script de arranque Docker.
- [x] Levantar configuración de Docker Compose aislado, `.env.example`, `deploy.sh` e infraestructura VPS.

## Fase 2: Módulos Core, Lógica de Negocio y Reglas
- [x] **Módulo de Autenticación y RBAC (ACLs):**
  - [x] Implementar autenticación JWT y hashing de contraseñas con Passlib/Bcrypt.
  - [x] Implementar middleware y dependencias de autorización de roles (`ADMIN`, `JEFE_DE_SALA`, `WAITER`, `SISTEMAS`, etc.).
  - [x] Implementar middleware de validación del NIP/PIN numérico (`hashed_pin`) para supervisores (Poka-Yoke).
- [x] **Módulo CRUD de Catálogos:**
  - [x] Endpoints FastAPI para gestión completa (Crear, Leer, Actualizar, Desactivar) de Ingredientes y Unidades de Medida.
  - [x] Endpoints FastAPI para gestión completa de Productos de AyB (Preparados vs Directos).
  - [x] Endpoints FastAPI para gestión de Recetas y vinculación de insumos.
  - [x] Endpoints FastAPI para gestión de Máquinas / Slots y generación de tokens de QR.
- [x] **Módulo de Lógica de Inventario y Operación:**
  - [x] Implementar modelos de datos y endpoints para gestión de stock por bodegas (`WAREHOUSE`, `KITCHEN`, `BAR`).
  - [x] Implementar módulo de porcionado y conversión de insumos macro a micro.
  - [x] Implementar módulo de registro y valorización monetaria de mermas y desperdicios.
  - [x] Implementar motor de descuento automático y atómico de inventario por comanda POS (Cocina vs Barra).
  - [x] Implementar servicio de alertas de stock mínimo con sugerencia de compras para n8n/notify.sh.
  - [x] Implementar modelos de datos y endpoints para configuración visual de botonera del POS (`POSCategory` / `POSButton`).
  - [x] Implementar modelos y endpoints para cobro/comanda de pedidos (`Order` / `OrderItem`), integrados de forma transaccional y atómica al descuento de inventario.
  - [x] Implementar endpoints KDS para listar comandas FIFO por estación y actualizar estados.
  - [x] Implementar gestor de WebSockets (`kds_manager`) para notificaciones en tiempo real a pantallas de Cocina y Barra.
  - [x] Implementar validación de niveles de clientes y sistema de cortesías con NIP.
  - [x] Crear endpoints de tickets de sistemas con los 4 estados (`PENDIENTE`, `EN_PROCESO`, `HOLD`, `FINALIZADO`).
  - [x] Crear endpoints de Caja y Control de Cuentas Pendientes (`cashier.py`).
  - [x] Crear endpoint de Corte de Caja / Reporte Z (`GET /api/v1/cashier/corte-caja`) con segregación de cobros, cortesías y deducción de mermas.
  - [x] Crear endpoint de Historial y Auditoría de Comandas (`GET /api/v1/cashier/history`).
  - [x] Crear endpoint de Bitácora de Mermas Valorizadas (`GET /api/v1/inventory/waste`).
  - [x] Implementar Mecanismo de Idempotencia / Anti-Double Tap (`client_order_id`) para blindar la emisión de comandas.
  - [x] Implementar Cancelaciones Auditadas con PIN de Supervisor (reversa limpia en `PENDING` y merma justificada automática en `PREPARING`/`READY`).
  - [x] Implementar Cierre Definitivo de Turno y Arqueo Inmutable (`POST /api/v1/cashier/corte-caja/close`, modelo `ShiftClosing`).
  - [x] Construir Suite de Pruebas Automatizadas End-to-End (`tests/test_restaurant_e2e.py`) con 100% de cobertura de flujos de comanda, KDS, asistencia, arqueo y seguros operativos.

## Fase 3: Automatizaciones y Sistema Nervioso (n8n & ntfy)

- [x] Configurar webhooks en FastAPI hacia n8n.
- [x] Integrar canales de `notify.sh` segregados (Meseros, Runners, Sistemas, Alertas).
- [x] Desplegar e integrar servidor privado autoalojado de **`ntfy`** (`binwiederhier/ntfy`) en Docker `casino_net` (Puerto host 8080).
- [x] Configurar subdominio `ntfy.smartopsia.com` y persistencia SQLite (`cache.db`, `user.db`).
- [x] Crear workflow modular de n8n para enrutamiento inteligente de eventos a topics de `ntfy`.
- [ ] Configurar cron job de escalamiento para minutas y tickets vencidos.


## Fase 4: Interfaces y PWAs (Capas Visibles)
- [x] Desarrollar PWA Cliente / Portal Público (`cliente.html`) con acceso cero fricción por QR (`?machine_id=...`), Sticky Cart Footer y Dock de Asistencia.
- [x] Desarrollar PWA Comandero Meseros (`pos.html`) con selector lateral de Venta vs Cortesía VIP y escáner de QR.
- [x] Desarrollar PWA KDS (`kds.html`) (Pantalla táctil de cocina/barra, conexión WebSocket con semáforo de tiempos y timbres sonoros).
- [x] Implementar infraestructura PWA (`manifest.json` y Service Worker `sw.js` para modo offline/standalone).
- [x] Desarrollar PWA Staff (`staff.html`) (Tickets de sistemas y autorización por PIN).
- [x] Desarrollar Portal de Caja / Barra (`cashier.html`) con módulo de Arqueo / Reporte Z e Historial de Auditoría.
- [x] Desarrollar Centro de Catálogo y Fichas Técnicas (`catalogo.html`) con Bitácora Gráfica de Mermas y Desperdicios.
- [x] Desarrollar Launchpad Central de Módulos (`index.html`).



## Fase 5: Inteligencia Artificial, RAG y Servidor MCP SmartOpsia
- [ ] Diseñar modelos ORM para almacenamiento de Embeddings Vectoriales (Manuales, Tickets, Minutas) usando `pgvector`.
- [ ] Crear pipeline de vectorización de documentos y motor de Búsqueda Híbrida (SQL + Coseno Vectorial).
- [ ] Construir Servidor MCP (Model Context Protocol) para SmartOpsia Agent.
- [ ] Implementar motor de consultas NL-to-SQL con validación estricta de ACLs/Roles por usuario.
- [ ] Desarrollar generador automatizado de reportes ejecutivos e insights en lenguaje natural.

## Fase 6: Demo comercial y presentación a clientes (2026-12-22)
- [x] Rediseñar landing `index.html` con clips animados por módulo y mensaje "a la medida en tiempo récord".
- [x] Demos en pestaña nueva con nombre fijo + guion de demo en 4 pasos.
- [x] Barra flotante de demo `gf-demo.js` en las 7 pantallas (navegar + reiniciar demo).
- [x] Arreglar Comandero (`pos.html`) que no cargaba (faltaba `</script>`).
- [x] Arreglar 404 de `notifications.js` en `/cliente`, `/pos`, `/kds`, etc.
- [x] Flujo completo probado en producción (2026-12-22): pedido QR por ntfy → validación en Comandero (sin duplicar) → KDS → entregado → cobro con tarjeta → corte del día. Falta ensayarlo en el navegador de la junta.
- [ ] Decidir datos del catálogo: hoy trae el menú/costos reales de Prestige (ej. "HAMBURGUESA PRESTIGE"). Opción: cargar un menú de ejemplo genérico para demos.
- [ ] Corregir costos de insumos capturados por caja en lugar de por pieza (márgenes de -2,900% en `catalogo`): SOUFLES 2 Oz ($932), TAPADERA 2 Oz ($950.20), PAPEL ENCERADO ($245), PAPAS GAJO ($911.87/GR).
- [x] Tema visual único `gf-theme.js` en las 7 pantallas; Avisos reescrita (bitácora en vivo, suscripción del celular), Staff con indicadores reales, Caja reescrita sobre la API.
- [x] WhatsApp del cotizador: `wa.me/526863290382`.
- [x] ntfy propio en el compose de GastroFlow (64 MB) + proxy host 44 en NPM; n8n limitado a 512 MB con un solo flujo (`GastroFlow - Despachador de avisos`).
- [x] Demos avisan solo a canales `demo-*` (`NTFY_TOPIC_PREFIX=demo-`); flujo viejo de Prestige en n8n desactivado.
- [x] Reglas de negocio revisadas: PIN de supervisor para cortesías/cancelaciones, KDS solo hacia adelante, corte en hora de Tijuana, inventario transaccional, folios sin choque, mesa en la comanda (`table_label`).
- [ ] Doble descuento de insumos en sub-recetas (cascada de inventario): pendiente de decidir.
- [ ] `tests/test_restaurant_e2e.py` falla junto con `test_integration.py` (BD en memoria compartida; ya fallaba antes). Solo pasa sola.

## Fase 7: Demo a la medida para A La Mexicana (2026-12-22)
Decisiones de Emilio: instancia aparte (`alamexicana.smartopsia.com`, su propia BD), sistema + página pública nueva, sucursales reales (Anáhuac y Las Américas), precios de referencia marcados.
- [x] A. Multi-sucursal en el backend: tabla `branches`, precio por sucursal (`product_branch_prices`), `branch_id` en comandas, cortes, inventario y mermas; encabezado `X-Branch` (vacío = sucursal principal, `ALL` = vista del dueño). La demo genérica queda con una sola sucursal "Matriz".
- [x] B. Marca por instancia (`GF_BRAND`): `/brand.js`, colores y nombre en las 7 pantallas, selector de sucursal.
- [x] C. Datos: carta real publicada en su sitio (153 platillos, 21 categorías, sin fotos de ellos), precios de referencia, insumos y recetas de ejemplo, personal genérico con PIN.
- [x] D. Página pública nueva: inicio, carta por sucursal, buffet/salón (reserva por WhatsApp a número de demo), sucursales. `noindex` y aviso "propuesta".
- [x] E. Infra: BD `alamexicana_db` en `gastroflow_db`, contenedor `alamexicana_backend` (256 MB), proxy en NPM, canales `alm-*`.
- [x] F. Prueba completa por sucursal y documentación.
- Nota: el sitio actual (hecho por un tercero) está preparado para un sistema "RestaIQ" que no existe aún; datos en `/data/sitio.json` y `/data/menu-<suc>.json`.
- Resultado: https://alamexicana.smartopsia.com (inicio, /carta, /eventos, /sucursales, /sistema). Prueba en producción: folios AME-/ANA-, precio por sucursal, cocina separada, cobros, agotado solo en una sucursal (409), corte por sucursal (CRTE-AME-/CRTE-ANA-) y rechazado en "Todas". BD regresada a limpia después.
- Respaldo previo: `/root/backups_vault/gastroflow_20261222_alm/` (BD genérica, BD A La Mexicana limpia, base de NPM).

## Fase 8: Fotos y versión celular de A La Mexicana (2026-12-22)
- [x] 22 fotos ilustrativas de licencia libre (`frontend/brands/alamexicana/fotos/`), con créditos en el pie de página.
- [x] Versión celular: encabezados compactos, favoritos deslizables, categoría activa a la vista y una sola barra abajo (llamar o pedido).
- [x] Encabezado fijo en todas las páginas y "1 platillo" en singular.
- Resultado: publicado (commit `784b034`) y probado en línea en 375 px y 1366 px: sin desbordes ni fotos rotas.

## Fase 9: Fotos de mejor calidad (2026-12-22)
- [x] 21 fotos nuevas de Pixabay con luz y color parejos; se conserva la de chilaquiles.
- [x] Solo llevan foto los platillos que corresponden; birria de res, sopes, mole con pollo y tampiqueña quedan sin foto.
- [ ] Pedir al restaurante fotos reales, empezando por la birria.
