# Registro de Errores y Soluciones (`errors.md`)

| ID Error | Fecha | Componente | Descripción del Problema | Solución Aplicada | Estado |
|---|---|---|---|---|---|
| - | - | - | Sin errores registrados en la fase inicial | - | Ok |
| E-2026-12-22-01 | 2026-12-22 | frontend/pos.html | El comandero no mostraba platillos ni íconos: al último `<script>` le faltaba `</script>`, el navegador no lo ejecutaba (sin error en consola). | Se agregó `</script>` antes de `</body>`. Verificar con conteo de `<script` vs `</script>`. | Resuelto |
| E-2026-12-22-02 | 2026-12-22 | frontend/*.html | `notifications.js` se pedía relativo (`/notifications.js`) y daba 404 en las rutas `/cliente`, `/pos`, etc.; `GastroNotify` quedaba indefinido (falla al enviar pedido QR). | Ruta absoluta `/frontend/notifications.js` en las 7 pantallas. | Resuelto |
| E-2026-12-22-03 | 2026-12-22 | BD ingredients | Márgenes negativos (-2,900%) en fichas técnicas: insumos de empaque con precio de caja como precio por pieza. | Pendiente de confirmar costos con Emilio antes de tocar la BD. | Abierto |
| E-2026-12-22-04 | 2026-12-22 | ntfy / n8n | `ntfy.smartopsia.com` responde 525 y bloquea CORS desde gastroflow; contenedor `smartops-n8n` detenido. Alertas y SSE del KDS sin servicio. | ntfy propio en el compose (64 MB) + proxy host 44 en NPM con SSE; n8n con límite de 512 MB y solo el flujo de GastroFlow. | Resuelto |
| E-2026-12-22-05 | 2026-12-22 | backend/routers/cashier.py | Cancelar en Caja tronaba con `NameError: timezone` (faltaba el import). | `from datetime import datetime, timezone`. | Resuelto |
| E-2026-12-22-06 | 2026-12-22 | backend inventario | `adjust_stock` hacía `commit` por insumo: si fallaba a la mitad, la comanda quedaba con inventario parcial. | `flush()` en el servicio y un solo `commit` en el router. | Resuelto |
| E-2026-12-22-07 | 2026-12-22 | backend comandas/caja | Se podía dar cortesía sin PIN, regresar una comanda entregada a pendiente y cobrar comandas canceladas. | `services/order_rules.py`: PIN de supervisor, transiciones solo hacia adelante, validaciones de cobro. | Resuelto |
| E-2026-12-22-08 | 2026-12-22 | frontend/pos.html | Validar QR usaba un ID de producto fijo y el pedido QR solo existía en el `localStorage` del celular (no llegaba a la tableta). | Pedido QR por ntfy (`demo-qr-pedidos`) con `product_id` real e idempotencia `QR-<folio>`. | Resuelto |
| E-2026-12-22-09 | 2026-12-22 | Cloudflare | Tras publicar, Caja se quedaba en "Cargando…": Cloudflare servía `notifications.js` viejo (sin `gfApi`) por 4 h. | Versión `?v=` en los scripts compartidos. | Resuelto |
| E-2026-12-22-10 | 2026-12-22 | n8n | `JavaScript heap out of memory` con heap de 256 MB. | Heap 320 MB, contenedor 512 MB, poda de ejecuciones a 72 h. | Resuelto |
