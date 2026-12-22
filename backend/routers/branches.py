"""
Router de Sucursales (`/api/v1/branches`)
=========================================
Lista de sucursales (pública, para el selector y la página del restaurante), resumen del día
por sucursal (vista del dueño) y precios / disponibilidad por sucursal.
"""

import uuid
from decimal import Decimal
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.core.deps import get_db, get_optional_current_user
from backend.models.branch import Branch, ProductBranchPrice
from backend.models.enums import OrderStatus, PaymentStatus
from backend.models.order import Order
from backend.models.product import Product
from backend.models.user import User
from backend.services.branches import active_branches, write_branch
from backend.services.order_rules import business_day_range, require_supervisor

router = APIRouter(prefix="/api/v1/branches", tags=["Sucursales"])


class BranchRead(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    short_name: str
    folio_prefix: str
    address: Optional[str] = None
    neighborhood: Optional[str] = None
    reference: Optional[str] = None
    zip_code: Optional[str] = None
    phone: Optional[str] = None
    whatsapp: Optional[str] = None
    map_url: Optional[str] = None
    open_time: str
    close_time: str
    hours_label: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None
    features: Optional[dict] = None
    sort_order: int = 0

    model_config = {"from_attributes": True}


class BranchPriceIn(BaseModel):
    product_id: uuid.UUID
    price: Optional[Decimal] = Field(None, ge=0, description="Nulo = precio general del producto")
    is_available: bool = True


class BranchPricesUpdate(BaseModel):
    items: List[BranchPriceIn]
    supervisor_pin: Optional[str] = None


class AvailabilityUpdate(BaseModel):
    is_available: bool
    supervisor_pin: Optional[str] = None


def _get_branch(db: Session, code: str) -> Branch:
    b = db.execute(select(Branch).where(func.lower(Branch.code) == code.lower())).scalars().first()
    if not b:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"La sucursal '{code}' no existe.")
    return b


@router.get("", response_model=List[BranchRead], summary="Sucursales activas")
def list_branches(db: Session = Depends(get_db)):
    return active_branches(db)


@router.get("/current", response_model=BranchRead, summary="Sucursal de esta petición (encabezado X-Branch)")
def current_branch(db: Session = Depends(get_db)):
    b = write_branch(db)
    if not b:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No hay sucursales configuradas.")
    return b


@router.get("/summary", summary="Venta del día por sucursal (vista del dueño)")
def branches_summary(day: Optional[str] = Query(None, description="AAAA-MM-DD; vacío = hoy"),
                     db: Session = Depends(get_db)):
    start, end, label = business_day_range(day)
    rows = []
    for b in active_branches(db):
        orders = db.execute(
            select(Order).where(Order.branch_id == b.id, Order.created_at >= start, Order.created_at < end,
                                Order.status != OrderStatus.CANCELLED)
        ).scalars().all()
        paid = [o for o in orders if o.payment_status == PaymentStatus.PAID]
        open_ = [o for o in orders if o.payment_status == PaymentStatus.PENDING]
        sales = sum((o.total_amount for o in paid), Decimal("0"))
        rows.append({
            "code": b.code,
            "name": b.short_name,
            "sales": float(sales),
            "cash": float(sum((o.total_amount for o in paid if o.payment_method == "CASH"), Decimal("0"))),
            "card": float(sum((o.total_amount for o in paid if o.payment_method == "CARD"), Decimal("0"))),
            "paid_count": len(paid),
            "avg_ticket": float(sales / len(paid)) if paid else 0.0,
            "open_count": len(open_),
            "open_amount": float(sum((o.total_amount for o in open_), Decimal("0"))),
            "in_kitchen": sum(1 for o in orders if o.status in (OrderStatus.PENDING, OrderStatus.PREPARING)),
        })
    return {
        "date": label,
        "branches": rows,
        "total_sales": round(sum(r["sales"] for r in rows), 2),
        "total_paid": sum(r["paid_count"] for r in rows),
    }


@router.get("/{code}/prices", summary="Precios y disponibilidad de la carta en una sucursal")
def branch_prices(code: str, db: Session = Depends(get_db)):
    b = _get_branch(db, code)
    overrides = {r.product_id: r for r in db.execute(
        select(ProductBranchPrice).where(ProductBranchPrice.branch_id == b.id)).scalars().all()}
    out = []
    for p in db.execute(select(Product).where(Product.is_active == True).order_by(Product.category, Product.name)).scalars().all():  # noqa: E712
        o = overrides.get(p.id)
        out.append({
            "product_id": str(p.id), "sku": p.sku, "name": p.name, "category": p.category,
            "base_price": float(p.price),
            "price": float(o.price) if o and o.price is not None else float(p.price),
            "is_available": o.is_available if o else True,
        })
    return {"branch": b.code, "items": out}


@router.put("/{code}/prices", summary="Actualizar precios de la carta en una sucursal (PIN de supervisor)")
def update_branch_prices(code: str, payload: BranchPricesUpdate, db: Session = Depends(get_db),
                         current_user: Optional[User] = Depends(get_optional_current_user)):
    b = _get_branch(db, code)
    require_supervisor(db, payload.supervisor_pin, "cambiar precios de la carta")
    for it in payload.items:
        row = db.execute(select(ProductBranchPrice).where(ProductBranchPrice.branch_id == b.id,
                                                          ProductBranchPrice.product_id == it.product_id)).scalars().first()
        if not row:
            row = ProductBranchPrice(branch_id=b.id, product_id=it.product_id)
            db.add(row)
        row.price = it.price
        row.is_available = it.is_available
    db.commit()
    return {"message": f"{len(payload.items)} precios actualizados en {b.short_name}."}


@router.patch("/{code}/products/{product_id}/availability",
              summary="Marcar un platillo como agotado / disponible en una sucursal")
def set_availability(code: str, product_id: uuid.UUID, payload: AvailabilityUpdate, db: Session = Depends(get_db)):
    b = _get_branch(db, code)
    if not db.get(Product, product_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Platillo no encontrado.")
    row = db.execute(select(ProductBranchPrice).where(ProductBranchPrice.branch_id == b.id,
                                                      ProductBranchPrice.product_id == product_id)).scalars().first()
    if not row:
        row = ProductBranchPrice(branch_id=b.id, product_id=product_id, price=None)
        db.add(row)
    row.is_available = payload.is_available
    db.commit()
    return {"message": ("Disponible" if payload.is_available else "Agotado") + f" en {b.short_name}."}
