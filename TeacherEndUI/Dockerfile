# Hosted copy of the department review app (TeacherEndUI), used by railway.json.
# Build from the repository root: it also needs projectphantom-local, Resources and UIs.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PHANTOM_DATA_DIR=/data
WORKDIR /app
COPY projectphantom-local/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt gunicorn==23.0.0
COPY . .
WORKDIR /app/TeacherEndUI
# One process keeps SQLite writes simple; threads handle several visitors at once.
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-5000} --workers 1 --threads 8 --timeout 120 app:app"]
