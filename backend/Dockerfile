FROM python:3.12-slim AS runtime

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

FROM runtime AS migration

COPY requirements-migrate.txt ./requirements-migrate.txt
RUN pip install --no-cache-dir -r requirements-migrate.txt

COPY alembic.ini ./alembic.ini
COPY migrations ./migrations
