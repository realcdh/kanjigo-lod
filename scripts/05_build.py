"""RDF(Turtle)、CSV、URIごとのHTML/Turtle、メタデータをつくる。
usage: python 05_build.py <aligned.json> <links.json> <sound.json> <repo_dir>
       python 05_build.py            規則の試験だけを行う
"""
import collections, csv, datetime, gzip, html, json, pathlib, shutil, sys, urllib.parse

BASE = "https://realcdh.github.io/kanjigo-lod/"
PREFIX = f"""@prefix kg: <{BASE}vocab#> .
@prefix k: <{BASE}k/> .
@prefix ontolex: <http://www.w3.org/ns/lemon/ontolex#> .
@prefix lime: <http://www.w3.org/ns/lemon/lime#> .
@prefix lexinfo: <http://www.lexinfo.net/ontology/3.0/lexinfo#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix wd: <http://www.wikidata.org/entity/> .

"""
POS = {"명사": "noun", "동사": "verb", "형용사": "adjective", "부사": "adverb", "관형사": "adnominalAdjective", "수사": "numeral", "대명사": "pronoun", "감탄사": "interjection", "조사": "particle"}
LEVEL = {"초급": "初級", "중급": "中級", "고급": "上級"}
KIND = {"same": ("SameWord", "同じ語"), "shifted": ("ShiftedMeaning", "訳語がちがう語"), "koreanOnly": ("NotInJMdict", "JMdictにない漢字語"), "noEquivalent": ("NoEquivalent", "訳語なし")}
TAIL = {"ク・キ": "TailK", "ツ・チ": "TailT", "ン": "TailN", "ウ・イ": "TailLong", "その他": "TailOpen"}

FORM = {"initial": "語頭では", "linking": "사이시옷がつくと"}
FINAL = ["", *"ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"]


def q(s, lang=""):
    return json.dumps(s, ensure_ascii=False) + (("@" + lang) if lang else "")


def tail(on):
    if len(on) > 1 and on[-1] in "クキ": return "ク・キ"
    if len(on) > 1 and on[-1] in "ツチ": return "ツ・チ"
    if on[-1] == "ン": return "ン"
    if len(on) > 1 and on[-1] in "ウイ": return "ウ・イ"
    return "その他"


def kata(s):
    """読みを比べるための形。かたかなにし、空白と「・」を除き、ヂ・ヅをジ・ズにそろえる"""
    s = "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in s if c not in " \u3000・")
    return s.replace("ヂ", "ジ").replace("ヅ", "ズ")


def ndl(w, L):
    """件名標目は、表記と読みがどちらも同じものだけにつなぐ(声明「せいめい」を仏教音楽の声明「ショウミョウ」につながない)"""
    if w["kind"] != "same" or not w["reading"]: return []
    return sorted({u for u, r in L["ndlsh"].get(w["ja"], []) if kata(r) == kata(w["reading"])})


def jmdict(w):
    """JMdict の公開検索のアドレス。見出しにある表記で引く"""
    return "https://www.edrdg.org/cgi-bin/wwwjdic/wwwjdic?1MUJ" + urllib.parse.quote(w["jmkey"]) if w["jmkey"] else ""


def cp(c):
    return "%04X" % ord(c)


def stmt(s, po):
    return s + " " + " ;\n    ".join(f"{p} {o}" for p, o in po) + " .\n"


