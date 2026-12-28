"""できあがったRDFを読み直して検査し、件数を docs/data/stats.json と docs/void.ttl に書く。
usage: python 06_check.py <repo_dir>      (pyoxigraph, rdflib が必要)
"""
import collections, datetime, gzip, html, json, pathlib, sys, urllib.parse
import pyoxigraph as ox, rdflib
from rdflib import OWL, RDF, RDFS, SKOS, URIRef

BASE = "https://realcdh.github.io/kanjigo-lod/"
KG = rdflib.Namespace(BASE + "vocab#")
SETS = {"www.wikidata.org": "http://www.wikidata.org/entity/", "id.ndl.go.jp": "http://id.ndl.go.jp/auth/ndlsh/", "w3id.org": "https://w3id.org/jp-cos/",
        "krdict.korean.go.kr": "https://krdict.korean.go.kr/", "www.edrdg.org": "https://www.edrdg.org/cgi-bin/wwwjdic/"}

PAGES = ("krdict.korean.go.kr", "www.edrdg.org")                # RDFの資源ではなく、ウェブページへのリンク


def vocab_html(R, v):
    """vocab.ttl から語彙のページをつくる"""
    e = lambda x: html.escape(str(x)) if x else ""
    ja = lambda x, *ps: next((o for p in ps for o in v.objects(x, p) if getattr(o, "language", "") == "ja"), "")
    parts = []
    for title, types in (("クラス", [OWL.Class]), ("分類", [KG.MatchType]), ("音読みの終わり方", [KG.TailType]), ("プロパティ", [OWL.ObjectProperty, OWL.DatatypeProperty])):
        rows = "".join(f'<tr id="{x.split("#")[1]}"><td>kg:{x.split("#")[1]}<td>{e(ja(x, SKOS.prefLabel, RDFS.label))}<td>{e(ja(x, SKOS.definition, RDFS.comment))}' for x in sorted({y for t in types for y in v.subjects(RDF.type, t)}))
        parts.append(f"<h2>{title}</h2><div class=tw><table><tr><th>名前<th>意味<th>説明{rows}</table></div>")
    (R / "docs/vocab.html").write_text(f'''<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>語彙 | 日韓漢字語LOD</title><link rel="alternate" type="text/turtle" href="vocab.ttl"><link rel="stylesheet" href="style.css"><header class="bar"><a href="./">日韓漢字語LOD</a><nav><a href="sparql.html">SPARQL</a><a href="vocab.html">語彙</a><a href="./#data">データ</a></nav></header><main><h1>語彙</h1><p>単語の形と意味は<a href="https://www.w3.org/2016/05/ontolex/">OntoLex-Lemon</a>で書き、足りない部分だけを独自に定めました。接頭辞<code>kg:</code>は<code>{BASE}vocab#</code>です。<a href="vocab.ttl">Turtle</a></p>{"".join(parts)}</main></html>''', encoding="utf-8")


