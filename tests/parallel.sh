#!/bin/sh
# The whole suite in four parts at once: the same tests as `python -m pytest -q`, sooner.
#   sh tests/parallel.sh            PYTHON=path/to/python to choose the interpreter
# The slow groups get a part each, the other files are dealt into the last two. Exits non-zero when a
# part fails or when a test file is in no part or in two.
set -u
cd "$(dirname "$0")/.." || exit 2
py=${PYTHON:-python}
# ken syncs every ledger row to disk, so on a disk the suite mostly waits: keep the test homes in memory when we can
if [ -z "${TMPDIR:-}" ] && [ -d /dev/shm ] && [ -w /dev/shm ]; then TMPDIR=/dev/shm; export TMPDIR; fi
out=$(mktemp -d) || exit 2
trap 'rm -r "$out"' EXIT
slow='tests/test_properties.py'
heavy='tests/test_disguised_terms.py tests/test_term_matching.py tests/test_performance.py tests/test_damage_sweep.py'
echo "$slow" > "$out/part1"
printf '%s\n' $heavy > "$out/part2"
ls -S tests/test_*.py | grep -vxF -f "$out/part1" -f "$out/part2" > "$out/rest"
awk 'NR % 2' "$out/rest" > "$out/part3"
awk 'NR % 2 == 0' "$out/rest" > "$out/part4"
ls tests/test_*.py | sort > "$out/all"
sort "$out"/part[1-4] > "$out/dealt"
cmp -s "$out/all" "$out/dealt" || { echo "NOT RUN: the parts are not the test files:"; diff "$out/all" "$out/dealt"; exit 2; }
for n in 1 2 3 4; do
    ( nice "$py" -m pytest -q -p no:cacheprovider --basetemp="$out/tmp$n" $(cat "$out/part$n") > "$out/log$n" 2>&1
      echo $? > "$out/code$n" ) &
done
wait
bad=0
for n in 1 2 3 4; do
    code=$(cat "$out/code$n" 2>/dev/null || echo "no exit code")
    if [ "$code" = 0 ]; then echo "part $n: $(tail -1 "$out/log$n")"
    else bad=1; echo "part $n FAILED (exit $code)"; cat "$out/log$n"; fi
done
exit $bad
