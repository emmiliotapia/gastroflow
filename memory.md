# Historial de Sesiones y Contexto (`memory.md`)

## Sesión Inicial - 2026-08-20
- **Visión General:** Definido el ecosistema Casino Intelligent Hub (ERP Modular White-Label).
- **Flujo de Datos QR:** Escaneo `?machine_id=X` canaliza hacia Cliente (AyB) o Staff (Tickets Sistemas).
- **Fase Actual:** Fase 1 - Cimientos y Base de Datos (Core Backend).
- **Modelos BD Implementados (SQLAlchemy 2.0):**
  - `Ingredient` (`ingredients`) con unidades de medida (`UnitOfMeasure`).
  - `Product` y `RecipeItem` (`products`, `recipe_items`) diferenciando `PREPARED` vs `DIRECT` y estación `KDSStation`.
  - `Machine` (`machines`) con número de serie, activo, zona y token de QR.
  - `User` y `Role` (`users`, `roles`) con RBAC en JSON y `hashed_pin` opcional para Poka-Yoke.

## Actualización de Arquitectura de IA (pgvector & MCP) - 2026-08-20
- **Capa RAG con `pgvector`:** PostgreSQL operará como BD híbrida (Relacional + Vectorial) para indexar tickets de soporte, manuales de slots y minutas de juntas.
- **Servidor MCP SmartOpsia Agent:** Definida la arquitectura del gateway MCP para interpretación en lenguaje natural, consultas NL-to-SQL con seguridad ACL y generación automática de reportes.
- **Roadmap Actualizado (`task.md`):** Incluida tarea para extensión `pgvector` en Fase 1 y Fase 5 dedicada para el Agente MCP SmartOpsia.

## Implementación de Inventario, Seguridad y Despliegue en VPS - 2026-08-20
- **Autenticación & RBAC:** Implementados JWT, hashing Bcrypt de contraseñas y NIP/PIN de Jefes de Sala (Poka-Yoke).
- **Catálogos y Fichas Técnicas:** CRUD de Insumos, Productos y cálculo de ganancias de Recetas.
- **Inventarios y POS:** Módulo de stock por bodegas, mermas valorizadas, porcionado y descuento atómico del POS.
- **Despliegue en VPS (SmartOps) Completado:**
  - PostgreSQL levantado en puerto host **`5434`** y FastAPI en puerto **`8001`**.
  - Seeder pobló roles, usuarios, 36 insumos y 8 recetas de AyB.

## Desarrollo del Frontend PWA (POS & KDS) - 2026-08-20
- **Infraestructura PWA:** Creados `manifest.json` y Service Worker `sw.js` para caché offline bajo estética premium Obsidian & Gold.
- **pos.html:** Interfaz del comandero con carrito, panel de rejilla táctil dinámica y lectura de parámetro de URL `?machine_id=...` para slots.
- **kds.html:** Pantalla táctil FIFO para cocina/barra con conexión persistente WebSocket y reconexión exponencial.
- **Servicio Estático Integrado:** Los archivos estáticos se montaron a través de FastAPI en la ruta `/frontend/` y ya se encuentran desplegados y probados en el puerto `8001` del VPS.

## Implementación de Máquinas, Tickets, Cortesías y PWA Staff - 2026-08-21
- **Modelo de Datos y Seguridad:** Añadida la columna `membership_tier` a `User`, e implementado el modelo `Ticket` para seguimiento de incidencias técnicas en sala.
- **Validación de Cortesías y PIN Poka-Yoke:**
  - El endpoint de creación de comandas (`/api/v1/orders/`) ahora comprueba automáticamente los niveles de membresía (`CLASSIC` < `GOLD` < `PLATINUM` < `VIP`) contra el `courtesy_tier_min` de cada producto.
  - Se añadió la capacidad de sobreescribir cobros de cortesías insuficientes suministrando un `supervisor_pin` en el payload de creación de comanda.
- **CRUD y Routers REST:** Creados los routers para Máquinas (`/api/v1/machines`) y Tickets (`/api/v1/tickets`), implementando el flujo de estados (`PENDIENTE` -> `EN_PROCESO` -> `HOLD` -> `FINALIZADO`) y cierre estricto mediante PIN.
- **PWA Staff y Control Técnico:** Diseñada la interfaz `staff.html` con estética premium Obsidian & Gold, incluyendo listado interactivo de tragamonedas con generación de etiquetas QR, gestor de tickets FIFO y teclado numérico virtual para validación de PIN de supervisores en el cierre.
- **Integraciones n8n:** Añadido despachador de webhooks asíncrono no bloqueante en `backend/utils/n8n.py`.

