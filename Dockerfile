FROM python:3.12-slim
WORKDIR /wiki
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY requirements-api.txt .
RUN python -m pip install --no-cache-dir -r requirements-api.txt
COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
