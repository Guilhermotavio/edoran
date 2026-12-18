#!/usr/bin/env bash
# Publica o vault como site no GitHub Pages (rodar uma vez só).
set -e
cd "$(dirname "$0")/.."

command -v git >/dev/null || sudo pacman -S --needed git
command -v gh  >/dev/null || sudo pacman -S --needed github-cli

# Login no GitHub (abre o navegador). "workflow" permite enviar o arquivo de publicação.
if gh auth status >/dev/null 2>&1; then
  gh auth refresh -h github.com -s workflow
else
  gh auth login -h github.com --web --git-protocol https -s workflow
fi
gh auth setup-git

USUARIO="$(gh api user -q .login)"

[ -d .git ] || git init -b main
git config user.email >/dev/null || git config user.email "${USUARIO}@users.noreply.github.com"
git config user.name  >/dev/null || git config user.name "${USUARIO}"

git add -A
git commit -m "Primeira versão do site da campanha" || true

if ! git remote get-url origin >/dev/null 2>&1; then
  if gh repo view "${USUARIO}/edoran" >/dev/null 2>&1; then
    git remote add origin "https://github.com/${USUARIO}/edoran.git"
  else
    gh repo create edoran --public --source=. --remote=origin
  fi
fi

# Liga o GitHub Pages usando o GitHub Actions
gh api -X POST "repos/${USUARIO}/edoran/pages" -f build_type=workflow >/dev/null 2>&1 \
  || gh api -X PUT "repos/${USUARIO}/edoran/pages" -f build_type=workflow >/dev/null 2>&1 || true

git push -u origin main

echo
echo "Pronto! Em uns 2 minutos o site estará em:"
echo "  https://$(echo "$USUARIO" | tr 'A-Z' 'a-z').github.io/edoran"
echo "Acompanhe a publicação em: https://github.com/${USUARIO}/edoran/actions"
