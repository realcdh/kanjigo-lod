# 日韓漢字語LOD

韓国語の漢字語23,010語に、日本の字体・読み・日本語訳を1語ごとに対応づけたRDFデータです。「図書館」は도서관、「約束」は약속。ハングルだけでは見えない共通の漢字を、データとして引けるようにしました。Wikidataにある韓国語の語彙素は、2026年12月28日の時点で1,310件です。韓国語の初級教材をつくる人が、学習者の知っている漢字で書ける語を選ぶ、といった場面で使えます。サイトの表は、読める学年と韓国語のレベルのボタンでしぼりこめます。

- サイト <https://realcdh.github.io/kanjigo-lod/>
- SPARQL(ブラウザの中で動きます) <https://realcdh.github.io/kanjigo-lod/sparql.html>
- 語彙 <https://realcdh.github.io/kanjigo-lod/vocab.html>
- 全データ [Turtle](docs/data/kanjigo.ttl.gz) ・ [CSV](docs/data/kanjigo.csv)

## 中身

2026年12月28日版の数です。

| | 数 |
|---|---|
| 韓国語の漢字語 | 23,010 |
| 漢字 | 2,775(うち学年別漢字配当表の字 1,004) |
| 音の対(漢字・音読み・韓国の漢字音) | 2,709 |
| トリプル | 612,703 |
| 外部へのリンク | 57,208 |

1語ごとに、次の3つに分けています。同じ漢字の語がJMdictにあるのに、辞典に日本語訳がない27語は分類していません。

| 分類 | 語数 | 例 |
|---|---|---|
| `kg:SameWord` 同じ語 | 19,273 | 약속 約束 |
| `kg:ShiftedMeaning` 訳語がちがう語 | 582 | 공부 工夫と書いて「勉強」 |
| `kg:NotInJMdict` JMdictにない漢字語 | 3,128 | 감기 感気と書いて「風邪」 |

分類は辞書の照合で機械的に決めています。「同じ語」は、韓国語基礎辞典の日本語訳に同じ漢字の語があるもの。品切と品切れのような送り仮名の差、寄附と寄付のような書きかえ、読みが同じで表記だけがちがう語も含みます。「訳語がちがう語」は、同じ漢字の語がJMdictにあるのに、日本語訳には別の語だけが挙がるもの。同じ漢字の見出しがJMdictにないものが「JMdictにない漢字語」です。JMdictという1つの辞書に見出しがないという意味で、日本語で使わないと決めるものではありません。

漢字の順だけがちがう語は36語あり、`kg:reorderedForm`で日本語の形を示しています。약혼(約婚)と日本語の婚約がその例です。

分類ごとに30語を無作為に選んで辞典の記述と見比べたところ、「同じ語」と「訳語がちがう語」に誤りはなく、「JMdictにない漢字語」では多くて1語でした。この見比べは言語モデルによるもので、人の確認は受けていません。

## 音の対

1字ごとに、日本の音読みと韓国の漢字音を組にしています。韓国の漢字音は、語の中で実際に読まれた音から集めました。同じ字でも形が変わる音は、別の音として数えません。

| 形 | 例 | あらわし方 |
|---|---|---|
| 語頭で変わる音 | 女 녀、여자(女子)では여 | `kg:initialForm`(117字分) |
| 사이시옷がつく形 | 回 회、횟수(回数)では횟 | `kg:linkingForm`(2字分) |
| 新字体に書きかえた字の、もとの字の音 | 広報の広に出る홍(弘) | 対に入れない |

元の辞典の誤記と、ふつうと異なる読みなど67か所は[data/corrections.csv](data/corrections.csv)で直しています。元の値、直した値、理由を1行ずつ書いています。日本語の辞書が々で書く語は、その表記にしています(전전は前前でなく前々)。

## URI

1字につき1ファイルです。語は、日本の字体で書いたときの最初の字のファイルに入っています。

| URI | 指すもの |
|---|---|
| `https://realcdh.github.io/kanjigo-lod/k/7D04#kanji` | 漢字「約」。`7D04`はUnicodeの符号位置 |
| `https://realcdh.github.io/kanjigo-lod/k/7D04#r1` | 「約」の音の対(ヤクと약) |
| `https://realcdh.github.io/kanjigo-lod/k/7D04#w36695` | 약속(約束)。番号は韓国語基礎辞典の見出し番号 |

ブラウザで開くとHTMLのページが出ます。RDFは末尾に`.ttl`をつけて取得してください。

```sh
curl https://realcdh.github.io/kanjigo-lod/k/7D04.ttl
```

