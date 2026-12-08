#!/bin/sh
set -eu

repo_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out_file=$(mktemp)
trap 'rm -f "$out_file"' EXIT

cc -std=c11 -Wall -Wextra -Werror -Wno-unused-parameter \
    -I"$repo_dir/tests/stubs" \
    -I"$repo_dir/firmware/include" \
    "$repo_dir/tests/test_routine_commands.c" -o "$out_file"

"$out_file"
