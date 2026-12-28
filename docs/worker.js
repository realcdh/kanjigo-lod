import init, {Store} from "./vendor/oxigraph/web.js";
const load = (async () => {
  await init({module_or_path: new URL("vendor/oxigraph/web_bg.wasm", import.meta.url)});
  const s = new Store();
  const gz = await fetch("data/kanjigo.ttl.gz");
  if (!gz.ok) throw Error("データを読み込めませんでした");
  // サーバーが Content-Encoding を付けた場合はブラウザが展開済みなので、先頭2バイトで見分ける
  let b = new Uint8Array(await gz.arrayBuffer());
  if (b[0] === 0x1f && b[1] === 0x8b) b = new Uint8Array(await new Response(new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer());
  s.load(b, {format: "text/turtle", no_transaction: true});
  s.load(await (await fetch("vocab.ttl")).text(), {format: "text/turtle"});
  return s;
})();
load.then(s => postMessage({ready: s.size}), e => postMessage({error: String(e)}));
onmessage = async ({data}) => {
  try {
    const s = await load, t = performance.now(), r = s.query(data);
    const ms = performance.now() - t;
    if (typeof r === "boolean") return postMessage({vars: ["ASK"], rows: [[String(r)]], n: 1, ms});
    if (r[0] && !(r[0] instanceof Map)) return postMessage({vars: ["主語", "述語", "目的語"], rows: r.slice(0, 500).map(q => [q.subject.value, q.predicate.value, q.object.value]), n: r.length, ms});
    const vars = [...new Set(r.flatMap(m => [...m.keys()]))];
    postMessage({vars, rows: r.slice(0, 500).map(m => vars.map(v => m.get(v)?.value ?? "")), n: r.length, ms});
  } catch (e) { postMessage({error: String(e)}); }
};