## Implementación de Portal de Caja y Cuentas Pendientes - 2026-08-21
- **Modelo de Cuentas y Cobros:** Añadida la enumeración `PaymentStatus` y los campos `payment_status` y `payment_method` a la cabecera del pedido `Order` para dar trazabilidad al cobro.
- **Automatización de Pago:** Las comandas creadas a $0.00 (100% cortesías por nivel o PIN) se registran automáticamente como `COMPLIMENTARY` con método de pago `COURTESY`. El resto inician en `PENDING` para su cobro definitivo en caja.
- **Router y API de Caja:** Creado `routers/cashier.py` para el listado FIFO de comandas pendientes de cobro y registro seguro de cobro (`CASH`/`CARD`/`COURTESY` con PIN de supervisor).
- **Portal de Caja / Barra:** Creado `frontend/cashier.html` con estética Obsidian & Gold para bartenders y cajeros de sala. Permite desglosar comandas activas por slot y realizar cobros parciales o cierres financieros de cuentas.

## Implementación de Menú Digital y PWA Cliente Anónimo - 2026-08-22
- **Portal de Clientes en Sala (`frontend/cliente.html`):** Desarrollado con estética Obsidian & Gold y usabilidad móvil táctil superior para jugadores en sala.
- **Acceso Cero Fricción:** Detección automática del identificador de máquina mediante parámetros de URL (`?machine_id=...`, `?slot=...`) sin requerir autenticación ni registro.
- **Sticky Cart Footer:** Barra inferior flotante fija verde esmeralda con contador de productos en tiempo real, total acumulado y botón "Enviar Pedido".
- **Garantía Transaccional y Sandboxing:** Las órdenes públicas se emiten con `current_user = None`, descuentan inventario de forma atómica en cocina o barra y emiten instantáneamente la comanda a KDS y al listado de cuentas abiertas de Caja.
- **Dock de Asistencia en Sala:** Botones discretos integrados para llamar mesero, solicitar recarga de saldo (Runners) y reportar fallas técnicas (Sistemas).
- **Enrutamiento Inteligente:** Mapeo automático de subdominios `menu.smartopsia.com` y `cliente.smartopsia.com` y rutas `/menu` y `/cliente`.

## Despliegue de Servidor Privado de Notificaciones Push (ntfy) - 2026-08-23
- **Contenedor Dedicado (`casino_ntfy`):** Integrada la imagen oficial `binwiederhier/ntfy` conectada a la red Docker `casino_net`.
- **Puerto y Mapeo Host:** Puerto host **`8080`** mapeado al puerto interno `80` del contenedor para balanceo por Nginx Proxy Manager.
- **Subdominio Configurado:** `https://ntfy.smartopsia.com` apuntando a `172.17.0.1:8080` (con WebSockets y SSL activados).
- **Persistencia y Control de Acceso:**
  - Archivo de configuración central: `docker/ntfy/server.yml`.
  - Base de datos SQLite persistente para mensajes y caché: `/var/cache/ntfy/cache.db`.
  - Base de datos de autenticación y tokens de seguridad: `/var/cache/ntfy/user.db`.
- **Topics Segregados Migrados al Servidor Privado:**
  - `https://ntfy.smartopsia.com/prestige-meseros` (Llamados de clientes y comida lista).
  - `https://ntfy.smartopsia.com/prestige-runners` (Solicitudes de recargas de créditos).
  - `https://ntfy.smartopsia.com/prestige-kds` (Nuevas comandas a cocina y barra).
  - `https://ntfy.smartopsia.com/prestige-sistemas` (Fallas técnicas en slots y tickets).
- **Scripts y n8n Actualizados:** `notify.sh`, `backend/utils/n8n.py` y `n8n_workflow_prestige.json` apuntan por defecto a `https://ntfy.smartopsia.com`.

## Cierre de Operación Restaurante & Suite de Pruebas E2E - 2026-08-23
- **Corte de Caja / Reporte Z (`GET /api/v1/cashier/corte-caja`):**
  - Módulo financiero para liquidar el turno con desglose segregado de ingresos (`CASH`, `CARD`, `COURTESY`).
  - Totalización de mermas y balance neto en caja (`Balance = Ventas - Mermas`).
  - Modal interactivo con opción de impresión en `frontend/cashier.html`.
- **Historial y Auditoría de Comandas (`GET /api/v1/cashier/history`):**
  - Permite auditar en tiempo real qué usuario emitió cada orden, en qué máquina/slot y el desglose de productos despachados con estado de pago.
- **Bitácora Gráfica de Mermas (`GET & POST /api/v1/inventory/waste`):**
  - Interfaz visual en `frontend/catalogo.html` para la bitácora de pérdidas valorizadas en Cocina/Barra, asegurando el descuento atómico de stock.
