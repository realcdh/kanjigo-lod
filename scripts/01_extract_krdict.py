"""国立国語院「韓国語基礎辞典」 の JSON 全体ファイルから、
漢字表記をもつ見出し語だけを取り出す。
usage: python -I 01_extract_krdict.py <krdict_json.zip> <out.jsonl>
"""
import json, sys, zipfile


def aslist(x):
    return [] if x is None else x if isinstance(x, list) else [x]


def feats(node):
    out = {}
    for f in aslist(node.get("feat")):
        out.setdefault(f["att"], []).append(f.get("val") or "")
    return out


def main(src, dst):
    z = zipfile.ZipFile(src)
    total = kept = 0
    with open(dst, "w", encoding="utf-8") as w:
        for name in sorted(z.namelist()):
            doc = json.loads(z.read(name))
            for e in doc["LexicalResource"]["Lexicon"]["LexicalEntry"]:
                total += 1
                f = feats(e)
                origin = (f.get("origin") or [""])[0]
                if not origin:
                    continue
                kept += 1
                lem = []
                for l in aslist(e.get("Lemma")):
                    lem += feats(l).get("writtenForm", [])
                pron = []
                for wf in aslist(e.get("WordForm")):
                    g = feats(wf)
                    if g.get("type") == ["발음"]:
                        pron += g.get("pronunciation", [])
                senses = []
                for s in aslist(e.get("Sense")):
                    sf = feats(s)
                    ja = en = None
                    for q in aslist(s.get("Equivalent")):
                        qf = feats(q)
                        lang = (qf.get("language") or [""])[0]
                        if lang == "일본어":
                            ja = ((qf.get("lemma") or [""])[0], (qf.get("definition") or [""])[0])
                        elif lang == "영어":
                            en = (qf.get("lemma") or [""])[0]
                    senses.append({"n": s.get("val"), "ko": (sf.get("definition") or [""])[0],
                                   "ja": ja, "en": en})
                w.write(json.dumps({
                    "id": e.get("val"), "form": lem, "origin": origin,
                    "pos": (f.get("partOfSpeech") or [""])[0],
                    "level": (f.get("vocabularyLevel") or [""])[0],
                    "unit": (f.get("lexicalUnit") or [""])[0],
                    "hom": (f.get("homonym_number") or [""])[0],
                    "pron": pron, "senses": senses}, ensure_ascii=False) + "\n")
    print("entries", total, "with origin", kept)


if __name__ == "__main__":
    main(*sys.argv[1:3])
