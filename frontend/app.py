"""frontend: the web pages. Gets all its data from the other two services."""
import os

import requests
from flask import Flask, jsonify, redirect, render_template, request, url_for
from prometheus_flask_exporter import PrometheusMetrics

PRODUCT_SERVICE_URL = os.environ.get("PRODUCT_SERVICE_URL", "http://product-service:5001")
ORDER_SERVICE_URL = os.environ.get("ORDER_SERVICE_URL", "http://order-service:5002")
APP_VERSION = os.environ.get("APP_VERSION", "1.0")


def fetch(url):
    """Return the JSON list at url, or None if that service is down."""
    try:
        reply = requests.get(url, timeout=5)
        reply.raise_for_status()
        return reply.json()
    except requests.RequestException:
        return None


def create_app(registry=None):
    app = Flask(__name__)
    # Adds /metrics for Prometheus: request counts and response times.
    PrometheusMetrics(app, registry=registry)

    @app.context_processor
    def add_version():
        return {"version": APP_VERSION}

    @app.get("/health")
    def health():
        return jsonify(status="ok", service="frontend", version=APP_VERSION)

    @app.get("/")
    def home():
        products = fetch(f"{PRODUCT_SERVICE_URL}/products")
        status = 200 if products is not None else 503
        return render_template("index.html", products=products), status

    @app.get("/orders")
    def orders():
        order_list = fetch(f"{ORDER_SERVICE_URL}/orders")
        status = 200 if order_list is not None else 503
        return render_template("orders.html", orders=order_list,
                               placed=request.args.get("placed", type=int)), status

    @app.post("/orders")
    def place_order():
        try:
            order = {"customer": request.form.get("customer", ""),
                     "product_id": int(request.form.get("product_id", "")),
                     "quantity": int(request.form.get("quantity", ""))}
        except ValueError:
            return render_template("error.html", message="Please enter a valid quantity"), 400
        try:
            reply = requests.post(f"{ORDER_SERVICE_URL}/orders", json=order, timeout=10)
            body = reply.json()
        except requests.RequestException:
            return render_template("error.html", message="Order service is unavailable"), 503
        if reply.status_code != 201:
            message = body.get("error", "Order failed")
            return render_template("error.html", message=message), reply.status_code
        return redirect(url_for("orders", placed=body["id"]))

    return app
