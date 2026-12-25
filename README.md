# Mini Store

A small microservices app used to demonstrate a CI/CD pipeline with Jenkins,
Docker, Kubernetes, Prometheus and Grafana.

| Service | Port | Job |
|---|---|---|
| frontend | 5000 | Web pages. Calls the other two services. |
| product-service | 5001 | Products and stock |
| order-service | 5002 | Orders. Calls product-service to reserve stock. |
| postgres | 5432 | Database |

Every service has `/health` and `/metrics`. The two that use the database also have `/ready`.

## Run it

    docker compose up -d --build

Then open port 5000. Stop it and delete its data with `docker compose down -v`.

## Run the unit tests for one service

    docker run --rm -v "$PWD/product-service:/src:ro" python:3.13-slim \
      sh -c "cp -r /src /app && cd /app && pip install -q -r requirements-dev.txt && pytest"
Built automatically by Jenkins.
new info
