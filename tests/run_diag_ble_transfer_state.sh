#!/bin/sh
set -eu
repo_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out_file=$(mktemp)
trap 'rm -f "$out_file"' EXIT
cc -std=c11 -Wall -Wextra -Werror -Wno-unused-function -Wno-unused-variable \
    -DCONFIG_JOYA_DIAG_HISTORY=1 \
    -DCONFIG_JOYA_DIAG_BLE=1 -DCONFIG_JOYA_DIAG_CAPACITY=16 \
    -DCONFIG_JOYA_DIAG_REPORT_MAX_RECORDS=10 \
    -I"$repo_dir/tests/diag_ble_stubs" -I"$repo_dir/tests/stubs" \
    -I"$repo_dir/firmware/include" "$repo_dir/tests/test_diag_ble_transfer_state.c" \
    "$repo_dir/firmware/src/diag_history.c" -o "$out_file"
"$out_file"
