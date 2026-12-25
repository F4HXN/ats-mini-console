#!/bin/sh
# Construire les paquets complets, sans rien à installer sur le PC d'arrivée :
#   ./paquets/construire.sh dossier-de-sortie [linux|windows]       (les deux par défaut, en même temps)
# Demande Docker. RAPIDE=1 : installateur Windows peu compressé, pour les essais.
set -eu
ICI=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p "$1/outils"; SORTIE=$(readlink -f "$1")
python3 - "$ICI/outils.lock.json" "$SORTIE/outils" <<'PY'
import concurrent.futures as cf, hashlib, json, pathlib, sys, urllib.request
def un(item):
    nom, o = item
    p = pathlib.Path(sys.argv[2]) / nom
    if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != o['sha256']:
        d = urllib.request.urlopen(urllib.request.Request(o['url'], headers={'User-Agent': 'curl/8'}), timeout=300).read()
        if hashlib.sha256(d).hexdigest() != o['sha256']: raise SystemExit('Empreinte incorrecte : ' + nom)
        p.write_bytes(d)
list(cf.ThreadPoolExecutor(4).map(un, json.load(open(sys.argv[1])).items()))
PY
un() {
  docker build -q -t "ats-mini-console-$1" -f "$ICI/Dockerfile.$1" "$ICI" >/dev/null
  docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -e RAPIDE -v "$ICI/..:/source:ro" -v "$SORTIE:/sortie" \
    "ats-mini-console-$1" python3 "/source/paquets/assembler_$1.py"
}
case ${2:-tout} in
  linux|windows) un "$2" ;;
  tout) un linux & l=$!; un windows & w=$!; wait $l; wait $w ;;
esac
cd "$SORTIE"; sha256sum ATS-Mini-Console-*.AppImage ats-mini-console_*.deb ATS-Mini-Console-*-Setup.exe 2>/dev/null | tee empreintes-sha256.txt
