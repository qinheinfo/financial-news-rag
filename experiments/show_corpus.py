"""Write experiments/data/corpus.html: a searchable view of what is in the Chroma index.
Chroma and Ollama must be running (the example searches are real queries)."""

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from rag.retriever import retrieve  # noqa: E402
from rag.vector_store import get_collection  # noqa: E402

QUERIES = ["What do analysts say about Tesla's price target?", "How many cars will Tesla deliver in Q4?",
           "How are iPhone sales doing?", "Can Nvidia sell its chips to China?"]

PAGE = r"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>RAG 新闻库</title><style>
:root{color-scheme:light;--bg:#f6f6f5;--card:#fff;--ink:#191919;--mute:#666;--line:#e3e3e1;--TSLA:#257de0;--AAPL:#f47230;--NVDA:#00b894}
@media(prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#111;--card:#191919;--ink:#efefef;--mute:#9c9c9c;--line:#333;--TSLA:#338ced;--AAPL:#e76624;--NVDA:#00a888}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,"Noto Sans CJK SC",sans-serif}
main{max-width:1080px;margin:auto;padding:28px 20px 60px}h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:34px 0 10px}
p{margin:0 0 10px;color:var(--mute)}.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:16px}
.legend{display:flex;gap:18px;margin-bottom:12px}.dot{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px}
#chart{display:flex;gap:8px;height:190px;align-items:flex-end}.day{flex:1;min-width:0;height:100%;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;font-size:12px;color:var(--mute);background:none;border:0;padding:0;cursor:pointer;font-family:inherit;border-radius:4px}
.day:hover,.day.on{background:var(--bg)}.day.on{color:var(--ink);font-weight:600}.stack{width:min(24px,80%);display:flex;flex-direction:column;gap:2px;margin:3px 0 6px}.stack i{display:block}.stack i:first-child{border-radius:4px 4px 0 0}
.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:12px}input,select{font:inherit;color:inherit;background:var(--card);border:1px solid var(--line);border-radius:6px;padding:7px 10px}input{flex:1;min-width:200px}
.wrap{overflow-x:auto;padding:0}table{border-collapse:collapse;width:100%}td,th{text-align:left;vertical-align:top;padding:10px 12px;border-top:1px solid var(--line)}th{border:0;color:var(--mute);font-weight:500;font-size:13px}
td.n{white-space:nowrap;color:var(--mute);font-size:13px;font-variant-numeric:tabular-nums}.h{font-weight:600}.s{color:var(--mute);font-size:14px;overflow-wrap:anywhere}a{color:inherit}
details{margin-bottom:8px}summary{cursor:pointer;font-weight:600}
</style><main><h1>RAG 新闻库</h1><p id="sub"></p>
<h2>每天多少条</h2><p>按发布日期（UTC）。点一天可以只看那天的新闻，再点一次取消。</p><div class="card"><div class="legend" id="legend"></div><div id="chart"></div></div>
<h2>搜索示例</h2><p>用 streaming 方式在库里真实搜索的前 5 条，也就是 AI 回答时会看到的内容。</p><div id="ex"></div>
<h2>全部新闻</h2><div class="bar"><input id="q" placeholder="按文字筛选标题和摘要" aria-label="筛选文字"><select id="t" aria-label="公司"><option value="">全部公司</option></select><select id="src" aria-label="来源"><option value="">全部来源</option></select><span id="n"></span></div>
<div class="card wrap"><table><thead><tr><th>时间（UTC）</th><th>公司</th><th>标题和摘要</th><th>来源</th></tr></thead><tbody id="b"></tbody></table></div>
</main><script id="d" type="application/json">__DATA__</script><script>
const {articles:A,examples:E}=JSON.parse(document.getElementById('d').textContent),$=i=>document.getElementById(i),T={TSLA:'特斯拉',AAPL:'苹果',NVDA:'英伟达'};
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}
function dot(t){const e=el('i','dot');e.style.background=`var(--${t})`;return e}
const when=a=>a.published_at.slice(0,16).replace('T',' '),days=[...new Set(A.map(a=>a.published_at.slice(0,10)))].sort();let day='';
$('sub').textContent=`${A.length} 条真实新闻，${days[0]} 至 ${days.at(-1)}，来自 Finnhub。库里存的是标题和摘要，不是全文。`;
for(const t in T){const s=el('span');s.append(dot(t),`${T[t]} ${A.filter(a=>a.ticker==t).length}`);$('legend').append(s);$('t').add(new Option(T[t],t))}
const cs={};A.forEach(a=>cs[a.source]=(cs[a.source]||0)+1);Object.entries(cs).sort((a,b)=>b[1]-a[1]).forEach(([s,n])=>$('src').add(new Option(`${s} (${n})`,s)));
const max=Math.max(...days.map(d=>A.filter(a=>a.published_at.startsWith(d)).length));
for(const d of days){const b=el('button','day'),x=A.filter(a=>a.published_at.startsWith(d)),st=el('div','stack');
 for(const t of ['NVDA','AAPL','TSLA']){const n=x.filter(a=>a.ticker==t).length;if(!n)continue;const i=el('i');i.style.height=n/max*135+'px';i.style.background=`var(--${t})`;st.append(i)}
 b.title=`${d}\n`+Object.keys(T).map(t=>`${T[t]} ${x.filter(a=>a.ticker==t).length}`).join('\n');b.append(el('span','',x.length),st,el('span','',d.slice(5)));
 b.onclick=()=>{day=day==d?'':d;document.querySelectorAll('.day').forEach(o=>o.classList.toggle('on',o==b&&!!day));draw()};$('chart').append(b)}
