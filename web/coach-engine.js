// Local two-player practice. Cards are data, never executable browser code.
// A bid is (quantity - 1) * 6 + face; zero always means challenge.
(() => {
  'use strict';
  const { DiceTable: table, Dice, LAB } = window;
  const presets = Object.freeze({
    normal: Object.freeze({bid:null,threshold:.5,only:false}),
    steady: Object.freeze({bid:null,threshold:.69,only:false}),
    bold: Object.freeze({bid:19,threshold:.15,only:false}),
    fours: Object.freeze({bid:19,threshold:.5,only:true})
  });

  const isBid = a => Number.isInteger(a) && a >= 13 && a <= 60;
  function cardOf(input) {
    if (!input || typeof input!=='object' || Array.isArray(input)) throw Error('请选择一张策略卡。');
    const {bid, threshold, only} = input;
    if (bid!==null && !isBid(bid)) throw Error('双人桌可以叫 3 至 10 个，点数为 1 至 6。');
    if (!Number.isFinite(threshold) || threshold<0 || threshold>1) throw Error('开骰门槛应在 0% 至 100% 之间。');
    if (typeof only!=='boolean') throw Error('请选择能否换一种叫法。');
    if (only && bid===null) throw Error('请先选一个指定叫法，例如「4 个 1」。');
    return {bid,threshold,only};
  }
  function text(a) {
    if (a===0) return '开骰';
    if (!isBid(a)) throw Error('叫法超出了双人桌的范围。');
    return `叫 ${Math.ceil(a/6)} 个 ${(a-1)%6+1}`;
  }
  function describe(input) {
    const {bid,threshold,only}=cardOf(input);
    if (only) return `固定叫「${text(bid).slice(2)}」。如果对手已经叫到这个数或更高，就开骰。`;
    const intro = bid===null ? '' : `每局第一次轮到你时，优先叫「${text(bid).slice(2)}」。叫不了或再次轮到你时，`;
    const challenge = threshold===0 ? '只在无法加叫时开骰' :
      `估计上家叫骰成立的概率低于 ${Number((threshold*100).toFixed(6))}% 或无法再加叫时开骰`;
    return intro+challenge+'。需要叫骰时，选最可能够数的叫法。';
  }

  // Only validated numeric literals enter this fixed source template. Keep the
  // probability recurrence and tie rule identical to those in table-engine.js.
  function python(input) {
    const {bid,threshold,only}=cardOf(input);
    return `def tails(p):
    mass = [1.0, 0, 0, 0, 0, 0]
    for i in range(1, 6):
        for k in range(i, 0, -1):
            mass[k] = mass[k] * (1 - p) + mass[k - 1] * p
        mass[0] = mass[0] * (1 - p)
    for k in range(4, -1, -1):
        mass[k] = mass[k] + mass[k + 1]
    return mass


def chance(o, action, plain, wild):
    face = (action - 1) % 6 + 1
    quantity = (action - 1) // 6 + 1
    extra = o["wild_active"] and face != 1
    need = quantity - o["my_dice"].count(face)
    if extra:
        need = need - o["my_dice"].count(1)
    if need > 5:
        return 0
    return (wild if extra else plain)[max(0, need)]


def decide(observation):
    bid = ${bid===null?'None':bid}
    threshold = ${threshold}
    only = ${only?'True':'False'}
    o = observation
    legal = o["legal_actions"]
    if only:
        return bid if bid in legal else 0
    if len(o["history"]) <= 1 and bid in legal:
        return bid
    plain, wild = tails(1 / 6), tails(1 / 3)
    if o["history"]:
        if len(legal) == 1 or chance(o, legal[1] - 1, plain, wild) < threshold:
            return 0
    best, score = legal[-1], -1
    for action in legal:
        if action:
            p = chance(o, action, plain, wild)
            if p > score:
                best, score = action, p
    return best
`;
  }


  // Small, explicit Chinese grammar. Unrecognized clauses are errors; never
  // accept arbitrary code or silently discard an instruction.
  function parse(input,base=presets.normal) {
    const fail=error=>({ok:false,error});
    const help='我能读懂「稳一点」「只喊四个 1」「优先叫 3 个 5」或「开骰门槛 50%」。也可以直接选策略卡。';
    if (typeof input!=='string' || !input.trim()) return fail('先说一个打法。'+help);
    if (input.length>180) return fail('这句话比较长，请先试一个简单的打法。'+help);
    try {
      const previous=cardOf(base);
      let s=input.normalize('NFKC').replace(/[\s，,。！!、?？“”「」‘’：:]/g,'').replace(/\.+$/,'');
      const before=s;
      s=s.replace(/^(?:我(?:从来)?(?:没玩过|不会玩|是(?:个)?新手|是初学者)|我是零基础|第一次玩)/,'')
        .replace(/^(?:先|请)?(?:教我|带我(?:玩)?|陪我(?:玩)?)(?:玩)?(?:一局|1局|一把|1把|一盘|吹牛骰|怎么(?:玩|叫骰))?/,'')
        .replace(/^(?:再|然后)?(?:请)?帮我(?:想|选|设计|推荐)(?:一?个|一?种)(?:适合新手的)?(?:打法|策略)/,'');
      if (!s && before) return {ok:true,card:{...presets.normal}};
      s=s.replace(/^(?:(?:请|麻烦|再)?(?:帮我|给我)|我(?:希望|想要|想|要|喜欢)(?:打得|打的|来个|用)?)?/,'')
        .replace(/^(?:一个|一种|来个|来一个|改成|换成|换个|试试|试一下)/,'')
        .replace(/(?:的)?(?:打法|策略|方案)?(?:吧|就行|试试|可以吗)?$/,'');

      const match=[...s.matchAll(/([0-9一二两三四五六七八九十]+)(?:个|颗|粒|x|×)([0-9一二两三四五六七八九十]+)/g)];
      if (match.length>1) return fail('一次只能设置一种固定叫法。请先选一个，例如「优先叫 4 个 1」。');
      let bid=null,only=false;
      if (match.length) {
        const digit=v=>/^\d+$/.test(v)?Number(v):v.length===1?'零一二三四五六七八九十'.indexOf(v.replace('两','二')):-1;
        const q=digit(match[0][1]),f=digit(match[0][2]);
        if (q<3 || q>10 || f<1 || f>6) return fail('双人桌每次要叫 3 至 10 个，点数为 1 至 6。例如「叫 4 个 1」。');
        bid=(q-1)*6+f;
        s=s.replace(match[0][0],'#');
        only=/(只|总是|每次都|永远|一直|不行就开|否则开|不能叫就开)/.test(s);
        s=s.replace(/(?:开局|第一步|第一次|首轮|每局)?(?:永远只|每次都只|只|总是|每次都|永远|一直|首次优先|优先|先|直接|首|尽量)?(?:叫|喊|报)?#(?:点)?(?:不行就开骰?|否则开骰?|不能叫就开骰?)?/,'');
      }
      let threshold=null;
      const th=s.match(/(?:(?:开骰|开|质疑)(?:的)?门槛|门槛|阈值|(?:对方|上家)?(?:叫骰|叫法)?(?:成立)?(?:概率)?低于)(?:调整为|调成|设为|定在|调到|改成|为)?(\d+(?:\.\d+)?)%(?:(?:就|再)?开骰?)?/);
      if (th) {
        threshold=Number(th[1])/100;
        if (threshold>1) return fail('开骰门槛只能设置为 0% 至 100% 之间的百分数。');
        s=s.replace(th[0],'');
      }
      if (bid!==null || threshold!==null) s=s.replace(/^(?:然后|其他时候|其它时候|之后|再|接着|改成|换成)/,'');
      const styles=[
        [/^(?:稳健|稳妥|稳|保守|谨慎|少冒险|不冒险|早开骰|多开骰|不轻信|不够稳就开)(?:型|些|一些|一点|点)?$/,'steady'],
        [/^(?:激进|大胆|冒险|敢诈|爱诈唬?|诈唬?|爱吹牛|吹牛|多跟叫|少开骰)(?:型|些|一些|一点|点)?$/,'bold'],
        [/^(?:普通|一般|正常|默认|概率|按概率|看概率|标准|均衡|常规|新手|看骰子再叫|看手牌再叫|按概率叫骰)(?:型|些|一些|一点|点)?$/,'normal']
      ];
      const style=styles.find(([re])=>re.test(s))?.[1];
      if (!style && (s || (bid===null && threshold===null))) return fail(help);
      if (only && (threshold!==null || style)) return fail('只叫指定的数量和点数时，不能再设另一种打法。试试「优先叫 4 个 1，开骰门槛 50%」。');
      if (threshold!==null && style) return fail('请只选一种风格或一个具体门槛，例如「开骰门槛 60%」。');
      // A standalone threshold requests probability play. A strict one-bid
      // card has no threshold, so start a normal card in that case.
      const profile=style?presets[style]:previous.only?presets.normal:previous;
      const card={bid:bid??profile.bid, threshold:only ? .5 : threshold??profile.threshold,only};
      return {ok:true,card:cardOf(card)};
    } catch (err) {
      return fail(err.message);
    }
  }

  function act(card,hand,h,legal) {
    if (card.only) return legal.includes(card.bid)?card.bid:0;
    if (h.length<=1 && legal.includes(card.bid)) return card.bid;
    return table.choose(2,hand,h,card.threshold);
  }
  function choose(input,hand,h) {
    const card=cardOf(input);
    if (!Array.isArray(hand) || hand.length!==5 || Array.from(hand).some(f=>!Number.isInteger(f)||f<1||f>6))
      throw Error('需要自己的 5 颗骰子，每颗为 1 至 6 点。');
    return act(card,hand,h,table.legal(2,h));
  }

  const thresholds = new Map([['trust',.15],['probability',.5],['skeptic',.69],['0.15',.15],['0.5',.5],['0.69',.69]]);
  function rival(input) {
    if (typeof input==='string') {
      if (thresholds.has(input)) return (hand,h)=>table.choose(2,hand,h,thresholds.get(input));
      if (!LAB?.models?.some(m=>m.id===input) || !LAB.weights?.[input] || !Dice?.infer)
        throw Error('此陪练不可用。可以先选择概率型陪练。');
      return (hand,h,legal,unit)=>{
        const p=Dice.infer(input,hand,h,h.length%2).probs;
        let last;
        for (const a of legal) {
          if (p[a]>0) {
            last=a;
            unit-=p[a];
            if (unit<0) return a;
          }
        }
        if (last===undefined || unit>1e-8) throw Error('模型未能选出合法动作，请改用概率型陪练。');
        return last;
      };
    }
    const card=cardOf(input);
    return (hand,h,legal)=>act(card,hand,h,legal);
  }

  // Same schedule as compare.js. Each pair consumes the same number of draws
  // even if one policy ends a hand earlier. No history-dependent deal drift.
  function generator(seed) {
    let t=seed|0;
    return ()=>{
      t=(t+0x6D2B79F5)|0;
      let r=Math.imul(t^(t>>>15),1|t);
      r^=r+Math.imul(r^(r>>>7),61|r);
      return ((r^(r>>>14))>>>0)/4294967296;
    };
  }

  function game(card,opponent,hands,seat,units) {
    const h=[];
    for (let round=0;round<49;round++) {
      const role=round%2, hand=hands[role], legal=table.legal(2,h);
      const a=role===seat?act(card,hand,h,legal):opponent(hand,h,legal,units[round]);
      if (!legal.includes(a)) throw Error('此局出现非法叫法，试赛未完成。请检查策略卡。');
      if (a===0) {
        const {winner,caller,bidder,count}=table.settle(hands,h);
        return {hands,actions:h.concat(0),winner,seat,won:winner===seat,count,caller,bidder};
      }
      h.push(a);
    }
    throw Error('叫骰次数越界，试赛未完成。');
  }

  // The observational unit is a matched pair, not an individual game.
  // Avoid reporting a zero-width sampling interval for a constant sample.
  function interval(points,min,max) {
    const n=points.length, avg=points.reduce((a,b)=>a+b,0)/n;
    const se=Math.sqrt(points.reduce((a,b)=>a+(b-avg)**2,0)/(n*(n-1)));
    const margin=se>0 ? 1.96*se : (max-min)*Math.sqrt(Math.log(40)/(2*n));
    return {lo:Math.max(min,avg-margin),hi:Math.min(max,avg+margin),se,
      method:se>0?'paired-normal':'paired-hoeffding'};
  }

  function summarize(card,opponent,seed,rows) {
    const games=rows.length;
    const pairs=[], freq=Array(61).fill(0);
    let firstWins=0,secondWins=0,challenged=0;
    for (let i=0;i<games;i+=2) {
      const a=rows[i],b=rows[i+1];
      firstWins+=+a.won;
      secondWins+=+b.won;
      pairs.push((+a.won + +b.won)/2);
      freq[b.actions[0]]++;
      if (a.actions[1]===0) challenged++;
    }
    const wins=firstWins+secondWins, openingCount=Math.max(...freq);
    return {card,opponent,seed,games,wins,rate:wins/games,firstWins,secondWins,
      ...(window.CoachLab?.adaptive(opponent)?{method:'single-series'}:interval(pairs,0,1)),rows,habit:{opening:freq.indexOf(openingCount),openingCount,
        openings:pairs.length,challenged,responses:pairs.length,openingCounts:freq}};
  }

  async function duel(input,opponent='full-29',options={}) {
    if (!table) throw Error('未找到裁判，请重新打开完整的 DiceLab。');
    const card=cardOf(input);
    const other=typeof opponent==='string'?opponent:cardOf(opponent);
    const teacher=window.CoachLab?.list.find(x=>x.id===other);
    const mem=teacher?CoachLab.fresh():null;
    let snap;
    const bot=teacher?(hand,h,legal,u)=>CoachLab.choose(snap,hand,h,u):rival(other);
    const {games=100,seed=7129,signal,onProgress}=options;
    if (!Number.isInteger(games)||games<4||games>10000||games%2)
      throw Error('请设置 4 至 10,000 之间的偶数局数，方便双方交换先手。');
    if (!Number.isInteger(seed)||seed<0||seed>4294967295)
      throw Error('牌组种子应为 0 至 4,294,967,295 的整数。');
    const random=generator(seed);
    const die=()=>{
      let x;
      do {x=random()*4294967296;} while (x>=4294967292);
      return 1+x%6;
    };
    const checkStop=()=>{
      if (signal?.aborted) throw new DOMException('已停止练习，本次不计入结果。','AbortError');
    };
    const rows=[];
    let next=0;
    checkStop();
    for (let i=0;i<games;i+=2) {
      if (i%(games<=500?20:100)===0 || performance.now()>=next) {
        onProgress?.(i,games);
        await new Promise(resolve=>setTimeout(resolve,0));
        checkStop();
        next=performance.now()+14;
      }
      const hands=[Array.from({length:5},die),Array.from({length:5},die)];
      // Never update on one half of a mirrored deal before playing its other seat.
      if(teacher)snap=CoachLab.start(other,mem);
      for (let seat=0;seat<2;seat++)
        rows.push(game(card,bot,hands.map(h=>h.slice()),seat,Array.from({length:49},random)));
      if(teacher)for(const row of rows.slice(i,i+2)){
        row.coachPlan=snap.policy;
        CoachLab.learn(snap,1-row.seat,row.actions.slice(0,-1),!row.won,mem);
      }
    }
    onProgress?.(games,games);
    checkStop();
    return summarize(card,other,seed,rows);
  }

  function compare(before,after) {
    const signature=op=>typeof op==='string'?op:JSON.stringify(cardOf(op));
    const valid=r=>r && Array.isArray(r.rows) && Number.isInteger(r.games) && r.games>=4 &&
      r.rows.length===r.games && !(r.games%2);
    if (!valid(before)||!valid(after)||before.seed!==after.seed||before.games!==after.games||
        signature(before.opponent)!==signature(after.opponent))
      throw Error('配对比较需要同一位对手、同一组牌和相同局数。');
    let improved=0,worsened=0;
    const changes=[];
    for (let i=0;i<before.games;i++) {
      const a=before.rows[i], b=after.rows[i];
      if (a.seat!==i%2 || b.seat!==a.seat || JSON.stringify(a.hands)!==JSON.stringify(b.hands) ||
          typeof a.won!=='boolean'||typeof b.won!=='boolean')
        throw Error('两次试赛的手牌或先后手不同，请重新配对。');
      if (b.won&&!a.won) improved++;
      if (a.won&&!b.won) worsened++;
      if (!(i%2)) changes.push(0);
      changes[changes.length-1]+=(+b.won - +a.won)/2;
    }
    return {delta:(improved-worsened)/before.games,improved,worsened,
      ...(window.CoachLab?.adaptive(before.opponent)?{method:'single-series'}:interval(changes,-1,1))};
  }

  window.CoachEngine=Object.freeze({presets,parse,describe,text,choose,python,duel,compare,validate:cardOf});
})();