def main(repo):
    R = pathlib.Path(repo); g = ox.Store()
    g.bulk_load(gzip.open(R / "docs/data/kanjigo.ttl.gz").read(), format=ox.RdfFormat.TURTLE)
    for f in (R / "docs/k").glob("*.ttl"): ox.Store().load(f.read_bytes(), format=ox.RdfFormat.TURTLE)   # 基準URIなしでも読める(アプリが1ファイルずつ読む)
    n = len(g); s = {"triples": n, "date": datetime.date.today().isoformat()}
    v = rdflib.Graph().parse(R / "docs/vocab.ttl"); defined = {str(x) for x in v.subjects()}
    P = f"PREFIX kg: <{KG}> PREFIX skos: <{SKOS}> "
    num = lambda q: int(next(iter(g.query(P + q)))[0].value)
    subj, inner, used = set(), set(), set(); ext, by = collections.Counter(), collections.Counter()
    for t in g:
        p, o = t.predicate.value, t.object
        subj.add(t.subject.value)
        if p.startswith(KG): used.add(p)
        if not isinstance(o, ox.NamedNode): continue
        if o.value.startswith(KG): used.add(o.value)
        elif o.value.startswith(BASE): inner.add(o.value)
        elif p != str(RDF.type):
            h = urllib.parse.urlsplit(o.value).netloc
            if h in SETS: ext[h] += 1; by[p, h] += 1
    assert used <= defined, used - defined                    # 使った語彙はすべて定義ずみ
    assert inner <= subj, list(inner - subj)[:5]              # 切れた内部URIがない
    s["links"] = dict(ext.most_common()); s["linksBy"] = {p.split("#")[-1].split("/")[-1] + " " + h: c for (p, h), c in by.most_common()}; s["linksTotal"] = sum(ext.values())
    s["linksPage"] = sum(ext[h] for h in PAGES); s["linksRdf"] = s["linksTotal"] - s["linksPage"]
    s["words"] = num("SELECT (COUNT(DISTINCT ?w) AS ?n) { ?w kg:matchType ?x }")
    s["kanji"] = num("SELECT (COUNT(?k) AS ?n) { ?k a kg:Kanji }"); s["gradeKanji"] = num("SELECT (COUNT(?k) AS ?n) { ?k kg:grade ?x }")
    s["soundPairs"] = num("SELECT (COUNT(?k) AS ?n) { ?k a kg:SoundPair }"); s["subjects"] = len(subj)
    s["match"] = {k: num(f"SELECT (COUNT(?w) AS ?n) {{ ?w kg:matchType kg:{k} }}") for k in ("SameWord", "ShiftedMeaning", "NotInJMdict", "NoEquivalent")}
    s["reordered"] = num("SELECT (COUNT(DISTINCT ?w) AS ?n) { ?w kg:reorderedForm ?x }"); s["jmdictEntry"] = num("SELECT (COUNT(DISTINCT ?w) AS ?n) { ?w kg:jmdictEntry ?x }")
    s["soundKanji"] = num("SELECT (COUNT(DISTINCT ?k) AS ?n) { ?k kg:soundPair ?x }")
    s["initialForm"], s["linkingForm"] = (num(f"SELECT (COUNT(DISTINCT ?p) AS ?n) {{ ?p kg:{f}Form ?x }}") for f in ("initial", "linking"))
    s["readable"] = {str(i): num(f"SELECT (COUNT(?w) AS ?n) {{ ?w kg:readableFromGrade {i} }}") for i in range(1, 7)}
    g.load((R / "docs/vocab.ttl").read_bytes(), format=ox.RdfFormat.TURTLE)
    tails = collections.defaultdict(dict)
    for r in g.query(P + 'SELECT ?t ?f (COUNT(?p) AS ?n) { ?p kg:tail/skos:prefLabel ?t ; kg:final ?f } GROUP BY ?t ?f ORDER BY DESC(?n)'):
        tails[r[0].value.replace("で終わる", "")][r[1].value] = int(r[2].value)
    s["tails"] = {k: tails[k] for k in ("ク・キ", "ツ・チ", "ン", "ウ・イ", "そのほか")}
    s["queries"] = {}
    for f in sorted((R / "queries").glob("*.rq")):
        rows = list(g.query(f.read_text(encoding="utf-8"))); assert rows, f
        s["queries"][f.stem] = len(rows); print(f.stem, len(rows), [[x.value for x in r] for r in rows[:10]])
    (R / "docs/data/stats.json").write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    ext = collections.Counter(ext)
    qs = [f.read_text(encoding="utf-8").split("\n", 1) for f in sorted((R / "queries").glob("*.rq"))]
    (R / "docs/data/queries.json").write_text(json.dumps([{"title": a[2:], "text": b.strip()} for a, b in qs], ensure_ascii=False, indent=1), encoding="utf-8")
    vocab_html(R, v)
    ls = "".join(f"""
<{BASE}#to-{h}-{p.split("#")[-1].split("/")[-1]}> a void:Linkset ; void:subjectsTarget <{BASE}#dataset> ; void:objectsTarget <{BASE}#target-{h}> ;
    void:linkPredicate <{p}> ; void:triples {c} .""" for (p, h), c in by.most_common()) + "".join(f"""
<{BASE}#target-{h}> a void:Dataset ; void:uriSpace "{SETS[h]}" .""" for h in ext)
    (R / "docs/void.ttl").write_text(f"""@prefix void: <http://rdfs.org/ns/void#> .
@prefix dcat: <http://www.w3.org/ns/dcat#> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<{BASE}#dataset> a void:Dataset, dcat:Dataset ;
    dct:title "日韓漢字語LOD"@ja, "Japanese-Korean Sino-Lexicon LOD"@en ;
    dct:description "韓国語の漢字語を、日本の漢字・読み・日本語訳と対応させたデータ。"@ja ;
    dct:license <https://creativecommons.org/licenses/by-sa/4.0/> ;
    dct:creator <https://github.com/realcdh> ; dct:publisher <https://github.com/realcdh> ;
    dcat:keyword "漢字"@ja, "漢字語"@ja, "韓国語"@ja, "漢字音"@ja, "Hanja"@en, "Sino-Korean"@en, "Kanji"@en ;
    dct:issued "2026-12-28"^^xsd:date ; dct:accrualPeriodicity <http://publications.europa.eu/resource/authority/frequency/MONTHLY> ;
    dct:modified "{s['date']}"^^xsd:date ;
    dct:source <https://krdict.korean.go.kr/>, <https://www.edrdg.org/>, <https://w3id.org/jp-cos/>, <https://www.wikidata.org/>, <https://id.ndl.go.jp/auth/ndla>, <https://github.com/BYVoid/OpenCC> ;
    void:triples {n} ; void:distinctSubjects {s['subjects']} ;
    void:vocabulary <{BASE}vocab#>, <http://www.w3.org/ns/lemon/ontolex#>, <http://www.w3.org/ns/lemon/lime#>, <http://www.lexinfo.net/ontology/3.0/lexinfo#>, <http://www.w3.org/2004/02/skos/core#> ;
    void:exampleResource <{BASE}k/56F3#w40295> ;
    void:dataDump <{BASE}data/kanjigo.ttl.gz> ;
    dcat:distribution [ a dcat:Distribution ; dcat:downloadURL <{BASE}data/kanjigo.ttl.gz> ; dcat:mediaType <https://www.iana.org/assignments/media-types/text/turtle> ; dcat:compressFormat <https://www.iana.org/assignments/media-types/application/gzip> ],
        [ a dcat:Distribution ; dcat:downloadURL <{BASE}data/kanjigo.csv> ; dcat:mediaType <https://www.iana.org/assignments/media-types/text/csv> ] .
{ls}
""", encoding="utf-8")
    rdflib.Graph().parse(R / "docs/void.ttl")
    print(json.dumps({k: v for k, v in s.items()}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
