"""
Datos de la demo para A La Mexicana (`backend/db/seed_alamexicana.py`)
======================================================================
Carga en la base de la instancia `alamexicana` (y SOLO ahí):
- Sus 2 sucursales (Anáhuac y Las Américas) con datos públicos de su sitio.
- La carta publicada en su sitio (153 platillos, 21 categorías) con PRECIOS DE REFERENCIA
  por sucursal (no confirmados; se ajustan con su menú impreso).
- Insumos y recetas de ejemplo para los platillos más vendidos (costos aproximados de Mexicali).
- Personal genérico con PIN de demostración y existencia inicial por sucursal.

Uso (dentro del contenedor de la instancia):
    GF_BRAND=alamexicana python -m backend.db.seed_alamexicana            # primera carga
    GF_BRAND=alamexicana python -m backend.db.seed_alamexicana --precios  # solo re-aplica precios
"""

import json
import os
import sys
from decimal import Decimal

from sqlalchemy import func, select

from backend.core.database import SessionLocal, auto_patch_schema
from backend.core.security import get_password_hash, get_pin_hash
from backend.models.branch import Branch, ProductBranchPrice
from backend.models.enums import KDSStation, ProductType, StockLocation, StockTransactionType, UnitOfMeasure, UserRole
from backend.models.ingredient import Ingredient
from backend.models.order import Order
from backend.models.product import Product, RecipeItem
from backend.models.user import Role, User
from backend.services.inventory_service import InventoryService

DATA = os.path.join(os.path.dirname(__file__), "data", "alamexicana_menu.json")

BRANCHES = [
    dict(code="anahuac", name="Sucursal Anáhuac", short_name="Anáhuac", folio_prefix="ANA", sort_order=1,
         address="Blvd. Anáhuac y Laguna Mayrán 498", neighborhood="Col. Gran Hacienda",
         reference="Frente a Farmacia Guadalajara", zip_code="21354", phone="686 519 2769",
         whatsapp="526865192769", map_url="https://g.co/kgs/afbJhVX",
         open_time="08:00", close_time="19:00", hours_label="Todos los días, 8:00 a.m. a 7:00 p.m.",
         features={"para_llevar": True, "facturacion": True, "musica_en_vivo": True}),
    dict(code="americas", name="Sucursal Las Américas", short_name="Las Américas", folio_prefix="AME", sort_order=2,
         address="Calz. de las Américas 502, esq. Calle Managua", neighborhood="Col. Cuauhtémoc Sur",
         reference="", zip_code="21200", phone="686 566 5262", whatsapp="526865665262",
         map_url="https://maps.app.goo.gl/PdL6FaoSxE6sUCKi7",
         open_time="08:00", close_time="19:00", hours_label="Todos los días, 8:00 a.m. a 7:00 p.m.",
         features={"para_llevar": True, "facturacion": True, "buffet": True, "buffet_dias": "Sábado y domingo",
                   "salon": True, "salon_capacidad": 40, "domicilio": True}),
]

# Personal genérico (nombres de ejemplo). PIN de demostración para autorizar cortesías, cancelaciones y cortes.
STAFF = [
    ("dueno", "Dueño (demo)", UserRole.ADMIN, "2468"),
    ("gerente.anahuac", "Gerente Anáhuac", UserRole.JEFE_DE_SALA, "1234"),
    ("gerente.americas", "Gerente Las Américas", UserRole.JEFE_DE_SALA, "5678"),
    ("mesero.anahuac", "Mesero Anáhuac", UserRole.WAITER, None),
    ("mesero.americas", "Mesero Las Américas", UserRole.WAITER, None),
    ("cocina", "Cocina", UserRole.KITCHEN_STAFF, None),
]

