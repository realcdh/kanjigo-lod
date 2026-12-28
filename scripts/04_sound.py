"""日本の音読みと韓国の漢字音の対応を数え、音読みだけから韓国の漢字音をどこまで当てられるかを試す。
usage: python -I 04_sound.py <aligned.json> <out.json>
"""
import collections, json, random, sys

L = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
T = ["", *"ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"]


def split(s):
    n = ord(s) - 0xAC00
    return L[n // 588], n % 588 // 28, T[n % 28]


def tail(on):
    """音読みの終わり方の5分類"""
    if len(on) > 1 and on[-1] in "クキ": return "ク・キ"
    if len(on) > 1 and on[-1] in "ツチ": return "ツ・チ"
    if on[-1] == "ン": return "ン"
    if len(on) > 1 and on[-1] in "ウイ": return "ウ・イ"
    return "その他"


def honrai(k, ko):
    """つづりの上の音 k を、字がもつ本来の漢字音にもどす。ko は辞書にあるその字の漢字音
    -> (本来の音, "" / "initial" 頭音法則の形 / "linking" 사이시옷のついた形)"""
    i, m, t = split(k)
    make = lambda x, t: chr(0xAC00 + L.index(x) * 588 + m * 28 + T.index(t))
    if t == "ㅅ" and make(i, "") in ko: return make(i, ""), "linking"           # 횟수(回数)の횟 -> 회
    y = m in (2, 3, 6, 7, 12, 17, 20)                                           # ㅑ ㅒ ㅕ ㅖ ㅛ ㅠ ㅣ
    for x in {("ㅇ", True): "ㄹㄴ", ("ㄴ", False): "ㄹ"}.get((i, y), ""):        # 요금(料金)の요 -> 료、내일(来日)の내 -> 래
        if make(x, t) in ko: return make(x, t), "initial"
    return k, ""


def main(src, dst):
    D = json.load(open(src, encoding="utf-8")); W, C = D["words"], D["chars"]
    tok = collections.Counter()          # (字, 音読み, 韓国の本来の漢字音) -> 語数
    forms = collections.defaultdict(set)  # (字, 音読み, 本来の音) -> {(つづりの上の音, 形)}
    drop, other = collections.Counter(), collections.Counter()
    for w in W:
        if w["on"]:
            for i, (c, o, k) in enumerate(zip(w["ja"], w["on"], w["hangul"])):
                ko = C[c]["ko"]; b, f = honrai(k, ko)
                if ko and b not in ko:
                    if i in w["rw"]: drop[w["hanja"][i], c, k] += 1; continue   # 弘報(広報)の홍を「広」の音にしない
                    other[c, o, k] += 1
                tok[c, o, b] += 1
                if f: forms[c, o, b].add((k, f))
    pair = collections.Counter((o, k) for _, o, k in tok)      # 字を1回ずつ数える
    tails = collections.defaultdict(collections.Counter)
    for _, o, k in tok: tails[tail(o)][split(k)[2]] += 1
    # 字ごとに5分割し、学習に使っていない字だけで当てる
    main_ko = {}
    for (c, o, k), n in tok.items():
        if n > main_ko.get((c, o), ("", 0))[1]: main_ko[c, o] = (k, n)
    chars = sorted({c for c, _ in main_ko}); random.Random(2026).shuffle(chars)
    hit = collections.Counter(); base = collections.Counter()
    for f in range(5):
        test = set(chars[f::5]); tr = collections.defaultdict(collections.Counter); tt = collections.defaultdict(collections.Counter)
        allk, allt = collections.Counter(), collections.Counter()
        for (c, o), (k, _) in main_ko.items():
            if c not in test:
                tr[o][k] += 1; tt[tail(o)][split(k)[2]] += 1; allk[k] += 1; allt[split(k)[2]] += 1
        for (c, o), (k, _) in main_ko.items():
            if c in test:
                top = [x for x, _ in tr[o].most_common(3)]
                hit["n"] += 1; hit["top1"] += k in top[:1]; hit["top3"] += k in top
                hit["tail"] += split(k)[2] == tt[tail(o)].most_common(1)[0][0]
                hit["tailBase"] += split(k)[2] == allt.most_common(1)[0][0]
                hit["syllBase3"] += k in [x for x, _ in allk.most_common(3)]
    n = hit["n"]
    res = {"tokens": sum(tok.values()), "triples": len(tok), "chars": len(chars), "pairs": len(pair),
           "cv": {k: v for k, v in hit.items()}, "cvRate": {k: round(100 * v / n, 1) for k, v in hit.items() if k != "n"},
           "tails": {k: dict(v.most_common()) for k, v in tails.items()},
           "tok": [[*k, v, sorted(forms[k])] for k, v in sorted(tok.items())],
           "initial": sum(any(f == "initial" for _, f in v) for v in forms.values()), "linking": sorted({(k[0], s) for k, v in forms.items() for s, f in v if f == "linking"}),
           "dropped": [[*k, v] for k, v in sorted(drop.items())], "other": [[*k, v] for k, v in sorted(other.items())]}
    json.dump(res, open(dst, "w", encoding="utf-8"), ensure_ascii=False)
    print({k: v for k, v in res.items() if k != "tok"})


if __name__ == "__main__":
    assert split("학") == ("ㅎ", 0, "ㄱ") and tail("ガク") == "ク・キ" and tail("コウ") == "ウ・イ"
    assert honrai("횟", ["회"]) == ("회", "linking") and honrai("숫", ["수", "촉"]) == ("수", "linking")
    assert honrai("내", ["래"]) == ("래", "initial") and honrai("요", ["료"]) == ("료", "initial") and honrai("여", ["녀"]) == ("녀", "initial")
    assert honrai("냥", ["량"]) == ("냥", "") and honrai("낙", ["악", "락"]) == ("락", "initial") and honrai("악", ["악", "락"]) == ("악", "")
    assert honrai("율", ["솔", "률"]) == ("률", "initial") and honrai("홍", ["광"]) == ("홍", "")
    if sys.argv[1:]: main(*sys.argv[1:3])
