#!/bin/sh
# Start the experiment's local model service in an empty mount and PID namespace.
set -eu
: "${OLLAMA_MODELS:=/usr/share/ollama/.ollama/models}"
model_store=$(realpath "$OLLAMA_MODELS")
export OLLAMA_MODELS=/models OLLAMA_NO_CLOUD=1
exec bwrap --die-with-parent --unshare-pid --unshare-ipc --unshare-uts \
  --ro-bind "$model_store" /models --ro-bind /usr /usr --ro-bind /lib /lib --ro-bind /lib64 /lib64 \
  --symlink usr/bin /bin --ro-bind /etc /etc --ro-bind /sys /sys --dev-bind /dev /dev --proc /proc \
  --tmpfs /tmp --dir "$HOME" --chdir /tmp --new-session \
  -- /usr/local/bin/ollama serve
