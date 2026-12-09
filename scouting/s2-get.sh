#!/bin/sh
# s2-get.sh <run dir> <url> <out> [late] — one Semantic Scholar GET for a
# scouting run.
#
# Every pillar agent of a run calls Semantic Scholar through this script, so
# the calls queue behind one lock in the run directory and the 3 s spacing
# holds across the whole run rather than per agent. The calls are
# unauthenticated, so they share one pool with every other such client and
# a 429 can arrive at any spacing: the script backs off while holding the
# lock, which holds the run's other agents back too. Each attempt is a line
# of `<run dir>/s2.log` (`<epoch> <status> <url>`), and a call that ends
# without a 200 adds `<epoch> FAIL <url>` — the counts the master puts in
# the commit body.
#
# A call makes four attempts, backing off 5, 15 and 30 s; `late` makes one,
# for the single late retry the caller gives a failed pin — five attempts
# per pin in all, the second spell minutes after the first.
#
# An <out> already holding a body is the run's cache: the call is skipped.
# Exit 0 with the body in <out>; 1 when the last attempt is not a 200 (no
# <out> is left); 75 when the queue held the call past 420 s, which the
# caller retries once before it counts the call as failed.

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
