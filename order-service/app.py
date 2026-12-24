"""order-service: saves orders. Calls product-service to reserve stock."""
import os
import time

import requests
from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from prometheus_flask_exporter import PrometheusMetrics
from sqlalchemy import text

db = SQLAlchemy()
PRODUCT_SERVICE_URL = os.environ.get("PRODUCT_SERVICE_URL", "http://product-service:5001")


class Order(db.Model):
    __tablename__ = "orders"
    id = db.Column(db.Integer, primary_key=True)
    customer = db.Column(db.String(100), nullable=False)
    product_id = db.Column(db.Integer, nullable=False)
    product_name = db.Column(db.String(100), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    total = db.Column(db.Integer, nullable=False)

    def to_dict(self):
        return {"id": self.id, "customer": self.customer,
                "product_id": self.product_id, "product_name": self.product_name,
                "quantity": self.quantity, "total": self.total}


def init_db(attempts=30, delay=2):
    """Create the table, waiting for the database if needed."""
    for attempt in range(1, attempts + 1):
        try:
            db.create_all()
            return
        except Exception:
            if attempt == attempts:
                raise
            time.sleep(delay)


def create_app(database_url=None):
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url or os.environ["DATABASE_URL"]
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
    db.init_app(app)
    # Adds /metrics for Prometheus: request counts and response times.
    PrometheusMetrics(app, registry=None if database_url is None else _test_registry())

    @app.get("/health")
    def health():
        return jsonify(status="ok", service="order-service")

    @app.get("/ready")
    def ready():
        try:
            db.session.execute(text("SELECT 1"))
        except Exception:
            return jsonify(status="database unavailable"), 503
        return jsonify(status="ready")

    @app.get("/orders")
    def list_orders():
        orders = Order.query.order_by(Order.id.desc()).limit(20).all()
        return jsonify([o.to_dict() for o in orders])

    @app.post("/orders")
    def create_order():
        body = request.get_json(silent=True)
        body = body if isinstance(body, dict) else {}
        customer = body.get("customer")
        customer = customer.strip() if isinstance(customer, str) else ""
        product_id, quantity = body.get("product_id"), body.get("quantity")
        if not customer or len(customer) > 100:
            return jsonify(error="Customer name is required"), 400
        if type(product_id) is not int or type(quantity) is not int:
            return jsonify(error="Product and quantity must be numbers"), 400

        # Step 1: ask product-service to reserve the stock.
        product_url = f"{PRODUCT_SERVICE_URL}/products/{product_id}"
        try:
            reply = requests.post(f"{product_url}/reserve",
                                  json={"quantity": quantity}, timeout=5)
            product = reply.json()
        except requests.RequestException:
            return jsonify(error="Product service is unavailable"), 503
        if reply.status_code != 200:
            return jsonify(error=product.get("error", "Order failed")), reply.status_code

        # Step 2: save the order. If that fails, give the stock back.
        order = Order(customer=customer, product_id=product_id,
                      product_name=product["name"], quantity=quantity,
                      total=product["price"] * quantity)
        try:
            db.session.add(order)
            db.session.commit()
        except Exception:
            db.session.rollback()
            try:
                requests.post(f"{product_url}/release",
                              json={"quantity": quantity}, timeout=5)
            except requests.RequestException:
                app.logger.error("Could not release stock for product %s", product_id)
            return jsonify(error="Could not save the order"), 500
        return jsonify(order.to_dict()), 201

    with app.app_context():
        init_db()
    return app


def _test_registry():
    from prometheus_client import CollectorRegistry
    return CollectorRegistry()
