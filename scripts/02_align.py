"""韓国語の漢字語を日本の字体・日本語の見出し・音読みにつきあわせる。
usage: python -I 02_align.py <origin.jsonl> <JPShinjitaiCharacters.txt> <kanjidic2.xml.gz> <JMdict_e.gz> <corrections.csv> <out.json>
       python -I 02_align.py            規則の試験だけを行う
"""
import collections, csv, gzip, json, re, sys, unicodedata
import xml.etree.ElementTree as ET

HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0002ffff]+")
KATA = {chr(c): chr(c - 0x60) for c in range(0x30A1, 0x30F7)}
VOICE = dict(zip("かきくけこさしすせそたちつてとはひふへほ", "がぎぐげござじずぜぞだぢづでどばびぶべぼ"))
SEMI = dict(zip("はひふへほ", "ぱぴぷぺぽ"))
# OpenCC の新字体表にない、韓国の標準字体と日本の字体の差
EXTRA = dict(zip("說靑淸內敎戶產顏旣敍稅脫悅銳閱晚勉硏姬彥卽錄祿綠每海梅敏繁瓶倂屛增憎僧層曾",
                 "説青清内教戸産顔既叙税脱悦鋭閲晩勉研姫彦即録禄緑毎海梅敏繁瓶併屏増憎僧層曽"))
EXTRA.update(zip("畵鬪飮尙揷娛頹囊毁豬廚賤", "画闘飲尚挿娯頽嚢毀猪厨賎"))
EXTRA["\u756b"] = EXTRA["\u7575"] = "画"
EXTRA["蔘"], EXTRA["强"] = "参", "強"
# 「同音の漢字による書きかえ」(1956年国語審議会報告)など、現代日本語で別の字に置きかえた字
REWRITE = dict(zip("劃慾讚歎綜疏痲", "画欲賛嘆総疎麻"))
EXTRA.update(REWRITE)


def hira(s):
    return "".join(KATA.get(c, c) for c in s)


def load_shinjitai(path):
    m = {}
    for line in open(path, encoding="utf-8"):
        if line.startswith("#") or "\t" not in line:
            continue
        new, olds = line.rstrip("\n").split("\t")  # OpenCC は 新字体 -> 旧字体 の向き
        for old in olds.split():
            if old != new:
                m[old] = new
    return m


def load_kanjidic(path):
    out = {}
    for c in ET.parse(gzip.open(path)).getroot().iter("character"):
        out[c.findtext("literal")] = {
            "grade": int(c.findtext("misc/grade") or 0),
            "on": [r.text.strip("-") for r in c.iter("reading") if r.get("r_type") == "ja_on"],
            "ko": [r.text for r in c.iter("reading") if r.get("r_type") == "korean_h"]}
    return out


def load_jmdict(path):
    """表記 -> [(ent_seq, [読み], 頻用か, [英語の訳])]"""
    out = collections.defaultdict(list)
    for e in ET.parse(gzip.open(path)).getroot().iter("entry"):
        rebs = [(r.findtext("reb"), [x.text for x in r.iter("re_restr")], r.find("re_pri") is not None)
                for r in e.iter("r_ele") if r.find("re_nokanji") is None]
        gl = [g.text for g in e.iter("gloss")][:3]
        for k in e.iter("k_ele"):
            keb = k.findtext("keb")
            rs = [r for r, restr, _ in rebs if not restr or keb in restr]
            out[keb].append((e.findtext("ent_seq"), rs, k.find("ke_pri") is not None, gl))
    return out


def surfaces(on):
    """1字の音読みが熟語の中でとりうる形"""
    b = hira(on).strip("-")
    yield b
    if b[0] in VOICE: yield VOICE[b[0]] + b[1:]
    if b[0] in SEMI: yield SEMI[b[0]] + b[1:]
    if len(b) > 1 and b[-1] in "つちくき":
        yield b[:-1] + "っ"
        if b[0] in VOICE: yield VOICE[b[0]] + b[1:-1] + "っ"
        if b[0] in SEMI: yield SEMI[b[0]] + b[1:-1] + "っ"


def align(word, reading, kd):
    """熟語の読みを1字ずつの音読みに割る。割れなければ None(訓読み・熟字訓など)"""
    if not word:
        return [] if not reading else None
    for on in kd.get(word[0], {}).get("on", []):
        for s in dict.fromkeys(surfaces(on)):
            if reading.startswith(s):
                rest = align(word[1:], reading[len(s):], kd)
                if rest is not None:
                    return [on] + rest
    return None