function row(a,first){const r=el('tr'),c=el('td','n'),m=el('td'),h=el('div','h');r.append(el('td','n',first??when(a)));c.append(dot(a.ticker),T[a.ticker]);
 if(/^https?:/.test(a.url)){const l=el('a','',a.headline);l.href=a.url;l.target='_blank';l.rel='noopener noreferrer';h.append(l)}else h.textContent=a.headline;
 m.append(h,el('div','s',a.content));r.append(c,m,el('td','n',a.source));return r}
function draw(){const q=$('q').value.toLowerCase(),x=A.filter(a=>(!day||a.published_at.startsWith(day))&&(!$('t').value||a.ticker==$('t').value)&&(!$('src').value||a.source==$('src').value)&&(a.headline+' '+a.content).toLowerCase().includes(q));
 $('b').replaceChildren(...x.map(a=>row(a)));$('n').textContent=`${x.length} 条`+(day?`（${day}）`:'')}
$('q').oninput=$('t').onchange=$('src').onchange=draw;const by=Object.fromEntries(A.map(a=>[a.article_id,a]));
E.forEach((e,i)=>{const d=el('details','card'),t=el('table');d.open=!i;d.append(el('summary','',e.question));e.hits.forEach(h=>t.append(row(by[h.id],`相关度 ${h.similarity.toFixed(2)}\n${when(by[h.id])}`)));t.querySelectorAll('td:first-child').forEach(c=>c.style.whiteSpace='pre-line');const w=el('div','wrap');w.append(t);d.append(w);$('ex').append(d)});draw();
</script></html>"""


def main():
    got = get_collection().get(include=["metadatas", "documents"])
    keep = ("ticker", "headline", "source", "url", "published_at")
    articles = [{"article_id": i, **{k: m[k] for k in keep}, "content": d.partition("\n")[2]}
                for i, m, d in zip(got["ids"], got["metadatas"], got["documents"])]
    articles.sort(key=lambda a: a["published_at"], reverse=True)
    examples = [{"question": q, "hits": [{"id": h["article_id"], "similarity": h["similarity"]}
                                         for h in retrieve(q, "streaming", time.time(), top_k=5)[0]]}
                for q in QUERIES]
    data = json.dumps({"articles": articles, "examples": examples}, ensure_ascii=False).replace("<", "\\u003c")
    out = ROOT / "experiments" / "data" / "corpus.html"
    out.write_text(PAGE.replace("__DATA__", data), encoding="utf-8")
    print(f"{len(articles)} articles -> {out}")


if __name__ == "__main__":
    main()
