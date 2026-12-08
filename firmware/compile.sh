#!/bin/bash
set -e
cd "$(dirname "$0")"

if [ ! -f "${JOYA_SIGNING_KEY:-}" ]; then
    echo "Clave de firma no configurada o inexistente." >&2
    exit 1
fi

west build -d build_joya -b joya_nrf52/nrf52832 . --sysbuild -- \
    -DSB_CONFIG_BOOT_SIGNATURE_KEY_FILE="\"$JOYA_SIGNING_KEY\""