SUF = re.compile(r"(をする|になる|である|する|だ|な|の|に|と|で)$")
KANA = re.compile(r"[\u3041-\u309f]")
KATAKANA = re.compile(r"[\u30a1-\u30ff]+")
OKURI = re.compile(r"[^\u3041-\u309f]*([^\u3041-\u309f][きぎしちびみりえけせてべめれげ][^\u3041-\u309f]*)+")
# 照合のときに同じとみなす書きかえ(寄附/寄付、紀念/記念)
NEAR = str.maketrans("附叛剝醗弘蒐廻倖繋傭瓷裡煽輌畸駈沮紀錬動礙巌輯稀蹶頽篇絃鑿窮冥蹈訊溜週滌瘡闕智讃繃鎔営裳暎焔迂顚沙",
                     "付反剥発広収回幸係用磁裏扇両奇駆阻記練働害岩集希決退編弦削究瞑踏尋留周浄創欠知賛包溶栄装映炎紆転砂")


def match(ja, w, jm, to_ja):
    """日本語訳の表記 w が漢字語 ja と同じ語なら (合った表記, 落とした語尾)、ちがえば None"""
    cand = [(w[:len(w) - len(tail)], tail) for tail in ("", *SUF.findall(w or ""))] if w else []
    norm = [re.sub(r"(.)々", r"\1\1", to_ja(b)).translate(NEAR) for b, _ in cand]
    word, ja = ja, ja.translate(NEAR)
    for c, n in zip(cand, norm):
        if n == ja: return c
    # 送り仮名の差(品切/品切れ)と、之・の の差(他山之石/他山の石、座右銘/座右の銘)。
    # 日本の辞書にある語と、動詞の送り仮名だけの差(割当量/割り当て量)に限る(高品格/高い品格 のような言いかえの句は同じ語としない)
    y = ja.replace("之", "")
    for c, n in zip(cand, norm):
        if (len(ja) > 1 and KANA.sub("", n) == y and (c[0] in jm or word in jm or OKURI.fullmatch(n))
                and ("の" not in n or len(y) > 2) and ("之" not in ja or re.search("[のが之]", n))): return c
    return None


def cut(kana, tail):
    """表記から語尾が落ちたときだけ、読みからも同じ語尾を落とす(建物「たてもの」の「の」は落とさない)"""
    k = hira(kana.replace("・", "") if KATAKANA.fullmatch(kana) else kana)  # イ・スンシン は一つの読み
    return k[:-len(tail)] if tail and k.endswith(tail) and k != tail else k


def parse_ja(lemma):
    """「せんえいだ【先鋭だ・尖鋭だ】。するどい【鋭い】」 -> [(かな, 表記)]"""
    out = []
    for part in re.split(r"[。、]", lemma or ""):
        m = re.match(r"\s*([^【]*)(?:【([^】]*)】)?", part)
        kana, w = m[1].strip(), m[2]
        if not kana or "対訳語" in kana: continue
        if w and HAN.search(kana) and not HAN.search(w): kana, w = w, kana  # 元の辞典でかなと漢字が逆の項目
        for x in (re.sub("[（）()]", "", w).split("・") if w else [None]):
            out.append((kana, x))
    return out


def converter(sj, jm):
    def to_ja(s):
        s = unicodedata.normalize("NFKC", s)
        t = "".join(EXTRA.get(c) or sj.get(c, c) for c in s)
        # 疏は「まばら・通じる」の語だけ疎になる(疏通→疎通)。上疏文のような語は疏のまま
        return t if "疏" not in s or t in jm else "".join(c if c == "疏" else d for c, d in zip(s, t))
    return to_ja


def classify(ja, senses, jm, to_ja):
    """-> 訳語の表, 分類, 表記, JMdict の見出し, 読みの候補"""
    eq = [parse_ja(s["ja"][0]) if s["ja"] else [] for s in senses]
    flat = [x for p in eq for x in p]
    hit = [(k, *m) for k, w in flat if (m := match(ja, w, jm, to_ja))]
    yomi = lambda b: [hira(x) for e in sorted(jm.get(b, []), key=lambda e: not e[2]) for x in e[1]]
    same, off = [], []
    for k, b, tail in hit:  # 「しょうにん・あきんど」は読みが二つ。並びは日本の辞書に合わせ、そこにない読み(大幅「おおばば」)は使わない
        xs = cut(k, tail).split("・")
        if KATAKANA.fullmatch(k): xs = yomi(b)[:1] or xs  # 「テハンミングク【大韓民国】」のような原音は、日本の辞書の第一の読みに
        same += [x for x in yomi(b) if x in xs] if b in jm else xs
        off += xs  # 日本の辞書にない読み(呼名「こめい」)は、音読みに割れるときだけ main で採る
    ent, key = jm.get(ja, []), ja
    for _, b, _ in hit:
        if not ent and b in jm: ent, key = jm[b], b
    # 表記は、国語院の訳が先に挙げる字体に従う(障礙ではなく障害、李夢竜ではなく李夢龍、労動力ではなく労働力)
    ja = next((b for _, b, _ in hit if len(b) == len(ja) and not KANA.search(b) and "々" not in b), ja)
    if not hit:  # 車輌/車両 のような表記だけの差は読みで拾う
        rd = yomi(key)
        same = [x for k, _ in flat for y in hira(k).split("・") for x in (y, SUF.sub("", y)) if x in rd]
    kind = "same" if hit or same else "koreanOnly" if not ent else "shifted" if flat else "noEquivalent"
    return eq, kind, ja, (key if ent else None), same or yomi(key) + off


