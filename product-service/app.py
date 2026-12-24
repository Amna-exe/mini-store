"""product-service: owns the product list and the stock levels."""
import os
import time

from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from prometheus_flask_exporter import PrometheusMetrics
from sqlalchemy import text

db = SQLAlchemy()

SAMPLE_PRODUCTS = [
    {"id": 1, "name": "Laptop", "price": 1200, "stock": 1000},
    {"id": 2, "name": "Headphones", "price": 80, "stock": 1000},
    {"id": 3, "name": "Keyboard", "price": 45, "stock": 1000},
    {"id": 4, "name": "Rare Poster", "price": 15, "stock": 0},
]


class Product(db.Model):
    __tablename__ = "products"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    stock = db.Column(db.Integer, nullable=False)

    def to_dict(self):
        return {"id": self.id, "name": self.name,
                "price": self.price, "stock": self.stock}


def init_db(attempts=30, delay=2):
    """Create the table and sample data, waiting for the database if needed."""
    for attempt in range(1, attempts + 1):
        try:
            db.create_all()
            if db.session.query(Product).count() == 0:
                db.session.add_all(Product(**p) for p in SAMPLE_PRODUCTS)
                db.session.commit()
            return
        except Exception:
            db.session.rollback()
            if attempt == attempts:
                raise
            time.sleep(delay)


def read_quantity():
    body = request.get_json(silent=True)
    quantity = body.get("quantity") if isinstance(body, dict) else None
    return quantity if type(quantity) is int and 1 <= quantity <= 1000 else None


def create_app(database_url=None):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url or os.environ["DATABASE_URL"]
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
    db.init_app(app)
    # Adds /metrics for Prometheus: request counts and response times.
    PrometheusMetrics(app, registry=None if database_url is None else _test_registry())

    @app.get("/health")
    def health():
        return jsonify(status="ok", service="product-service")

    @app.get("/ready")
    def ready():
        try:
            db.session.execute(text("SELECT 1"))
        except Exception:
            return jsonify(status="database unavailable"), 503
        return jsonify(status="ready")

    @app.get("/products")
    def list_products():
        products = Product.query.order_by(Product.id).all()
        return jsonify([p.to_dict() for p in products])

    @app.get("/products/<int:product_id>")
    def get_product(product_id):
        product = db.session.get(Product, product_id)
        if product is None:
            return jsonify(error="Product not found"), 404
        return jsonify(product.to_dict())

    @app.post("/products/<int:product_id>/reserve")
    def reserve(product_id):
        quantity = read_quantity()
        if quantity is None:
            return jsonify(error="Quantity must be between 1 and 1000"), 400
        # One UPDATE, so two orders at once can never oversell the stock.
        changed = Product.query.filter(
            Product.id == product_id, Product.stock >= quantity
        ).update({Product.stock: Product.stock - quantity})
        db.session.commit()
        product = db.session.get(Product, product_id)
        if product is None:
            return jsonify(error="Product not found"), 404
        if not changed:
            return jsonify(error="Not enough stock"), 409
        return jsonify(product.to_dict())

    @app.post("/products/<int:product_id>/release")
    def release(product_id):
        quantity = read_quantity()
        if quantity is None:
            return jsonify(error="Quantity must be between 1 and 1000"), 400
        changed = Product.query.filter(Product.id == product_id).update(
            {Product.stock: Product.stock + quantity})
        db.session.commit()
        if not changed:
            return jsonify(error="Product not found"), 404
        return jsonify(status="released")

    with app.app_context():
        init_db()
    return app


def _test_registry():
    from prometheus_client import CollectorRegistry
    return CollectorRegistry()
