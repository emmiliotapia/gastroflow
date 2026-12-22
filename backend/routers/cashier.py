"""
Router REST para el Portal de Caja y POS Central (`/api/v1/cashier`)
===================================================================
Este router expone los endpoints para:
- Crear órdenes y comandas directamente desde la caja/barra.
- Listar y gestionar cuentas abiertas en orden FIFO (`PENDING` y `COMPLIMENTARY`).
- Cobro y liquidación financiera con soporte de cortesías VIP y validación PIN de supervisor.
- Gestión y trazabilidad de inventario de Barra (`StockLocation.BAR`).
"""

import uuid
from decimal import Decimal
from typing import Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from backend.core.deps import get_db, get_optional_current_user
from backend.models.enums import PaymentStatus, OrderStatus, StockLocation, KDSStation
from backend.models.machine import Machine
from backend.models.order import Order, OrderItem
from backend.models.product import Product
from backend.models.user import User
from backend.schemas.order import OrderRead, OrderPay, OrderCreate, OrderItemRead
from backend.services.inventory_service import InventoryService
from backend.services.order_rules import authorize_courtesy, business_day_range, location_code, next_folio, normalize_payment, require_supervisor, resolve_table_label
from backend.websockets.kds_manager import kds_manager
from backend.services.branches import bind_to_order, apply_branch_to_dto, read_branch_id, scope, unit_price_or_409, write_branch
from backend.utils.n8n import trigger_order_webhook

router = APIRouter(prefix="/api/v1/cashier", tags=["Portal de Caja y Control de Cobros"])


def _build_cashier_order_dto(order: Order) -> OrderRead:
    """Helper para estructurar la comanda con datos de máquina y colaborador."""
    dto = OrderRead.model_validate(order)
    dto.machine_code = location_code(order)
    dto.created_by_name = order.created_by.full_name if order.created_by else "Cajero / Barra"
    apply_branch_to_dto(dto, order)
    
    dto.items = []
    for item in order.items:
        it_dto = OrderItemRead.model_validate(item)
        if item.product:
            it_dto.product_name = item.product.name
            it_dto.destination_kds = item.product.destination_kds
        else:
            it_dto.product_name = "Artículo"
            it_dto.destination_kds = KDSStation.BAR
        dto.items.append(it_dto)
    return dto


# ------------------------------------------------------------------------------
# 1. LISTADO DE CUENTAS PENDIENTES (FIFO)
# ------------------------------------------------------------------------------

