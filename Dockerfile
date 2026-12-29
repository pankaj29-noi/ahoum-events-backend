FROM python:3.12-slim AS app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-runtime.txt .
RUN pip install --no-cache-dir -r requirements-runtime.txt && useradd --create-home --uid 10001 app && chown app:app /app
COPY --chown=app:app . .
RUN su app -s /bin/sh -c 'python manage.py collectstatic --noinput'
EXPOSE 8000
CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-2} --access-logfile -"]

FROM app AS development
RUN pip install --no-cache-dir -r requirements.txt
USER app

FROM app AS production
ENV DJANGO_SETTINGS_MODULE=config.settings.production
USER app
