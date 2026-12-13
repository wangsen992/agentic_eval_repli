#!/bin/sh
set -eu
cd -P "$(dirname "$0")/.."
export CAMOUFOX_INSTALL_DIR="$PWD/.runtime/browser"
cli=./node_modules/.bin/camoufox-cli
ready() {
  [ -x "$cli" ] && node --input-type=module -e '
    import { launchPath } from "camoufox-js/dist/pkgman.js";
    import { accessSync, constants } from "node:fs";
    accessSync(launchPath(), constants.X_OK);
  ' >/dev/null 2>&1
}
case ${1:-} in
  --check) ready; exit $? ;;
  '') ;;
  *) echo 'Usage: setup.sh [--check]' >&2; exit 2 ;;
esac
if ready; then exit 0; fi
command -v npm >/dev/null && node -e 'const [m,n]=process.versions.node.split(".").map(Number); process.exit(+(m<20 || (m===20 && n<10)))' || {
  echo 'Install Node.js >=20.10 and npm, then retry.' >&2; exit 1;
}
mkdir -p .runtime
mkdir .runtime/setup.lock 2>/dev/null || {
  echo 'Setup is locked. Wait for it to finish; remove .runtime/setup.lock only if no setup is running.' >&2; exit 1;
}
trap 'rmdir .runtime/setup.lock' EXIT
trap 'exit 1' HUP INT TERM
npm ci --no-audit --no-fund
"$cli" install
ready