@router.get(
    "/orders",
    response_model=List[OrderRead],
    summary="Listar cuentas abiertas y pendientes de cobro (FIFO)",
    description="Retorna todas las comandas no liquidadas ordenadas cronológicamente con datos del colaborador y máquina."
)
def get_pending_orders(
    machine_id: Optional[uuid.UUID] = Query(None, description="Filtrar por máquina/slot específica"),
    include_complimentary: bool = Query(True, description="Incluir cuentas de cortesía abiertas"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
) -> List[OrderRead]:
    valid_statuses = [PaymentStatus.PENDING]
    if include_complimentary:
        valid_statuses.append(PaymentStatus.COMPLIMENTARY)

    stmt = (
        select(Order)
        .options(
            joinedload(Order.items).joinedload(OrderItem.product),
            joinedload(Order.machine),
            joinedload(Order.created_by)
        )
        .where(Order.payment_status.in_(valid_statuses), Order.status != OrderStatus.CANCELLED)
    )

    if machine_id:
        stmt = stmt.where(Order.machine_id == machine_id)
    stmt = scope(stmt, Order, db)

    # Ordenar cronológicamente ascendente (FIFO)
    stmt = stmt.order_by(Order.created_at.asc())
    orders = db.execute(stmt).unique().scalars().all()
    
    return [_build_cashier_order_dto(o) for o in orders]


# ------------------------------------------------------------------------------
# 2. GENERACIÓN DIRECTA DE ÓRDENES DESDE CAJA / BARRA
# ------------------------------------------------------------------------------

@router.post(
    "/orders",
    response_model=OrderRead,
    status_code=status.HTTP_201_CREATED,
    summary="Generar nueva orden / comanda desde caja",
    description="Permite al cajero o barman levantar un pedido con idempotencia anti-double tap, descontar stock de forma atómica y disparar KDS."
)
def create_cashier_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
) -> OrderRead:
    # 0. Control de Idempotencia / Anti-Double Tap
    if payload.client_order_id:
        stmt_existing = (
            select(Order)
            .options(
                joinedload(Order.items).joinedload(OrderItem.product),
                joinedload(Order.machine),
                joinedload(Order.created_by),
                joinedload(Order.cancelled_by)
            )
            .where(Order.client_order_id == payload.client_order_id.strip())
        )
        existing_order = db.execute(stmt_existing).unique().scalar_one_or_none()
        if existing_order:
            return _build_cashier_order_dto(existing_order)

    # 1. Validar máquina o asignar general 000
    target_machine = None
    if payload.machine_id:
        target_machine = db.get(Machine, payload.machine_id)
    elif payload.machine_code and payload.machine_code.upper() not in ["000", "SALA", "BARRA"]:
        stmt_m = select(Machine).where(
            (Machine.asset_code.ilike(payload.machine_code.strip())) |
            (Machine.serial_number.ilike(payload.machine_code.strip()))
        )
        target_machine = db.execute(stmt_m).scalars().first()

    # 2. Iniciar Transacción de Comanda
    try:
        branch = write_branch(db)
        folio = next_folio(db, branch.folio_prefix if branch else "COM")

        order = Order(
            branch_id=branch.id if branch else None,
            machine_id=target_machine.id if target_machine else None,
            client_order_id=payload.client_order_id.strip() if payload.client_order_id else None,
            order_number=folio,
            table_label=resolve_table_label(payload.table_label, payload.machine_code, bool(target_machine)),
            status=OrderStatus.PENDING,
            total_amount=Decimal("0.00"),
            notes=payload.notes,
            created_by_id=current_user.id if current_user else None
        )
        db.add(order)
        db.flush()


        total_accumulated = Decimal("0.00")
        stations_affected = set()
        courtesy_ok = None

        for item in payload.items:
            product = db.get(Product, item.product_id)
            if not product or not product.is_active:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Producto con ID '{item.product_id}' no disponible."
                )

            item_price = Decimal("0.00") if item.is_courtesy else unit_price_or_409(db, product, branch)

            # Cortesía: siempre autorizada por supervisor (sesión o PIN)
            if item.is_courtesy and courtesy_ok is None:
                courtesy_ok = authorize_courtesy(db, payload.supervisor_pin, current_user)

            subtotal = item_price * item.quantity
            total_accumulated += subtotal

            order_item = OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=item.quantity,
                unit_price=item_price,
                subtotal=subtotal
            )
            db.add(order_item)
            stations_affected.add(product.destination_kds)

            # Descontar stock
            dest_loc = StockLocation.BAR if product.destination_kds == KDSStation.BAR else StockLocation.KITCHEN
            InventoryService.deduct_product_stock(
                db=db,
                product_id=product.id,
                order_quantity=item.quantity,
                location=dest_loc,
                user_id=current_user.id if current_user else None
            )

        order.total_amount = total_accumulated
        if total_accumulated == Decimal("0.00"):
            order.payment_status = PaymentStatus.COMPLIMENTARY
            order.payment_method = "COURTESY"
        else:
            order.payment_status = PaymentStatus.PENDING

        db.commit()
        db.refresh(order)

    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Error creando orden desde caja: {str(e)}"
        )

    # Broadcast KDS y n8n
    stmt = (
        select(Order)
        .options(
            joinedload(Order.items).joinedload(OrderItem.product),
            joinedload(Order.machine),
            joinedload(Order.created_by)
        )
        .where(Order.id == order.id)
    )
    final_order = db.execute(stmt).unique().scalar_one()
    dto = _build_cashier_order_dto(final_order)
    order_payload = dto.model_dump(mode="json")

    for st in stations_affected:
        kds_manager.broadcast_sync(
            station=st.value,
            message={
                "event": "NEW_ORDER",
                "station": st.value,
                "order": order_payload
            }
        )

    trigger_order_webhook(order_payload)
    return dto


