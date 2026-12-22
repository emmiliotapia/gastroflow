"""
Servicio de avisos push: n8n (despachador) + ntfy privado (`n8n.py`)
======================================================================================
Este módulo maneja el envío asíncrono y no bloqueante de alertas hacia
los canales segregados de operación:
- meseros: Llamados de clientes desde máquinas y avisos de órdenes listas en cocina/barra.
- runners: Solicitudes de recargas de créditos en slots y cobros.
- kds: Nuevas comandas y pedidos enviados a cocina y barra.
- sistemas: Reportes de fallas técnicas en slots y tickets de mantenimiento.
- alertas: Notificaciones de stock mínimo e inventarios críticos.
"""

import json
import logging
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Optional

logger = logging.getLogger("n8n_integration")

# Pool de hilos para no bloquear el bucle de eventos de FastAPI
executor = ThreadPoolExecutor(max_workers=5)

# Despachador n8n: un solo webhook recibe el aviso ya armado y lo publica en ntfy.
# Workflow "GastroFlow - Despachador de avisos (ntfy)" (n8n_workflow_gastroflow.json).
N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "https://n8n.smartopsia.com/webhook/gastroflow-avisos").strip()

# Servidor ntfy privado. Los topics llevan prefijo para separar demo de producción:
#   demo-   -> gastroflow.smartopsia.com (demos comerciales). Default.
#   <cliente>- -> instalación real de un cliente.
NTFY_SERVER = os.getenv("NTFY_SERVER", "https://ntfy.smartopsia.com").rstrip("/")
NTFY_TOPIC_PREFIX = os.getenv("NTFY_TOPIC_PREFIX", "demo-")
# Token opcional (tk_...) si el servidor ntfy requiere autenticación para publicar
NTFY_TOKEN = os.getenv("NTFY_TOKEN", "").strip()
# URL pública de la app para los botones/clicks de las notificaciones
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "https://gastroflow.smartopsia.com").rstrip("/")

# Cloudflare bloquea el UA por defecto 'Python-urllib' (error 1010) -> UA propio
USER_AGENT = "GastroFlow/1.0 (+https://gastroflow.smartopsia.com)"

STATION_TOPICS = {"KITCHEN": "cocina", "BAR": "barra", "SNACK_BAR": "snack"}
STATION_LABELS = {"KITCHEN": "Cocina", "BAR": "Barra", "SNACK_BAR": "Snack"}

# Ruta de entrega de avisos:
#   n8n  -> webhook al despachador n8n; si n8n no responde, push directo a ntfy (respaldo). Default.
#   ntfy -> solo push directo al servidor ntfy.
NOTIFY_VIA = os.getenv("NOTIFY_VIA", "n8n").strip().lower()


def _post_json(url: str, body: dict, timeout: int, auth: bool = False) -> int:
    headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT}
    if auth and NTFY_TOKEN:
        headers["Authorization"] = f"Bearer {NTFY_TOKEN}"
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.getcode()


