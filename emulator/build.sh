#!/usr/bin/env bash
set -euo pipefail
build_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
docker build --pull=false \
  --build-context emulator-tools="${HARMONY_CLT:-$HOME/command-line-tools}/emulator" \
  --tag harmony-emulator:26.0.0-ubuntu22.04-vnc \
  --build-arg "EMULATOR_UID=$(id -u)" \
  --build-arg "EMULATOR_GID=$(id -g)" \
  "$build_dir"