# ------------------------------------------------------------------------------
# 3. PROCESAR COBRO Y CIERRE FINANCIERO
# ------------------------------------------------------------------------------

@router.post(
    "/orders/{order_id}/pay",
    response_model=OrderRead,
    summary="Procesar pago y cerrar cuenta de comanda",
    description="Liquida la comanda actualizando su estado a PAID o COMPLIMENTARY con PIN de supervisor si aplica."
)
def pay_order(
    order_id: uuid.UUID,
    payload: OrderPay,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
) -> OrderRead:
    stmt = (
        select(Order)
        .options(
            joinedload(Order.items).joinedload(OrderItem.product),
            joinedload(Order.machine),
            joinedload(Order.created_by)
        )
        .where(Order.id == order_id)
    )
    order = db.execute(stmt).unique().scalar_one_or_none()
    bind_to_order(db, order)  # inventario y mermas van a la sucursal de la comanda

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Comanda con ID '{order_id}' no encontrada."
        )

    if order.payment_status in (PaymentStatus.PAID, PaymentStatus.COMPLIMENTARY):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Esta comanda ya ha sido liquidada previamente."
        )
    if order.status == OrderStatus.CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se puede cobrar una comanda cancelada."
        )

    method = normalize_payment(payload.payment_method)

    if method == "COURTESY":
        authorize_courtesy(db, payload.supervisor_pin, current_user)
        for item in order.items:
            item.unit_price = Decimal("0.00")
            item.subtotal = Decimal("0.00")
        order.total_amount = Decimal("0.00")
        order.payment_status = PaymentStatus.COMPLIMENTARY
        order.payment_method = "COURTESY"
    else:
        order.payment_status = PaymentStatus.PAID
        order.payment_method = method

    db.commit()
    db.refresh(order)
    return _build_cashier_order_dto(order)


# ------------------------------------------------------------------------------
# 4. AGREGAR CONSUMOS A CUENTA ABIERTA
# ------------------------------------------------------------------------------

class OrderItemAdd(BaseModel):
    product_id: uuid.UUID = Field(..., description="ID del producto a agregar")
    quantity: Decimal = Field(..., gt=0, description="Cantidad a agregar")
    is_courtesy: bool = Field(default=False, description="Indica si se otorga como cortesía ($0.00)")


class OrderAddItems(BaseModel):
    items: List[OrderItemAdd] = Field(..., min_length=1)
    supervisor_pin: Optional[str] = Field(None, description="PIN de supervisor si se incluye alguna cortesía")