def word_ttl(w, L):
    u = f"<{BASE}k/{cp(w['ja'][0])}#w{w['id']}>"
    po = [("a", "ontolex:MultiwordExpression" if w["unit"] == "구" else "ontolex:Word"),
          ("rdfs:label", q(w["form"], "ko")), ("lime:language", '"ko"'),
          ("ontolex:canonicalForm", f"<{BASE}k/{cp(w['ja'][0])}#f{w['id']}>"),
          ("kg:japaneseForm", q(w["show"], "ja")), ("kg:matchType", "kg:" + KIND[w["kind"]][0]),
          ("kg:character", ", ".join(f"<{BASE}k/{cp(c)}#kanji>" for c in dict.fromkeys(w["ja"])))]
    if w["rev"]: po.append(("kg:reorderedForm", q(w["rev"], "ja")))
    if w["reading"]: po.append(("kg:japaneseReading", q(w["reading"], "ja-Hira")))
    if w["pos"] in POS: po.append(("lexinfo:partOfSpeech", "lexinfo:" + POS[w["pos"]]))
    if w["level"] in LEVEL: po.append(("kg:level", q(LEVEL[w["level"]], "ja")))
    if w["grade"] <= 6: po.append(("kg:readableFromGrade", str(w["grade"])))
    po.append(("dct:source", f"<https://krdict.korean.go.kr/jpn/dicSearch/SearchView?ParaWordNo={w['id']}>"))
    if w["jmkey"]: po += [("rdfs:seeAlso", f"<{jmdict(w)}>"), ("kg:jmdictEntry", ", ".join(q(x) for x in w["jm"]))]
    if w["kind"] == "same":
        i = L["wdItem"].get(w["form"] + "|" + w["ja"])
        if i: po.append(("ontolex:denotes", "wd:" + i.rsplit("/", 1)[1]))
    if nd := ndl(w, L): po.append(("dct:subject", ", ".join(f"<{u}>" for u in nd)))
    if w["ko1"]: po.append(("kg:koreanLexeme", "wd:" + w["ko1"].rsplit("/", 1)[1]))
    lj = L["lex_ja"].get(w["ja"], [])
    if len(lj) == 1 and w["jm"]: po.append(("kg:japaneseLexeme", "wd:" + lj[0].rsplit("/", 1)[1]))
    out = [stmt("", [])[:0]]
    sen = []
    for n, (s, eq) in enumerate(zip(w["senses"], w["eq"]), 1):
        su = f"<{BASE}k/{cp(w['ja'][0])}#s{w['id']}-{n}>"
        sp = [("a", "ontolex:LexicalSense")]
        if s["ja"] and s["ja"][1]: sp.append(("skos:definition", q(s["ja"][1].strip(), "ja")))
        e = list(dict.fromkeys(x or k for k, x in eq))
        if e: sp.append(("kg:japaneseEquivalent", ", ".join(q(x, "ja") for x in e)))
        if s["en"] and s["en"].strip(): sp.append(("kg:englishEquivalent", q(s["en"].strip(), "en")))
        sen.append((su, sp))
    po.append(("ontolex:sense", ", ".join(u for u, _ in sen)))
    out = [stmt(u, po)]
    fp = [("a", "ontolex:Form"), ("ontolex:writtenRep", q(w["form"], "ko") + ", " + q(w["hanja"], "ko-Hani"))]
    if w["pron"]: fp.append(("ontolex:phoneticRep", q(w["pron"][0], "ko-Hang")))
    out.append(stmt(f"<{BASE}k/{cp(w['ja'][0])}#f{w['id']}>", fp))
    return "".join(out + [stmt(*x) for x in sen])


def kanji_ttl(c, info, L, pairs, trad):
    u = f"<{BASE}k/{cp(c)}#kanji>"
    po = [("a", "kg:Kanji"), ("rdfs:label", q(c, "ja"))]
    if trad: po.append(("kg:koreanForm", ", ".join(q(t, "ko-Hani") for t in trad)))
    if 1 <= info["grade"] <= 6: po.append(("kg:grade", str(info["grade"])))
    if c in L["wdChar"]:
        po.append(("skos:exactMatch", "wd:Q%d" % min(int(x.rsplit("Q", 1)[1]) for x in L["wdChar"][c])))
    if c in L["cos"]: po.append(("kg:curriculumItem", f"<{L['cos'][c]}>"))
    ps = [(f"<{BASE}k/{cp(c)}#r{i}>", [("a", "kg:SoundPair"), ("kg:onyomi", q(o, "ja-Kana")), ("kg:hangul", q(h, "ko")), ("kg:wordCount", str(n)), ("kg:tail", "kg:" + TAIL[tail(o)]), ("kg:final", q(FINAL[(ord(h) - 0xAC00) % 28] or "なし")),
            *(("kg:" + f + "Form", q(s, "ko")) for s, f in fs)])
          for i, (o, h, n, fs) in enumerate(pairs, 1)]
    if ps: po.append(("kg:soundPair", ", ".join(x for x, _ in ps)))
    return stmt(u, po) + "".join(stmt(*x) for x in ps)


FOOT = """<footer><small><a href="../">日韓漢字語LOD</a>(realcdh) <a rel="license" href="https://creativecommons.org/licenses/by-sa/4.0/deed.ja">CC BY-SA 4.0</a>。出典 国立国語院<a href="https://krdict.korean.go.kr/jpn/">韓国語基礎辞典</a>、<a href="https://www.edrdg.org/">EDRDG</a>のJMdict・KANJIDIC2(<a href="https://www.edrdg.org/edrdg/licence.html">ライセンス</a>)、<a href="../#license">ほか</a></small></footer>"""


