#!/usr/bin/env bash
set -euo pipefail

ORIGINAL_REF="$(git branch --show-current)"

echo "== Rodada 1: main, esperado APROVADO =="
docker compose down -v && docker compose up -d --build --wait
python3 -m evals.runner.gate --baseline evals/baselines/v1-baseline.json && echo "OK: aprovado" || { echo "FALHA: deveria aprovar"; exit 1; }

echo "== Rodada 2: app da v1-baseline, esperado REPROVADO =="
docker compose down -v
git checkout --no-overlay v1-baseline -- app
docker compose up -d --build --wait
if python3 -m evals.runner.gate --baseline evals/baselines/v1-baseline.json; then
  echo "FALHA: deveria reprovar"; git checkout --no-overlay "$ORIGINAL_REF" -- app; exit 1
fi
echo "OK: reprovado como esperado"
git checkout --no-overlay "$ORIGINAL_REF" -- app

echo "== Rodada 3: app parado, esperado REPROVADO por erro de avaliador =="
docker compose down -v && docker compose up -d --build --wait
docker compose stop app
if python3 -m evals.runner.gate --baseline evals/baselines/v1-baseline.json; then
  echo "FALHA: deveria reprovar por erro"; exit 1
fi
echo "OK: reprovado por erro de avaliador"
docker compose up -d --build --wait