# Insumos: (código, nombre, unidad, costo por unidad MXN, mínimo por sucursal, categoría)
KG, L, PZ = UnitOfMeasure.KG, UnitOfMeasure.L, UnitOfMeasure.PIECE
INGREDIENTS = [
    ("TORT-MAIZ", "Tortilla de maíz", PZ, "0.90", 200, "Tortillería"),
    ("TORT-HAR", "Tortilla de harina", PZ, "3.00", 60, "Tortillería"),
    ("TOTOPO", "Totopo para chilaquiles", KG, "45.00", 4, "Tortillería"),
    ("POLLO", "Pollo deshebrado", KG, "120.00", 4, "Carnes"),
    ("BIRRIA", "Birria de res", KG, "210.00", 4, "Carnes"),
    ("MACHACA", "Machaca de res", KG, "380.00", 1.5, "Carnes"),
    ("ARRACHERA", "Arrachera", KG, "330.00", 3, "Carnes"),
    ("BISTEC", "Bistec de res", KG, "200.00", 3, "Carnes"),
    ("RES-CALDO", "Res para caldo", KG, "160.00", 4, "Carnes"),
    ("TOCINO", "Tocino", KG, "180.00", 1.5, "Carnes"),
    ("HUEVO", "Huevo", PZ, "3.20", 180, "Abarrotes"),
    ("FRIJOL", "Frijol refrito", KG, "40.00", 6, "Guarniciones"),
    ("ARROZ", "Arroz rojo", KG, "35.00", 5, "Guarniciones"),
    ("PAPA", "Papa para freír", KG, "28.00", 8, "Verdura"),
    ("Q-MONT", "Queso Monterrey Jack", KG, "160.00", 3, "Lácteos"),
    ("Q-FRESCO", "Queso fresco", KG, "120.00", 2, "Lácteos"),
    ("CREMA", "Crema", L, "70.00", 3, "Lácteos"),
    ("LECHE", "Leche", L, "28.00", 6, "Lácteos"),
    ("SALSA-V", "Salsa verde de la casa", L, "40.00", 4, "Salsas"),
    ("SALSA-R", "Salsa roja de la casa", L, "40.00", 4, "Salsas"),
    ("CONSOME", "Consomé de birria", L, "55.00", 6, "Salsas"),
    ("AGUACATE", "Aguacate", KG, "70.00", 3, "Verdura"),
    ("CEBOLLA", "Cebolla", KG, "25.00", 3, "Verdura"),
    ("CILANTRO", "Cilantro", KG, "60.00", 0.5, "Verdura"),
    ("VERDURA", "Verdura mixta para caldo", KG, "30.00", 4, "Verdura"),
    ("HARINA-HC", "Harina para hot cakes", KG, "40.00", 4, "Abarrotes"),
    ("CAFE", "Café molido", KG, "260.00", 1, "Cafetería"),
    ("NARANJA", "Naranja para jugo", KG, "22.00", 10, "Verdura"),
]

