"""Build a standalone offline viewer. Run python3 view/build.py from any directory."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAB = next(p for p in (ROOT.parent.parent, ROOT.parent.parent/'outputs'/'DiceLab')
           if (p/'web'/'table-engine.js').is_file())


def build():
    engine=(LAB/'web'/'table-engine.js').read_bytes()
    digest=hashlib.sha256(engine).hexdigest()
    def load(name):
        return json.loads((ROOT/'prob'/name).read_bytes())
    data={}
    for mode in ['15','50','69','mix']:
        d={k:load(f'{k}-{mode}.json') for k in ('policy','hands','scores')}
        check=d['scores']['validation']
        assert check['verified'] and check['engineSHA256']==digest
        assert len(d['hands'])==252==len(d['policy'])
        assert sum(r['weight'] for r in d['hands'])==7776
        assert all(d['policy'][r['hand']]['']==r['action'] for r in d['hands'])
        data[mode]=d
    packed=json.dumps(data,separators=(',',':')).replace('<',r'\u003c')
    path=ROOT/'上限实验.html'
    path.write_text(PAGE.replace('/*ENGINE*/',engine.decode()).replace('/*DATA*/',packed),encoding='utf-8')
    print(path.name,path.stat().st_size,'bytes')


PAGE=r'''<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>胜率上限实验 · DiceLab</title>
<style>
*{box-sizing:border-box}
:root{--blue:#2155be;--ink:#172b49;--muted:#516782;--line:#dbe4ef;--teal:#087b70;color:var(--ink);background:#f3f6fb;font:15px/1.65 Inter,"Helvetica Neue","PingFang SC","Microsoft YaHei",system-ui,sans-serif;font-variant-numeric:tabular-nums}
body,h1,h2,h3,p{margin:0}
main,nav{margin:auto;width:min(1130px,93vw)}
header,section,details{background:white;border:1px solid var(--line)}
header{border-width:0 0 1px}
nav,.row,.history,.actions,.pre{display:flex;align-items:center;gap:10px}
nav,.row{justify-content:space-between}
nav{height:68px}
.logo{display:flex;align-items:center;gap:8px;font:800 25px/1 "Avenir Next",system-ui,sans-serif;color:var(--ink);letter-spacing:-1px}
.logo svg{width:30px}
a{color:var(--blue);text-decoration:none;font-weight:600}
a:hover{text-decoration:underline}
main{padding:28px 0 55px}
h1{text-wrap:balance;font-size:clamp(23px,3vw,30px);line-height:1.4;letter-spacing:-.02em}
h2{font-size:18px}
p,small{color:var(--muted);font-size:14px}
h1+p{margin-top:6px}
.row{flex-wrap:wrap}
button,select{font:inherit;color:inherit;cursor:pointer}
button{border:1px solid var(--line);background:white;color:var(--blue);font-size:14px;font-weight:600;padding:7px 12px;border-radius:9px;min-height:39px}
button:hover{background:#f1f6ff;border-color:#98b0d8}
button:disabled{color:#788696;cursor:default;background:white}
:focus-visible,.cube:focus-within{outline:3px solid #245bc8;outline-offset:3px}
.targets{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin:21px 0 14px}
.targets button{text-align:left;padding:15px 19px;border-radius:14px;color:var(--ink)}
.targets strong{font-size:16px}
.targets em{font-style:normal;font-size:13px;font-weight:500;color:var(--muted)}
.targets .mark{display:inline-flex;align-items:center;justify-content:center;color:transparent;border:1px solid #c8d4e6;border-radius:100%;font-size:13px;width:20px;height:20px}
.targets [aria-pressed=true]{border-color:var(--blue);box-shadow:inset 0 0 0 1px var(--blue);background:#f4f8ff}
.targets [aria-pressed=true] .mark{color:white;background:var(--blue)}
.targets b{display:block;font-size:clamp(23px,3vw,33px);font-weight:650;letter-spacing:-.04em;line-height:1.4;margin-top:5px}
.targets [aria-pressed=true] b{color:var(--blue)}
.stats{border-radius:13px;background:#e6efff;color:#244779;display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:18px;padding:16px 21px}
.stats p{color:#34547d;margin-top:3px}
.pre{gap:21px}
.pre b{display:block;color:#184ba8;font-size:21px}
.grid{display:grid;gap:16px;grid-template-columns:0.87fr 1.13fr;margin:16px 0}
section,details{border-radius:15px;padding:clamp(17px,2.1vw,25px)}
section{min-width:0}
#dice,.seats{display:grid;gap:11px;grid-template-columns:repeat(5,minmax(0,1fr));margin:14px 0 9px}
.cube{display:block;position:relative;border-radius:14px;background:linear-gradient(#fff,#f4f7fc);border:1px solid #cad7e8;box-shadow:0 3px 0 #e1e9f4,0 5px 10px #132f5907;padding:13%}
.cube:hover{border-color:var(--blue)}
.cube select{position:absolute;inset:0;width:100%;height:100%;opacity:0}
.cube span{display:grid;aspect-ratio:1;grid-template:repeat(3,1fr)/repeat(3,1fr);gap:6%;padding:4%}
.cube i{background:#203757;border-radius:50%}
.cube[data-d="1"] i,.cube[data-d="4"] i{background:#cf482e}
.cube[data-d="1"] i{transform:scale(1.6)}
.seats{grid-template-columns:1fr 1fr;background:#ecf1f8;padding:4px;gap:4px;border-radius:11px;margin-top:20px}
.seats button{background:transparent;border-color:transparent;color:var(--muted);border-radius:8px}
.seats [aria-pressed=true]{background:white;color:var(--blue);box-shadow:0 1px 5px #2236561a}
.chance{display:flex;align-items:baseline;justify-content:space-between;gap:8px;margin:16px 0 3px}
.chance b{font-size:30px;color:var(--teal);letter-spacing:-.03em}
.meter{height:9px;border-radius:6px;background:#e9eff6;overflow:hidden;margin-bottom:13px}
.meter i{display:block;height:100%;background:#129386}
.history{flex-wrap:wrap;gap:6px;margin-top:13px}
.history:empty{display:none}
.history span{border-radius:6px;color:#2b528c;background:#edf4ff;font-size:13px;padding:3px 8px}
.history .them{color:#784415;background:#fff1de}
.suggest{background:#eff8f7;border-radius:12px;padding:15px 19px;margin:13px 0;color:#145d59}
.suggest h3{color:#08796e;font-size:26px;line-height:1.35;margin:3px 0}
.suggest p{color:#33615f}
#paths{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:10px}
#paths button{padding:8px}
#paths small{display:block;font-size:13px;font-weight:500}
.actions{gap:6px}
.actions button{border:none;padding:4px 8px}
summary{font-weight:650;color:var(--blue);cursor:pointer}
details p{margin-top:10px}
footer{color:var(--muted);font-size:13px;margin-top:14px}
@media(max-width:800px){.grid{grid-template-columns:minmax(0,1fr)}#dice{max-width:440px}.stats{grid-template-columns:auto;gap:9px}.pre b{display:inline;margin-left:9px;font-size:16px}.targets button{padding:12px}}
@media(max-width:600px){.targets{grid-template-columns:1fr 1fr;gap:8px;margin:14px 0 10px}.targets strong{font-size:14px}.targets em{font-size:12px}.targets button{padding:10px 13px}.row{gap:5px}.targets b{margin:0}.stats{padding:12px 14px}.stats strong{font-size:14px}.pre{gap:14px}p,small,nav a,button{font-size:13px}main{padding-top:18px}.grid{gap:12px;margin:12px 0}.logo{font-size:22px}nav{height:58px}#dice{gap:7px}.cube{border-radius:10px}#paths button{padding:7px 3px}.seats{margin:12px 0 8px}.chance{margin-top:8px}.chance b{font-size:25px}h2{font-size:16px}.actions button{padding-inline:4px}}
@media(max-width:360px){.targets button{padding:8px 10px}section,details{padding:12px}#paths{grid-template-columns:1fr 1fr}.pre{gap:10px}.pre b{font-size:14px}}
</style></head>
<body>
<header><nav><a class="logo" href="../../DiceLab.html#tests"><svg viewBox="0 0 32 34" aria-hidden="true"><path d="M1 8 16 0 31 8 16 16Z" fill="#5989ea"/><path d="M1 9 15 17V34L1 26Z" fill="#2256be"/><path d="M31 9 17 17V34L31 26Z" fill="#163b8b"/><g fill="white"><ellipse cx="16" cy="8" rx="3" ry="1.8"/><circle cx="6" cy="16" r="1.8"/><circle cx="11" cy="26" r="1.8"/><circle cx="21" cy="25" r="1.8"/><circle cx="24" cy="21" r="1.8"/><circle cx="27" cy="17" r="1.8"/></g></svg>DiceLab</a><a href="README.md">查看实验方法 ↗</a></nav></header>
<main>
<h1>面对固定打法，最多能赢多少？</h1>
<p>双人简版，双方各五颗骰子。你看不到对手的骰子。选一种对手，查看先后手各占一半时的最高胜率。</p>
<div id="targets" class="targets" role="group" aria-label="选择对手"></div>
<div class="stats" id="stats" aria-live="polite"></div>
<div class="grid">
<section><div class="row"><h2>换一手骰子试试</h2><button id="roll">重新摇骰</button></div>
<div id="dice" role="group" aria-label="我的五颗骰子"></div>
<p>点一颗骰子改点数，或重新摇五颗。</p>
<div class="seats" role="group" aria-label="谁先叫"><button data-seat="0">我先叫</button><button data-seat="1">对手先叫</button></div>
<div class="chance"><strong>这手骰子的最高胜率</strong><b id="chance" aria-live="polite"></b></div>
<div class="meter"><i id="bar"></i></div><p id="hand-note"></p>
</section>
<section><div class="row"><h2>跟着最优打法走一局</h2><div class="actions"><button id="back">退一步</button><button id="home">回到开局</button></div></div>
<div id="step" aria-live="polite"></div>
<p id="prompt"></p><div id="paths" role="group" aria-labelledby="prompt"></div></section>
</div>
<details><summary>为什么能算出上限？</summary>
<p>每人摇五颗公平骰子，有 7,776 种等可能的排列。合并顺序不同的同一手骰子后，有 252 种手牌。我们按每手实际出现的次数计分，分别计算先叫和后叫。</p>
<p>每次轮到你，电脑逐个比较所有合法叫法和开骰，先看哪些对手手牌符合之前的叫法，再算每种选择最终能赢多少。你看不到对手的牌，同样的信息只能选同一招。如果有多招并列，只展示其中一招。</p>
<p>对手会估计上一手叫法成立的概率。低于它的开骰门槛时就开，否则选择最可能成立的合法叫法，同分时选编号小的。到达最高叫法时必须开骰。1 开始时是万能点，第一次有人叫 1 后，本局 1 只算自己。</p>
<p id="proof"></p></details>
<footer>胜率由完整枚举计算，显示时四舍五入。对手若改变打法或换成真人，这些上限就不再适用。</footer>
</main>
<script>
/*ENGINE*/
const db=/*DATA*/;
const q=s=>document.querySelector(s),fmt=n=>n.toLocaleString('zh-CN'),pct=x=>x.toFixed(2)+'%';
const names={'15':'很少开骰','50':'灰狼','69':'常开骰',mix:'身份未知'};
const orders=['50','15','69','mix'];
const act=a=>a?'叫 '+Math.ceil(a/6)+' 个 '+((a-1)%6+1):'开骰';
const pips=[[],[5],[1,9],[1,5,9],[1,3,7,9],[1,3,5,7,9],[1,3,4,6,7,9]];
let mode='50',dice=[1,2,3,4,4],seat=0,tree,path=[];
q('#targets').innerHTML=orders.map(id=>`<button data-mode="${id}"><span class="row"><strong>${names[id]}</strong><span aria-hidden="true" class="mark">✓</span></span><b>${pct(db[id].scores.equal.pct)}</b><em>${id==='mix'?'三者等概率':'开骰门槛 '+id+'%'}</em></button>`).join('');
q('#dice').innerHTML=dice.map((_,i)=>`<label class="cube"><span aria-hidden="true"></span><select aria-label="第 ${i+1} 颗骰子点数">${[1,2,3,4,5,6].map(v=>`<option value="${v}">${v} 点</option>`).join('')}</select></label>`).join('');
function branch(){return {weight:0,wins:0,openWins:0,children:new Map()};}
// A terminal event may have different outcomes for indistinguishable hidden hands.
// Collect exact outcome and reply masses on each public prefix of the strategy.
function replay(id,hand,start){
  const d=db[id],policy=d.policy[hand.join('')],root=branch();
  for(const level of id==='mix'?[.15,.50,.69]:[d.scores.threshold])for(const r of d.hands){
    const other=Array.from(r.hand,Number),h=[],nodes=[root],players=start?[other,hand]:[hand,other];
    let cur=root;
    while(true){
      const mine=h.length%2===start;
      const a=mine?policy[h.join(',')]:DiceTable.choose(2,other,h,level);
      if(!Number.isInteger(a))throw Error('策略与对局记录不一致');
      cur.mine=mine;
      if(mine&&h.length&&DiceTable.settle(players,h).winner===start)cur.openWins+=r.weight;
      if(!cur.children.has(a))cur.children.set(a,branch());
      cur=cur.children.get(a);nodes.push(cur);
      if(!a)break;
      h.push(a);
    }
    const won=DiceTable.settle(players,h).winner===start;
    for(const node of nodes){node.weight+=r.weight;if(won)node.wins+=r.weight;}
  }
  const ref=d.hands.find(r=>r.hand===hand.join(''));
  if(root.wins!==ref[start?'second':'first']||root.weight!==(id==='mix'?3:1)*7776)throw Error('重放核验失败');
  return root;
}
function reset(){
  const s=db[mode].scores,unknown=mode==='mix';
  for(const b of document.querySelectorAll('[data-mode]'))b.setAttribute('aria-pressed',b.dataset.mode===mode);
  for(const b of document.querySelectorAll('[data-seat]'))b.setAttribute('aria-pressed',+b.dataset.seat===seat);
  document.querySelectorAll('.cube').forEach((c,i)=>{
    const v=dice[i];c.dataset.d=v;c.querySelector('select').value=v;
    c.querySelector('span').innerHTML=pips[v].map(p=>`<i style="grid-area:${Math.ceil(p/3)} / ${(p-1)%3+1}"></i>`).join('');
  });
  q('#stats').innerHTML=`<div><strong>${unknown?'每局从三种对手中随机选一位，身份保密。':'对手是'+names[mode]+'，按固定规则行动。'}</strong>
  <p>${unknown?'每位出现的机会都是三分之一，只能根据叫法猜它是谁。':'它认为上一手成立的概率低于 '+mode+'% 就开骰。'} 这个上限只适用于当前对手设定。</p></div>
  <div class="pre"><small>你先叫<b>${pct(s.first.pct)}</b></small><small>你后叫<b>${pct(s.second.pct)}</b></small></div>`;
  q('#proof').textContent='这一项共计 '+fmt(s.equal.total)+' 种等可能的情况，包含双方骰子、先后手'+(unknown?'和对手身份':'')+'，最优打法能赢其中的 '+fmt(s.equal.wins)+' 种。';
  tree=replay(mode,[...dice].sort(),seat);
  const val=pct(100*tree.wins/tree.weight);
  q('#chance').textContent=val;q('#bar').style.width=val;
  q('#hand-note').textContent='只看你拿到这五颗骰子且'+(seat?'对手':'你')+'先叫的情况。上方总胜率还算入了其他手牌和另一种先后手。';
  path=[];show();
}
function show(){
  let node=tree;
  const history=[];
  function advance(action){
    history.push(`<span class="${node.mine?'me':'them'}">${node.mine?'你':'对手'}${act(action)}</span>`);
    node=node.children.get(action);
  }
  for(const reply of path){
    if(node.mine)advance(node.children.keys().next().value);
    advance(reply);
  }
  let title='等对手先叫',caption='轮到对手',note='选一种开局，看你该怎么回应。',alternative='';
  if(node.mine){
    const best=node.children.keys().next().value;
    if(best&&history.length)alternative=' 若现在就开骰，胜率为 '+pct(100*node.openWins/node.weight)+'。';
    title=act(best);caption='你的最优动作';note=best?'这样叫并继续按最优打法，胜率为 ':'开骰后你赢的机会为 ';
    advance(best);
  }else if(!node.children.size){
    caption='对手已开骰';title='本局结束';note='对手开骰后你赢的机会为 ';
  }
  const over=!node.children.size;
  q('#step').innerHTML=`<div class="history">${history.join('')}</div>
    <div class="suggest"><span>${caption}</span><h3>${title}</h3>
    <p>${seat&&!path.length?note:note+pct(100*node.wins/node.weight)+'。'+alternative}</p></div>`;
  q('#prompt').textContent=over?'这里汇总所有与叫法相符的暗骰。可以退一步看另一种回应。':'对手可能怎么回应？选一项继续。百分比表示出现的机会。';
  q('#paths').innerHTML=Array.from(node.children).sort((a,b)=>b[1].weight-a[1].weight).map(([a,c])=>
    `<button data-reply="${a}">${act(a)}<small>${pct(100*c.weight/node.weight)}</small></button>`).join('');
  q('#back').disabled=q('#home').disabled=!path.length;
}
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{mode=b.dataset.mode;reset();});
document.querySelectorAll('[data-seat]').forEach(b=>b.onclick=()=>{seat=+b.dataset.seat;reset();});
document.querySelectorAll('.cube select').forEach((el,i)=>el.onchange=()=>{dice[i]=+el.value;reset()});
q('#roll').onclick=()=>{dice=dice.map(()=>1+Math.floor(Math.random()*6));reset();};
q('#back').onclick=()=>{path.pop();show();};
q('#home').onclick=()=>{path=[];show();};
q('#paths').onclick=e=>{
  const b=e.target.closest('button');if(!b)return;
  path.push(+b.dataset.reply);show();q('#back').focus({preventScroll:true});
};
reset();
</script></body></html>'''


if __name__=='__main__':
    build()
