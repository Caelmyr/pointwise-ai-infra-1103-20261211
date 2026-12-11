#!/usr/bin/env bash
# End-to-end night-shift walkthrough: drift diagnosis -> gated trial tape ->
# frozen mount -> process/modeling desk claims -> reopen and re-query.
set -euo pipefail

cd "$(dirname "$0")/.."
VAULT="$(mktemp -d)"
trap 'rm -rf "$VAULT"' EXIT
W="python3 -m wearreel --vault $VAULT"
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1

echo '== 1. register shelf and the two model runs =='
$W load examples/shelf.json
$W pass rack examples/prior.json
$W pass rack examples/stable.json
$W pass rack examples/mixed.json

echo '== 2. drift diagnosis (expect 1 and -1/4, exact reduced ratios) =='
printf '{"other":"stable"}\n' | $W drift rack prior -
printf '{"other":"mixed"}\n'  | $W drift rack prior -

echo '== 3. sub-threshold request must not occupy a tape or leave a record =='
printf '{"id":"rejected","operator":"night-printer","first":"prior","second":"mixed"}\n' \
  | $W trial rack - || echo "   -> refused as expected"
$W state rack

echo '== 4. print the single sealed trial tape (family-hold strategy) =='
printf '{"id":"night-tape","operator":"night-printer","first":"prior","second":"stable"}\n' \
  | $W trial rack - | tee "$VAULT/tape.json"
DIGEST=$(python3 -c "import json;print(json.load(open('$VAULT/tape.json'))['digest'])")

echo '== 4b. second trial request conflicts; manual print still works =='
printf '{"id":"second","operator":"night-printer","first":"prior","second":"stable"}\n' \
  | $W trial rack - || echo "   -> sealed as expected"
$W print rack examples/manual.json >/dev/null && echo "   -> manual print still available"

echo '== 5. mount the finalized tape, once =='
printf '{"id":"night-slot","reel":"night-tape","station":"microscope","orientation":1,"trim_front":0,"trim_back":0,"reel_digest":"%s"}\n' "$DIGEST" \
  | $W mount rack -

echo '== 6. process desk: deliverable seams are real reads; the rest are refused =='
printf '{"id":"seam-bc","purpose":"seam","recipient":"process-desk","select":["edge-b","edge-c"]}\n' \
  | $W claim rack night-slot -
printf '{"id":"seam-de","purpose":"seam","recipient":"process-desk","select":["edge-d","edge-e"]}\n' \
  | $W claim rack night-slot -
printf '{"id":"seam-ab","purpose":"seam","recipient":"process-desk","select":["edge-a","edge-b"]}\n' \
  | $W claim rack night-slot - || echo "   -> seam a|b not deliverable, no ticket"

echo '== 7. modeling desk: one contiguous window per family, same tape =='
FAM1=$(python3 -c "import json;print(json.load(open('$VAULT/tape.json'))['trial']['families'][0]['id'])")
FAM2=$(python3 -c "import json;print(json.load(open('$VAULT/tape.json'))['trial']['families'][1]['id'])")
FAM3=$(python3 -c "import json;print(json.load(open('$VAULT/tape.json'))['trial']['families'][2]['id'])")
for pair in "fam-one $FAM1" "fam-two $FAM2" "fam-three $FAM3"; do
  set -- $pair
  printf '{"id":"%s","purpose":"family","recipient":"modeling-desk","select":["%s"]}\n' "$1" "$2" \
    | $W claim rack night-slot -
done

echo '== 8. sign one ticket, then reopen the vault and re-query commitments =='
TDIGEST=$(printf '{"id":"seam-bc","purpose":"seam","recipient":"process-desk","select":["edge-b","edge-c"]}\n' \
  | $W preview-claim rack night-slot - >/dev/null; $W receipt rack seam-bc | python3 -c "import json,sys;print(json.load(sys.stdin)['digest'])")
printf '{"recipient":"process-desk","desk":"process-review","digest":"%s"}\n' "$TDIGEST" \
  | $W ack rack seam-bc -
python3 -m wearreel --vault "$VAULT" reel rack night-tape | python3 -c "
import json,sys
rec=json.load(sys.stdin)
c=rec['trial']['commitments']
print('   strategy     :', c['strategy'])
print('   order        :', c['piece_order'])
print('   seams kept   :', c['deliverable']['seams'])
print('   seams lost   :', [r['seam'] for r in c['undeliverable']['seams']])
print('   families kept:', c['deliverable']['families'])"
$W deliveries-csv rack
