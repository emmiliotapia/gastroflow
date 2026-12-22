"""
Reglas de negocio compartidas de comandas (`order_rules.py`)
===========================================================
Un solo lugar para lo que Comandero, Menú QR, Cocina (KDS) y Caja deben hacer igual:
- Quién puede autorizar una cortesía o una cancelación (PIN de supervisor).
- Qué cambios de estado son válidos en cocina.
- Folio consecutivo de comanda sin choques.
- "Hoy" en la zona horaria del negocio (no en UTC del servidor).
- Métodos de pago homologados (CASH / CARD / COURTESY).
"""

import os
import re
from datetime import datetime, time, timedelta
from typing import Optional, Tuple
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.core.security import verify_pin
from backend.models.enums import OrderStatus, UserRole
from backend.models.order import Order
from backend.models.user import User

BUSINESS_TZ = ZoneInfo(os.getenv("BUSINESS_TZ", "America/Tijuana"))

SUPERVISOR_ROLES = (UserRole.JEFE_DE_SALA, UserRole.ADMIN)

# Flujo de cocina: solo hacia adelante. CANCELLED solo por los endpoints de cancelación
# (exigen PIN y registran merma o reversa de inventario).
ALLOWED_TRANSITIONS = {
    OrderStatus.PENDING: {OrderStatus.PREPARING, OrderStatus.READY, OrderStatus.DELIVERED},
    OrderStatus.PREPARING: {OrderStatus.READY, OrderStatus.DELIVERED},
    OrderStatus.READY: {OrderStatus.DELIVERED, OrderStatus.PREPARING},  # regresar a fuego si faltó algo
    OrderStatus.DELIVERED: set(),
    OrderStatus.CANCELLED: set(),
}

PAYMENT_ALIASES = {
    "CASH": "CASH", "EFECTIVO": "CASH",
    "CARD": "CARD", "TARJETA": "CARD", "DEBITO": "CARD", "CREDITO": "CARD",
    "COURTESY": "COURTESY", "CORTESIA": "COURTESY", "CORTESÍA": "COURTESY",
}


def find_supervisor(db: Session, pin: Optional[str]) -> Optional[User]:
    """Regresa el Jefe de Sala / Admin activo dueño del PIN, o None."""
    if not pin:
        return None
    pin = str(pin).strip()
    users = db.execute(
        select(User).options(joinedload(User.role)).where(User.is_active == True)  # noqa: E712
    ).unique().scalars().all()
    for u in users:
        if u.role and u.role.name in SUPERVISOR_ROLES and u.hashed_pin and verify_pin(pin, u.hashed_pin):
            return u
    return None


def require_supervisor(db: Session, pin: Optional[str], action: str) -> User:
    if not pin:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Se requiere el PIN de supervisor para {action}.")
    sup = find_supervisor(db, pin)
    if not sup:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"El PIN de supervisor no es válido para {action}.")
    return sup


def is_supervisor_user(user: Optional[User]) -> bool:
    return bool(user and user.role and user.role.name in SUPERVISOR_ROLES)


def authorize_courtesy(db: Session, pin: Optional[str], current_user: Optional[User]) -> User:
    """
    Una cortesía ($0) solo procede si la autoriza un supervisor:
    sesión de Jefe de Sala/Admin o PIN válido. Nunca por una bandera enviada desde el navegador.
    """
    if is_supervisor_user(current_user):
        return current_user
    return require_supervisor(db, pin, "autorizar la cortesía")


def check_transition(current: OrderStatus, new: OrderStatus) -> None:
    if new == current:
        return
    if new == OrderStatus.CANCELLED:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Para cancelar use la opción Cancelar (pide PIN de supervisor).")
    if new not in ALLOWED_TRANSITIONS.get(current, set()):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"La comanda está {current.value} y no puede pasar a {new.value}.")


def next_folio(db: Session, prefix: str = "COM") -> str:
    """
    Siguiente folio tomando el mayor número existente (no el conteo, que choca tras borrados).
    La numeración es única para todo el restaurante; el prefijo dice la sucursal (ANA-00012, AME-00013).
    """
    nums = db.execute(select(Order.order_number)).scalars().all()
    top = 0
    for n in nums:
        m = re.search(r"(\d+)$", n or "")
        if m:
            top = max(top, int(m.group(1)))
    return f"{(prefix or 'COM').upper()}-{top + 1:05d}"


def normalize_payment(method: Optional[str], default: str = "CASH") -> str:
    m = (method or default).strip().upper()
    if m not in PAYMENT_ALIASES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Método de pago no válido. Use efectivo, tarjeta o cortesía.")
    return PAYMENT_ALIASES[m]


def business_day_range(day: Optional[str] = None) -> Tuple[datetime, datetime, str]:
    """Inicio y fin (con zona horaria) del día de negocio; day = 'AAAA-MM-DD' o None para hoy."""
    today = datetime.now(BUSINESS_TZ).date()
    if day:
        try:
            today = datetime.strptime(day, "%Y-%m-%d").date()
        except ValueError:
            pass
    start = datetime.combine(today, time.min, tzinfo=BUSINESS_TZ)
    return start, start + timedelta(days=1), today.isoformat()


GENERIC_LOCATIONS = {"", "000", "SALA", "BARRA"}


def resolve_table_label(payload_table: Optional[str], machine_code: Optional[str], has_machine: bool) -> Optional[str]:
    """Mesa a guardar: la enviada, o el código libre que no correspondió a ninguna máquina (ej. 'MESA 04')."""
    label = (payload_table or "").strip()
    if not label and not has_machine:
        label = (machine_code or "").strip()
    label = label.upper()[:40]
    return None if label in GENERIC_LOCATIONS else label


def location_code(order) -> str:
    """Código visible de ubicación: máquina > mesa > 000 (sala/barra)."""
    if getattr(order, "machine", None):
        return order.machine.asset_code
    return getattr(order, "table_label", None) or "000"