def _execute_notify_script(
    channel: str,
    title: str,
    message: str,
    payload: dict,
    priority: str = "5",
    tags: str = "rotating_light,bell",
    click_url: Optional[str] = None,
    actions: Optional[list] = None
):
    """
    Publica un aviso en el topic {NTFY_TOPIC_PREFIX}{channel}.
    1. Vía n8n (NOTIFY_VIA=n8n): el webhook recibe el mensaje ntfy completo y lo reenvía.
    2. Respaldo: si n8n falla o NOTIFY_VIA=ntfy, push directo al servidor ntfy.
    Nunca se publica en los dos caminos a la vez (evita avisos duplicados).
    """
    ntfy_msg = {
        "topic": f"{NTFY_TOPIC_PREFIX}{channel}",
        "title": title,
        "message": message,
        "priority": int(priority) if str(priority).isdigit() else 5,
        "tags": [t.strip() for t in tags.split(",") if t.strip()],
    }
    if click_url:
        ntfy_msg["click"] = click_url
    if actions:
        ntfy_msg["actions"] = actions

    if NOTIFY_VIA == "n8n" and N8N_WEBHOOK_URL:
        try:
            body = {
                "channel": channel,
                "timestamp": datetime.now().isoformat(),
                "ntfy": ntfy_msg,
                "data": payload,
            }
            status = _post_json(N8N_WEBHOOK_URL, body, timeout=4)
            if 200 <= status < 300:
                logger.info(f"[NOTIFY:n8n] '{ntfy_msg['topic']}' entregado a n8n ({status}).")
                return
            logger.warning(f"[NOTIFY:n8n] n8n respondió {status}; se usa ntfy directo.")
        except Exception as e:
            logger.warning(f"[NOTIFY:n8n] n8n no disponible ({e}); se usa ntfy directo.")

    try:
        status = _post_json(NTFY_SERVER, ntfy_msg, timeout=3, auth=True)
        logger.info(f"[NOTIFY:ntfy] Push a '{ntfy_msg['topic']}' ({status}).")
    except Exception as e:
        logger.warning(f"[NOTIFY:ntfy] No se pudo publicar '{ntfy_msg['topic']}' en {NTFY_SERVER}: {e}")


def _items_summary(items: list) -> str:
    """Texto compacto '2x Hamburguesa, 1x Refresco' para el cuerpo del push."""
    return ", ".join(
        f"{int(float(it.get('quantity', 1)))}x {it.get('product_name', 'Artículo')}" for it in items
    ) or "Sin artículos"


def _items_by_station(order_data: dict) -> dict:
    """Agrupa los artículos de la orden por estación KDS (KITCHEN, BAR, SNACK_BAR)."""
    groups: dict = {}
    for it in order_data.get("items", []):
        groups.setdefault(it.get("destination_kds") or "KITCHEN", []).append(it)
    return groups


def _order_location(order_data: dict) -> str:
    code = order_data.get("machine_code") or "000"
    if code == "000":
        return "Sala / Barra"
    return code if code.upper().startswith(("MESA", "BARRA", "TERRAZA")) else f"Máq. {code}"


def trigger_order_webhook(order_data: dict):
    """
    NUEVA COMANDA:
    - Un push por estación ({prefix}kds-cocina / kds-barra / kds-snack) solo con sus artículos.
    - Un push resumen al topic {prefix}comandas (supervisión / jefe de sala).
    """
    order_num = order_data.get("order_number", "COM-XXXX")
    where = _order_location(order_data)
    waiter = order_data.get("created_by_name") or "Staff"
    notes = order_data.get("notes")
    kds_url = f"{PUBLIC_BASE_URL}/kds"

    for station, items in _items_by_station(order_data).items():
        label = STATION_LABELS.get(station, station)
        msg = f"{_items_summary(items)}\n{where} · Mesero: {waiter}"
        if notes:
            msg += f"\nNota: {notes}"
        executor.submit(
            _execute_notify_script,
            f"kds-{STATION_TOPICS.get(station, station.lower())}",
            f"🔥 Nueva comanda {label} #{order_num}",
            msg,
            order_data,
            "5",
            "rotating_light,fire,cooking",
            kds_url,
            [{"action": "view", "label": "Abrir KDS", "url": kds_url}]
        )

    # Canal maestro de KDS ({prefix}kds): lo escucha la pantalla de cocina por SSE
    all_summary = _items_summary(order_data.get("items", []))
    executor.submit(
        _execute_notify_script,
        "kds",
        f"🔥 Nueva comanda #{order_num}",
        f"{all_summary}\n{where} · Mesero: {waiter}",
        order_data,
        "5",
        "rotating_light,fire,cooking",
        kds_url,
        [{"action": "view", "label": "Abrir KDS", "url": kds_url}]
    )

    try:
        total = float(order_data.get("total_amount", 0))
    except (ValueError, TypeError):
        total = 0.0
    executor.submit(
        _execute_notify_script,
        "comandas",
        f"📝 Comanda registrada #{order_num}",
        f"{_items_summary(order_data.get('items', []))}\n{where} · {waiter} · Total ${total:.2f}",
        order_data,
        "3",
        "memo,fork_and_knife",
        f"{PUBLIC_BASE_URL}/pos",
    )


