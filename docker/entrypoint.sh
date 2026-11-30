#!/bin/sh
# web:     apply migrations, then serve the app with gunicorn on port 8000
# cleanup: delete expired exams, outputs and sessions every few minutes
# other:   run the given command (e.g. "python manage.py shell")
set -eu

case "${1:-web}" in
  web)
    python manage.py migrate --noinput
    exec gunicorn pdfnum.wsgi \
      --bind 0.0.0.0:8000 \
      --worker-class gthread \
      --workers "${GUNICORN_WORKERS:-2}" \
      --threads "${GUNICORN_THREADS:-8}" \
      --timeout "${GUNICORN_TIMEOUT:-120}" \
      --graceful-timeout 60 \
      --access-logfile -
    ;;
  cleanup)
    # The healthcheck (docker/healthcheck.py) reads the role and the heartbeat:
    # this container is healthy while cleanup runs keep succeeding.
    run_dir="${PDFNUM_RUN_DIR:-/run/pdfnum}"
    echo cleanup > "$run_dir/role"
    while true; do
      if python manage.py cleanup; then
        touch "$run_dir/cleanup-heartbeat"
      else
        echo "cleanup failed; retrying in the next round" >&2
      fi
      sleep "${PDFNUM_CLEANUP_INTERVAL:-300}"
    done
    ;;
  *)
    exec "$@"
    ;;
esac
