FROM python:3.13-slim

WORKDIR /app

# Copied first so Docker can reuse this layer when only the code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Run as a normal user instead of root.
RUN useradd --uid 1000 --no-create-home appuser
USER 1000

EXPOSE 5000
CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "8", "--access-logfile", "-", "app:create_app()"]
