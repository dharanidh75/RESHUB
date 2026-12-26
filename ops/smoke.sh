#!/bin/sh
# Only on a clean, disposable Actions runner. No cloud credentials.
set -eu
test "${GITHUB_ACTIONS:-}" = true
test ! -e backend/.env
export COMPOSE_PROJECT_NAME="smoke${GITHUB_RUN_ID}"
export RESHUB_ENV=development
export VITE_API_URL=http://localhost:8000 VITE_FIREBASE_API_KEY=fixture
export VITE_FIREBASE_AUTH_DOMAIN=example.invalid VITE_FIREBASE_PROJECT_ID=fixture
export VITE_FIREBASE_STORAGE_BUCKET=fixture VITE_FIREBASE_MESSAGING_SENDER_ID=123 VITE_FIREBASE_APP_ID=fixture
tmp=$(mktemp -d)
export COMPOSE_FILE="docker-compose.yml:$tmp/db.yml"
cat > "$tmp/db.yml" <<'YAML'
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_HOST_AUTH_METHOD: trust
    command: ["postgres", "-c", "listen_addresses="]
    volumes:
      - socket:/var/run/postgresql
    healthcheck:
      test: ["CMD", "pg_isready", "-U", "postgres"]
      interval: 2s
      retries: 30
  backend:
    volumes:
      - socket:/var/run/postgresql
volumes:
  socket:
YAML
echo 'DATABASE_URL=postgresql://postgres@/postgres?host=/var/run/postgresql' > backend/.env
cleanup() {
    docker compose logs --tail 40 backend
    docker compose down -v
    rm -f backend/.env
}
trap cleanup EXIT
docker compose build
docker compose up -d --wait db
docker compose run --rm backend python -m scripts.prepare_db
docker compose up -d --wait --wait-timeout 150
curl -fsS http://localhost:8000/ready | grep ready
curl -fsS http://localhost/health | grep ok
docker compose exec -T backend sh -c 'echo fixture > /data/uploads/sentinel'
docker compose stop backend
db() { docker compose exec -T db "$@"; }
db pg_dump -U postgres -Fc postgres > "$tmp/db.dump"
db createdb -U postgres recovered
db pg_restore -U postgres -d recovered --exit-on-error < "$tmp/db.dump"
test "$(db psql -U postgres -d recovered -Atc 'SELECT version_num FROM alembic_version')" = "$(db psql -U postgres -Atc 'SELECT version_num FROM alembic_version')"
docker compose up -d --force-recreate --wait --wait-timeout 150 backend
docker compose exec -T backend grep fixture /data/uploads/sentinel
