"""外部データへのリンクを集める。結果は表記とURIの対応だけを保存する。
usage: python -I 03_links.py <aligned.json> <cs-items.ttl.gz> <out.json>
"""
import gzip, json, re, sys, time, urllib.parse, urllib.request

WD = "https://query.wikidata.org/sparql"


def ask(url, q, tries=5):
    for i in range(tries):
        try:
            r = urllib.request.Request(url, urllib.parse.urlencode({"query": q}).encode(),
                                       {"Accept": "application/sparql-results+json", "User-Agent": "lod-link-builder/1.0"})
            d = json.loads(urllib.request.urlopen(r, timeout=120).read())
            return [{k: v["value"] for k, v in b.items()} for b in d["results"]["bindings"]]
        except Exception as e:
            print("retry", url, repr(e)[:120], file=sys.stderr); time.sleep(5 * (i + 1))
    raise SystemExit("gave up " + url)


def lit(s, lang=""):
    return json.dumps(s, ensure_ascii=False) + (("@" + lang) if lang else "")


def chunks(xs, n):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def main(src, cos, dst):
    d = json.load(open(src, encoding="utf-8"))
    out = {}
    # 学習指導要領LOD: 学年別漢字配当表の1字ごとの項目(2017年告示)
    t = gzip.open(cos, "rt", encoding="utf-8").read()
    out["cos"] = {m[2]: m[1] for m in re.finditer(r"<(https://w3id\.org/jp-cos/82100[0-9]+)> a [^\n]+\n[^\n]+\n  schema:description '''(.)'''", t)}
    print("学習指導要領LOD", len(out["cos"]), flush=True)
    # Wikidata: 漢字の項目
    chars = sorted(d["chars"]); k = {}
    for c in chunks(chars, 300):
        for b in ask(WD, "SELECT DISTINCT ?i ?c WHERE { VALUES ?c {%s} ?i wdt:P487 ?c ; wdt:P31 ?t . VALUES ?t { wd:Q17300291 wd:Q53764782 } }" % " ".join(map(lit, c))):
            k.setdefault(b["c"], []).append(b["i"])
    out["wdChar"] = k; print("Wikidata 漢字", len(k), flush=True)
    # Wikidata: 語彙素
    for lang, q in (("ja", "Q5287"), ("ko", "Q9176")):
        lx = {}
        for b in ask(WD, "SELECT ?l ?m WHERE { ?l dct:language wd:%s ; wikibase:lemma ?m . }" % q):
            lx.setdefault(b["m"], []).append(b["l"])
        lx = {k: v for k, v in lx.items() if re.search("[가-힣]" if lang == "ko" else "[^\x00-\x7f]", k)}  # 英字だけの見出しなど、照合に使わないものを除く
        out["lex_" + lang] = lx; print("語彙素", lang, len(lx), flush=True)
    # Wikidata: 韓国語版と日本語版の記事名が両方とも一致する項目だけ
    pairs = sorted({(w["form"], w["ja"]) for w in d["words"]}); it = {}
    for c in chunks(pairs, 250):
        for b in ask(WD, """SELECT ?i ?k ?j WHERE { VALUES (?k ?j) {%s}
          ?a schema:name ?k ; schema:isPartOf <https://ko.wikipedia.org/> ; schema:about ?i .
          ?b schema:name ?j ; schema:isPartOf <https://ja.wikipedia.org/> ; schema:about ?i .
          FILTER NOT EXISTS { ?i wdt:P31 wd:Q4167410 } }""" % " ".join("(%s %s)" % (lit(x, "ko"), lit(y, "ja")) for x, y in c)):
            it[b["k"] + "|" + b["j"]] = b["i"]
    out["wdItem"] = it; print("Wikidata 項目", len(it), flush=True)
    # Web NDL Authorities: 国立国会図書館件名標目。同じ表記でも読みがちがえば別の件名なので(声明はショウミョウ)、読みも残す
    nd = {}
    for c in chunks(sorted({w["ja"] for w in d["words"] if w["kind"] == "same"}), 200):
        for b in ask("https://id.ndl.go.jp/auth/ndla/sparql", """SELECT DISTINCT ?s ?l ?r WHERE { VALUES ?l {%s} ?s <http://www.w3.org/2000/01/rdf-schema#label> ?l ;
          <http://www.w3.org/2008/05/skos-xl#prefLabel> ?x . ?x <http://ndl.go.jp/dcndl/terms/transcription> ?r .
          FILTER(STRSTARTS(STR(?s),'http://id.ndl.go.jp/auth/ndlsh/') && LCASE(LANG(?r)) = 'ja-kana') }""" % " ".join(map(lit, c))):
            nd.setdefault(b["l"], []).append([b["s"], b["r"]])
        time.sleep(.5)
    out["ndlsh"] = nd; print("NDLSH", len(nd), flush=True)
    json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main(*sys.argv[1:4])
