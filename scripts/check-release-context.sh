#!/usr/bin/env bash
# Exercise the real Docker ignore rules using empty marker files only.
set -euo pipefail
probe=$(mktemp -d)
trap 'rm -rf "$probe"' EXIT
mkdir -p "$probe/input"
cp .dockerignore "$probe/input/"
for file in .env .git/config .aws/credentials server.key frontend/.npmrc \
  datasets/raw/input.csv datasets/synthetic/held-out.json artifacts/phase8/run.json \
  backend/.venv/bin/python backend/medequiflow/evaluation_fixtures.py \
  frontend/node_modules/example.js frontend/dist/index.html frontend/src/example.test.ts \
  frontend/e2e/visual/darwin/example.png .github/workflows/ci.yml \
  datasets/synthetic/development.json; do
  mkdir -p "$probe/input/$(dirname "$file")"
  touch "$probe/input/$file"
done
docker build --output "type=local,dest=$probe/output" -f - "$probe/input" <<'DOCKER'
FROM scratch
COPY . /
DOCKER
test "$(cd "$probe/output" && find . -type f)" = "./datasets/synthetic/development.json"
test "$(git ls-files -- datasets artifacts)" = "datasets/synthetic/development.json"