# Recetas por porción (nombre exacto del platillo en la carta → [(código insumo, cantidad)])
RECIPES = {
    "Desayuno Completo #1": [("MACHACA", "0.08"), ("HUEVO", "2"), ("TOTOPO", "0.12"), ("SALSA-R", "0.12"),
                             ("CREMA", "0.03"), ("Q-FRESCO", "0.03"), ("FRIJOL", "0.10"), ("PAPA", "0.12")],
    "Chilaquiles rojos o verdes": [("TOTOPO", "0.15"), ("SALSA-R", "0.15"), ("CREMA", "0.04"), ("Q-FRESCO", "0.04"),
                                   ("CEBOLLA", "0.02"), ("FRIJOL", "0.10"), ("PAPA", "0.12")],
    "Chilaquiles en crema suiza con pollo gratinado": [("TOTOPO", "0.15"), ("SALSA-V", "0.15"), ("CREMA", "0.05"),
                                                       ("Q-MONT", "0.06"), ("POLLO", "0.12"), ("FRIJOL", "0.10"), ("PAPA", "0.12")],
    "Chilaquiles divorciados con arrachera y huevo": [("TOTOPO", "0.16"), ("SALSA-V", "0.08"), ("SALSA-R", "0.08"),
                                                      ("ARRACHERA", "0.15"), ("HUEVO", "2"), ("CREMA", "0.04"), ("FRIJOL", "0.10")],
    "Quesabirrias": [("TORT-MAIZ", "3"), ("BIRRIA", "0.18"), ("Q-MONT", "0.09"), ("CONSOME", "0.30"),
                     ("CEBOLLA", "0.02"), ("CILANTRO", "0.01")],
    "Tacos de birria": [("TORT-MAIZ", "3"), ("BIRRIA", "0.15"), ("CONSOME", "0.30"), ("CEBOLLA", "0.02"), ("CILANTRO", "0.01")],
    "Caldo de res": [("RES-CALDO", "0.30"), ("VERDURA", "0.25"), ("ARROZ", "0.08"), ("TORT-MAIZ", "3")],
    "Enchiladas suizas": [("TORT-MAIZ", "4"), ("POLLO", "0.14"), ("CREMA", "0.06"), ("SALSA-V", "0.12"),
                          ("Q-MONT", "0.07"), ("ARROZ", "0.10"), ("FRIJOL", "0.10")],
    "Hot cakes California": [("HARINA-HC", "0.15"), ("LECHE", "0.10"), ("HUEVO", "3"), ("TOCINO", "0.05")],
    "Hot cakes sencillos": [("HARINA-HC", "0.15"), ("LECHE", "0.10"), ("HUEVO", "1")],
    "Bistec ranchero": [("BISTEC", "0.20"), ("SALSA-R", "0.10"), ("FRIJOL", "0.10"), ("ARROZ", "0.10"), ("PAPA", "0.12")],
    "Huevo ranchero": [("HUEVO", "2"), ("SALSA-R", "0.08"), ("FRIJOL", "0.10"), ("PAPA", "0.12")],
    "Huevo con machaca": [("HUEVO", "2"), ("MACHACA", "0.06"), ("FRIJOL", "0.10"), ("PAPA", "0.12")],
    "Tampiqueña": [("ARRACHERA", "0.20"), ("TORT-MAIZ", "1"), ("TORT-HAR", "1"), ("POLLO", "0.05"), ("Q-MONT", "0.05"),
                   ("FRIJOL", "0.10"), ("ARROZ", "0.10"), ("AGUACATE", "0.08")],
    "Quesadillas norteñas": [("TORT-HAR", "3"), ("ARRACHERA", "0.15"), ("Q-MONT", "0.10"), ("AGUACATE", "0.06"), ("FRIJOL", "0.10")],
    "Orden de guacamole": [("AGUACATE", "0.20"), ("CEBOLLA", "0.02"), ("CILANTRO", "0.01")],
    "Café de olla": [("CAFE", "0.015")],
    "Taza de café": [("CAFE", "0.012")],
    "Jugo de naranja": [("NARANJA", "0.45")],
}

# Existencia inicial por sucursal = mínimo × factor (Las Américas queda corta de aguacate para mostrar la alerta)
STOCK_FACTOR = {"anahuac": Decimal("3"), "americas": Decimal("2.5")}
SHORT_IN = {"americas": {"AGUACATE": Decimal("0.6")}}


def _guard():
    brand = os.getenv("GF_BRAND", "").strip().lower()
    if brand != "alamexicana":
        sys.exit("ALTO: este script solo corre en la instancia de A La Mexicana (GF_BRAND=alamexicana).")


def _branches(db):
    rows = {}
    for data in BRANCHES:
        b = db.execute(select(Branch).where(Branch.code == data["code"])).scalars().first()
        if not b:
            b = Branch(**data)
            db.add(b)
        else:
            for k, v in data.items():
                setattr(b, k, v)
        rows[data["code"]] = b
    db.flush()
    # La "Matriz" automática no aplica aquí: se quita si no tiene comandas, si no, se desactiva
    matriz = db.execute(select(Branch).where(Branch.code == "matriz")).scalars().first()
    if matriz:
        used = db.execute(select(func.count(Order.id)).where(Order.branch_id == matriz.id)).scalar()
        if used:
            matriz.is_active = False
        else:
            db.delete(matriz)
    db.flush()
    return rows


def _staff(db):
    roles = {}
    for r in UserRole:
        role = db.execute(select(Role).where(Role.name == r)).scalars().first()
        if not role:
            role = Role(name=r, description=r.value.replace("_", " ").title())
            db.add(role)
            db.flush()
        roles[r] = role
    for username, full_name, role, pin in STAFF:
        if db.execute(select(User).where(User.username == username)).scalars().first():
            continue
        db.add(User(username=username, email=f"{username}@demo.alamexicana.mx", full_name=full_name,
                    hashed_password=get_password_hash(f"demo-{username}"), hashed_pin=get_pin_hash(pin) if pin else None,
                    role_id=roles[role].id, is_active=True))
    db.flush()


