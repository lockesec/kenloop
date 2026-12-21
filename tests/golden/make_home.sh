#!/bin/sh
# Build a golden home: the data directory one release of ken writes, frozen for the tests that replay
# it with the current code (tests/test_golden_homes.py). Run once per release, from the repository:
#
#     sh tests/golden/make_home.sh v0.2.0          # any git ref; writes tests/golden/v0.2.0/
#     sh tests/golden/make_home.sh 54860a7 v0.2.0  # a ref with no tag, and the name to file it under
#
# It runs that ref's own source (git archive, stdlib only, no install) over a fixed script of write
# commands touching every ledger, on fixed days, with no network. A command the ref does not have
# yet fails and is recorded, not fatal: MANIFEST lists every command with its exit code, so the test
# knows what that release wrote.
set -eu
REF=${1:?usage: make_home.sh REF [NAME]}
NAME=${2:-$REF}
REPO=$(cd "$(dirname "$0")/../.." && pwd)
OUT="$REPO/tests/golden/$NAME"
[ -e "$OUT" ] && { echo "make_home: $OUT exists; a golden home is written once" >&2; exit 1; }
WORK=$(mktemp -d)
SRC="$WORK/src"
mkdir -p "$SRC"
git -C "$REPO" archive "$REF" src | tar -x -C "$SRC"
HOME_DIR=/tmp/kenloop-golden-home         # a fixed path, so nothing stored can name the work dir
[ -e "$HOME_DIR" ] && { echo "make_home: $HOME_DIR exists; remove it first" >&2; exit 1; }
MANIFEST="$WORK/MANIFEST"
DAY=2030-01-06

ken() {
    set +e
    env -i PATH=/usr/bin:/bin HOME="$WORK/fakehome" LC_ALL=C.UTF-8 TZ=UTC \
        KENLOOP_HOME="$HOME_DIR" KENLOOP_TODAY="$DAY" PYTHONPATH="$SRC/src" PYTHONDONTWRITEBYTECODE=1 \
        http_proxy=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 \
        python3 -m kenloop "$@" >/dev/null 2>&1
    echo "$? $DAY ken $*" | sed "s|$WORK|WORK|g" >> "$MANIFEST"
    set -e
}

ken init
cat > "$HOME_DIR/facts.md" <<'EOF'
# Facts

## Held
- Python
- Linux
EOF
mkdir -p "$HOME_DIR/resumes"
printf 'Python, Linux and Kubernetes.\n' > "$HOME_DIR/resumes/resume.md"
printf 'We need Python, Linux and Kubernetes.\n' > "$WORK/posting.txt"

ken plan alpha --goal "how packets find their way"
cat > "$HOME_DIR/topics/alpha/syllabus.md" <<'EOF'
# alpha

## Path

0. **net** — packets and addresses
1. **routing** — how a path is chosen

## Concepts
- net :: packets :: what a packet carries :: same:packets
- net :: addresses :: how a host is named :: before:net:packets
- routing :: tables :: how a router picks the next hop :: depth:mechanism
- routing :: headers :: the fields a router reads :: part-of:routing:tables
- net :: dns :: how a name becomes an address
EOF
ken sync alpha
ken bank alpha net:packets --q "What does a packet carry?" --a "a header and a payload" --ref "notes"
ken place alpha --rung 0 --result pass --probe "what is a packet?" --answer "a chunk of data with a header"
ken place alpha --rung 1 --result miss --probe "how is a route chosen?" --answer "not sure"
ken record alpha net:packets ok --confidence high --qtype recall
ken record alpha net:addresses partial --hint-depth 1 --qtype applied --etype term-confusion
ken record alpha routing:tables miss --mode predict --before "the shortest cable wins"
ken taught alpha routing:tables --note "longest prefix match"
ken record alpha routing:headers ok --lookup
ken mark alpha net:addresses fuzzy --why "mixed up names and numbers"
ken focus alpha --why "golden home"
ken note alpha "asked about subnet masks"
ken gap alpha routing:tables "skipped the prefix-length step" --kind step
ken recall alpha routing:tables --listed "headers"
ken propose alpha 1 --why "rung 0 passed"
ken propose alpha --verdict agree
ken trail alpha net:addresses --why "started from a DNS question"
ken ask "Why does DNS use UDP?"
ken rung q1 alpha "net :: datagrams :: a packet sent without a connection"
ken scout alpha net:packets "net :: fragments :: a packet split in transit" --why "MTU came up"
ken branch alpha net:packets "net :: checksums :: how corruption is caught" --by learner
ken close alpha --three "packets carry headers" --three "addresses come first" --three "routes use prefixes" --fuzzy "masks" --perceived "ok" --idea net:packets --chunks 3 --acts 2

DAY=2030-01-13
ken record alpha net:packets ok --confidence med --qtype applied
ken regrade alpha net:addresses ok --why "the answer was right" --by tutor --on 2030-01-06
ken plan beta --goal "the same ideas, seen from security"
cat > "$HOME_DIR/topics/beta/syllabus.md" <<'EOF'
# beta

## Concepts
- wire :: packets :: what a packet carries, for a defender :: same:packets
- wire :: spoofing :: forging a source address
EOF
ken sync beta
ken link alpha/net:packets beta/wire:packets --rel related --by learner --why "the same idea"
ken record beta wire:spoofing partial
ken move alpha routing:headers beta --domain wire
sed -i 's/^- net :: packets :: what a packet carries :: same:packets$/- net :: packet basics :: what a packet carries :: same:packets/' "$HOME_DIR/topics/alpha/syllabus.md"
ken rename alpha net:packets net:packet-basics
ken settings alpha --intent understand --depth mechanism

ken plan gamma --goal "an exam" --career
cat > "$HOME_DIR/topics/gamma/syllabus.md" <<'EOF'
# gamma

## Concepts
- linux :: permissions :: who may read, write and run a file
EOF
ken sync gamma
ken cert exam-date gamma --set 2030-06-01
ken cert assessment gamma --source "vendor practice" --area linux=70 --overall 70
ken record gamma linux:permissions ok
ken jobs promote alpha net:dns --why "used at work"
ken jobs intake --company Acme --role "Site reliability engineer" --jd "$WORK/posting.txt"
ken jobs check acme-site-reliability-engineer
ken jobs upskill
ken explore new "How a router learns a route" --kind paper --source "doi:10.0000/example" --explored "how routes spread" --question "what stops a loop?" --hole "read the metric as distance"
ken explore stuck 1 "a route is a rumour with a cost"
ken explore pair alpha/net:addresses alpha/net:dns
ken explore bridge 1 beta/wire:spoofing --mapping "both rest on trusting what a neighbour says" --distance near
ken explore used 1 landed
ken rebuild alpha --check

mkdir -p "$OUT"
cp -a "$HOME_DIR/." "$OUT/"
cp "$MANIFEST" "$OUT/MANIFEST"
if grep -rlF "$WORK" "$OUT" >/dev/null 2>&1; then
    echo "make_home: the home names the work dir $WORK; refusing to keep it" >&2
    exit 1
fi
echo "wrote $OUT ($(grep -vc '^0 ' "$OUT/MANIFEST") of $(wc -l < "$OUT/MANIFEST") commands failed on $REF; see MANIFEST)"
echo "remove $HOME_DIR and $WORK when done"
