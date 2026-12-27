#!/bin/sh
# One lock per run dir spaces every agent's calls; backoff sleeps while holding it on purpose.

usage="usage: s2-get.sh <run dir> <url> <out> [late] | s2-get.sh tally <run dir>"

if [ "$#:${1-}" = 2:tally ]; then
  [ -s "$2/s2.log" ] || { echo "S2: no calls"; exit 0; }
  awk '$2 == "FAIL" { last[$3] = "FAIL"; next }
       { a++; last[$3] = $2 } $2 == 429 { r++ }
       END { for (u in last) if (last[u] == "FAIL") f++
             printf "S2: %d attempts, %d HTTP 429, %d failed\n", a, r, f }' "$2/s2.log"
  exit 0
fi

case "$#:${4-}" in 3: | 4:late) ;; *) echo "$usage" >&2; exit 2 ;; esac
run=$1 url=$2 out=$3
waits="0 5 15 30"; [ "${4-}" = late ] && waits=0

exec 9>"$run/s2.lock"
flock -w 420 9 || { echo "s2: queued past 420 s" >&2; exit 75; }
[ -s "$out" ] && exit 0 # another agent fetched it while this call queued

code=000
for wait in $waits; do
  sleep "$wait"
  code=$(curl -sS --max-time 30 -o "$out" -w '%{http_code}' "$url")
  echo "$(date +%s) $code $url" >>"$run/s2.log"
  case "$code" in 429 | 5?? | 000) ;; *) break ;; esac
done
sleep 3

[ "$code" = 200 ] && exit 0
echo "$(date +%s) FAIL $url" >>"$run/s2.log"
rm -f "$out"
echo "s2: HTTP $code" >&2
exit 1
