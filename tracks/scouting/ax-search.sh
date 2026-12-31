#!/bin/sh
usage="usage: ax-search.sh naming|about <text> <since YYYY-MM-DD> <out.tsv>"

[ $# = 4 ] || { echo "$usage" >&2; exit 2; }
mode=$1 text=$2 since=$3 out=$4
case "$mode" in
  naming) strategy=keyword ;;
  about) strategy=embedding ;;
  *) echo "$usage" >&2; exit 2 ;;
esac

body=$(mktemp)
trap 'rm -f "$body"' EXIT
for wait in 0 5 15 30; do
  sleep "$wait"
  code=$(curl -sS --max-time 30 -G "https://api.alphaxiv.org/search/v2/paper/discover/$strategy" \
    --data-urlencode "q=$text" -d prioritize=default -d "publishedAfter=$since" \
    -o "$body" -w '%{http_code}')
  case "$code" in 429 | 5?? | 000) ;; *) break ;; esac
done
[ "$code" = 200 ] || { echo "alphaxiv: HTTP $code" >&2; exit 1; }

# The keyword index ignores case, so `naming` keeps only the papers that spell the name as given.
jq -r --arg mode "$mode" --arg name "$text" '
  ($name | gsub("(?<c>[][\\\\.*+?(){}|^$])"; "\\\(.c)")) as $n
  | .[]
  | select(.paperId | test("^[0-9]{4}\\.[0-9]{5}(v[0-9]+)?$"))
  | select($mode == "about" or
      ([.title, .abstract, .snippets[]?.snippet] | map(. // "" | gsub("\\s+"; " "))
       | any(test("(^|[^A-Za-z0-9])" + $n + "($|[^A-Za-z0-9])"))))
  | [(.paperId | sub("v[0-9]+$"; "")), (.publicationDate // "")[:10], .title]
  | @tsv' "$body" >"$out"
