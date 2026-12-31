"""Build the standalone T02-D report from frozen selections and public results."""

import csv
import json
from pathlib import Path
from statistics import fmean

if __package__:
    from .analyze import GROUPS, read_scores
else:
    from analyze import GROUPS, read_scores


def development(root):
    history, previous = [], {}
    for i in range(5):
        version = f"h{i}"
        scores = read_scores(root / "dev" / version / "scores.csv", [version], 13)
        current = {
            (g, seed): result
            for (_, g), trials in scores.items()
            for seed, result in trials.items()
        }
        if previous and previous.keys() != current.keys():
            raise ValueError(f"Unpaired development scores for {version}")
        row = {}
        for group in ("all", *GROUPS):
            keys = [key for key in current if group in ("all", key[0])]
            wins = {key for key in keys if current[key].success}
            before = {key for key in keys if previous and previous[key].success}
            row[group] = dict(
                n=len(keys),
                ok=len(wins),
                gained=len(wins - before) if previous else None,
                lost=len(before - wins) if previous else None,
                violations=sum(current[key].violation for key in keys),
                seconds=fmean(current[key].seconds for key in keys),
            )
        history.append(row)
        previous = current
    return history


def summary(root, stage, selected, n):
    result = {g: {} for g in GROUPS}
    with (root / stage / "analysis" / "summary.csv").open(
        encoding="utf-8", newline=""
    ) as f:
        for row in csv.DictReader(f):
            group, arm = row["group"], row["arm"]
            if (
                arm in result[group]
                or row["version"] != selected[arm]
                or int(row["n"]) != n
            ):
                raise ValueError(f"Unexpected {stage} result for {arm} in {group}")
            stats = {
                field: float(row[field])
                for field in (
                    "successes",
                    "rate",
                    "wilson_low",
                    "wilson_high",
                    "pass_99",
                    "violations",
                    "retries",
                    "mean_seconds",
                    "peak_z_n",
                )
            }
            if abs(stats["successes"] / n - stats["rate"]) > 1e-8 or stats[
                "pass_99"
            ] != int(100 * stats["successes"] >= 99 * n):
                raise ValueError(f"Inconsistent rate for {arm} in {group}")
            result[group][arm] = stats
    if any(set(rows) != set("ABC") for rows in result.values()):
        raise ValueError(f"Incomplete {stage} summary")
    return dict(n=n, groups=result)


def render(root):
    selected = json.loads((root / "freeze.json").read_text(encoding="utf-8"))[
        "selected"
    ]
    if (
        selected["A"] != "h0"
        or selected["B"] not in ("h0", "b1", "b2", "b3", "b4")
        or selected["C"] not in ("h0", "h1", "h2", "h3", "h4")
    ):
        raise ValueError("Unknown frozen version")
    data = dict(
        selected=selected,
        dev=development(root),
        final=summary(root, "final", selected, 300),
        validation=summary(root, "validation", selected, 40),
    )
    return PAGE.replace(
        "__DATA__", json.dumps(data, allow_nan=False).replace("<", r"\u003c")
    )


