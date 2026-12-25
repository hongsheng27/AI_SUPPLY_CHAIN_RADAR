# Build from the repo root: the code imports itself as `backend.app`.
FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

# Before the code, so a code change does not reinstall every package.
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY alembic.ini ./
COPY backend backend

# Mapping runs write their trace files to outputs/.
RUN useradd --create-home app && mkdir outputs && chown app outputs
USER app

EXPOSE 8010
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8010"]
