
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "ecommerce_web.db"

engine = create_engine(
    f"sqlite:///{DB_PATH.as_posix()}",
    connect_args={"check_same_thread": False}
)

app = FastAPI(title="E-Commerce Revenue Analyzer")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


with engine.begin() as conn:
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_number TEXT NOT NULL UNIQUE,
            customer TEXT NOT NULL,
            product TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            unit_price REAL NOT NULL CHECK(unit_price >= 0),
            unit_cost REAL NOT NULL CHECK(unit_cost >= 0),
            status TEXT NOT NULL DEFAULT 'Completed'
        )
    """))


class OrderInput(BaseModel):
    order_number: str = Field(min_length=1, max_length=50)
    customer: str = Field(min_length=1, max_length=100)
    product: str = Field(min_length=1, max_length=100)
    quantity: int = Field(gt=0)
    unit_price: float = Field(ge=0)
    unit_cost: float = Field(ge=0)
    status: str = "Completed"


@app.get("/api/health")
def health():
    return {"status": "ok", "message": "Backend is running"}


@app.get("/api/orders")
def get_orders():
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT * FROM orders ORDER BY id DESC")
        ).mappings().all()
        return [dict(row) for row in rows]


@app.post("/api/orders")
def add_order(order: OrderInput):
    try:
        with engine.begin() as conn:
            result = conn.execute(text("""
                INSERT INTO orders
                (order_number, customer, product, quantity,
                 unit_price, unit_cost, status)
                VALUES
                (:order_number, :customer, :product, :quantity,
                 :unit_price, :unit_cost, :status)
            """), order.model_dump())

            new_id = result.lastrowid

        return {"message": "Order added successfully", "id": new_id}
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail="Could not add order. Check for a duplicate order number."
        ) from exc


@app.put("/api/orders/{order_id}")
def update_order(order_id: int, order: OrderInput):
    with engine.begin() as conn:
        result = conn.execute(text("""
            UPDATE orders SET
                order_number = :order_number,
                customer = :customer,
                product = :product,
                quantity = :quantity,
                unit_price = :unit_price,
                unit_cost = :unit_cost,
                status = :status
            WHERE id = :id
        """), {**order.model_dump(), "id": order_id})

        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Order not found")

    return {"message": "Order updated successfully"}


@app.delete("/api/orders/{order_id}")
def delete_order(order_id: int):
    with engine.begin() as conn:
        result = conn.execute(
            text("DELETE FROM orders WHERE id = :id"),
            {"id": order_id}
        )

        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Order not found")

    return {"message": "Order deleted successfully"}


@app.get("/api/analytics")
def get_analytics():
    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT
                COALESCE(SUM(
                    CASE WHEN status = 'Completed'
                    THEN quantity * unit_price ELSE 0 END
                ), 0) AS revenue,
                COALESCE(SUM(
                    CASE WHEN status = 'Completed'
                    THEN quantity * (unit_price - unit_cost)
                    ELSE 0 END
                ), 0) AS contribution,
                COUNT(*) AS total_orders
            FROM orders
        """)).mappings().one()

        return dict(result)

app.mount(
    "/",
    StaticFiles(directory=str(BASE_DIR / "static"), html=True),
    name="static"
)