def page(title, body, depth, ttl=""):
    r = "../" * depth
    alt = f'<link rel="alternate" type="text/turtle" href="{ttl}">' if ttl else ""
    return f"""<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>{alt}<link rel="stylesheet" href="{r}style.css"><header class="bar"><a href="{r or './'}">日韓漢字語LOD</a><nav><a href="{r}sparql.html">SPARQL</a><a href="{r}vocab.html">語彙</a><a href="{r}#data">データ</a></nav></header><main>{body}</main>{FOOT}</html>"""


def kanji_html(c, info, L, pairs, trad, ws, others):
    e = html.escape
    g = f"小学{info['grade']}年" if 1 <= info["grade"] <= 6 else "中学以上の常用漢字" if info["grade"] == 8 else "常用漢字以外"
    li = "".join(f"<li>{e(o)} <b lang=ko>{e(h)}</b> <small>{''.join(FORM[f] + f'<span lang=ko>{e(s)}</span> ' for s, f in fs)}{n}語</small></li>" for o, h, n, fs in pairs)
    note = "<p><small>音の横の語数は、日本語の読みを1字ずつの音読みに分けられた語だけを数えています。下の一覧には、この字を使う語がすべて入ります。</small></p>" if li else ""
    links = []
    if c in L["wdChar"]: links.append(f'<a href="https://www.wikidata.org/wiki/Q{min(int(x.rsplit("Q", 1)[1]) for x in L["wdChar"][c])}">Wikidata</a>')
    if c in L["cos"]: links.append(f'<a href="{L["cos"][c]}">学習指導要領LOD</a>')
    links.append(f'<a href="{cp(c)}.ttl">Turtle</a>')
    rows = []
    for w in ws:
        eq = "、".join(dict.fromkeys(x or k for p in w["eq"] for k, x in p)) or "—"
        rows.append(f'<tr id="w{w["id"]}"><td lang=ko><a href="https://krdict.korean.go.kr/jpn/dicSearch/SearchView?ParaWordNo={w["id"]}">{e(w["form"])}</a><td>{e(w["show"])}<td>{e(eq)}<td><i class="{w["kind"]}">{KIND[w["kind"]][1]}</i>{f"<br><small>日本語では{w['rev']}</small>" if w["rev"] else ""}')
    oth = " ".join(f'<a href="{cp(w["ja"][0])}#w{w["id"]}"><span lang=ko>{e(w["form"])}</span> {e(w["show"])}</a>' for w in others)
    jump = " ".join(f'<a href="#{i}">{x} {len(y)}語</a>' for i, x, y in (("first", f"「{c}」で始まる語", ws), ("others", "ほかの語", others)) if y)
    jump = f'<p class="lk">{jump}</p>'
    t = f" <small>韓国の字体 <span lang=ko>{e('・'.join(trad))}</span></small>" if trad else ""
    return page(f"{c} | 日韓漢字語LOD", f'<section class="kh" id="kanji"><div class="masu">{c}</div><div><h1>{c}{t}</h1><p>{g}</p><ul class="snd">{li}</ul>{note}<p class="lk">{" ".join(links)}</p>{jump}</div></section>'
                + (f"<h2 id=first>「{c}」で始まる韓国語 {len(ws)}語</h2><div class=tw><table><tr><th>韓国語<th>漢字<th>日本語の訳<th>分類{''.join(rows)}</table></div>" if ws else "")
                + (f"<h2 id=others>「{c}」を含むほかの語 {len(others)}語</h2><p class=oth>{oth}</p>" if others else ""), 1, cp(c) + ".ttl")


