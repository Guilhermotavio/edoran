#!/usr/bin/env bash
# Envia as mudanças do vault para o site.
set -e
cd "$(dirname "$0")/.."
git add -A
if git diff --cached --quiet; then
  echo "Nada mudou desde a última publicação."
  exit 0
fi
git commit -m "Atualização $(date '+%d/%m/%Y %H:%M')"
git push
echo "Enviado! O site atualiza em uns 2 minutos."