def trigger_order_status_notification(order_data: dict, status: str):
    """
    Cambios de estado de la orden:
    - PREPARING  -> {prefix}comandas (prioridad 3): cocina/barra tomó la comanda.
    - DELIVERED  -> {prefix}comandas (prioridad 2): orden finalizada / entregada.
    - CANCELLED  -> {prefix}kds-<estación> + {prefix}meseros (prioridad 4).
    (READY se maneja en trigger_order_ready_notification.)
    """
    order_num = order_data.get("order_number", "COM-XXXX")
    where = _order_location(order_data)
    summary = _items_summary(order_data.get("items", []))

    if status == "PREPARING":
        executor.submit(_execute_notify_script, "comandas", f"👨‍🍳 En preparación #{order_num}",
                        f"{summary}\n{where}", order_data, "3", "cook,hourglass_flowing_sand", f"{PUBLIC_BASE_URL}/kds")
    elif status == "DELIVERED":
        executor.submit(_execute_notify_script, "comandas", f"✅ Orden finalizada #{order_num}",
                        f"Entregada en {where}\n{summary}", order_data, "2", "white_check_mark", f"{PUBLIC_BASE_URL}/pos")
    elif status == "CANCELLED":
        reason = order_data.get("cancellation_reason") or "Sin motivo"
        msg = f"{summary}\n{where} · Motivo: {reason}"
        for station in _items_by_station(order_data):
            executor.submit(_execute_notify_script, f"kds-{STATION_TOPICS.get(station, station.lower())}",
                            f"❌ Comanda cancelada #{order_num}", msg, order_data, "4", "x,warning", f"{PUBLIC_BASE_URL}/kds")
        executor.submit(_execute_notify_script, "meseros", f"❌ Comanda cancelada #{order_num}",
                        msg, order_data, "4", "x,warning", f"{PUBLIC_BASE_URL}/pos")


def trigger_order_ready_notification(order_data: dict):
    """
    Notifica a meseros y runners que una orden ha sido marcada como READY con alarma sonora y vibración.
    """
    order_num = order_data.get("order_number", "COM-XXXX")
    where = _order_location(order_data)
    
    items_summary = ", ".join([f"{it.get('quantity', 1)}x {it.get('product_name', 'Item')}" for it in order_data.get('items', [])]) or "Platillos listos"

    title = f"🚨 ¡ORDEN LISTA PARA ENTREGA! #{order_num}"
    msg = f"Comanda #{order_num} lista para llevar a {where}.\nDetalle: {items_summary}"
    
    actions = [{"action": "view", "label": "Ver en POS", "url": f"{PUBLIC_BASE_URL}/pos"}]
    executor.submit(_execute_notify_script, "meseros", title, msg, order_data, "5", "rotating_light,bell,plate,runner", f"{PUBLIC_BASE_URL}/pos", actions)
    executor.submit(_execute_notify_script, "runners", title, msg, order_data, "5", "rotating_light,runner,bell", f"{PUBLIC_BASE_URL}/pos", actions)


def trigger_waiter_call_alert(machine_id: str, notes: Optional[str] = None, user_name: Optional[str] = None):
    """
    Dispara alerta urgente (Sonido + Vibración Máxima) cuando el cliente llama a mesero.
    """
    title = f"🛎️🚨 CLIENTE LLAMA A MESERO: MÁQUINA {machine_id}"
    msg = f"El cliente en la Máquina {machine_id} solicita atención urgente de mesero en sala."
    if notes:
        msg += f" (Nota: {notes})"

    payload = {
        "event": "waiter_call",
        "machine_id": machine_id,
        "notes": notes,
        "requested_by": user_name or "Cliente QR"
    }
    actions = [{"action": "view", "label": "Atender en POS", "url": f"{PUBLIC_BASE_URL}/pos"}]
    executor.submit(
        _execute_notify_script,
        "meseros",
        title,
        msg,
        payload,
        "5",
        "rotating_light,bell,raising_hand,loudspeaker",
        f"{PUBLIC_BASE_URL}/pos",
        actions
    )


