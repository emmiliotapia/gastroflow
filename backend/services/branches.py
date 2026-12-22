"""
Sucursal activa por petición (`backend/services/branches.py`)
============================================================
Cada pantalla manda el encabezado `X-Branch` (o `?branch=`) con el código de su sucursal:
- código (ej. `anahuac`) → lee y escribe en esa sucursal.
- `ALL` → vista del dueño: las lecturas juntan todas las sucursales; las escrituras van a la principal.
- vacío → sucursal principal (la primera activa). Así una instalación de una sola sucursal no cambia.

La sucursal se guarda en `db.info` (la misma sesión que usan el endpoint y los servicios),
para no tener que pasarla por cada función.
"""

import uuid
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from fastapi import Depends, HTTPException, status
from starlette.requests import HTTPConnection
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from backend.core.deps import get_db
from backend.models.branch import Branch, ProductBranchPrice

ALL_VALUES = {"ALL", "TODAS", "*"}
DEFAULT_CODE = "matriz"


def ensure_default_branch(db: Session) -> Branch:
    """Crea la sucursal 'Matriz' si no hay ninguna y le asigna los registros sin sucursal."""
    branch = db.execute(select(Branch).order_by(Branch.sort_order, Branch.created_at)).scalars().first()
    if not branch:
        branch = Branch(code=DEFAULT_CODE, name="Matriz", short_name="Matriz", folio_prefix="COM", sort_order=0)
        db.add(branch)
        db.flush()
    for table in ("orders", "shift_closings", "stock_levels", "stock_transactions", "waste_logs"):
        db.execute(text(f"UPDATE {table} SET branch_id = :b WHERE branch_id IS NULL"), {"b": branch.id})
    db.commit()
    return branch


def active_branches(db: Session) -> List[Branch]:
    return db.execute(
        select(Branch).where(Branch.is_active == True).order_by(Branch.sort_order, Branch.name)  # noqa: E712
    ).scalars().all()


def _default_branch(db: Session) -> Optional[Branch]:
    cached = db.info.get("_default_branch")
    if cached is not None:
        return cached
    branches = active_branches(db)
    default = branches[0] if branches else None
    db.info["_default_branch"] = default
    db.info["_multi_branch"] = len(branches) > 1
    return default


def bind_branch(request: HTTPConnection, db: Session = Depends(get_db)) -> None:
    """Dependencia de router: fija la sucursal de la petición en la sesión."""
    raw = (request.headers.get("X-Branch") or request.query_params.get("branch") or "").strip()
    default = _default_branch(db)
    db.info["branch_all"] = False
    if raw.upper() in ALL_VALUES:
        db.info["branch_all"] = True
        db.info["branch"] = None
        return
    branch = None
    if raw:
        branch = db.execute(select(Branch).where(func.lower(Branch.code) == raw.lower())).scalars().first()
        if not branch or not branch.is_active:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"La sucursal '{raw}' no existe o está inactiva.")
    db.info["branch"] = branch or default


def read_branch_id(db: Session) -> Optional[uuid.UUID]:
    """Sucursal para filtrar lecturas; None = todas (vista del dueño o instalación sin sucursales)."""
    if db.info.get("branch_all"):
        return None
    b = db.info.get("branch")
    return b.id if b else None


def write_branch(db: Session) -> Optional[Branch]:
    """Sucursal donde se registra una escritura (con 'ALL' se usa la principal)."""
    return db.info.get("branch") or _default_branch(db)


def write_branch_id(db: Session) -> Optional[uuid.UUID]:
    b = write_branch(db)
    return b.id if b else None


def is_multi_branch(db: Session) -> bool:
    if "_multi_branch" not in db.info:
        _default_branch(db)
    return bool(db.info.get("_multi_branch"))


def branch_price_map(db: Session, branch_id: Optional[uuid.UUID]) -> Dict[uuid.UUID, ProductBranchPrice]:
    if not branch_id:
        return {}
    rows = db.execute(select(ProductBranchPrice).where(ProductBranchPrice.branch_id == branch_id)).scalars().all()
    return {r.product_id: r for r in rows}


def price_for(db: Session, product, branch_id: Optional[uuid.UUID]) -> Tuple[Decimal, bool]:
    """Precio y disponibilidad del producto en la sucursal (sin registro = precio general, disponible)."""
    if branch_id:
        row = db.execute(
            select(ProductBranchPrice).where(ProductBranchPrice.product_id == product.id,
                                             ProductBranchPrice.branch_id == branch_id)
        ).scalars().first()
        if row:
            return (row.price if row.price is not None else product.price), bool(row.is_available)
    return product.price, True


def all_prices(db: Session) -> Dict[uuid.UUID, Dict[str, dict]]:
    """{product_id: {codigo_sucursal: {price, available}}} para la carta pública con todas las sucursales."""
    out: Dict[uuid.UUID, Dict[str, dict]] = {}
    rows = db.execute(select(ProductBranchPrice, Branch.code).join(Branch, Branch.id == ProductBranchPrice.branch_id)).all()
    for row, code in rows:
        out.setdefault(row.product_id, {})[code] = {
            "price": float(row.price) if row.price is not None else None,
            "available": bool(row.is_available),
        }
    return out


def apply_branch_to_dto(dto, order) -> None:
    """Agrega sucursal al DTO de comanda; el nombre solo si hay más de una sucursal."""
    from sqlalchemy.orm import object_session
    b = getattr(order, "branch", None)
    if not b:
        return
    dto.branch_code = b.code
    sess = object_session(order)
    dto.branch_name = b.short_name if sess is not None and is_multi_branch(sess) else None


def unit_price_or_409(db: Session, product, branch: Optional[Branch]) -> Decimal:
    """Precio del platillo en la sucursal; 409 si está agotado o no se vende ahí."""
    price, available = price_for(db, product, branch.id if branch else None)
    if not available:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            f"'{product.name}' está agotado en {branch.short_name if branch else 'esta sucursal'}.")
    return price


def scope(stmt, model, db: Session):
    """Filtra una consulta a la sucursal de la petición (sin filtro en la vista 'Todas')."""
    bid = read_branch_id(db)
    return stmt.where(model.branch_id == bid) if bid else stmt


def bind_to_order(db: Session, order) -> None:
    """Las operaciones sobre una comanda (agregar, cancelar) afectan el inventario de SU sucursal."""
    b = getattr(order, "branch", None)
    if b:
        db.info["branch"] = b
        db.info["branch_all"] = False


def branch_stock_map(db: Session, branch_id: uuid.UUID) -> Dict[uuid.UUID, Decimal]:
    """Existencia por insumo en una sucursal (suma de sus bodegas)."""
    from backend.models.stock import StockLevel
    rows = db.execute(
        select(StockLevel.ingredient_id, func.sum(StockLevel.quantity))
        .where(StockLevel.branch_id == branch_id, StockLevel.ingredient_id.is_not(None))
        .group_by(StockLevel.ingredient_id)
    ).all()
    return {ing_id: (qty or Decimal("0")) for ing_id, qty in rows}
