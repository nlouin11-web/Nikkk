#!/bin/bash
# CC0 MakeHuman data used by human.py. Usage: fetch_assets.sh <dir>; then export ASSETS=<dir>
set -e; mkdir -p "$1"; cd "$1"
curl -sSL "$(curl -s https://registry.npmjs.org/ara3d-data/latest | python3 -c 'import json,sys;print(json.load(sys.stdin)["dist"]["tarball"])')" -o ara.tgz
mkdir -p npm_ara3d-data anny; tar xzf ara.tgz -C npm_ara3d-data
pip download --no-deps -d . anny==0.6.2; python3 -I -m zipfile -e anny-0.6.2-py3-none-any.whl anny