- **Suite de Pruebas Automatizadas End-to-End (`tests/test_restaurant_e2e.py`):**
  - Validación automatizada completa de Flujo 1 (Comanda QR -> KDS FIFO -> Cashier -> Pago Efectivo/Cortesía PIN -> Descuento atómico -> Arqueo Reporte Z).
  - Validación automatizada de Flujo 2 (Asistencia Runners `🟡 Pedir Saldo`, Meseros y Falla Técnica Sistemas hacia `ntfy`).
  - Validación de Flujo 3 (Merma valorizada y balance neto en corte de turno).
  - Validación de Flujo 4 (Idempotencia Anti-Double Tap, Cancelación con PIN y Reversa/Merma automática, Cierre Blindado con Arqueo de Efectivo).
  - Resultado: 100% de éxito en todas las pruebas.

## Seguros Operativos y Blindaje Transaccional - 2026-08-23
- **Idempotencia / Anti-Double Tap (`client_order_id`):**
  - Cada solicitud de comanda en `cliente.html`, `pos.html` y `cashier.html` envía un token único de cliente. Si la red o el usuario reintenta, el backend detecta el token existente y retorna la comanda ya procesada sin duplicar registros ni descontar stock múltiple.
- **Cancelaciones Auditadas con PIN (Poka-Yoke):**
  - Todo intento de cancelación exige obligatoriamente un `supervisor_pin` válido (`JEFE_DE_SALA` o `ADMIN`).
  - Si la comanda estaba en `PENDING` (no cocinada), se genera una reversa limpia al inventario.
  - Si la comanda estaba en `PREPARING`, `READY` o `DELIVERED`, se registra automáticamente una `WasteLog` (merma justificada) asociada al supervisor que autorizó.
- **Cierre Definitivo de Turno & Reporte Z Inmutable (`POST /api/v1/cashier/corte-caja/close`, modelo `ShiftClosing`):**
  - Genera un certificado inmutable (`CRTE-YYYYMMDD-XXXX`) registrando el arqueo físico declarado vs teórico calculado, diferencia monetaria (sobrante/faltante) y autorización mediante PIN.

## Integración y Validación de Notificaciones Push n8n & ntfy.sh - 2026-10-20
- **Verificación de Canales en Vivo:**
  - `prestige-meseros`: Llamados de meseros y órdenes listas (READY).
  - `prestige-runners`: Solicitudes de recarga de créditos en slots.
  - `prestige-kds`: Comandas hacia cocina y barra.
  - `prestige-sistemas`: Tickets de fallas técnicas en slots.
- **Enrutamiento Dual Blindado:** `backend/utils/n8n.py` despacha con `NOTIFY_VIA=n8n` asegurando compatibilidad nativa con los webhooks del flujo Prestige de n8n y fallback directo a `ntfy.smartopsia.com` / `ntfy.sh`.








