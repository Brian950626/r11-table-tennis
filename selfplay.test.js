// 自動對打測試：讓「測試機器人」（bot.js）代替玩家，每個造型的打法都在四種難度各打 20 局。
// 檢查：每局都能正常打完、R-11 發球不會犯規、疊上打法個性後難度越高 R-11 拿的分仍然越多、打旋轉球也越多。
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
// 困難和極難都要比前一級明顯難，不能只差一點點
ok(share('hard') < share('normal') * 0.45, `困難比普通明顯難：測試機器人拿到的分數比例 ${pc(share('normal'))} → ${pc(share('hard'))}`);
ok(share('expert') < share('hard') * 0.65, `極難比困難明顯難：測試機器人拿到的分數比例 ${pc(share('hard'))} → ${pc(share('expert'))}`);
console.log(fails ? `\n${fails} 項失敗` : '\n全部通過');
process.exit(fails ? 1 : 0);
