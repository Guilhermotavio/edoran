#!/usr/bin/env bash
# Envia as mudanças do vault para o site e traz as notas geradas pelo GitHub.
set -e
cd "$(dirname "$0")/.."
git add -A
if ! git diff --cached --quiet; then
  git commit -m "Atualização $(date '+%d/%m/%Y %H:%M')"
fi
if ! git pull --rebase --autostash; then
  echo "Conflito ao juntar com a versão do GitHub. Me chame (Claude) para resolver."
  exit 1
fi
if [ -z "$(git log origin/main..HEAD --oneline)" ]; then
  echo "Nada novo para enviar. O vault já está igual ao GitHub."
  exit 0
fi
git push
echo "Enviado! O site atualiza em uns 2 minutos."
