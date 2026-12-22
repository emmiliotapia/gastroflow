"""
Pruebas de sucursales (multi-sucursal)
======================================
Dos sucursales con precios distintos: cada comanda toma el precio, el folio, el inventario
y el corte de SU sucursal; la vista "Todas" (X-Branch: ALL) junta ambas para el dueño.

Correr sola:  python -m pytest tests/test_branches.py -q
"""

import os
import sys
from decimal import Decimal

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-secret-key-branches"
os.environ["NOTIFY_VIA"] = "none"
os.environ["NTFY_SERVER"] = "http://127.0.0.1:9"  # sin red: los avisos fallan en silencio
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from backend.core.deps import get_db  # noqa: E402
from backend.core.security import get_password_hash, get_pin_hash  # noqa: E402
from backend.main import app  # noqa: E402
from backend.models.base import Base  # noqa: E402
from backend.models.branch import Branch, ProductBranchPrice  # noqa: E402
from backend.models.enums import KDSStation, ProductType, StockLocation, UnitOfMeasure, UserRole  # noqa: E402
from backend.models.ingredient import Ingredient  # noqa: E402
from backend.models.product import Product, RecipeItem  # noqa: E402
from backend.models.stock import StockLevel  # noqa: E402
from backend.models.user import Role, User  # noqa: E402

engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base.metadata.create_all(bind=engine)


def _db():
    db = Session()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _db
client = TestClient(app)
IDS = {}


def setup_module(_):
    db = Session()
    role = Role(name=UserRole.JEFE_DE_SALA, description="Gerente")
    db.add(role)
    db.flush()
    db.add(User(username="gerente", email="gerente@demo.mx", full_name="Gerente Demo",
                hashed_password=get_password_hash("x"), hashed_pin=get_pin_hash("4321"), role_id=role.id, is_active=True))
    ana = Branch(code="anahuac", name="Sucursal Anáhuac", short_name="Anáhuac", folio_prefix="ANA", sort_order=1)
    ame = Branch(code="americas", name="Sucursal Las Américas", short_name="Las Américas", folio_prefix="AME", sort_order=2)
    db.add_all([ana, ame])
    db.flush()
    tortilla = Ingredient(code="TORT", name="Tortilla", unit_of_measure=UnitOfMeasure.PIECE,
                          cost_per_unit=Decimal("1.5"), current_stock=Decimal("0"), minimum_stock=Decimal("10"))
    db.add(tortilla)
    db.flush()
    chila = Product(sku="CHI-01", name="Chilaquiles suizos", category="Chilaquiles", product_type=ProductType.PREPARED,
                    destination_kds=KDSStation.KITCHEN, price=Decimal("200.00"))
    cafe = Product(sku="CAF-01", name="Café de olla", category="Bebidas", product_type=ProductType.DIRECT,
                   destination_kds=KDSStation.BAR, price=Decimal("45.00"))
    db.add_all([chila, cafe])
    db.flush()
    db.add(RecipeItem(product_id=chila.id, ingredient_id=tortilla.id, quantity=Decimal("6"),
                      unit_of_measure=tortilla.unit_of_measure))
    db.add_all([
        ProductBranchPrice(product_id=chila.id, branch_id=ana.id, price=Decimal("210.00")),
        ProductBranchPrice(product_id=chila.id, branch_id=ame.id, price=Decimal("260.00")),
        ProductBranchPrice(product_id=cafe.id, branch_id=ame.id, price=None, is_available=False),
    ])
    db.commit()
    IDS.update(ana=ana.id, ame=ame.id, chila=str(chila.id), cafe=str(cafe.id), tortilla=str(tortilla.id))
    # Existencia inicial por sucursal (compra)
    for code in ("anahuac", "americas"):
        r = client.post("/api/v1/inventory/adjust", headers={"X-Branch": code}, json={
            "location": "WAREHOUSE", "transaction_type": "PURCHASE", "quantity": 100,
            "ingredient_id": IDS["tortilla"], "notes": "Compra inicial"})
        assert r.status_code in (200, 201), r.text


def _order(branch, product, qty=1, table="MESA 01"):
    return client.post("/api/v1/pos/order", headers={"X-Branch": branch}, json={
        "table_label": table, "machine_code": table, "items": [{"product_id": product, "quantity": qty}]})


