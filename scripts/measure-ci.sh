#!/usr/bin/env bash
# The browser test for measurement, on this site with its switch on in a test build (the charity's
# family/MEASUREMENT.md, "Tests"; docs/DECISIONS.md, 59). CI's "measurement" job runs it; so can a maintainer:
#
#   (cd web && npm ci && npm run build) && bash scripts/measure-ci.sh
#
# It finishes the draft of the measurement privacy notice in the build only (the site refuses to start with the
# switch on while the notice still says NNNNNNN or "(draft"), starts the site on a made-up tag with no record
# loaded, and runs scripts/measure-check.mjs against the privacy notice and the home page: nothing goes to Google
# before "Accept", the two buttons look the same, "Reject" stores only the choice, and withdrawing deletes Google's
# cookies. The site sends its own content security policy here, with the kit's hosts added as it would be on the
# server, so the test also shows that the policy lets the tag load after "Accept" and not before. The test answers
# every request to Google itself, so nothing leaves this computer. Needs Node 22 and Playwright with Chromium.
# Nothing in the repository is changed: web/dist is the build's own folder, and the notice is put back as built.
set -euo pipefail
cd "$(dirname "$0")/.."
PORT="${MEASURE_PORT:-8021}"
notice=web/dist/privacy-measurement.html
[[ -f "$notice" ]] || { echo "no $notice: build the pages first (cd web && npm ci && npm run build)" >&2; exit 2; }
cp "$notice" "$notice.as-built"
data="$(mktemp -d)"
cleanup() {
  [[ -n "${server:-}" ]] && kill "$server" 2>/dev/null || true
  mv -f "$notice.as-built" "$notice"
  rm -rf "$data"
}
trap cleanup EXIT
sed -i -e 's/NNNNNNN/1234567/g' -e 's/ (draft, for when measurement is turned on)//' "$notice"

# Started from the environment's own program where there is one: a site left running under `uv run` holds uv's
# cache, and a CI job then waits on it at its end.
serve=(uv run councils)
[[ -x .venv/bin/councils ]] && serve=(.venv/bin/councils)
COUNCILS_DATA_DIR="$data" COUNCILS_ADS_MEASUREMENT=1 COUNCILS_ADS_TAG=AW-123456789 \
  "${serve[@]}" serve --host 127.0.0.1 --port "$PORT" >"$data/serve.log" 2>&1 &
server=$!
for _ in $(seq 1 60); do
  curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null 2>&1 && break
  kill -0 "$server" 2>/dev/null || { cat "$data/serve.log" >&2; exit 1; }
  sleep 1
done
curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null || { cat "$data/serve.log" >&2; exit 1; }
# the switch is on: the page carries the kit's script, and the policy names the tag's host
curl -fsS "http://127.0.0.1:$PORT/privacy" | grep -q '/family/measure.js' \
  || { echo "measurement is not on: /privacy does not load the kit's measure.js" >&2; exit 1; }
curl -fsSI "http://127.0.0.1:$PORT/privacy" | grep -i '^content-security-policy:' | grep -q 'https://www.googletagmanager.com' \
  || { echo "the site's content security policy does not name the Google tag's host" >&2; exit 1; }

# The family kit's blocks for the notices (web/privacy; docs/DECISIONS.md, 61) reach a reader only inside a notice:
# the build copied none of them, and none is at an address of its own. The measurement set says "charity number
# NNNNNNN" until the charity is registered.
[[ ! -e web/dist/privacy ]] || { echo "the build copied web/privacy into web/dist" >&2; exit 1; }
for file in VERSION privacy.json controller.html measurement/controller.html measurement/measurement.html; do
  code="$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/privacy/$file")"
  [[ "$code" == 404 ]] || { echo "/privacy/$file is served ($code): the kit's blocks must not be" >&2; exit 1; }
done

failed=0
for page in /privacy /; do
  node scripts/measure-check.mjs "http://127.0.0.1:$PORT$page" || failed=1
  echo
done
exit "$failed"
