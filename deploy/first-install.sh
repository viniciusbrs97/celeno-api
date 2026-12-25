#!/usr/bin/env bash
# The first install on the server, run once by the server's user (not root): sudo asks for the password once.
#   - Two Postgres roles, each owning its database (celeno for the API, celeno_kratos for Kratos), with random
#     passwords that are never printed: they go straight into .env and kratos/.env (mode 600).
#   - linger: this user's services (deploy/*.service) start at boot, with no one logged in.
# Usage, from the celeno-api checkout: bash deploy/first-install.sh https://celeno.example.com
set -euo pipefail
cd "$(dirname "$0")/.."
front=${1:?usage: bash deploy/first-install.sh https://celeno.<domain>}

if [ -e .env ] || [ -e kratos/.env ]; then
  echo '.env or kratos/.env already exist: nothing done' >&2
  exit 1
fi
api_password=$(openssl rand -hex 24)
kratos_password=$(openssl rand -hex 24)

# The passwords go to psql through stdin, never in a command line.
(cd /tmp && sudo -u postgres psql -v ON_ERROR_STOP=1 -q) <<SQL
CREATE ROLE celeno LOGIN PASSWORD '$api_password';
CREATE ROLE celeno_kratos LOGIN PASSWORD '$kratos_password';
CREATE DATABASE celeno OWNER celeno;
CREATE DATABASE celeno_kratos OWNER celeno_kratos;
SQL
sudo loginctl enable-linger "$USER"

umask 077
cat > .env <<ENV
DATABASE_URL=postgresql+asyncpg://celeno:$api_password@127.0.0.1:5432/celeno
ENVIRONMENT=prod
SESSION_COOKIE_SECURE=true
SHOW_DOCS=false
CORS_ORIGINS=$front
FRONT_URL=$front
SERVICE_TOKEN=$(openssl rand -hex 32)
KRATOS_PUBLIC_URL=http://127.0.0.1:4443
KRATOS_ADMIN_URL=http://127.0.0.1:4444
ENV
cat > kratos/.env <<ENV
DSN=postgres://celeno_kratos:$kratos_password@127.0.0.1:5432/celeno_kratos?sslmode=disable
SECRETS_COOKIE=$(openssl rand -hex 16)
SECRETS_CIPHER=$(openssl rand -hex 16)
COURIER_SMTP_CONNECTION_URI=smtp://localhost:1025/?disable_starttls=true
ENV
echo 'done: roles and databases created, .env and kratos/.env written (600), linger on'