def reordered(ja, eq):
    """訳語に、同じ漢字の順だけがちがう語があれば返す(約婚 -> 婚約)"""
    return next((x for p in eq for _, x in p if x and x != ja and HAN.fullmatch(x) and sorted(x) == sorted(ja)), None)


def noma(ja, jm):
    """日本語の辞書が々で書く語は、その表記にする(前前 -> 前々)。民主主義のように々を使わない語はそのまま"""
    x = re.sub(r"(.)\1", r"\1々", ja)
    return x if x in jm else ja


def load_fix(path):
    fix = collections.defaultdict(list)
    for r in csv.DictReader(open(path, encoding="utf-8")): fix[r["id"]].append(r)
    return fix


def main(src, shin, kdp, jmp, fixp, dst):
    sj, kd, jm, fix = load_shinjitai(shin), load_kanjidic(kdp), load_jmdict(jmp), load_fix(fixp)
    to_ja = converter(sj, jm)
    words, skip = [], collections.Counter()
    for line in open(src, encoding="utf-8"):
        r = json.loads(line)
        fx = {f["項目"]: f for f in fix.pop(r["id"], [])}
        if f := fx.get("漢字"): r["origin"] = r["origin"].replace(f["原文"], f["訂正"])
        hanja = unicodedata.normalize("NFKC", re.sub(r"[\s\-^ㆍ·]", "", r["origin"]))
        if not HAN.fullmatch(hanja):
            skip["漢字以外を含む語源"] += 1; continue
        if r["form"][0].startswith("-") or r["form"][0].endswith("-"):
            skip["接辞"] += 1; continue
        hangul = re.sub(r"[\s\-^ㆍ·]", "", r["form"][0])
        if len(hangul) != len(hanja):
            skip["字数が合わない"] += 1; continue
        ja = to_ja(hanja)
        if f := fx.get("訳語"):
            if not any(f["原文"] in x for s in r["senses"] for x in s["ja"][:1]): print("訂正が当たらない(元の辞典が直った?)", f)
            for s in r["senses"]: s["ja"][:1] = [x.replace(f["原文"], f["訂正"]) for x in s["ja"][:1]]
        eq, kind, ja, key, reads = classify(ja, r["senses"], jm, to_ja)
        ent = jm.get(key, [])
        if "分類" in fx: kind = fx["分類"]["訂正"]
        if "読み" in fx: reads = [fx["読み"]["訂正"]]
        on = reading = None
        for k in dict.fromkeys(reads):
            a = align(ja, k, kd)
            if a: on, reading = a, k; break
        if reading is None and reads: reading = reads[0]
        words.append({**{k: r[k] for k in ("id", "pos", "level", "hom", "unit")}, "form": r["form"][0], "pron": r["pron"][:1],
                      "hanja": hanja, "ja": ja, "show": noma(ja, jm), "hangul": hangul, "kind": kind, "reading": reading, "on": on,
                      "jm": [e[0] for e in ent if reading in e[1]] or [e[0] for e in ent], "jmkey": key,
                      "rev": reordered(ja, eq) if kind != "same" else None,
                      # 書きかえで別の字になったところ(弘報->広報)。漢字音は元の字のもの
                      "rw": [i for i, (x, y) in enumerate(zip(hanja, ja)) if x in REWRITE or y not in (x, to_ja(x))], "common": any(e[2] for e in ent), "jgloss": ent[0][3] if ent else [],
                      "eq": eq, "senses": r["senses"],
                      "grade": max((kd.get(c, {}).get("grade") or 99) for c in ja)})
    if fix: print("使われなかった訂正", dict(fix))
    chars = {c: {**kd[c], "ko": set(kd[c]["ko"])} for w in words for c in w["ja"] if c in kd}
    for w in words:  # 韓国の漢字音は、旧字体の項目に載っているもの(臺「대」)も合わせる
        for i, (x, y) in enumerate(zip(w["hanja"], w["ja"])):
            if x in kd and y in chars and i not in w["rw"]: chars[y]["ko"] |= set(kd[x]["ko"])
    for v in chars.values(): v["ko"] = sorted(v["ko"])
    json.dump({"words": words, "chars": chars}, open(dst, "w", encoding="utf-8"), ensure_ascii=False)
    print("対象", len(words), "除外", dict(skip))
    print("分類", collections.Counter(w["kind"] for w in words))
    print("音読みで割れた語", sum(bool(w["on"]) for w in words), "読みあり", sum(bool(w["reading"]) for w in words))
    print("漢字", len(chars), "配当漢字", sum(1 <= v["grade"] <= 6 for v in chars.values()))
    miss = collections.Counter(c for w in words if w["kind"] == "koreanOnly" for c in w["ja"] if not 1 <= kd.get(c, {}).get("grade", 0) <= 8)
    print("日本語にない語の常用外の字", miss.most_common(60))


