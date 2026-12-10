FROM docker.arvancloud.ir/python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt /app/
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . /app/

RUN chmod +x /app/docker-entrypoint.sh && \
    mkdir -p /app/data /app/media /app/staticfiles && \
    DJANGO_DEBUG=False python manage.py collectstatic --noinput

EXPOSE 8002

ENTRYPOINT ["/app/docker-entrypoint.sh"]