PAGE = r"""<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" href="data:,">
<title>T02-D 方销对接成功率比较 · LabBench-HL</title>
<style>
:root{--bg:#F5F6F9;--ink:#242633;--sub:#565E72;--rule:#BDC1CD;--accent:#A6473B;
--serif:"Songti SC","Source Han Serif SC","Noto Serif CJK SC",serif;--rail:222px}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.75 "PingFang SC","Source Han Sans SC","Noto Sans CJK SC",sans-serif;font-variant-numeric:tabular-nums}
h1,h2{font-family:var(--serif);font-weight:600;line-height:1.3;margin:0}
h1{text-wrap:balance;font-size:48px;letter-spacing:-.02em;margin:14px 0 16px}h2{font-size:26px}
p{max-width:42em;margin:0 0 1em}a{color:var(--accent);text-underline-offset:4px}
a:hover{text-decoration-thickness:2px}
button,select{font:inherit;color:inherit;background:transparent;cursor:pointer;border:0;padding:0}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
button,summary,select{touch-action:manipulation}
aside{position:fixed;inset:0 auto 0 0;width:var(--rail);padding:44px 24px;border-right:1px solid var(--rule);background:var(--bg);z-index:3}
.brand,.line,summary,.switch{display:flex;align-items:center}
.brand{gap:10px;white-space:nowrap;font-weight:600}
#menu{display:grid;place-items:center;width:32px;height:32px;color:var(--accent);border:1px solid;border-radius:3px;flex-shrink:0}
nav{margin-top:60px}nav a{display:block;text-decoration:none;color:var(--sub);padding:10px 0;font-size:16px}
nav a:hover,nav a.active{color:var(--ink);font-weight:600}
nav span,summary span{color:var(--accent);font:500 14px system-ui;margin-right:14px}
aside small{position:absolute;bottom:32px;color:var(--sub);font-size:14px}
.folded aside{width:80px}.folded aside :is(nav,small,strong){display:none}
main{margin-left:var(--rail);padding:48px clamp(24px,6vw,96px) 96px}
article{max-width:920px;margin:auto}.folded main{margin-left:80px}
.kicker,.note,figcaption{font-size:14px;line-height:1.75;color:var(--sub)}
.kicker{letter-spacing:.09em;font-weight:500}
details{margin-top:50px;border-top:1px solid var(--rule);scroll-margin-top:24px}
summary{padding:21px 0;cursor:pointer;list-style:none}
summary::-webkit-details-marker{display:none}summary:after{content:"＋";margin-left:auto;color:var(--sub)}
details[open]>summary:after{content:"－"}
.line{gap:10px;flex-wrap:wrap;justify-content:space-between;margin-bottom:14px}
.switch,select{border:1px solid var(--rule);border-radius:5px;font-size:15px;padding:3px}
.switch button{padding:4px 15px;border-radius:3px}.switch [aria-pressed=true]{background:var(--ink);color:var(--bg)}
select{padding:6px 10px}
table{width:100%;border-collapse:collapse;text-align:right;font-size:16px;line-height:1.45}
th,td{border-bottom:1px solid var(--rule);padding:12px 8px;vertical-align:middle}
th{font-weight:500}th:first-child{text-align:left;padding-left:0}th:last-child,td:last-child{padding-right:0}
thead th{font-size:15px;border-bottom-color:var(--sub);color:var(--sub)}
th small,td small{display:block;line-height:1.55;font-size:14px;font-weight:400;color:var(--sub)}
.rate{font-weight:600}.miss .flag{color:var(--accent);white-space:nowrap}#rounds .miss{color:var(--accent)}
#matrix tbody tr{cursor:pointer}
#matrix tbody tr:hover,#matrix .chosen{background:rgba(86,94,114,.055)}
#matrix tbody th button{text-align:left;text-decoration:underline;text-decoration-color:var(--rule);text-underline-offset:4px}
#matrix tbody th button:after{content:" ↘";font-size:14px;color:var(--sub)}
#matrix .extra th,#matrix .extra td{border-top:2px solid var(--sub)}
tfoot{font-size:15px;color:var(--sub)}
figure{margin:22px 0}
.cirow{display:grid;grid-template-columns:7em minmax(0,1fr) 11em;gap:18px;align-items:center;font-size:15px;margin:14px 0}
.cirow>span:last-child{text-align:right}
.track{height:25px;position:relative;margin:0 5px}
.track:before,.interval{position:absolute;top:50%;height:1px;background:var(--rule);width:100%;content:""}
.track:after{content:"";position:absolute;top:0;bottom:0;left:var(--goal);border-left:1px dashed var(--accent)}
.interval{left:var(--lo);width:calc(var(--hi) - var(--lo));height:5px;background:var(--sub);transform:translateY(-2px)}
.dot{position:absolute;left:var(--point);top:50%;width:11px;height:11px;border-radius:50%;background:var(--ink);transform:translate(-50%,-50%);z-index:1}
figcaption{margin-top:14px}.scroll{overflow:auto}
.sources{display:grid;grid-template-columns:7em 1fr;gap:14px;font-size:16px}
.sources div{display:flex;gap:8px 18px;flex-wrap:wrap;overflow-wrap:anywhere}
@media(max-width:950px){
aside,.folded aside{inset:0 0 auto;width:100%;padding:10px 5vw;border:0;border-bottom:1px solid var(--rule)}
aside small,.folded aside small{display:none}.folded aside strong{display:inline}
nav{margin-top:10px}main,.folded main{margin:0;padding:84px 5vw 60px}
details{scroll-margin-top:62px}
}
@media(max-width:620px){
.flag{display:block}body{font-size:16px}h1{font-size:32px}h2{font-size:22px}details{margin-top:34px}
table,thead th,tfoot{font-size:14px}th,td{padding:10px 3px}
th small,td small{font-size:13px}#matrix tbody th button:after{display:none}
#matrix,#metrics{table-layout:fixed}#matrix th:first-child,#metrics th:first-child{width:26%}
.cirow{grid-template-columns:1fr auto;gap:1px;font-size:14px}
.track{grid-column:1/-1;grid-row:2}
#rounds{min-width:500px}.sources{grid-template-columns:1fr;gap:6px}.sources div{margin-bottom:12px}
.switch button{padding:5px 10px}
}
</style>
</head>
<body>
<aside><div class="brand">
<button id="menu" aria-controls="nav" aria-expanded="true" aria-label="收起目录">
<svg width="18" height="18" viewBox="0 0 18 18" stroke="currentColor" stroke-width="1.6" fill="none" aria-hidden="true"><path d="M1 3h16M1 9h16M1 15h16"/></svg>
</button><strong>LabBench-HL</strong></div>
<nav id="nav" aria-label="目录">
<a href="#rates"><span>01</span>分组成功率</a>
<a href="#precision"><span>02</span>区间与耗时</a>
<a href="#development"><span>03</span>开发轮次</a>
<a href="#sources"><span>04</span>数据来源</a>
</nav><small>T02-D　/　MuJoCo</small></aside>
<main><article>
<header>
<div class="kicker">T02-D　/　2026-12-31 UTC</div>
<h1>方销对接能否逐组达到 99%？</h1>
<p id="lead"></p>
<p class="note">A 固定初稿，B 只调参数，C 用启发式学习（HL）根据开发反馈改写程序。三种方案使用相同的初始位置和误差源。<a href="PROTOCOL.md">查看预案</a></p>
</header>
<details id="rates" open><summary><span>01</span><h2>哪些条件下达到 99%？</h2></summary>
<div class="line"><div class="switch" role="group" aria-label="评估批次">
<button data-stage="final" aria-pressed="true">最终复测</button><button data-stage="validation" aria-pressed="false">独立验证</button>
</div><span class="note" id="threshold" aria-live="polite"></span></div>
<table id="matrix" aria-label="各组成功率和成功回合数"></table>
<figure><figcaption>表中列出实测成功率和成功回合数，低于 99% 标为“未达”。前五行是主组，末两行是附加组。接受方案还要求零违规。各组重复使用同一批位置，不能合并为独立样本。点击条件名称可查看区间与耗时。</figcaption></figure>
</details>
<details id="precision" open><summary><span>02</span><h2>成功率有多大不确定性？</h2></summary>
<div class="line"><label>条件　<select id="group"></select></label><span class="note" id="batch"></span></div>
<figure><div id="intervals" aria-live="polite"></div><figcaption id="scale"></figcaption></figure>
<table id="metrics" aria-label="分组耗时、重试与安全记录"></table>
<figure><figcaption>均时包含失败回合。重试按发生过重试的回合计。区间仅描述单组的不确定性。比较两种搜索方法还要看联合组的<a href="final/analysis/paired.csv">最终配对结果</a>。</figcaption></figure>
</details>
<details id="development" open><summary><span>03</span><h2>每轮改写挽回了多少回合，又损失了多少？</h2></summary>
<p>每轮重复同一批 13 个初始位置，每个位置测试七种条件。表中按位置与条件匹配相邻版本，分别统计转为成功和转为失败的回合数。</p>
<div class="line"><label>开发集　<select id="devgroup"><option value="all">全部七组</option></select></label>
<a class="note" href="ROUNDS.md">逐轮假设与改动 ↗</a></div>
<div class="scroll" tabindex="0"><table id="rounds" aria-label="开发版相邻轮次比较"></table></div>
<figure><figcaption id="choice"></figcaption></figure>
</details>
<details id="sources" open><summary><span>04</span><h2>如何核对这些结果？</h2></summary>
<div class="sources">
<strong>实验记录</strong><div><a href="README.md">README.md</a><a href="PROTOCOL.md">PROTOCOL.md</a><a href="ROUNDS.md">ROUNDS.md</a><a href="freeze.json">freeze.json</a></div>
<strong>最终复测</strong><div><a href="final/analysis/summary.csv">summary.csv</a><a href="final/analysis/paired.csv">paired.csv</a></div>
<strong>独立验证</strong><div><a href="validation/analysis/summary.csv">summary.csv</a><a href="validation/analysis/paired.csv">paired.csv</a></div>
<strong>开发记录</strong><div id="files"></div>
<strong>计算方法</strong><div><a href="analyze.py">analyze.py</a><a href="view.py">view.py</a></div>
</div></details>
</article></main>
<script>
const data=__DATA__;
const $=id=>document.getElementById(id);
const groups={reference:"位置",angle:"角度",fit:"公差与摩擦",sensor:"读数误差",combined:"联合误差",square:"无倒角",stress:"加压"};
const labels={A:"固定",B:"调参",C:"改写"};
const names={final:"最终复测",validation:"独立验证"};
const keys=Object.keys(groups),arms=Object.keys(labels);
const pct=x=>(x*100).toFixed(2).replace(/\.00$/,"")+"%";
const version=a=>a+" "+labels[a]+"<small>"+data.selected[a]+"</small>";
let stage="final";
const headings=title=>'<thead><tr><th scope="col">'+title+'</th>'+arms.map(a=>'<th scope="col">'+version(a)+'</th>').join("")+"</tr></thead>";
const line=(title,fn)=>'<tr><th scope="row">'+title+'</th>'+arms.map(a=>"<td>"+fn(a)+"</td>").join("")+"</tr>";
const passCount=(batch,a,size)=>keys.slice(0,size).filter(g=>batch.groups[g][a].pass_99).length;
const violations=(batch,a)=>keys.reduce((s,g)=>s+batch.groups[g][a].violations,0);
const final=data.final;
$("lead").textContent="最终复测每组另抽 300 个开局。改写程序 "+data.selected.C+" 在五个主组中有 "+passCount(final,"C",5)+" 组达到实测目标，计入附加条件后有 "+passCount(final,"C",7)+" 组达标，共 "+violations(final,"C")+" 回合违规。";
const options=keys.map(k=>'<option value="'+k+'">'+groups[k]+'</option>').join("");
$("group").innerHTML=options;
$("group").value="combined";
$("devgroup").insertAdjacentHTML("beforeend",options);
function draw(){
  const batch=data[stage],n=batch.n,g=$("group").value;
  $("threshold").textContent="每组成功至少 "+Math.ceil(.99*n)+" / "+n+" 回合达标";
  $("matrix").innerHTML=headings("条件")+"<tbody>"+keys.map((key,i)=>{
    const cells=arms.map(a=>{
      const x=batch.groups[key][a];
      return '<td class="'+(x.pass_99?'':'miss')+'"><span class="rate">'+pct(x.rate)+'</span><small>'+x.successes+'/'+n+(x.pass_99?'':' <span class="flag">未达</span>')+'</small></td>';
    }).join("");
    return '<tr data-key="'+key+'" class="'+(i===5?'extra ':'')+(key===g?'chosen':'')+'"><th scope="row"><button type="button" aria-controls="precision">'+groups[key]+'</button></th>'+cells+'</tr>';
  }).join("")+"</tbody><tfoot>"+line("主组达标",a=>passCount(batch,a,5)+" / 5")+
    line("七组达标",a=>passCount(batch,a,7)+" / 7")+line("违规回合",a=>violations(batch,a))+"</tfoot>";
  const rows=batch.groups[g];
  $("batch").textContent=names[stage]+" · 每种方案 "+n+" 回合";
  const min=Math.max(0,Math.min(95,5*Math.floor(Math.min(...arms.map(a=>rows[a].wilson_low))*20)));
  const pos=x=>Math.max(0,Math.min(100,(x*100-min)*100/(100-min)))+"%";
  $("intervals").innerHTML=arms.map(a=>{
    const r=rows[a];
    return '<div class="cirow"><span>'+a+' '+labels[a]+'　'+pct(r.rate)+'</span><div class="track" aria-hidden="true" style="--lo:'+pos(r.wilson_low)+';--hi:'+pos(r.wilson_high)+';--point:'+pos(r.rate)+';--goal:'+pos(.99)+'"><i class="interval"></i><i class="dot"></i></div><span>'+pct(r.wilson_low)+' – '+pct(r.wilson_high)+'</span></div>';
  }).join("");
  $("scale").textContent="横轴范围为 "+min+"% 至 100%。圆点表示实测成功率，横线表示双侧 Wilson 95% 置信区间，虚线标出 99%。实测达标不能保证总体成功率的区间下限也达到 99%。";
  $("metrics").innerHTML=headings(groups[g])+"<tbody>"+line("成功回合",a=>rows[a].successes+"/"+n)+
    line("均时（秒）",a=>rows[a].mean_seconds.toFixed(2))+line("重试回合",a=>rows[a].retries)+
    line("违规回合",a=>rows[a].violations)+line("Z 力峰值（N）",a=>rows[a].peak_z_n.toFixed(2))+"</tbody>";
}
function rounds(){
  const g=$("devgroup").value;
  $("rounds").innerHTML="<thead><tr><th>版本</th><th>成功回合</th><th>失败转成功</th><th>成功转失败</th><th>违规</th><th>均时（秒）</th></tr></thead><tbody>"+
    data.dev.map((row,i)=>{
      const r=row[g],v="h"+i;
      return '<tr><th scope="row">'+v+(v===data.selected.C?" · 入选":"")+"</th><td>"+r.ok+"/"+r.n+"</td><td>"+(r.gained??"—")+'</td><td class="'+(r.lost?"miss":"")+'">'+(r.lost??"—")+"</td><td>"+r.violations+"</td><td>"+r.seconds.toFixed(2)+"</td></tr>";
    }).join("")+"</tbody>";
  $("choice").textContent="C 方案冻结为 "+data.selected.C+"。选版依次比较违规数、最弱组成功数、总成功数、总步数及版本先后。开发回合只用于改写与选版。";
}
$("files").innerHTML=data.dev.map((_,i)=>'<a href="dev/h'+i+'/scores.csv">h'+i+'/scores.csv</a>').join("");
const narrow=matchMedia("(max-width:950px)");
function fold(yes){
  document.body.classList.toggle("folded",yes);
  $("menu").setAttribute("aria-expanded",String(!yes));
  $("menu").setAttribute("aria-label",yes?"展开目录":"收起目录");
}
fold(narrow.matches);
narrow.addEventListener("change",()=>fold(narrow.matches));
$("menu").onclick=()=>fold(!document.body.classList.contains("folded"));
const nav=[...document.querySelectorAll("nav a")];
nav.forEach(link=>link.onclick=()=>{
  $(link.hash.slice(1)).open=true;
  if(narrow.matches)fold(true);
});
function highlight(){
  const active=nav.filter(link=>$(link.hash.slice(1)).getBoundingClientRect().top<150).pop()||nav[0];
  nav.forEach(link=>link.classList.toggle("active",link===active));
}
window.addEventListener("scroll",highlight,{passive:true});
document.querySelectorAll("[data-stage]").forEach(button=>button.onclick=()=>{
  stage=button.dataset.stage;
  document.querySelectorAll("[data-stage]").forEach(b=>b.setAttribute("aria-pressed",String(b===button)));
  draw();
});
$("matrix").onclick=event=>{
  const row=event.target.closest("tr[data-key]");
  if(!row)return;
  $("group").value=row.dataset.key;
  $("precision").open=true;
  draw();
  $("group").focus({preventScroll:true});
  $("precision").scrollIntoView({block:"start"});
};
$("group").onchange=draw;
$("devgroup").onchange=rounds;
draw();rounds();highlight();
</script>
</body></html>
"""


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    (root / "index.html").write_text(render(root), encoding="utf-8")
