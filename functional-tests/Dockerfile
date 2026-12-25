FROM python:3.13-slim

WORKDIR /tests
RUN pip install --no-cache-dir pytest==9.2.0 selenium==4.55.0
COPY . .

ENV PYTHONDONTWRITEBYTECODE=1
CMD ["pytest", "-v", "-p", "no:cacheprovider", "--junitxml=/reports/results.xml"]
