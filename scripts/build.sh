#!/bin/sh
# 元データの取得から検査までをまとめて実行する。
# usage: sh scripts/build.sh [--links]
#   --links  外部リンク(data/links.json)も取り直す。数十分かかる
# KRDICT=番号  韓国語基礎辞典のダウンロード番号(省略すると2026年12月版)
set -eu
cd "$(dirname "$0")/.."
mkdir -p raw work data
get() { [ -s "raw/$1" ] || { curl -fL --retry 5 --retry-all-errors -A "Mozilla/5.0" -o "raw/$1.part" "$2" && mv "raw/$1.part" "raw/$1"; }; }
get krdict_json.zip "https://krdict.korean.go.kr/dicBatchDownload?seq=${KRDICT:-226}"
get JMdict_e.gz https://www.edrdg.org/pub/Nihongo/JMdict_e.gz
get kanjidic2.xml.gz https://www.edrdg.org/kanjidic/kanjidic2.xml.gz
get JPShinjitaiCharacters.txt https://raw.githubusercontent.com/BYVoid/OpenCC/master/data/dictionary/JPShinjitaiCharacters.txt
get cs-items.ttl.gz https://jp-cos.github.io/cs-items-20220830.ttl.gz

[ -d work/venv ] || { python3 -m venv work/venv && work/venv/bin/pip install -q -r scripts/requirements.txt; }
py=work/venv/bin/python
$py scripts/01_extract_krdict.py raw/krdict_json.zip work/krdict.jsonl
$py scripts/02_align.py work/krdict.jsonl raw/JPShinjitaiCharacters.txt raw/kanjidic2.xml.gz raw/JMdict_e.gz data/corrections.csv work/aligned.json
if [ "${1:-}" = --links ]; then $py scripts/03_links.py work/aligned.json raw/cs-items.ttl.gz data/links.json || echo "一部の相手先に接続できず、取得できた分だけを使います" >&2; fi
$py scripts/04_sound.py work/aligned.json work/sound.json
$py scripts/05_build.py work/aligned.json data/links.json work/sound.json .
$py scripts/06_check.py .
$py scripts/07_shacl.py .