## 質問の例

小学2年までの漢字だけで書ける、初級の韓国語を出します(119語)。ほかの例は[queries](queries)にあります。

```sparql
PREFIX kg: <https://realcdh.github.io/kanjigo-lod/vocab#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT DISTINCT ?漢字 ?韓国語 ?学年 WHERE {
  ?w kg:readableFromGrade ?学年 ; kg:level "初級"@ja ; kg:matchType kg:SameWord ;
     kg:japaneseForm ?漢字 ; rdfs:label ?韓国語 .
  FILTER(?学年 <= 2 && STRLEN(?漢字) >= 2)
} ORDER BY ?学年 ?漢字
```

## つないでいるデータ

RDFの資源へのリンクは17,041、辞典のウェブページへのリンクは40,167、合わせて57,208です。

| 相手 | つなぐ先 | つなぎ方 | リンク数 |
|---|---|---|---|
| Wikidata | RDFの資源 | 漢字の項目、語彙素、韓国語版と日本語版の記事名がどちらも一致した項目 | 13,611 |
| 国立国会図書館件名標目 | RDFの資源 | 「同じ語」のうち、名前と読みがどちらも同じ件名 | 2,426 |
| 学習指導要領LOD | RDFの資源 | 学年別漢字配当表の1字ごとの項目 | 1,004 |
| 韓国語基礎辞典 | ウェブページ | 出典の見出し | 23,010 |
| JMdict | ウェブページ | 同じ漢字の日本語見出し(検索ページ)。項目番号は`kg:jmdictEntry` | 17,157 |

## つくり直す

元データの取得、変換、検査までを1つのコマンドで行います。Python 3とcurlが必要です。

```sh
sh scripts/build.sh          # 外部リンクは data/links.json を使う
sh scripts/build.sh --links  # 外部リンクも取り直す
```

毎月の自動更新も同じコマンドです。検査では、未定義の語彙がないこと、データ内のリンク先がすべて存在すること、[shapes.ttl](docs/shapes.ttl)(SHACL)に全件が合うことを確かめます。1つでも外れると止まります。

## 更新

JMdictとKANJIDIC2は毎月、韓国語基礎辞典は年に2回更新します。毎月1日の自動処理([monthly.yml](.github/workflows/monthly.yml))が元データを取り直してつくり直し、検査にすべて通ったときだけ公開します。韓国語基礎辞典のサーバーにはGitHub Actionsからつながらなかったので、抜き出した結果を[data/krdict.jsonl.gz](data/krdict.jsonl.gz)に置き、3月と9月に`KRDICT=ダウンロード番号 sh scripts/build.sh`で新しい版に入れかえます。語のURIには同辞典の見出し番号を使っているので、語が増えても今あるURIは変わりません。まちがいを見つけたら、語のURIを添えて[Issues](https://github.com/realcdh/kanjigo-lod/issues)に書いてください。辞典側の誤りは国立国語院に、変換の誤りはこのリポジトリで直します。

## このデータを使ったもの

- [ハングルふりがな](https://realcdh.github.io/hangul-furigana/) 日本語の文章の漢字に、韓国語の読みをふるウェブアプリ

## 出典とライセンス

データは[CC BY-SA 4.0](LICENSE)、`scripts`と`docs`のプログラムは[MIT](LICENSE-CODE)です。

- 国立国語院(韓国)「[韓国語基礎辞典](https://krdict.korean.go.kr/jpn/)」 CC BY-SA 2.0 KR
- EDRDG「[JMdict](https://www.edrdg.org/wiki/index.php/JMdict-EDICT_Dictionary_Project)・[KANJIDIC2](https://www.edrdg.org/wiki/index.php/KANJIDIC_Project)」 CC BY-SA 4.0([EDRDGのライセンス](https://www.edrdg.org/edrdg/licence.html))
- 「[学習指導要領LOD](https://jp-cos.github.io/)」 CC BY 4.0
- 国立国会図書館「[Web NDL Authorities](https://id.ndl.go.jp/auth/ndla)」から取得したデータ。[利用条件](https://id.ndl.go.jp/information/use/)は、申請不要、取得元の明示が必要
- 「[Wikidata](https://www.wikidata.org/)」 CC0
- 「[OpenCC](https://github.com/BYVoid/OpenCC)」 Apache License 2.0(新旧字体の対応表)
- 「[Oxigraph](https://github.com/oxigraph/oxigraph)」 MITまたはApache License 2.0(ブラウザで動くSPARQL)

使うときは「日韓漢字語LOD(realcdh、CC BY-SA 4.0)」と書いてください。
