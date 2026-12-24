#!/usr/bin/env bash
# Notas do Pomar OS (o Notas do macOS). Idempotente.
#   /usr/local/bin/macbook-notas                                   o app (macbook-notas --nota-rapida: Nota Rápida)
#   /usr/local/share/applications/macbook-notas.desktop
#   /usr/local/share/icons/hicolor/scalable/apps/macbook-notas.svg o ícone (desenho próprio)
# Os dados de cada usuário ficam em ~/.local/share/pomar/notas (não são apagados ao remover).
# Uso (root): instalar.sh [usuário]        instalar.sh --remover
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd)
[ "$(id -u)" = 0 ] || { echo "ERRO: execute como root" >&2; exit 1; }
APPS=/usr/local/share/applications
ICO=/usr/local/share/icons/hicolor/scalable/apps
if [ "${1:-}" = --remover ]; then
  rm -f /usr/local/share/pomar/cantos/acoes.d/notas.json /usr/local/bin/macbook-notas "$APPS/macbook-notas.desktop" "$ICO/macbook-notas.svg"
  update-desktop-database "$APPS" 2>/dev/null || true
  echo "notas: removido (os dados dos usuários ficam)"; exit 0
fi
install -Dm755 "$AQUI/notas.py" /usr/local/bin/macbook-notas
install -Dm644 "$AQUI/macbook-notas.desktop" "$APPS/macbook-notas.desktop"
install -Dm644 "$AQUI/macbook-notas.svg" "$ICO/macbook-notas.svg"
install -Dm644 "$AQUI/cantos-nota-rapida.json" /usr/local/share/pomar/cantos/acoes.d/notas.json  # Cantos Ativos ▸ Nota Rápida
python3 -m py_compile /usr/local/bin/macbook-notas
rm -rf /usr/local/bin/__pycache__
gtk-update-icon-cache -q /usr/local/share/icons/hicolor 2>/dev/null || true
update-desktop-database "$APPS" 2>/dev/null || true
echo "notas: instalado"
