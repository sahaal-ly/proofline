#!/bin/sh
# Creates .env, or adds secrets that are missing from it. Existing values are never changed.
set -eu
cd "$(dirname "$0")/.."
umask 077
[ -e .env ] || cp .env.example .env
for key in POSTGRES_PASSWORD PROOFLINE_APP_DB_PASSWORD PROOFLINE_SIGNING_KEY PROOFLINE_ENCRYPTION_KEY; do
  if ! grep -q "^${key}=." .env; then
    value=$(openssl rand -hex 32)
    grep -v "^${key}=" .env > .env.tmp || true
    printf '%s=%s\n' "$key" "$value" >> .env.tmp
    mv .env.tmp .env
    echo "Added ${key} to .env"
  fi
done