def test_precio_y_folio_por_sucursal():
    a = _order("anahuac", IDS["chila"])
    b = _order("americas", IDS["chila"])
    assert a.status_code == 201, a.text
    assert b.status_code == 201, b.text
    assert Decimal(a.json()["total_amount"]) == Decimal("210.00")
    assert Decimal(b.json()["total_amount"]) == Decimal("260.00")
    assert a.json()["order_number"].startswith("ANA-")
    assert b.json()["order_number"].startswith("AME-")
    assert a.json()["branch_name"] == "Anáhuac"


def test_agotado_en_una_sucursal():
    r = _order("americas", IDS["cafe"])
    assert r.status_code == 409
    assert "agotado" in r.json()["detail"]
    assert _order("anahuac", IDS["cafe"]).status_code == 201


def test_carta_con_precio_de_la_sucursal():
    ame = {p["sku"]: p for p in client.get("/api/v1/products", headers={"X-Branch": "americas"}).json()}
    assert Decimal(ame["CHI-01"]["price"]) == Decimal("260.00")
    assert ame["CAF-01"]["is_available"] is False
    todas = {p["sku"]: p for p in client.get("/api/v1/products?all_prices=true").json()}
    assert todas["CHI-01"]["branch_prices"]["anahuac"]["price"] == 210.0


def test_cuentas_e_inventario_separados():
    ana = client.get("/api/v1/cashier/orders?include_complimentary=false", headers={"X-Branch": "anahuac"}).json()
    ame = client.get("/api/v1/cashier/orders?include_complimentary=false", headers={"X-Branch": "americas"}).json()
    todas = client.get("/api/v1/cashier/orders?include_complimentary=false", headers={"X-Branch": "ALL"}).json()
    assert all(o["order_number"].startswith("ANA-") for o in ana)
    assert all(o["order_number"].startswith("AME-") for o in ame)
    assert len(todas) == len(ana) + len(ame)

    db = Session()
    levels = db.execute(select(StockLevel).where(StockLevel.ingredient_id.is_not(None))).scalars().all()
    by_branch = {}
    for lv in levels:
        by_branch[lv.branch_id] = by_branch.get(lv.branch_id, Decimal("0")) + lv.quantity
    db.close()
    # 100 comprados - 6 tortillas por chilaquiles en cada sucursal
    assert by_branch[IDS["ana"]] == Decimal("94")
    assert by_branch[IDS["ame"]] == Decimal("94")
    ing = {i["code"]: i for i in client.get("/api/v1/ingredients", headers={"X-Branch": "americas"}).json()}
    assert Decimal(str(ing["TORT"]["current_stock"])) == Decimal("94")


def test_corte_y_cierre_por_sucursal():
    ana = [o for o in client.get("/api/v1/cashier/orders?include_complimentary=false", headers={"X-Branch": "anahuac"}).json()]
    for o in ana:
        r = client.post(f"/api/v1/cashier/orders/{o['id']}/pay", headers={"X-Branch": "anahuac"}, json={"payment_method": "CASH"})
        assert r.status_code == 200, r.text
    corte = client.get("/api/v1/cashier/corte-caja", headers={"X-Branch": "anahuac"}).json()
    assert corte["total_sales_amount"] == 255.0  # 210 chilaquiles + 45 café
    corte_ame = client.get("/api/v1/cashier/corte-caja", headers={"X-Branch": "americas"}).json()
    assert corte_ame["total_sales_amount"] == 0.0

    r = client.post("/api/v1/cashier/corte-caja/close", headers={"X-Branch": "ALL"},
                    json={"declared_cash": 255, "supervisor_pin": "4321"})
    assert r.status_code == 400
    r = client.post("/api/v1/cashier/corte-caja/close", headers={"X-Branch": "anahuac"},
                    json={"declared_cash": 255, "supervisor_pin": "4321"})
    assert r.status_code in (200, 201), r.text
    assert r.json()["folio"].startswith("CRTE-ANA-")

    summary = client.get("/api/v1/branches/summary").json()
    rows = {b["code"]: b for b in summary["branches"]}
    assert rows["anahuac"]["sales"] == 255.0
    assert rows["americas"]["open_count"] == 1


def test_sin_encabezado_usa_la_principal_y_sucursal_inexistente():
    cur = client.get("/api/v1/branches/current").json()
    assert cur["code"] == "anahuac"
    assert client.get("/api/v1/products", headers={"X-Branch": "tijuana"}).status_code == 404
