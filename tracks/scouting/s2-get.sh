#!/bin/sh
# One lock per run dir spaces every agent's calls; backoff sleeps while holding it on purpose.
# The scout prompt counts `FAIL` lines of `s2.log`.

case "$#:${4-}" in 3: | 4:late) ;; *) echo "usage: s2-get.sh <run dir> <url> <out> [late]" >&2; exit 2 ;; esac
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
