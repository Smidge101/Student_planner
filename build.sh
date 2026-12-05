#!/usr/bin/env bash
# Render runs this on every deploy (see render.yaml). Stops at the first error.
set -o errexit

pip install -r requirements.txt

# Build the React app into frontend/dist, which Django serves.
(cd frontend && npm ci && npm run build)

cd backend
python manage.py collectstatic --no-input   # admin CSS/JS into staticfiles/
python manage.py migrate --no-input
python manage.py createcachetable           # shared cache for login rate limits
python manage.py ensure_admin               # your admin account, from env vars
