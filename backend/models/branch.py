"""
Sucursales (`backend/models/branch.py`)
=======================================
Un restaurante puede tener varias sucursales con su propia carta de precios, comandas,
cortes de caja e inventario. Una instalación con una sola sucursal funciona igual que antes:
se crea "Matriz" automáticamente y todo se le asigna.
"""

import uuid
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, ForeignKey, Integer, JSON, Numeric, String, Text, UniqueConstraint, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.models.base import Base, TimestampMixin


class Branch(Base, TimestampMixin):
    __tablename__ = "branches"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(30), unique=True, index=True, nullable=False,
                                      comment="Identificador corto usado en URLs y en el encabezado X-Branch (ej. anahuac)")
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    short_name: Mapped[str] = mapped_column(String(40), nullable=False)
    folio_prefix: Mapped[str] = mapped_column(String(6), default="COM", nullable=False,
                                              comment="Prefijo del folio de comanda (ej. ANA-00012)")
    address: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    neighborhood: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    reference: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    zip_code: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    whatsapp: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    map_url: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    open_time: Mapped[str] = mapped_column(String(5), default="08:00", nullable=False)
    close_time: Mapped[str] = mapped_column(String(5), default="19:00", nullable=False)
    hours_label: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    lat: Mapped[Optional[Decimal]] = mapped_column(Numeric(9, 6), nullable=True)
    lng: Mapped[Optional[Decimal]] = mapped_column(Numeric(9, 6), nullable=True)
    features: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True,
                                                     comment="Servicios: buffet, salon (capacidad), domicilio, musica, etc.")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    def __repr__(self) -> str:
        return f"<Branch(code='{self.code}')>"


class ProductBranchPrice(Base, TimestampMixin):
    """Precio y disponibilidad de un platillo en una sucursal. Sin registro = precio general del producto."""
    __tablename__ = "product_branch_prices"
    __table_args__ = (UniqueConstraint("product_id", "branch_id", name="uq_product_branch_price"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"),
                                                  nullable=False, index=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("branches.id", ondelete="CASCADE"),
                                                 nullable=False, index=True)
    price: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 2), nullable=True,
                                                     comment="Nulo = usa el precio general del producto")
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False,
                                               comment="Falso = no se vende en esta sucursal o está agotado hoy")

    branch: Mapped["Branch"] = relationship("Branch")