def _menu(db, branches, menu, prices_only=False):
    products = {}
    for it in menu["items"]:
        p = db.execute(select(Product).where(Product.sku == it["sku"])).scalars().first()
        if not p and prices_only:
            continue
        if not p:
            p = Product(sku=it["sku"])
            db.add(p)
        if not prices_only:
            p.name = it["name"]
            p.description = it["description"] or None
            p.category = it["category"]
            p.product_type = ProductType[it["type"]]
            p.destination_kds = KDSStation[it["station"]]
            p.is_active = True
            if p.product_type == ProductType.DIRECT and not p.current_stock:
                p.current_stock = Decimal("0")
        p.price = Decimal(str(it["prices"]["anahuac"]))  # precio general = el de Anáhuac
        db.flush()
        for code, price in it["prices"].items():
            row = db.execute(select(ProductBranchPrice).where(ProductBranchPrice.product_id == p.id,
                                                              ProductBranchPrice.branch_id == branches[code].id)).scalars().first()
            if not row:
                row = ProductBranchPrice(product_id=p.id, branch_id=branches[code].id, is_available=True)
                db.add(row)
            row.price = Decimal(str(price))
        products[it["name"]] = p
    db.flush()
    return products


def _ingredients_and_recipes(db, products):
    ings = {}
    for code, name, unit, cost, minimum, cat in INGREDIENTS:
        ing = db.execute(select(Ingredient).where(Ingredient.code == code)).scalars().first()
        if not ing:
            ing = Ingredient(code=code, current_stock=Decimal("0"))
            db.add(ing)
        ing.name, ing.unit_of_measure, ing.cost_per_unit = name, unit, Decimal(cost)
        ing.minimum_stock, ing.category, ing.is_active = Decimal(str(minimum)), cat, True
        ings[code] = ing
    db.flush()
    for dish, lines in RECIPES.items():
        p = products.get(dish)
        if not p:
            print(f"  ! receta sin platillo en la carta: {dish}")
            continue
        db.query(RecipeItem).filter(RecipeItem.product_id == p.id).delete()
        for code, qty in lines:
            db.add(RecipeItem(product_id=p.id, ingredient_id=ings[code].id, quantity=Decimal(qty),
                              unit_of_measure=ings[code].unit_of_measure))
    db.flush()
    return ings


def _initial_stock(db, branches, ings, products):
    for code, branch in branches.items():
        db.info["branch"], db.info["branch_all"] = branch, False
        for icode, ing in ings.items():
            qty = (ing.minimum_stock * STOCK_FACTOR[code]).quantize(Decimal("0.001"))
            qty = SHORT_IN.get(code, {}).get(icode, qty)
            InventoryService.adjust_stock(db=db, location=StockLocation.WAREHOUSE,
                                          transaction_type=StockTransactionType.PURCHASE, quantity=qty,
                                          ingredient_id=ing.id, notes="Inventario inicial de la demo")
        for name in ("Sodas", "Botella de agua"):
            p = products.get(name)
            if p:
                InventoryService.adjust_stock(db=db, location=StockLocation.BAR,
                                              transaction_type=StockTransactionType.PURCHASE, quantity=Decimal("48"),
                                              product_id=p.id, notes="Inventario inicial de la demo")
    db.flush()


def main():
    _guard()
    prices_only = "--precios" in sys.argv
    auto_patch_schema()
    menu = json.load(open(DATA, encoding="utf-8"))
    with SessionLocal() as db:
        branches = _branches(db)
        if prices_only:
            _menu(db, branches, menu, prices_only=True)
            db.commit()
            print("Precios de referencia re-aplicados.")
            return
        already = db.execute(select(func.count(Product.id))).scalar()
        _staff(db)
        products = _menu(db, branches, menu)
        ings = _ingredients_and_recipes(db, products)
        if not already:
            _initial_stock(db, branches, ings, products)
        db.commit()
        print(f"Listo: {len(branches)} sucursales, {len(products)} platillos, {len(ings)} insumos, "
              f"{len(RECIPES)} recetas, {len(STAFF)} usuarios de demo.")


if __name__ == "__main__":
    main()