@router.post(
    "/orders/{order_id}/items",
    response_model=OrderRead,
    summary="Agregar consumos a una comanda abierta"
)
def add_items_to_order(
    order_id: uuid.UUID,
    payload: OrderAddItems,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
) -> OrderRead:
    stmt = (
        select(Order)
        .options(
            joinedload(Order.items).joinedload(OrderItem.product),
            joinedload(Order.machine),
            joinedload(Order.created_by)
        )
        .where(Order.id == order_id)
    )
    order = db.execute(stmt).unique().scalar_one_or_none()
    bind_to_order(db, order)  # inventario y mermas van a la sucursal de la comanda

    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comanda no encontrada.")

    if order.payment_status in (PaymentStatus.PAID, PaymentStatus.COMPLIMENTARY) or order.status == OrderStatus.CANCELLED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No se pueden agregar productos a una comanda cerrada o cancelada.")

    # Cortesía: siempre autorizada por supervisor (sesión o PIN)
    if any(item.is_courtesy for item in payload.items):
        authorize_courtesy(db, payload.supervisor_pin, current_user)

    stations_affected = set()
    total_added = Decimal("0.00")

    try:
        for item in payload.items:
            product = db.get(Product, item.product_id)
            if not product or not product.is_active:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Producto no disponible.")

            price = Decimal("0.00") if item.is_courtesy else unit_price_or_409(db, product, order.branch)
            subtotal = price * item.quantity
            total_added += subtotal

            existing_item = next((oi for oi in order.items if oi.product_id == product.id and oi.unit_price == price), None)
            if existing_item:
                existing_item.quantity += item.quantity
                existing_item.subtotal += subtotal
            else:
                new_item = OrderItem(
                    order_id=order.id,
                    product_id=product.id,
                    quantity=item.quantity,
                    unit_price=price,
                    subtotal=subtotal
                )
                db.add(new_item)

            stations_affected.add(product.destination_kds)

            dest_loc = StockLocation.BAR if product.destination_kds == KDSStation.BAR else StockLocation.KITCHEN
            InventoryService.deduct_product_stock(
                db=db,
                product_id=product.id,
                order_quantity=item.quantity,
                location=dest_loc,
                user_id=current_user.id if current_user else None
            )

        order.total_amount += total_added
        if order.status in (OrderStatus.READY, OrderStatus.DELIVERED):
            order.status = OrderStatus.PREPARING  # hay platillos nuevos que preparar
        db.commit()
        db.refresh(order)

    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Error agregando consumos: {str(e)}")

    dto = _build_cashier_order_dto(order)
    order_payload = dto.model_dump(mode="json")

    for st in stations_affected:
        kds_manager.broadcast_sync(
            station=st.value,
            message={"event": "NEW_ORDER", "station": st.value, "order": order_payload}
        )

    return dto


# ------------------------------------------------------------------------------
# 5. STOCK DE BARRA (`StockLocation.BAR`)
# ------------------------------------------------------------------------------