def main(al, li, so, repo):
    d = json.load(open(al, encoding="utf-8")); W, C = d["words"], d["chars"]
    L = json.load(open(li, encoding="utf-8"))
    S = json.load(open(so, encoding="utf-8")); R = pathlib.Path(repo); today = datetime.date.today().isoformat()
    forms = collections.Counter(w["form"] for w in W)
    for w in W:
        lk = L["lex_ko"].get(w["form"], [])
        w["ko1"] = lk[0] if len(lk) == 1 and forms[w["form"]] == 1 else None
    trad, first, inc, pairs = (collections.defaultdict(x) for x in (list, list, list, list))
    for w in W:
        for a, b in zip(w["hanja"], w["ja"]):
            if a != b and a not in trad[b]: trad[b].append(a)
        first[w["ja"][0]].append(w)
        for c in dict.fromkeys(w["ja"][1:]):
            if c != w["ja"][0]: inc[c].append(w)
    for c, *p in S["tok"]: pairs[c].append(p)
    lv = {"초급": 0, "중급": 1, "고급": 2}
    order = lambda w: (lv.get(w["level"], 3), len(w["ja"]), w["ja"])
    allc = sorted({c for w in W for c in w["ja"]})
    kd = R / "docs" / "k"; shutil.rmtree(kd, ignore_errors=True); kd.mkdir(parents=True); (R / "docs/data").mkdir(exist_ok=True)
    full = [PREFIX]
    head = PREFIX + f"""<{BASE}k/CODE.ttl> <http://rdfs.org/ns/void#inDataset> <{BASE}#dataset> ;
    dct:license <https://creativecommons.org/licenses/by-sa/4.0/> ;
    dct:source <https://krdict.korean.go.kr/>, <https://www.edrdg.org/> .

"""
    for c in allc:
        info = C.get(c, {"grade": 0}); ps = sorted(pairs[c], key=lambda x: -x[2]); ws = sorted(first[c], key=order)
        t = kanji_ttl(c, info, L, ps, trad[c]) + "".join(word_ttl(w, L) for w in ws)
        full.append(t)
        (kd / f"{cp(c)}.ttl").write_text(head.replace("CODE", cp(c), 1) + t, encoding="utf-8")
        (kd / f"{cp(c)}.html").write_text(kanji_html(c, info, L, ps, trad[c], ws, sorted(inc[c], key=order)), encoding="utf-8")
    with gzip.GzipFile(R / "docs/data/kanjigo.ttl.gz", "wb", 9, mtime=0) as f: f.write("".join(full).encode())
    with open(R / "docs/data/kanjigo.csv", "w", encoding="utf-8-sig", newline="") as f:
        cw = csv.writer(f); cw.writerow(["uri", "韓国語", "韓国の漢字表記", "日本の字体", "日本語の読み", "日本語の訳", "分類", "学習レベル", "読める学年", "Wikidata", "国立国会図書館件名標目", "漢字の順がちがう日本語", "JMdict項目番号"])
        for w in sorted(W, key=lambda w: (w["ja"], w["id"])):
            s = w["kind"] == "same"
            cw.writerow([f"{BASE}k/{cp(w['ja'][0])}#w{w['id']}", w["form"], w["hanja"], w["show"], w["reading"] or "", "、".join(dict.fromkeys(x or k for p in w["eq"] for k, x in p)),
                         KIND[w["kind"]][1], LEVEL.get(w["level"], ""), w["grade"] if w["grade"] <= 6 else "", L["wdItem"].get(w["form"] + "|" + w["ja"], "") if s else "", " ".join(ndl(w, L)), w["rev"] or "", " ".join(w["jm"])])
    # 検索窓とアプリが使う小さな索引
    K = {"same": 0, "shifted": 1, "koreanOnly": 2, "noEquivalent": 3}
    idx = [[w["show"], w["form"], K[w["kind"]], "、".join(list(dict.fromkeys(x or k for p in w["eq"] for k, x in p))[:3]), lv.get(w["level"], 3), w["grade"] if w["grade"] <= 6 else 0, w["id"], w["reading"] or "", int(bool(w["on"])), w["hanja"] if w["hanja"] != w["show"] else "", (ndl(w, L) or [""])[0].rsplit("/")[-1]] for w in sorted(W, key=order)]
    (R / "docs/data/index.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("漢字", len(allc), "語", len(W), today)


if __name__ == "__main__":
    T = {"ndlsh": {"声明": [["x", "ショウミョウ"]], "仮名": [["y", "カナ"]], "約束": [["z", "ヤクソク"]], "三日月": [["m", "ミカズキ"]]}}
    t = lambda ja, r, kind="same": ndl({"ja": ja, "reading": r, "kind": kind}, T)
    assert (t("声明", "せいめい"), t("仮名", "かめい"), t("約束", "やくそく"), t("三日月", "みかづき"), t("約束", "やくそく", "shifted")) == ([], [], ["z"], ["m"], [])
    assert jmdict({"jmkey": "品切れ"}).endswith("?1MUJ%E5%93%81%E5%88%87%E3%82%8C") and not jmdict({"jmkey": None})
    if sys.argv[1:]: main(*sys.argv[1:5])
