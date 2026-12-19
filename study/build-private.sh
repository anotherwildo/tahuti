#!/usr/bin/env bash
# Build and start Tahuti Study, the private edition with your library inside.
#
#   study/build-private.sh [LIBRARY_DIR] [DECK_DIR]
#
# Defaults are William's folders. The image stays on this computer: never
# push it, because it contains your books and deck pictures.
set -euo pipefail
cd "$(dirname "$0")/.."

# The Elements drive mounts in different places; use the first that exists.
if [ -n "${1:-}" ]; then
  LIBRARY_DIR="$1"
else
  LIBRARY_DIR=""
  for d in /mnt/Elements_2/eBooks/Esoteric /run/media/"$USER"/Elements/eBooks/Esoteric; do
    [ -d "$d" ] && { LIBRARY_DIR="$d"; break; }
  done
  LIBRARY_DIR="${LIBRARY_DIR:-/mnt/Elements_2/eBooks/Esoteric}"
fi
DECK_DIR="${2:-$HOME/Downloads/Thoth Tarot Deck Remastered}"
DAY_URL="${THELEMIC_DAY_URL:-https://thelemic-day.anotherwildo.workers.dev}"
IMAGE="tahuti-study:private"
NAME="tahuti-study"
PORT="${PORT:-9393}"

for d in "$LIBRARY_DIR" "$DECK_DIR"; do
  [ -d "$d" ] || { echo "Folder not found: $d" >&2; exit 1; }
done
docker buildx version >/dev/null 2>&1 || {
  echo "This needs Docker's buildx plugin: sudo dnf install docker-buildx-plugin" >&2; exit 1; }

echo "Library: $LIBRARY_DIR"
echo "Deck:    $DECK_DIR"
echo "The first build reads and indexes every book; that can take a while."
# --network host: on Fedora, firewalld often blocks DNS from Docker's build
# containers ("Temporary failure resolving deb.debian.org"); this avoids it.
docker buildx build --load --network host -t "$IMAGE" -f study/Dockerfile \
  --build-context library="$LIBRARY_DIR" \
  --build-context deck="$DECK_DIR" \
  --build-arg THELEMIC_DAY_URL="$DAY_URL" \
  --build-arg DAY_VERSION="${DAY_VERSION:-1}" \
  --build-arg OCR_MODE="${OCR_MODE:-garbled}" \
  .

docker rm -f "$NAME" >/dev/null 2>&1 || true
# On the host's network so it can reach Ollama at 127.0.0.1:11434 for the
# optional AI interpretations, but listening only on 127.0.0.1, so the library
# is still reachable only from this computer.
docker run -d --name "$NAME" --restart unless-stopped --network host \
  -e HOST=127.0.0.1 -e PORT="$PORT" -e OLLAMA_URL="${OLLAMA_URL:-http://127.0.0.1:11434}" \
  -v tahuti-study-data:/data "$IMAGE" >/dev/null
echo "Tahuti Study is running: http://localhost:$PORT"
