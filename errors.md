# Registro de Errores y Soluciones (`errors.md`)

| ID Error | Fecha | Componente | Descripción del Problema | Solución Aplicada | Estado |
|---|---|---|---|---|---|
| - | - | - | Sin errores registrados en la fase inicial | - | Ok |
| E-2026-12-22-01 | 2026-12-22 | frontend/pos.html | El comandero no mostraba platillos ni íconos: al último `<script>` le faltaba `</script>`, el navegador no lo ejecutaba (sin error en consola). | Se agregó `</script>` antes de `</body>`. Verificar con conteo de `<script` vs `</script>`. | Resuelto |
| E-2026-12-22-02 | 2026-12-22 | frontend/*.html | `notifications.js` se pedía relativo (`/notifications.js`) y daba 404 en las rutas `/cliente`, `/pos`, etc.; `GastroNotify` quedaba indefinido (falla al enviar pedido QR). | Ruta absoluta `/frontend/notifications.js` en las 7 pantallas. | Resuelto |
| E-2026-12-22-03 | 2026-12-22 | BD ingredients | Márgenes negativos (-2,900%) en fichas técnicas: insumos de empaque con precio de caja como precio por pieza. | Pendiente de confirmar costos con Emilio antes de tocar la BD. | Abierto |
| E-2026-12-22-04 | 2026-12-22 | ntfy / n8n | `ntfy.smartopsia.com` responde 525 y bloquea CORS desde gastroflow; contenedor `smartops-n8n` detenido. Alertas y SSE del KDS sin servicio. | Pendiente: levantar servicios. | Abierto |