## Rediseño de landing comercial y preparación de demo en vivo - 2026-12-22
- **Objetivo:** dejar la landing y los demos listos para juntas con dueños de restaurantes. Mensaje comercial: los módulos son una **guía**; GastroFlow se hace **100% a la medida y en tiempo récord**.
- **Landing nueva (`frontend/index.html`):** paleta crema + tinta + naranja (#f0641e), tipografía Bricolage Grotesque / Plus Jakarta Sans / JetBrains Mono. Secciones: hero con clip animado (pedido Mesa → Cocina → Mesero → Caja), vitrina de 7 módulos con mini clip animado por módulo (HTML/CSS/JS, no video), guion de demo en 4 pasos (`#demo`), beneficios, "A tu medida" (`#medida`), precios de referencia, FAQ, cotizador (misma lógica de precios que antes).
  - Los clips se pausan fuera de pantalla (IntersectionObserver) y respetan `prefers-reduced-motion`.
  - Los botones de demo abren cada módulo en **pestaña con nombre fijo** (`gf-cliente`, `gf-pos`, `gf-kds`, `gf-cashier`, …): un segundo clic reutiliza la pestaña.
  - Respaldo de la landing anterior: `frontend/index_old_20261222.html`. Copia de trabajo: `frontend/index_v2.html` (igual a index.html).
- **Barra de demo (`frontend/gf-demo.js`):** se carga al final de las 7 pantallas. Pastilla "Demo" abajo a la izquierda: saltar entre módulos, volver a la landing y "Reiniciar demo" (borra llaves `gastro_*` / `restaurant_*` de localStorage).
- **Flujo entre pantallas:** Menú QR guarda el pedido en `localStorage` (`gastro_pending_qr_orders`); el Comandero lo valida en "Validar QR" y lo manda a la API; la Cocina (KDS) consulta `/api/v1/kds/orders` cada 4 s. Por eso la demo debe hacerse con todas las pestañas **en el mismo navegador**.
- **Respaldo de los HTML originales:** `/root/backups_vault/gastroflow_frontend_20261222/`.
- **Commits:** `e9a41fc` (landing), `1de02b1` (arreglos de demos + barra).

## Avisos en vivo, reglas de negocio y pantallas conectadas - 2026-12-22 (tarde)
- **Avisos:** ntfy propio (`gastroflow_ntfy`, 64 MB, en `docker-compose.gastroflow.yml`, publicado por NPM como `ntfy.smartopsia.com`, proxy host 44). n8n (`/root/infra`) limitado a 512 MB con un solo flujo activo: `GastroFlow - Despachador de avisos (ntfy)` (webhook `gastroflow-avisos`). El flujo viejo de Prestige quedó desactivado. Prefijo `demo-`: los demos no suenan en canales `prestige-*`.
- **Flujo entre pantallas (reemplaza lo anterior):** el pedido del Menú QR viaja por ntfy (`demo-qr-pedidos`), así que ya funciona **de un celular a la tableta**, no solo en el mismo navegador. El Comandero lo valida y crea la comanda con `client_order_id=QR-<folio>` (si se toca dos veces no se duplica).
- **Reglas de negocio** en `backend/services/order_rules.py`: PIN de supervisor (JEFE_DE_SALA/ADMIN) para cortesías y cancelaciones ya en cocina; KDS solo avanza; día de negocio en hora de Tijuana; formas de pago CASH/CARD/COURTESY; folios por máximo; mesa en la comanda (`orders.table_label`, se crea sola al arrancar).
- **Pantallas:** tema único `frontend/gf-theme.js`; helpers `gfApi`, `gfNtfy`, `GastroNotify.pin/choose` en `notifications.js`. Caja reescrita sobre la API (cobro, cambio, cortesía con PIN, corte del día y cierre Z). Avisos con bitácora real de 12 h. Catálogo ajusta existencias con movimiento auditado (`/api/v1/inventory/adjust`).
- **Probado en producción:** QR → validar → cocina → entregado → cobro con tarjeta → corte ($45, comanda COM-00007). La de prueba COM-00006 se canceló.
- **Commits:** `5ad0612`, `9de099b`, `13fe958`, `9ce7023`, `2f08bf9`.

## Instancia A La Mexicana (2026-12-22)
- Contenedor `alamexicana_backend` (misma imagen y código, `mem_limit 256m`, `172.17.0.1:8004`), `.env.alamexicana` (fuera de git: BD `alamexicana_db`, `GF_BRAND=alamexicana`, `NTFY_TOPIC_PREFIX=alm-`).
- Un `git pull` actualiza las dos instancias; tras cambios de backend reiniciar `gastroflow_backend` **y** `alamexicana_backend`.
- Volver a dejar la demo limpia: `docker stop alamexicana_backend; docker exec -i gastroflow_db pg_restore -U gastroflow_admin -d alamexicana_db --clean --if-exists < /root/backups_vault/gastroflow_20261222_alm/alamexicana_db_limpia.dump; docker start alamexicana_backend` (ojo: `-i`, si no pg_restore lee vacío).
- Recargar la carta/precios: `docker exec -e GF_BRAND=alamexicana alamexicana_backend python -m backend.db.seed_alamexicana [--precios]`.
- NPM: proxy_host 71 / certificado 76 (`npm-76`) dados de alta por SQLite + `certbot` dentro de `smartops-npm` (no hay API documentada). Script: `/root/backups_vault/gastroflow_20261222_alm/npm_add.py`.
- PIN demo: 1234 gerente Anáhuac, 5678 gerente Las Américas, 2468 dueño. WhatsApp de la demo → 526863290382 (Emilio), nunca al restaurante.

- **Fotos (fase 8):** cada foto tiene versión grande y `-s` (miniatura). El mapa platillo/categoría → foto está en `site.js` (`DISH_PHOTOS`, `CAT_PHOTOS`); si se agrega una foto, registrar autor y licencia en `platillos/creditos.json`. Al cambiar `site.js`, subir `?v=` en las páginas que lo cargan (caché de Cloudflare).
- **Encabezado fijo:** `#alm-header` lleva `display: contents`; sin eso, `sticky` no funciona porque su contenedor mide lo mismo que el encabezado.
- **Fotos (fase 9):** las que usa el sitio están en `frontend/brands/alamexicana/platillos/` (Pixabay, más los chilaquiles de Flickr). `fotos/` es el juego anterior: ya no se usa y no se borra sin el sí de Emilio. El encuadre de las franjas se ajusta en `CAT_POS` (`site.js`). La llave de la API de Pixabay vive fuera del repo.