if __name__ == "__main__":
    assert align("学校", "がっこう", {"学": {"on": ["ガク"]}, "校": {"on": ["コウ", "キョウ"]}}) == ["ガク", "コウ"]
    assert parse_ja("せんえいだ【先鋭だ・尖鋭だ】。はげしい【激しい】")[1] == ("せんえいだ", "尖鋭だ")
    # 直したことのある誤りの再発を止める試験
    jm = {k: [("1", v, True, [])] for k, v in {"建物": ["たてもの"], "恋人": ["こいびと"], "疎通": ["そつう"], "建立": ["こんりゅう", "けんりつ"], "大韓民国": ["だいかんみんこく", "てはんみんぐく"], "大幅": ["おおはば"], "呼名": ["よびな"], "品切れ": ["しなぎれ"], "車両": ["しゃりょう"], "工夫": ["くふう"], "大字": ["だいじ"], "他山の石": ["たざんのいし"]}.items()}
    tj = converter({"龍": "竜", "國": "国", "當": "当", "權": "権", "勞": "労", "來": "来", "戀": "恋"}, jm)
    def t(hanja, *lemma): return classify(tj(hanja), [{"ja": [x]} for x in lemma], jm, tj)[1:]
    assert t("建物", "たてもの【建物】")[3][0] == "たてもの"
    assert t("戀人", "こいびと【恋人】")[1:] == ("恋人", "恋人", ["こいびと"])
    assert t("先鋭", "せんえいだ【先鋭だ】")[3][0] == "せんえい"
    assert t("各自", "かくじで【各自で】")[3][0] == "かくじ"
    assert t("品切", "しなぎれ【品切れ】") == ("same", "品切", "品切れ", ["しなぎれ"])
    assert t("他山之石", "たざんのいし【他山の石】")[0] == "same"
    assert t("建物", "けんぶつ・たてもの【建物】")[3] == ["たてもの"]
    assert t("大幅", "おおばば【大幅】")[3][0] == "おおはば"
    assert t("呼名", "こめい【呼名】")[3] == ["よびな", "こめい"]
    assert t("建立", "けんりつ・こんりゅう【建立】")[3][0] == "こんりゅう"
    assert t("大韓民國", "テハンミングク【大韓民国】")[3] == ["だいかんみんこく"]
    assert t("李舜臣", "イ・スンシン【李舜臣】")[3] == ["いすんしん"]
    assert t("割當量", "わりあてりょう【割り当て量】")[0] == t("寄附者", "きふしゃ【寄付者】")[0] == "same"
    assert t("勞動力", "ろうどうりょく【労働力】")[1] == "労働力"
    assert t("王權", "王権 【おうけん】")[::3] == ("same", ["おうけん"])
    assert t("高品格", "たかいひんかく【高い品格】")[0] == "koreanOnly"
    assert t("各各", "おのおの【各々】")[::3] == ("same", ["おのおの"])
    assert t("大字", "だいのじ【大の字】")[0] == "shifted"
    assert t("工夫", "べんきょう【勉強】")[0] == "shifted"
    assert t("李夢龍", "イモンニョン【李夢龍】")[:2] == ("same", "李夢龍")
    jm["障礙"] = jm["障害"] = [("1", ["しょうがい"], True, [])]
    assert t("障礙", "しょうがい【障害・障碍・障礙】")[1] == "障害"
    r = lambda ja, *l: reordered(ja, [parse_ja(x) for x in l])
    assert (r("約婚", "こんやく【婚約】"), r("感気", "かぜ【風邪】"), r("洗手", "てあらい【手洗い】")) == ("婚約", None, None)
    assert (tj("疏通"), tj("上疏文")) == ("疎通", "上疏文")
    assert [noma(x, {"前々": 1, "民主主義": 1}) for x in ("前前", "民主主義", "約束")] == ["前々", "民主主義", "約束"]
    print("規則の試験 ok")
    if sys.argv[1:]: main(*sys.argv[1:7])
