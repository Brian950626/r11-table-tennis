// 自動對打測試：讓「測試機器人」（bot.js）代替玩家，每個造型的打法都在四種難度各打 20 局。
// 檢查：每局都能正常打完、R-11 發球不會犯規、疊上打法個性後難度越高 R-11 拿的分仍然越多、打旋轉球也越多。
// 另外用「像真人的玩家」（新手、一般玩家、高手）檢查難度分級：每升一級都有一種玩家明顯變得難打。
// 執行：node selfplay.test.js
const E = require('./engine.js');
const SK = require('./skins.js');
const BOT = require('./bot.js');

function mulberry32(a) {
  return function () { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

function playGame(diff, seed, robotStyle) {
  const rnd = mulberry32(seed);
  const g = E.createGame(diff, { rng: mulberry32(seed + 1), style: robotStyle });
  const dt = 1 / 60, st = { robotServeFaults: 0, robotHits: 0, robotSpin: 0 };
  const bot = BOT.create({ rng: rnd });
  for (let frame = 0; frame < 60 * 60 * 40 && g.phase !== 'over'; frame++) {
    bot.step(g, dt);
    E.update(g, dt);
    for (const e of g.events) if (e.kind === 'point' && e.reason === 'serveFault' && e.hitter === 'r') st.robotServeFaults++;
    for (const e of g.events) if (e.kind === 'hit' && e.who === 'r' && e.type !== 'serve') { st.robotHits++; if (Math.abs(e.spinTop || 0) + Math.abs(e.spinSide || 0) > 0.2) st.robotSpin++; }
    g.events.length = 0;
  }
  return { g, st };
}

let fails = 0;
const botPts = {}, allPts = {}; // 每個難度，所有造型加起來
const ok = (cond, msg) => { console.log((cond ? '  通過  ' : '  失敗  ') + msg); if (!cond) fails++; };
for (const skin of SK.list) {
  const style = E.STYLES[skin.style];
  console.log(`${skin.title}（打法：${style ? style.name : skin.style}）`);
  if (!style) { ok(false, `${skin.title} 的打法 ${skin.style} 不在 engine.js 的 STYLES 裡`); continue; }
  const robotPts = {}, spinRate = {};
  for (const diff of ['easy', 'normal', 'hard', 'expert']) {
    let unfinished = 0, faults = 0, pp = 0, pr = 0, longest = 0, rHits = 0, rSpin = 0;
    for (let s = 1; s <= 20; s++) {
      const { g, st } = playGame(diff, s * 131, skin.style);
      if (!g.winner) unfinished++;
      faults += st.robotServeFaults; pp += g.score.p; pr += g.score.r; longest = Math.max(longest, g.longest);
      rHits += st.robotHits; rSpin += st.robotSpin;
    }
    // 看 R-11 拿到的分數比例：困難以上 R-11 幾乎每局都贏，只看分數會卡在 11 分上不去
    robotPts[diff] = pr / Math.max(1, pp + pr); spinRate[diff] = rSpin / Math.max(1, rHits);
    botPts[diff] = (botPts[diff] || 0) + pp; allPts[diff] = (allPts[diff] || 0) + pp + pr;
    const nm = E.DIFFS[diff].name;
    console.log(`  ${nm}：測試機器人 ${pp} 分、R-11 ${pr} 分（${Math.round(robotPts[diff] * 100)}%），最長回合 ${longest} 拍，R-11 打旋轉球 ${Math.round(spinRate[diff] * 100)}%`);
    ok(unfinished === 0, `${nm} 20 局都正常打完`);
    ok(faults === 0, `${nm} R-11 發球沒有犯規`);
  }
  ok(robotPts.easy < robotPts.normal && robotPts.normal < robotPts.hard && robotPts.hard < robotPts.expert, `${skin.title}：難度越高，R-11 拿的分數比例越高`);
  ok(spinRate.easy < spinRate.normal && spinRate.normal < spinRate.hard && spinRate.hard < spinRate.expert, `${skin.title}：難度越高，R-11 越常打旋轉球`);
}
console.log('全部造型加起來');
const share = (d) => botPts[d] / allPts[d], pc = (v) => Math.round(v * 100) + '%';
// 每一級都要比前一級明顯難，不能只差一點點
for (const [a, b, gap] of [['easy', 'normal', 0.2], ['normal', 'hard', 0.25], ['hard', 'expert', 0.08]]) ok(share(a) - share(b) > gap, `${E.DIFFS[b].name}比${E.DIFFS[a].name}明顯難：測試機器人拿到的分數比例 ${pc(share(a))} → ${pc(share(b))}`);

// ---------- 難度分級 ----------
// 測試機器人不用反應時間、手移動沒有速度上限，看不出球變快對「人」有多難。這裡的玩家像真人：看到對方擊球後過一下才反應、
// 手移動有速度上限、站的位置和左右都對不準，但是跟大部分的人一樣開著自動對準。會站到準星附近、高球就扣、會往 R-11 的另一邊打。
//   react：反應時間（秒，最快、最慢）　vx、vz：左右、前後每秒最多移幾公尺　off：左右看錯多少（公尺，標準差）
//   swipe：擊球時往旁邊揮多快（m/s，最慢、最快），越快打得越開　read：看對 R-11 在哪一邊的機率
const PLAYERS = {
  new: { name: '新手', react: [0.36, 0.52], vx: 1.7, vz: 1.0, off: 0.2, swipe: [0.3, 1.4], read: 0.55 },
  avg: { name: '一般玩家', react: [0.27, 0.35], vx: 2.4, vz: 1.6, off: 0.11, swipe: [0.7, 1.7], read: 0.7 },
  good: { name: '高手', react: [0.2, 0.26], vx: 3.4, vz: 2.2, off: 0.075, swipe: [1.4, 2.5], read: 0.9 },
};
function person(P, rnd) {
  const gauss = () => { let u = 0; while (!u) u = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rnd()); };
  const between = (a, b) => a + (b - a) * rnd(), toward = (cur, to, max) => cur + Math.max(-max, Math.min(max, to - cur));
  let plan = null, waitT = 0;
  return (g, dt) => {
    const p = g.pad, b = g.ball;
    if (g.phase === 'serveWait' && g.server === 'p') { plan = null; p.tx *= 0.98; p.tz = 1.65; waitT += dt; if (waitT > 0.5) { E.serve(g); waitT = 0; } return; }
    if ((g.phase !== 'serve' && g.phase !== 'rally') || g.hitter !== 'r') { plan = null; p.tx = toward(p.tx, 0, dt); p.tz = toward(p.tz, 1.62, P.vz * dt); return; }
    if (!plan) {
      // 對方一擊球就看好球路：path 是球彈起後經過的地方
      const s = Object.assign({}, b), ev = [], path = [];
      let up = false, end = false;
      for (let t = 0; t < 3 && !end; t += 1 / 240) {
        ev.length = 0; E.stepBall(s, 1 / 240, ev);
        for (const e of ev) { if (e.type === 'bounce' && e.side === 'p' && !up) up = true; else if (up && e.type !== 'netcord') end = true; }
        if (up) path.push({ x: s.x, z: s.z });
      }
      const side = rnd() < P.read ? -(Math.sign(g.robot.x) || 1) : rnd() < 0.5 ? 1 : -1;
      plan = { path, t: 0, react: between(P.react[0], P.react[1]), off: P.off * gauss(), sx: side * between(P.swipe[0], P.swipe[1]),
        z: Math.min(3.6, Math.max(1, (g.sweet ? g.sweet.z : 1.62) + 0.22 * gauss())), push: g.sweet && g.sweet.y > 0.24 ? between(1.3, 2.2) : between(0.5, 0.9) };
    }
    if ((plan.t += dt) < plan.react) return;
    const at = plan.path.find((q) => q.z >= Math.max(1, p.z));
    if (at) p.tx = toward(p.tx, at.x + plan.off, P.vx * dt);
    if (g.recvBounced && b.vz > 0 && (p.z - b.z) / b.vz < 0.16 * g.diff.ts) { p.tz -= plan.push * dt; p.tx += plan.sx * dt; } // 球快到了：往前、往旁邊揮
    else p.tz = toward(p.tz, plan.z, P.vz * dt);
  };
}
// 某種玩家在某個難度拿到的分數比例
function personShare(who, diff, games) {
  let pp = 0, all = 0;
  for (let s = 1; s <= games; s++) {
    const g = E.createGame(diff, { rng: mulberry32(s * 733 + 1), style: 'allround' }), step = person(PLAYERS[who], mulberry32(s * 733));
    g.pad.auto = true;
    for (let f = 0; f < 60 * 60 * 30 && g.phase !== 'over'; f++) { step(g, 1 / 60); E.update(g, 1 / 60); g.events.length = 0; }
    pp += g.score.p; all += g.score.p + g.score.r;
  }
  return pp / all;
}
console.log('難度分級（像真人的玩家，開著自動對準）');
// 每升一級，都有一種程度的玩家從「打得贏」變成「很難打」
for (const [who, a, b, lo, hi] of [['new', 'easy', 'normal', 0.85, 0.65], ['avg', 'normal', 'hard', 0.65, 0.35], ['good', 'hard', 'expert', 0.65, 0.45]]) {
  const x = personShare(who, a, 10), y = personShare(who, b, 10);
  ok(x > lo && y < hi && x - y > 0.3, `${PLAYERS[who].name}：${E.DIFFS[a].name}拿得到 ${pc(x)} 的分，換成${E.DIFFS[b].name}只剩 ${pc(y)}`);
}
console.log(fails ? `\n${fails} 項失敗` : '\n全部通過');
process.exit(fails ? 1 : 0);
