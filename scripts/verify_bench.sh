#!/usr/bin/env bash
# Independent verification bench over HTTP: reverse mount, asymmetric trim,
# actual read-head claim of edge-b, then the full forgery matrix after restart.
set -euo pipefail

cd "$(dirname "$0")/.."
VAULT="$(mktemp -d)"
trap 'rm -rf "$VAULT"' EXIT
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
PORT=22517

python3 -m wearreel --vault "$VAULT" serve --port "$PORT" >"$VAULT/server.log" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null || true; rm -rf "$VAULT"' EXIT
for _ in $(seq 1 50); do
  curl -sf "http://127.0.0.1:$PORT/healthz" >/dev/null && break
  sleep 0.1
done
B="http://127.0.0.1:$PORT/shelves/rack"
ROOT="http://127.0.0.1:$PORT/shelves"
post() { curl -sS -o "$VAULT/out.json" -w '%{http_code}' -H 'Content-Type: application/json' -d "@$2" "$B$1"; }
show() { echo "   HTTP $1 -> $(cat "$VAULT/out.json")"; }

echo '== 1. independent bench: shelf, qualified a..f tape, reverse mount =='
curl -sS -X POST -H 'Content-Type: application/json' -d @examples/shelf.json "$ROOT" >/dev/null
cp examples/manual.json "$VAULT/tape.json"
python3 - "$VAULT/tape.json" <<'PY'
import json,sys
doc=json.load(open(sys.argv[1])); doc['id']='verify-tape'
json.dump(doc,open(sys.argv[1],'w'))
PY
code=$(post /print "$VAULT/tape.json"); show "$code" "$VAULT/tape.json"; test "$code" = 201
DIGEST=$(python3 -c "import json;print(json.load(open('$VAULT/out.json'))['digest'])")
cat >"$VAULT/mount.json" <<JSON
{"id":"acceptance","reel":"verify-tape","station":"verify-bench",
 "orientation":-1,"trim_front":1,"trim_back":0,"reel_digest":"$DIGEST"}
JSON
code=$(post /mount "$VAULT/mount.json"); show "$code" "$VAULT/mount.json"; test "$code" = 201

echo '== 2. head reads physical [9,11) as [26,25]; over-trimming is refused =='
cat >"$VAULT/read.json" <<'JSON'
{"start":9,"end":11}
JSON
code=$(post /mount-read/acceptance "$VAULT/read.json"); show "$code" "$VAULT/read.json"; test "$code" = 200
python3 -c "import json;assert json.load(open('$VAULT/out.json'))['values']==[26,25]"
cat >"$VAULT/badtrim.json" <<JSON
{"id":"bad","reel":"verify-tape","station":"verify-bench",
 "orientation":-1,"trim_front":3,"trim_back":0,"reel_digest":"$DIGEST"}
JSON
code=$(post /mount "$VAULT/badtrim.json"); show "$code" "$VAULT/badtrim.json"; test "$code" = 400

echo '== 3. claim edge-b from the real entry point and acknowledge =='
cat >"$VAULT/claim.json" <<'JSON'
{"id":"edge-b-ticket","purpose":"piece","recipient":"inspector","select":["edge-b"]}
JSON
code=$(post /claim/acceptance "$VAULT/claim.json"); show "$code" "$VAULT/claim.json"; test "$code" = 201
python3 - "$VAULT/out.json" <<'PY'
import json,sys
r=json.load(open(sys.argv[1]))
assert r['reading']['native']==[4,6], r
assert r['reading']['physical']==[9,11], r
assert r['reading']['values']==[25,26], r
print('   native [4,6), physical [9,11), restored grays [25,26]')
PY
TDIGEST=$(python3 -c "import json;print(json.load(open('$VAULT/out.json'))['digest'])")
cat >"$VAULT/ack.json" <<JSON
{"recipient":"inspector","desk":"verify-desk","digest":"$TDIGEST"}
JSON
code=$(post /ack/edge-b-ticket "$VAULT/ack.json"); show "$code" "$VAULT/ack.json"; test "$code" = 201

echo '== 4. restart the service and read the original ticket back =='
kill $PID; wait $PID 2>/dev/null || true
python3 -m wearreel --vault "$VAULT" serve --port "$PORT" >"$VAULT/server2.log" 2>&1 &
PID=$!
for _ in $(seq 1 50); do
  curl -sf "http://127.0.0.1:$PORT/healthz" >/dev/null && break
  sleep 0.1
done
curl -sS "$B/receipt/edge-b-ticket" | tee "$VAULT/re-read.json"
python3 -c "
import json
r=json.load(open('$VAULT/re-read.json'))
assert r['reading']['values']==[25,26] and r['reading']['physical']==[9,11]"

echo '== 5. forgery matrix: bad digest, foreign recipient, re-claim, duplicate ack =='
cat >"$VAULT/bad-digest.json" <<JSON
{"recipient":"inspector","desk":"verify-desk","digest":"$(python3 -c 'print("0"*64)')"}
JSON
code=$(post /ack/edge-b-ticket "$VAULT/bad-digest.json"); show "$code" "$VAULT/bad-digest.json"; test "$code" = 400
cat >"$VAULT/foreign.json" <<JSON
{"recipient":"intruder","desk":"verify-desk","digest":"$TDIGEST"}
JSON
code=$(post /ack/edge-b-ticket "$VAULT/foreign.json"); show "$code" "$VAULT/foreign.json"; test "$code" = 400
code=$(post /claim/acceptance "$VAULT/claim.json"); show "$code" "$VAULT/claim.json"; test "$code" = 409
code=$(post /ack/edge-b-ticket "$VAULT/ack.json"); show "$code" "$VAULT/ack.json"; test "$code" = 409

echo '== 6. source check proves no neighbor gray was signed as edge-b =='
curl -sS "$B/source-check/edge-b-ticket" \
  | python3 -c "import json,sys;r=json.load(sys.stdin);assert r['difference_count']==0;print('   source-check:',r)"
echo 'ALL VERIFICATION CHECKS PASSED'