def trigger_runner_recharge_alert(machine_id: str, amount: Optional[str] = None, notes: Optional[str] = None, user_name: Optional[str] = None):
    """
    Dispara alerta urgente hacia Runners para recarga de créditos.
    """
    title = f"⚡💰 SOLICITUD DE RECARGA: MÁQUINA {machine_id}"
    msg = f"Cliente en Máquina {machine_id} solicita recarga de saldo."
    if amount:
        msg += f" Monto sugerido: ${amount}"
    if notes:
        msg += f" ({notes})"

    payload = {
        "event": "recharge_request",
        "machine_id": machine_id,
        "amount": amount,
        "notes": notes,
        "requested_by": user_name or "Cliente QR"
    }
    actions = [{"action": "view", "label": "Atender Recarga", "url": f"{PUBLIC_BASE_URL}/pos"}]
    executor.submit(
        _execute_notify_script,
        "runners",
        title,
        msg,
        payload,
        "5",
        "rotating_light,moneybag,zap,runner",
        f"{PUBLIC_BASE_URL}/pos",
        actions
    )


def trigger_system_failure_alert(machine_id: str, description: str, user_name: Optional[str] = None, ticket_folio: Optional[str] = None):
    """
    Dispara alerta crítica hacia Sistemas y Mantenimiento.
    """
    title = f"🚨🔴 FALLA TÉCNICA EN SLOT: MÁQUINA {machine_id}"
    msg = f"Reporte de falla ({ticket_folio or 'TKT-NUEVO'}): {description}"

    payload = {
        "event": "technical_failure",
        "machine_id": machine_id,
        "ticket_folio": ticket_folio,
        "description": description,
        "reported_by": user_name or "Cliente QR"
    }
    actions = [{"action": "view", "label": "Ver en Staff", "url": f"{PUBLIC_BASE_URL}/staff"}]
    executor.submit(
        _execute_notify_script,
        "sistemas",
        title,
        msg,
        payload,
        "5",
        "rotating_light,warning,tools,red_circle",
        f"{PUBLIC_BASE_URL}/staff",
        actions
    )


def trigger_ticket_webhook(ticket_data: dict):
    """Dispara el webhook general de tickets con prioridad alta."""
    actions = [{"action": "view", "label": "Ver Ticket", "url": f"{PUBLIC_BASE_URL}/staff"}]
    executor.submit(
        _execute_notify_script,
        "sistemas",
        f"🚨 Ticket {ticket_data.get('folio', 'TKT')}",
        ticket_data.get("description", "Actualización de ticket"),
        ticket_data,
        "5",
        "rotating_light,tools,clipboard",
        f"{PUBLIC_BASE_URL}/staff",
        actions
    )


def trigger_stock_webhook(alert_data: dict):
    """Dispara el webhook de alertas de inventario crítico."""
    executor.submit(
        _execute_notify_script,
        "alertas",
        "⚠️ ALERTA DE STOCK CRÍTICO",
        f"Insumo {alert_data.get('name', 'N/A')} bajo de stock de seguridad.",
        alert_data,
        "4",
        "package,warning,chart_with_downwards_trend",
        f"{PUBLIC_BASE_URL}/catalogo"
    )


def trigger_runner_alert_webhook(machine_id: str, action: str):
    """Compatibilidad con flujos de servicio rápido."""
    if action == "mesero":
        trigger_waiter_call_alert(machine_id=machine_id)
    elif action == "recarga":
        trigger_runner_recharge_alert(machine_id=machine_id)
    elif action == "falla":
        trigger_system_failure_alert(machine_id=machine_id, description="Falla reportada desde terminal")
    else:
        executor.submit(
            _execute_notify_script,
            "runners",
            f"⚡ Alerta de Servicio: {action.upper()}",
            f"Acción solicitada '{action}' en máquina {machine_id}",
            {"machine_id": machine_id, "action": action},
            "5",
            "rotating_light,bell"
        )

