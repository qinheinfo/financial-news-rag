#!/usr/bin/env bash
# One-time setup: Python venv, Kafka and Ollama binaries. Safe to re-run.
# Needs: Java 17+, curl, zstd, and uv or python3.12.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/env.sh"
mkdir -p "$LOCAL_DIR/downloads"
cd "$LOCAL_DIR/downloads"

if [ ! -x "$ROOT/.venv/bin/python" ]; then
    if command -v uv >/dev/null; then uv venv --python 3.12 "$ROOT/.venv"
    else python3.12 -m venv "$ROOT/.venv"; fi
fi
if command -v uv >/dev/null; then
    uv pip install --python "$ROOT/.venv/bin/python" -r "$ROOT/requirements-rag.txt"
else
    "$ROOT/.venv/bin/python" -m pip install -r "$ROOT/requirements-rag.txt"
fi

if [ ! -d "$KAFKA_HOME" ]; then
    tgz="kafka_2.13-$KAFKA_VERSION.tgz"
    url="https://archive.apache.org/dist/kafka/$KAFKA_VERSION/$tgz"
    curl -fL -C - -o "$tgz" "$url"
    # Apache's .sha512 is "name: HEX HEX ..." wrapped over several lines
    want="$(curl -fsSL "$url.sha512" | tr -d ' \n' | sed 's/^.*://' | tr 'A-F' 'a-f')"
    echo "$want  $tgz" | sha512sum -c -
    tar -xzf "$tgz" -C "$LOCAL_DIR"
    rm "$tgz"
fi

if [ ! -x "$OLLAMA_HOME_DIR/bin/ollama" ]; then
    pkg="ollama-linux-amd64.tar.zst"
    url="https://github.com/ollama/ollama/releases/download/$OLLAMA_VERSION"
    curl -fL -C - -o "$pkg" "$url/$pkg"
    want="$(curl -fsSL "$url/sha256sum.txt" | awk -v f="$pkg" '{n=$2; sub(/^[*]?(\.\/)?/,"",n)} n==f {print $1}')"
    echo "$want  $pkg" | sha256sum -c -
    mkdir -p "$OLLAMA_HOME_DIR"
    # CUDA libraries are large and useless without an NVIDIA GPU
    exclude=(); command -v nvidia-smi >/dev/null || exclude=(--exclude='*cuda*')
    tar --zstd "${exclude[@]}" -xf "$pkg" -C "$OLLAMA_HOME_DIR"
    rm "$pkg"
fi
echo "Setup done. Next: start-kafka.sh, start-chroma.sh, start-ollama.sh, then pull-models.sh"