@router.get(
    "/bar-stock",
    summary="Consultar existencias de Barra (Bebidas, Licores, Cigarros)"
)
def get_bar_stock(
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    """Retorna las existencias físicas en la bodega de Barra (BAR)."""
    return InventoryService.get_stock_by_location(db=db, location=StockLocation.BAR)


# ------------------------------------------------------------------------------
# 6. CORTE DE CAJA / REPORTE Z Y AUDITORÍA FINANCIERA
# ------------------------------------------------------------------------------

from datetime import datetime, timezone
from backend.models.waste import WasteLog

class CorteCajaSummary(BaseModel):
    shift_date: str
    generated_at: str
    total_sales_amount: float
    cash_total: float
    card_total: float
    courtesy_total: float
    paid_orders_count: int
    complimentary_orders_count: int
    pending_orders_count: int
    total_orders_count: int
    total_waste_cost: float
    waste_records_count: int
    net_revenue: float
    items_breakdown: List[dict]


def _day_totals(db: Session, start_day: datetime, end_day: datetime) -> dict:
    """
    Totales del día de negocio. Regla única para el corte y el cierre Z:
    - Canceladas no cuentan (ni venta ni artículos).
    - Venta = comandas cobradas (efectivo / tarjeta).
    - Cortesías = valor a precio de lista de todo artículo entregado en $0.
    - Pendientes = comandas vivas sin cobrar (deben quedar en $0 antes del cierre).
    """
    orders = db.execute(scope(
        select(Order)
        .options(joinedload(Order.items).joinedload(OrderItem.product))
        .where(Order.created_at >= start_day, Order.created_at < end_day, Order.status != OrderStatus.CANCELLED),
        Order, db)
    ).unique().scalars().all()

    t = {"cash_total": Decimal("0.00"), "card_total": Decimal("0.00"), "courtesy_total": Decimal("0.00"),
         "paid_count": 0, "comp_count": 0, "pending_count": 0, "pending_amount": Decimal("0.00"),
         "orders_count": len(orders)}
    items_dict = {}
    for o in orders:
        if o.payment_status == PaymentStatus.PAID:
            t["paid_count"] += 1
            key = "card_total" if o.payment_method == "CARD" else "cash_total"
            t[key] += o.total_amount
        elif o.payment_status == PaymentStatus.COMPLIMENTARY:
            t["comp_count"] += 1
        elif o.payment_status == PaymentStatus.PENDING:
            t["pending_count"] += 1
            t["pending_amount"] += o.total_amount

        for it in o.items:
            list_price = it.product.price if it.product else Decimal("0.00")
            if it.unit_price == 0 and list_price:
                t["courtesy_total"] += list_price * it.quantity
            p_name = it.product.name if it.product else "Artículo"
            row = items_dict.setdefault(p_name, {"name": p_name, "quantity": 0.0, "total": 0.0})
            row["quantity"] += float(it.quantity)
            row["total"] += float(it.subtotal)

    waste_logs = db.execute(
        scope(select(WasteLog).where(WasteLog.created_at >= start_day, WasteLog.created_at < end_day), WasteLog, db)
    ).scalars().all()
    t["total_waste"] = sum([w.total_cost for w in waste_logs], Decimal("0.00"))
    t["waste_count"] = len(waste_logs)
    t["items"] = sorted(items_dict.values(), key=lambda r: -r["total"])
    return t


@router.get(
    "/corte-caja",
    response_model=CorteCajaSummary,
    summary="Generar Corte de Caja / Reporte Z del Turno",
    description="Calcula el arqueo financiero del turno segregado por método de pago (CASH, CARD, COURTESY), cuentas liquidadas y valorización de mermas."
)
def get_corte_caja(
    target_date: Optional[str] = Query(None, description="Fecha en formato YYYY-MM-DD (por defecto hoy)"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
) -> CorteCajaSummary:
    start_day, end_day, day_label = business_day_range(target_date)
    now = datetime.now(start_day.tzinfo)
    t = _day_totals(db, start_day, end_day)
    total_sales = t["cash_total"] + t["card_total"]
    total_waste_cost = t["total_waste"]

    return CorteCajaSummary(
        shift_date=day_label,
        generated_at=now.strftime("%Y-%m-%d %H:%M:%S"),
        total_sales_amount=float(total_sales),
        cash_total=float(t["cash_total"]),
        card_total=float(t["card_total"]),
        courtesy_total=float(t["courtesy_total"]),
        paid_orders_count=t["paid_count"],
        complimentary_orders_count=t["comp_count"],
        pending_orders_count=t["pending_count"],
        total_orders_count=t["orders_count"],
        total_waste_cost=float(total_waste_cost),
        waste_records_count=t["waste_count"],
        net_revenue=float(total_sales - total_waste_cost),
        items_breakdown=t["items"]
    )


# ------------------------------------------------------------------------------
# 7. HISTORIAL GENERAL Y AUDITORÍA DE COMANDAS DE CAJA
# ------------------------------------------------------------------------------

@router.get(
    "/history",
    response_model=List[OrderRead],
    summary="Historial general y auditoría de comandas de caja",
    description="Permite consultar comandas pasadas (pagadas, cortesías, pendientes) con filtros de fecha, máquina o folio."
)
def get_cashier_history(
    target_date: Optional[str] = Query(None, description="Fecha YYYY-MM-DD"),
    payment_status: Optional[PaymentStatus] = Query(None, description="Filtrar por estado de pago"),
    machine_code: Optional[str] = Query(None, description="Filtrar por máquina"),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
) -> List[OrderRead]:
    stmt = (
        select(Order)
        .options(
            joinedload(Order.items).joinedload(OrderItem.product),
            joinedload(Order.machine),
            joinedload(Order.created_by)
        )
    )

    if target_date:
        start_day, end_day, _ = business_day_range(target_date)
        stmt = stmt.where(Order.created_at >= start_day, Order.created_at < end_day)

    if payment_status:
        stmt = stmt.where(Order.payment_status == payment_status)

    if machine_code:
        stmt = stmt.join(Order.machine, isouter=True).where(
            (Machine.asset_code.ilike(f"%{machine_code}%")) |
            (Order.notes.ilike(f"%{machine_code}%"))
        )

    stmt = scope(stmt, Order, db).order_by(Order.created_at.desc()).limit(limit)
    orders = db.execute(stmt).unique().scalars().all()
    return [_build_cashier_order_dto(o) for o in orders]


# ------------------------------------------------------------------------------
# 8. CIERRE DE TURNO / REPORTE Z INMUTABLE Y CANCELACIONES AUDITADAS
# ------------------------------------------------------------------------------

from pydantic import ConfigDict
from backend.models.shift import ShiftClosing
from backend.schemas.order import OrderCancel

class ShiftCloseRequest(BaseModel):
    declared_cash: Decimal = Field(..., ge=0, description="Efectivo físico contado en caja")
    supervisor_pin: str = Field(..., min_length=4, max_length=6, description="PIN del supervisor para autorizar el arqueo definitivo")
    cashier_name: Optional[str] = Field("Cajero en Turno", description="Nombre o identificador del cajero")
    notes: Optional[str] = Field(None, description="Observaciones o justificaciones de diferencias")


class ShiftClosingRead(BaseModel):
    id: uuid.UUID
    folio: str
    shift_date: str
    cashier_name: str
    expected_cash: Decimal
    declared_cash: Decimal
    difference: Decimal
    card_total: Decimal
    courtesy_total: Decimal
    total_sales: Decimal
    total_waste: Decimal
    net_balance: Decimal
    paid_orders_count: int
    complimentary_orders_count: int
    supervisor_name: Optional[str] = None
    notes: Optional[str] = None
    created_at: Any

    model_config = ConfigDict(from_attributes=True)


@router.post(
    "/corte-caja/close",
    response_model=ShiftClosingRead,
    status_code=status.HTTP_201_CREATED,
    summary="Cierre Definitivo de Turno / Reporte Z con Arqueo",
    description="Exige PIN de supervisor. Registra de forma inmutable el arqueo, calcula diferencias y blinda el turno."
)
def close_cashier_shift(
    payload: ShiftCloseRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
) -> ShiftClosingRead:
    # 0. El cierre Z es de una sucursal (en la vista "Todas" no se puede cerrar)
    if db.info.get("branch_all"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Elige la sucursal que vas a cerrar; el cierre Z es por sucursal.")
    branch = write_branch(db)

    # 1. Validar PIN de supervisor
    supervisor = require_supervisor(db, payload.supervisor_pin, "autorizar el cierre de turno")

    # 2. Totales del día de negocio (hora local)
    start_day, end_day, day_label = business_day_range()
    day_obj = start_day.date()
    t = _day_totals(db, start_day, end_day)
    cash_total, card_total, courtesy_total = t["cash_total"], t["card_total"], t["courtesy_total"]
    paid_count, comp_count = t["paid_count"], t["comp_count"]
    total_sales = cash_total + card_total
    total_waste = t["total_waste"]

    # Diferencia de arqueo
    difference = payload.declared_cash - cash_total
    net_balance = total_sales - total_waste

    # Generar folio único
    date_str = day_obj.strftime("%Y%m%d")
    prefix = branch.folio_prefix if branch and branch.folio_prefix != "COM" else ""
    base = f"CRTE-{prefix + '-' if prefix else ''}{date_str}-"
    closing_count = db.execute(
        select(func.count(ShiftClosing.id)).where(ShiftClosing.folio.like(f"{base}%"))
    ).scalar() or 0
    folio = f"{base}{closing_count + 1:04d}"

    closing = ShiftClosing(
        branch_id=branch.id if branch else None,
        folio=folio,
        shift_date=day_obj.isoformat(),
        cashier_name=payload.cashier_name or (current_user.full_name if current_user else "Cajero General"),
        expected_cash=cash_total,
        declared_cash=payload.declared_cash,
        difference=difference,
        card_total=card_total,
        courtesy_total=courtesy_total,
        total_sales=total_sales,
        total_waste=total_waste,
        net_balance=net_balance,
        paid_orders_count=paid_count,
        complimentary_orders_count=comp_count,
        supervisor_id=supervisor.id,
        notes=payload.notes
    )
    db.add(closing)
    db.commit()
    db.refresh(closing)

    dto = ShiftClosingRead.model_validate(closing)
    dto.supervisor_name = supervisor.full_name
    return dto


@router.get(
    "/corte-caja/closures",
    response_model=List[ShiftClosingRead],
    summary="Listar cierres de turno y arqueos inmutables",
    description="Retorna el histórico de cierres de caja y Reportes Z autorizados por supervisor."
)
def get_shift_closings(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
) -> List[ShiftClosingRead]:
    stmt = (
        select(ShiftClosing)
        .options(joinedload(ShiftClosing.supervisor))
        .order_by(ShiftClosing.created_at.desc())
        .limit(limit)
    )
    stmt = scope(stmt, ShiftClosing, db)
    closings = db.execute(stmt).scalars().all()
    res = []
    for c in closings:
        dto = ShiftClosingRead.model_validate(c)
        dto.supervisor_name = c.supervisor.full_name if c.supervisor else "Supervisor"
        res.append(dto)
    return res


@router.post(
    "/orders/{order_id}/cancel",
    response_model=OrderRead,
    summary="Cancelar comanda desde caja con PIN de supervisor",
    description="Permite al cajero o supervisor cancelar una comanda abierta o en proceso con PIN y justificación."
)
def cancel_cashier_order(
    order_id: uuid.UUID,
    payload: OrderCancel,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
) -> OrderRead:
    # 1. Validar PIN
    supervisor = require_supervisor(db, payload.supervisor_pin, "autorizar la cancelación")

    stmt = (
        select(Order)
        .options(
            joinedload(Order.items).joinedload(OrderItem.product),
            joinedload(Order.machine),
            joinedload(Order.created_by)
        )
        .where(Order.id == order_id)
    )
    order = db.execute(stmt).unique().scalar_one_or_none()
    bind_to_order(db, order)  # inventario y mermas van a la sucursal de la comanda
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comanda no encontrada.")
    if order.status == OrderStatus.CANCELLED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="La comanda ya fue cancelada.")
    if order.payment_status == PaymentStatus.PAID:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="La comanda ya fue cobrada; no se puede cancelar.")

    if order.status in [OrderStatus.PREPARING, OrderStatus.READY, OrderStatus.DELIVERED]:
        for item in order.items:
            reason = f"Cancelación caja #{order.order_number}: {payload.reason} (Autorizó: {supervisor.full_name})"
            InventoryService.record_order_cancellation_waste(
                db=db,
                product_id=item.product_id,
                order_quantity=item.quantity,
                reason=reason,
                user_id=supervisor.id
            )
    else:
        for item in order.items:
            notes = f"Reversa por cancelación caja #{order.order_number}: {payload.reason} (Autorizó: {supervisor.full_name})"
            InventoryService.revert_product_stock(
                db=db,
                product_id=item.product_id,
                order_quantity=item.quantity,
                notes=notes,
                user_id=supervisor.id
            )

    order.status = OrderStatus.CANCELLED
    order.cancellation_reason = payload.reason
    order.cancelled_by_id = supervisor.id
    order.cancelled_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(order)

    dto = _build_cashier_order_dto(order)
    order_payload = dto.model_dump(mode="json")
    kds_manager.broadcast_sync(station="WAITERS", message={"event": "ORDER_CANCELLED", "order_id": str(order.id), "order": order_payload})
    return dto



