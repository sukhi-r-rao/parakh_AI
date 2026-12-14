# Image shared by the API and the workers. Build from the repository root.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/srv/backend:/srv

WORKDIR /srv
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --default-timeout=120 --retries=10 -r requirements.txt

COPY backend ./backend
COPY ml ./ml

RUN useradd --system --uid 10001 parakh
USER parakh
WORKDIR /srv/backend

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
