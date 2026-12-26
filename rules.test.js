// 規則測試：確認出界、掛網、漏接、發球順序、Deuce、擦網重發都判定正確，單人和雙人模式都測。
// 執行：node rules.test.js
const E = require('./engine.js');
let fails = 0;
const ok = (cond, msg) => { console.log((cond ? '  通過  ' : '  失敗  ') + msg); if (!cond) fails++; };

// 跑到出現得分或重發為止，回傳過程中的事件
function runUntilPoint(g, secs) {
  const out = [];
  for (let i = 0; i < secs * 120; i++) {
    E.update(g, 1 / 120);
    out.push(...g.events); g.events.length = 0;
    if (out.some((e) => e.kind === 'point' || e.kind === 'let')) break;
  }
  return out;
}
// 設定成「某一方剛擊球」的狀態
function rallyFrom(g, hitter, pos, target, flightTime) {
  g.phase = 'rally'; g.hitter = hitter; g.recvBounced = false; g.netHit = false; g.netTouched = false;
  Object.assign(g.ball, pos, { spin: 'none' });
  Object.assign(g.ball, E.aimVelocity(g.ball, target.x, target.z, flightTime));
  g.robot.plan = null;
  g.pad.tx = 1.0; g.pad.tz = 2.0; // 玩家球拍移到旁邊，不要碰到球
}
const pointOf = (ev) => ev.find((e) => e.kind === 'point');

console.log('回合判定');
let g = E.createGame('normal'); g.events.length = 0;
rallyFrom(g, 'p', { x: 0, y: 0.25, z: 1.5 }, { x: 0, z: -1.7 }, 0.45);
let pt = pointOf(runUntilPoint(g, 4));
ok(pt && pt.winner === 'r' && pt.reason === 'out', '玩家打出底線 → 機器人得分（出界）');


// 擦邊球：球心落在端線外、但球的半徑還碰得到桌邊 → 好球（正式規則）；再遠一點才是出界
const landAt = (z, x) => {
  const t = E.createGame('normal'); t.events.length = 0;
  rallyFrom(t, 'p', { x: 0, y: 0.25, z: 1.5 }, { x: x || 0, z }, 0.45);
  const ev = runUntilPoint(t, 4), pt = pointOf(ev);
  // 只看玩家這一球：算好球之後 R-11 會打回來，它自己打出界不算
  return { bounce: ev.find((e) => e.kind === 'bounce'), out: !!pt && pt.reason === 'out' && pt.hitter === 'p' };
};
let la = landAt(-(E.HZ + 0.015));
ok(la.bounce && la.bounce.z < -E.HZ && !la.out, '球心超出端線 1.5 公分、球還擦到桌邊 → 算落在桌上（擦邊球）');
la = landAt(-(E.HZ + 0.035));
ok(!la.bounce && la.out, '球心超出端線 3.5 公分 → 出界');
la = landAt(-0.9, E.HX + 0.015);
ok(la.bounce && !la.out, '邊線也一樣：球心超出 1.5 公分還擦到桌邊 → 好球');

// 球不能穿過桌子：在端線外、比桌面低的地方往前打，會撞到桌子側面彈回來（失分），從桌子底下往上打會撞到桌底
const inside = (b) => Math.abs(b.x) < E.HX && Math.abs(b.z) < E.HZ && b.y < 0.02 - 1e-4 && b.y > -0.045 - 0.02 + 1e-4;
for (const [label, pos, vel] of [
  ['端線外、比桌面低 3 公分往前上方打', { x: 0.2, y: -0.03, z: 1.42 }, { vx: 0, vy: 2.2, vz: -5.8 }],
  ['端線外、剛好在桌面高度往前打', { x: -0.3, y: 0.005, z: 1.41 }, { vx: 0.3, vy: 1.8, vz: -5.5 }],
  ['邊線外、比桌面低往桌子裡打', { x: 0.8, y: -0.02, z: 0.6 }, { vx: -4, vy: 1.5, vz: -1 }],
  ['從桌子底下往上打', { x: 0.1, y: -0.2, z: 1.0 }, { vx: 0, vy: 3, vz: -1 }],
]) {
  const t = E.createGame('normal'); t.events.length = 0;
  t.phase = 'rally'; t.hitter = 'p'; t.recvBounced = false; t.netHit = false; t.netTouched = false; t.robot.plan = null; t.pad.tx = 1.2; t.pad.tz = 3;
  Object.assign(t.ball, pos, vel, { spin: 'none', spinTop: 0, spinSide: 0 });
  let through = false; const ev = [];
  for (let i = 0; i < 4 * 120 && !ev.some((e) => e.kind === 'point'); i++) { E.update(t, 1 / 120); if (inside(t.ball)) through = true; ev.push(...t.events); t.events.length = 0; }
  const p2 = pointOf(ev);
  ok(!through && ev.some((e) => e.kind === 'tableSide') && p2 && p2.winner === 'r', `${label} → 撞到桌子彈開，沒有穿過去，玩家失分`);
}

g = E.createGame('normal'); g.events.length = 0;
g.phase = 'rally'; g.hitter = 'p'; g.pad.tz = 2.0;
Object.assign(g.ball, { x: 0, y: 0.25, z: 1.5, vx: 0, spin: 'none', vz: -1.5 / 0.25, vy: (0.08 - 0.25 + 0.5 * 9.81 * 0.25 * 0.25) / 0.25 });
pt = pointOf(runUntilPoint(g, 4));
ok(pt && pt.winner === 'r' && pt.reason === 'net', '玩家打太低掛網 → 機器人得分（掛網）');

g = E.createGame('normal'); g.events.length = 0;
rallyFrom(g, 'r', { x: 0, y: 0.25, z: -1.6 }, { x: 0.3, z: 0.9 }, 0.5);
g.pad.tx = -1.0; g.pad.x = -1.0;
pt = pointOf(runUntilPoint(g, 4));
ok(pt && pt.winner === 'r' && pt.reason === 'miss', '機器人打進好球、玩家沒接 → 機器人得分（漏接）');

console.log('發球');
g = E.createGame('normal', { first: 'r' }); g.events.length = 0; g.pad.tx = 1.0; g.pad.tz = 2.0;
const bounces = [];
for (let i = 0; i < 600 && bounces.length < 2; i++) {
  E.update(g, 1 / 120);
  for (const e of g.events) if (e.kind === 'bounce') bounces.push(e.z > 0 ? '玩家' : '機器人');
  g.events.length = 0;
}
ok(bounces[0] === '機器人' && bounces[1] === '玩家', `機器人發球先彈自己這邊再過網（${bounces.join('→')}）`);

g = E.createGame('normal');
const order = [];
for (const [p, r] of [[0, 0], [1, 0], [1, 1], [2, 1], [3, 1], [4, 1], [10, 10], [11, 10], [11, 11], [12, 11]]) {
  g.score.p = p; g.score.r = r; g.winner = null; E._test.resetForServe(g);
  order.push(`${p}:${r}=${g.server}`);
}
ok(order.join(' ') === '0:0=p 1:0=p 1:1=r 2:1=r 3:1=p 4:1=p 10:10=p 11:10=r 11:11=p 12:11=r', '每 2 分換發、10:10 後每分換發');

let lets = 0, scoreKept = true;
for (let k = 0; k < 400 && lets < 3; k++) {
  g = E.createGame('normal', { first: 'r' }); g.pad.tx = 1.0; g.pad.tz = 2.0; g.events.length = 0;
  if (runUntilPoint(g, 5).some((e) => e.kind === 'let')) { lets++; if (g.score.p || g.score.r) scoreKept = false; }
}
ok(lets > 0 && scoreKept, '發球擦網落在對面 → 重發，比分不變');

// 玩家站在各種位置發球（包含左右最邊邊），發球失誤不能太多
let seed = 7;
const lcg = () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648);
let serves = 0, serveFaults = 0;
for (let i = 0; i < 15; i++) for (let j = 0; j < 6; j++) {
  g = E.createGame('normal', { rng: lcg }); g.events.length = 0;
  g.pad.tx = E.PAD.xMin + ((E.PAD.xMax - E.PAD.xMin) * i) / 14; g.pad.tz = E.PAD.zMin + ((E.PAD.zMax - E.PAD.zMin) * j) / 5;
  for (let k = 0; k < 60; k++) E.update(g, 1 / 60);
  E.serve(g); serves++;
  const p = pointOf(runUntilPoint(g, 3));
  if (p && p.reason === 'serveFault') serveFaults++;
}
ok(serveFaults <= serves * 0.05, `玩家從各種站位發球，失誤 ${serveFaults}／${serves} 球（不超過 5%）`);
E.setRng(Math.random);

console.log('比賽結束條件');
const finish = (p, r, winner) => { const x = E.createGame('normal'); x.score.p = p; x.score.r = r; x.phase = 'rally'; x.hitter = 'p'; E._test.point(x, winner, 'miss'); return x.winner; };
ok(finish(10, 9, 'p') === 'p', '11:9 結束');
ok(finish(10, 10, 'p') === null, '11:10 還沒結束（要領先 2 分）');
ok(finish(11, 10, 'p') === 'p', '12:10 結束');

console.log('雙人對戰（玩家 1 在近端 p、玩家 2 在遠端 r）');
function mulberry32(a) {
  return function () { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
const pvp = (o) => E.createGame('normal', Object.assign({ mode: 'pvp' }, o));
const step = (x, secs) => { const out = []; for (let i = 0; i < secs * 120; i++) { E.update(x, 1 / 120); out.push(...x.events); x.events.length = 0; } return out; };

g = pvp({ rng: mulberry32(11) });
const order2 = [];
let deuceFlag = false;
for (const [p, r] of [[0, 0], [1, 0], [1, 1], [2, 1], [3, 1], [4, 1], [10, 10], [11, 10], [11, 11], [12, 11]]) {
  g.score.p = p; g.score.r = r; g.winner = null; g.events.length = 0; E._test.resetForServe(g);
  order2.push(`${p}:${r}=${g.server}`);
  if (p === 10 && r === 10) deuceFlag = g.events.some((e) => e.kind === 'serveReady' && e.deuce);
}
ok(order2.join(' ') === '0:0=p 1:0=p 1:1=r 2:1=r 3:1=p 4:1=p 10:10=p 11:10=r 11:11=p 12:11=r', '每 2 分換發、10:10 後每分換發');
ok(deuceFlag, '10:10 時通知 Deuce');

g = pvp({ first: 'r' }); g.events.length = 0;
g.pad2.tx = 0.5; g.pad2.tz = -2.0; g.pad.tx = 1.0; g.pad.tz = 2.0;
step(g, 1.5);
const waited = g.phase === 'serveWait' && g.server === 'r';
ok(Math.abs(g.ball.x - (g.pad2.x + 0.13)) < 0.02 && g.ball.z < -1.4, '等發球時球拿在玩家 2 的球拍旁邊');
E.serve(g, 'p'); const p1Ignored = g.phase === 'serveWait';
E.serve(g, 'r');
ok(waited && p1Ignored && g.phase === 'toss', '玩家 2 發球要自己按，不會自動發；玩家 1 按發球沒有用');
const bounces2 = [];
for (let i = 0; i < 600 && bounces2.length < 2; i++) {
  E.update(g, 1 / 120);
  for (const e of g.events) if (e.kind === 'bounce') bounces2.push(e);
  g.events.length = 0;
}
const sides2 = bounces2.map((e) => (e.z > 0 ? '玩家 1' : '玩家 2')).join('→');
ok(sides2 === '玩家 2→玩家 1', `玩家 2 發球先彈自己這邊再過網（${sides2}）`);
ok(bounces2[1] && bounces2[1].x > 0.2 && bounces2[1].z > 0.9, '玩家 2 發球的落點跟著他的球拍：拍子往 +x、站得遠 → 發到 +x 的深處');

// 玩家 1 打過去，玩家 2 站在球的路線上接，玩家 1 不回擊
g = pvp({ rng: mulberry32(5) }); g.events.length = 0;
rallyFrom(g, 'p', { x: 0, y: 0.25, z: 1.5 }, { x: 0.2, z: -0.9 }, 0.5);
const path = Object.assign({}, g.ball), pev = [];
let bounced = false, meetX = null;
for (let t = 0; t < 3 && meetX === null; t += 1 / 480) {
  pev.length = 0; E.stepBall(path, 1 / 480, pev);
  if (pev.some((e) => e.type === 'bounce')) bounced = true;
  if (bounced && path.z <= -1.6) meetX = path.x;
}
Object.assign(g.pad2, { x: meetX, tx: meetX, z: -1.6, tz: -1.6 });
const ev2 = runUntilPoint(g, 5), hitR = ev2.find((e) => e.kind === 'hit' && e.who === 'r'), pt2 = pointOf(ev2);
ok(hitR, '玩家 2 站對位置就接得到球');
ok(pt2 && pt2.winner === 'r' && pt2.reason === 'miss' && g.score.r === 1, '玩家 2 打回去、玩家 1 沒接 → 玩家 2 得分（漏接）');

// 玩家 2 的擊球是玩家 1 的鏡像：他的「往前」是 +z，他的「右手邊」是 -x
function p2Shot(vx, vz) {
  const x = pvp({ rng: mulberry32(3) }); x.events.length = 0;
  x.phase = 'rally'; x.hitter = 'p'; x.recvBounced = true;
  Object.assign(x.ball, { x: 0, y: 0.35, z: -1.6, vx: 0, vy: 0, vz: -3, spin: 'none' });
  Object.assign(x.pad2, { x: 0, z: -1.6, vx, vz });
  E._test.playerHit(x, 'r');
  return { type: x.events.find((e) => e.kind === 'hit').type, hitter: x.hitter, land: E.predictBounce(x, 'p') };
}
const smash2 = p2Shot(0, 2.0), chop2 = p2Shot(0, -1.5), right2 = p2Shot(-1.5, 0), left2 = p2Shot(1.5, 0);
ok(smash2.type === 'smash' && smash2.hitter === 'r' && smash2.land && smash2.land.z > 0.8, '玩家 2 往網子推（+z）→ 扣殺，打到玩家 1 那邊深處');
ok(chop2.type === 'chop' && chop2.land && chop2.land.z > 0.5, '玩家 2 往後拉（-z）→ 下旋長球（玩家沒有放短），落在玩家 1 那邊深處');
ok(right2.land && left2.land && right2.land.x < -0.15 && left2.land.x > 0.15, '玩家 2 擊球時往自己右手邊（-x）移 → 球往他的右手邊飛');

let lets2 = 0, kept2 = true;
for (let k = 0; k < 400 && lets2 < 3; k++) {
  g = pvp({ first: 'r' }); g.pad.tx = 1.0; g.pad.tz = 2.0; g.events.length = 0;
  E.serve(g, 'r');
  if (runUntilPoint(g, 5).some((e) => e.kind === 'let')) {
    lets2++;
    step(g, 2);
    if (g.score.p || g.score.r || g.phase !== 'serveWait' || g.server !== 'r') kept2 = false;
  }
}
ok(lets2 > 0 && kept2, '玩家 2 發球擦網落在對面 → 重發，比分不變，還是玩家 2 發');

// 兩人共用一台時鏡頭不會跟著人走：每支球拍可以另外設最遠走到哪（pad.xMax、pad.zMax），自動對準也不會把球拍帶到外面
{
  const roam = (lim) => {
    const x = pvp(); x.phase = 'rally';
    for (const p of [x.pad, x.pad2]) Object.assign(p, lim);
    Object.assign(x.pad, { tx: 9, tz: 9 }); Object.assign(x.pad2, { tx: -9, tz: -9 });
    for (let i = 0; i < 120; i++) { Object.assign(x.ball, { x: 0, y: 3, z: 0, vx: 0, vy: 0, vz: 0 }); E.update(x, 1 / 60); }
    return [x.pad.x, x.pad.z, -x.pad2.x, -x.pad2.z];
  };
  const all = roam({}), near2 = roam({ xMax: 1.05, zMax: 2.2 }), is = (a, w) => a.every((v, i) => Math.abs(v - w[i % 2]) < 0.01);
  ok(is(all, [E.PAD.xMax, E.PAD.zMax]), `沒有另外設：兩個人最遠都可以走到 PAD 的範圍（${all.map((v) => v.toFixed(2)).join('、')}）`);
  ok(is(near2, [1.05, 2.2]), `設了 xMax 1.05、zMax 2.2：兩個人最遠都只走到那裡（${near2.map((v) => v.toFixed(2)).join('、')}）`);
  for (const [name, from, sg] of [['玩家 1', 'r', 1], ['玩家 2', 'p', -1]]) {
    const x = pvp({ rng: mulberry32(9) }), who = sg > 0 ? 'p' : 'r', me = sg > 0 ? x.pad : x.pad2; x.events.length = 0;
    rallyFrom(x, from, { x: 0, y: 0.35, z: -sg * 1.5 }, { x: 0.1 * sg, z: sg * 1.25 }, 0.45);
    const s = Object.assign({}, x.ball), ev = []; let up = false, front = 0; // front：完美時機的範圍從離網多遠開始
    while (!front) { ev.length = 0; E.stepBall(s, 1 / 1000, ev); if (ev.some((e) => e.type === 'bounce')) up = true; if (up && Math.abs(E.timingOf(x, s).tau) <= x.diff.perfect) front = sg * s.z; }
    const lim = front - 0.08; Object.assign(me, { auto: true, x: 0, tx: 0, z: sg * lim, tz: sg * lim }); // 站的地方只差一點就完美
    E.aimRecv(x, who); const free = sg * me.aim.z;
    me.zMax = lim; E.aimRecv(x, who); const aim = sg * me.aim.z; let far = 0, hit = false;
    for (let i = 0; i < 90 && !hit; i++) { E.update(x, 1 / 60); far = Math.max(far, sg * me.z); hit = x.events.some((e) => e.kind === 'hit' && e.who === who); }
    ok(free > front && aim <= lim && far <= lim + 1e-9 && hit, `${name}：平常自動對準會往後帶到 ${free.toFixed(2)}；zMax 設 ${lim.toFixed(2)} 時只帶到 ${aim.toFixed(2)}，一樣打得到`);
  }
}

const finish2 = (p, r, winner) => { const x = pvp(); x.score.p = p; x.score.r = r; x.phase = 'rally'; x.hitter = 'r'; E._test.point(x, winner, 'miss'); return x.winner; };
ok(finish2(9, 10, 'r') === 'r', '玩家 2 拿到 11:9 獲勝');
ok(finish2(10, 10, 'r') === null && finish2(11, 11, 'p') === null, 'Deuce 之後 10:11、12:11 都還沒結束');
ok(finish2(11, 12, 'r') === 'r' && finish2(12, 11, 'p') === 'p', 'Deuce 之後領先 2 分才獲勝（11:13、13:11）');

console.log('三戰兩勝／五戰三勝');
// 讓 who 拿下目前這一局（對手 5 分），回傳最後一分的 point 事件
function winGame(x, who) {
  x.score.p = who === 'p' ? 10 : 5; x.score.r = who === 'r' ? 10 : 5;
  x.phase = 'rally'; x.hitter = who; x.events.length = 0;
  E._test.point(x, who, 'miss');
  return x.events.find((e) => e.kind === 'point');
}
// 一局打完後走到下一局（跑完死球時間和局間休息）
function toNextGame(x) { x.events.length = 0; E._test.afterPoint(x); const ev = x.events.slice(); step(x, E.BREAK_SECS + 0.5); return ev; }

ok(E.createGame('normal').match.bestOf === 1 && E.createGame('normal', { bestOf: 4 }).match.bestOf === 1, '預設一局制；不合法的局數（4）當成一局制');
ok(winGame(E.createGame('normal'), 'p').over === true, '一局制：拿下一局就贏得比賽，跟原本一樣');

let m = pvp({ bestOf: 3, first: 'p' });
let ev = winGame(m, 'p');
ok(ev.gameOver && !ev.over && m.winner === null && m.match.games.p === 1, '三戰兩勝：玩家 1 拿下第 1 局，比賽還沒結束');
let brk = toNextGame(m);
ok(brk.some((e) => e.kind === 'gameEnd' && e.winner === 'p' && e.gameNo === 1 && e.last.p === 11 && e.last.r === 5), '局間會發出「這局結束」事件，帶著這局比分 11:5');
ok(m.match.gameNo === 2 && m.score.p === 0 && m.score.r === 0 && m.phase === 'serveWait', '休息完自動進入第 2 局，比分歸零');
ok(m.server === 'r', '第 2 局由上一局先接發球的玩家 2 先發球');
winGame(m, 'r'); toNextGame(m);
ok(m.match.games.p === 1 && m.match.games.r === 1 && m.match.gameNo === 3 && m.server === 'p', '1:1 進入第 3 局，又換玩家 1 先發球');
ev = winGame(m, 'r');
ok(ev.over && m.winner === 'r' && m.match.games.r === 2, '玩家 2 先拿到 2 局 → 贏得整場比賽');
m.events.length = 0; E._test.afterPoint(m);
ok(m.phase === 'over' && m.events.some((e) => e.kind === 'gameover' && e.winner === 'r'), '比賽結束後進入結算，不會再開下一局');
ok(m.match.history.length === 3 && m.match.history[1].r === 11, '每局比分都有記下來');

m = pvp({ bestOf: 5 });
for (let i = 0; i < 2; i++) { winGame(m, 'p'); toNextGame(m); }
ok(m.winner === null && m.match.games.p === 2, '五戰三勝：拿 2 局還沒贏');
ev = winGame(m, 'p');
ok(ev.over && m.winner === 'p' && m.match.games.p === 3, '五戰三勝：先拿到 3 局才贏得比賽');

m = pvp({ bestOf: 3 }); m.score.p = 11; m.score.r = 11; m.phase = 'rally'; m.hitter = 'p'; E._test.point(m, 'p', 'miss');
ok(m.match.games.p === 0 && !m.gameWinner, 'Deuce 中途（12:11）不算拿下這局');

console.log('前後自動對準');
// 懶惰的玩家：只對準左右，前後一直站在 zUser。回傳 R-11 打到桌上的球接到幾成
function lazy(auto, zUser, seed, diff, how) {
  let st = seed; const rnd = () => ((st = (st * 1664525 + 1013904223) >>> 0) / 4294967296);
  E.setRng(rnd);
  const g = E.createGame(diff || 'normal', {});
  g.pad.auto = auto;
  let hits = 0, miss = 0, wait = 0, maxPush = 0;
  for (let f = 0; f < 60 * 60 * 20 && hits + miss < 150 && g.phase !== 'over'; f++) {
    for (const e of g.events) {
      if (e.kind === 'hit' && e.who === 'p' && e.type !== 'serve') { hits++; maxPush = Math.max(maxPush, Math.abs(g.pad.vz)); }
      if (e.kind === 'point' && e.hitter === 'r' && e.winner === 'r') miss++;
    }
    g.events.length = 0;
    const t = how === 'hint' ? g.hint : g.sweet || g.hint;
    g.pad.tx = g.hitter === 'r' && t ? t.x : 0; g.pad.tz = zUser;
    if (g.phase === 'serveWait' && g.server === 'p' && (wait += 1 / 60) > 0.5) { E.serve(g); wait = 0; }
    E.update(g, 1 / 60);
  }
  E.setRng(Math.random);
  return { rate: hits / Math.max(1, hits + miss), maxPush };
}
for (const z of [1.0, 3.4]) {
  const off = lazy(false, z, 11), on = lazy(true, z, 11);
  ok(on.rate > off.rate + 0.1 && on.rate > 0.85, `只管左右、一直站在離網 ${z} 公尺：自動對準開 ${(on.rate * 100).toFixed(0)}%、關 ${(off.rate * 100).toFixed(0)}% 接得到`);
  ok(on.maxPush < 0.05, '自動對準滑動的部分不算揮拍速度（不會自己變成扣殺或削球）');
}
{
  const g = E.createGame('normal', {});
  g.phase = 'rally'; g.hitter = 'r'; g.recvBounced = false;
  Object.assign(g.ball, { x: 0.2, y: 0.25, z: -1.2, vx: 0, vy: 1.2, vz: 6.5, spinTop: 0, spinSide: 0 });
  const sw = E.predictSweet(g, 'p'), bo = E.predictBounce(g, 'p');
  g.pad.tz = g.pad.z = sw.z;
  const r0 = E.receiveZ(g, 'p');
  ok(Math.abs(r0.z - sw.z) < 0.03, `站在最佳擊球點附近：自動對準不動（${r0.z.toFixed(2)}）`);
  // 站得差一點（DIFFS.pull 公尺以內）：直接帶進完美時機的範圍；站得差很多：只帶到打得到的地方，不會自動變完美
  const tauAt = (x, z) => { const s = Object.assign({}, x.ball), ev = []; let b = false; for (let i = 0; i < 4000; i++) { ev.length = 0; E.stepBall(s, 1 / 1000, ev); if (ev.some((e) => e.type === 'bounce')) b = true; if (b && s.z >= z) return E.timingOf(x, s).tau; } return 9; };
  const pulled = [], notFar = [];
  for (const d of ['easy', 'normal', 'hard', 'expert']) {
    const x = E.createGame(d, {}); x.phase = 'rally'; x.hitter = 'r'; Object.assign(x.ball, g.ball);
    let edge = sw.z; while (Math.abs(tauAt(x, edge)) <= x.diff.perfect) edge -= 0.01; // 完美範圍最前面在哪裡
    x.pad.tz = edge - x.diff.pull * 0.4; pulled.push(Math.abs(tauAt(x, E.receiveZ(x, 'p').z)) < x.diff.perfect);
    x.pad.tz = edge - x.diff.pull * 3; notFar.push(Math.abs(tauAt(x, E.receiveZ(x, 'p').z)) > x.diff.perfect);
  }
  ok(pulled.every(Boolean), '站得只差一點：四種難度，自動對準都把球拍帶進完美時機的範圍');
  ok(notFar.every(Boolean), '站得差很多：只帶到打得到的地方，要完美還是得自己站對');
  g.pad.tz = g.pad.z = Math.max(E.PAD.zMin, bo.z - 0.3);
  const r = E.receiveZ(g, 'p');
  ok(r.z > bo.z && r.z < sw.z, `站在落點前面（${g.pad.z.toFixed(2)}）打不到：往後移到打得到的地方（${r.z.toFixed(2)}，落點 ${bo.z.toFixed(2)}、最佳擊球點 ${sw.z.toFixed(2)}）`);
  g.pad.auto = true; E.aimRecv(g, 'p');
  ok(Math.abs(g.pad.z + g.pad.az - r.z) < 1e-9, '球拍的目標 = 玩家自己的位置 + 自動移的量');
  // 玩家自己再走到準星：不會多移（每幀照他現在的位置重新算）
  g.pad.tz = sw.z;
  for (let i = 0; i < 30; i++) { E.assistStep(g, g.pad); E.movePad(g.pad, 1 / 60, E.PAD.zMin, E.PAD.zMax); }
  ok(Math.abs(g.pad.z - sw.z) < 0.03 && Math.abs(g.pad.azs) < 0.03, `自己走到準星，球拍停在準星（${g.pad.z.toFixed(2)}），不會多退`);
}
{
  // 退台站著、左右只對準球的落點：球彈起後還一直往旁邊飛，左右也要幫忙對
  const off = lazy(false, 3.0, 11, 'hard', 'hint'), on = lazy(true, 3.0, 11, 'hard', 'hint');
  ok(on.rate > 0.8 && on.rate > off.rate + 0.3, `困難、退台 3 公尺、左右只看落點：自動對準開 ${(on.rate * 100).toFixed(0)}%、關 ${(off.rate * 100).toFixed(0)}% 接得到`);
}
// 會前後走位、會扣殺、往後拉的測試機器人：開著自動對準也一樣打得好，扣殺、下旋、拉球都還在
{
  const B = require('./bot.js');
  const play = (auto) => {
    let st = 5; const rnd = () => ((st = (st * 1664525 + 1013904223) >>> 0) / 4294967296);
    E.setRng(rnd);
    const g = E.createGame('normal', {}), bot = B.create({ rng: rnd, mix: { smash: 0.15, chop: 0.07, loop: 0.3, far: 0.2 } });
    g.pad.auto = auto;
    const types = {}; let hits = 0, miss = 0;
    for (let f = 0; f < 60 * 60 * 15 && g.phase !== 'over'; f++) {
      for (const e of g.events) {
        if (e.kind === 'hit' && e.who === 'p' && e.type !== 'serve') { hits++; types[e.type] = (types[e.type] || 0) + 1; }
        if (e.kind === 'point' && e.hitter === 'r' && e.winner === 'r') miss++;
      }
      g.events.length = 0; bot.step(g, 1 / 60); E.update(g, 1 / 60);
    }
    E.setRng(Math.random);
    return { rate: hits / Math.max(1, hits + miss), types };
  };
  const off = play(false), on = play(true);
  ok(on.rate >= off.rate - 0.03, `會走位的機器人：自動對準開 ${(on.rate * 100).toFixed(0)}%、關 ${(off.rate * 100).toFixed(0)}% 接得到（不會幫倒忙）`);
  ok(on.types.smash > 0 && on.types.loop > 0 && (on.types.chop || 0) > 0, `開著自動對準，前後揮一樣打得出扣殺、拉球、下旋（${JSON.stringify(on.types)}）`);
}

console.log('R-11 每一級的能力');
{
  // 讓 R-11 在同樣的情況下打很多拍，數它失誤、扣殺、拉球各幾次，打到玩家反方向時離中線多遠
  const shots = (diff, o) => {
    const c = Object.assign({ from: 'drive', top: 0.4, y: 0.15, px: 0 }, o), n = 1500;
    let seed = 11; const rng = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    const x = E.createGame(diff, { rng, style: 'allround' }), num = {}, away = [];
    let sp = 0;
    for (let i = 0; i < n; i++) {
      Object.assign(x, { phase: 'rally', hitter: 'p', recvBounced: true, lastPerfect: false }); x.lastShot.p = c.from;
      x.pad.x = c.px; x.pad.z = 1.6; x.robot.x = 0;
      Object.assign(x.ball, { x: 0, y: c.y, z: -1.6, vx: 0, vy: -0.5, vz: -4, spinTop: c.top, spinSide: 0 });
      E._test.robotHit(x);
      const t = x.lastShot.r; num[t] = (num[t] || 0) + 1; sp += Math.hypot(x.ball.vx, x.ball.vz) * x.diff.ts / n;
      if (t !== 'error' && x.hint.x * c.px < 0) away.push(Math.abs(x.hint.x));
    }
    return { rate: (t) => (num[t] || 0) / n, away: away.reduce((a, b) => a + b, 0) / Math.max(1, away.length), widest: Math.max(...away), speed: sp };
  };
  const pct = (v) => (v * 100).toFixed(1) + '%', LV = ['easy', 'normal', 'hard', 'expert'], NM = LV.map((d) => E.DIFFS[d].name);
  // 每一級都要感覺得出來比前一級強：少白送分、球更快、救得到更多球
  const free = LV.map((d) => shots(d).rate('error'));
  ok(free[0] > free[1] * 2 && free[1] > free[2] * 1.5 && free[2] > free[3] * 1.5, `越難越少自己失誤：接一般回球的失誤率 ${LV.map((d, i) => NM[i] + ' ' + pct(free[i])).join(' → ')}`);
  ok(free[1] < 0.06, `普通：不會一直白送分（${pct(free[1])}）`);
  const fast = LV.map((d) => shots(d).speed);
  ok(fast.every((v, i) => !i || v > fast[i - 1] * 1.15), `每一級的球都比前一級快 15% 以上：每秒 ${fast.map((v, i) => NM[i] + ' ' + v.toFixed(1)).join(' → ')} 公尺`);
  // R-11 站在一邊，玩家往另一邊打：off 是球偏離拍子中心多少、side 是往旁邊揮多快，兩個都大就會打到角落
  const saves = (diff, push, off, side) => {
    let got = 0, land = 0;
    for (let i = 0; i < 40; i++) {
      let seed = i * 7 + 3; const rng = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
      const x = E.createGame(diff, { rng, style: 'allround' }), m = i % 2 ? 1 : -1;
      Object.assign(x, { phase: 'rally', hitter: 'r', recvBounced: true, rallyHits: 5 });
      Object.assign(x.robot, { x: -m * 0.25, z: -1.62 });
      Object.assign(x.ball, { x: 0, y: 0.24, z: 1.6, vx: 0, vy: 0.4, vz: 3.5, spinTop: 0, spinSide: 0 });
      Object.assign(x.pad, { x: -m * off * x.diff.pReach * 0.99, z: 1.6, vx: m * side, vz: -push, hist: [] }); x.pad.tx = x.pad.x; x.pad.tz = 1.6;
      E._test.playerHit(x);
      let inside = false;
      for (let f = 0; f < 300 && x.phase === 'rally' && x.hitter === 'p'; f++) { x.events.length = 0; E.update(x, 1 / 60); inside = inside || x.recvBounced; }
      if (inside) { land++; if (x.hitter === 'r') got++; }
    }
    return got / Math.max(1, land);
  };
  const SPOTS = [['一般回球打中間', 0.2, 0.3, 0], ['一般回球打兩邊', 0.2, 0.9, 0.3], ['一般回球打角落', 0.2, 1, 1], ['拉球打中間', 0.8, 0.3, 0], ['拉球打兩邊', 0.8, 0.9, 0.3], ['拉球打角落', 0.8, 1, 1], ['扣殺打中間', 2.2, 0.3, 0], ['扣殺打兩邊', 2.2, 0.9, 0.3], ['扣殺打角落', 2.2, 1, 1]];
  const save = LV.map((d) => SPOTS.map(([, ...a]) => saves(d, ...a))), total = save.map((v) => v.reduce((a, b) => a + b, 0)), at = (d, nm) => save[LV.indexOf(d)][SPOTS.findIndex((q) => q[0] === nm)];
  ok(total.every((v, i) => !i || v > total[i - 1] + 0.3), `越難救得到的球越多：9 種球裡 ${total.map((v, i) => NM[i] + ' ' + v.toFixed(1)).join(' → ')} 種`);
  ok(at('normal', '拉球打兩邊') < 0.2 && at('hard', '拉球打兩邊') > 0.8, `拉球打到 R-11 的另一邊：普通救不到（${pct(at('normal', '拉球打兩邊'))}），困難救得到（${pct(at('hard', '拉球打兩邊'))}）`);
  ok(at('hard', '拉球打角落') < 0.2 && at('expert', '拉球打角落') > 0.8, `拉球打到角落：困難救不到（${pct(at('hard', '拉球打角落'))}），極難連這種球都救得到（${pct(at('expert', '拉球打角落'))}）`);
  ok(at('expert', '扣殺打角落') < 0.5, `極難也不是打不穿的牆：扣殺打到最角落還是得得到分（救到 ${pct(at('expert', '扣殺打角落'))}）`);
  for (const [d, nm, most] of [['hard', '困難', 0.035], ['expert', '極難', 0.02]]) {
    const plain = shots(d).rate('error'), smashed = shots(d, { from: 'smash', top: 1 }).rate('error');
    ok(plain < most, `${nm}：接一般的回球很少自己失誤，不會白送分（${pct(plain)}）`);
    ok(smashed > 0.1 && smashed > plain * 4, `${nm}：被扣殺時還是常常失誤，要主動打出好球才拿得到分（${pct(smashed)}）`);
  }
  const wE = shots('expert', { px: 0.3 }), wH = shots('hard', { px: 0.3 });
  ok(wE.away > wH.away + 0.02, `極難把玩家拉得比困難更開（往反方向打，平均離中線 ${wH.away.toFixed(2)} → ${wE.away.toFixed(2)} 公尺）`);
  ok(wE.widest < E.HX - 0.05, `再開也都打在桌上（最開 ${wE.widest.toFixed(2)} 公尺，桌邊 ${E.HX}）`);
  // 大家的回球又快又平，R-11 擊球時球高大多在 15～25 公分：扣殺的門檻太高，就等於從來不扣
  const [hN, hH, hE] = ['normal', 'hard', 'expert'].map((d) => shots(d, { y: 0.21 }).rate('smash'));
  ok(hN > 0.4 && hN < 0.75, `普通：稍微高一點的球（21 公分）也會扣殺，但不是每次（${pct(hN)}）`);
  ok(hH > 0.6, `困難：稍微高一點的球（21 公分）多半直接扣殺（${pct(hH)}）`);
  ok(hE > 0.7 && hE > hH && hH > hN, `越難越常扣稍微高一點的球（普通 ${pct(hN)} → 困難 ${pct(hH)} → 極難 ${pct(hE)}）`);
  const [lN, lH, lE] = ['normal', 'hard', 'expert'].map((d) => shots(d, { top: 0 }).rate('loop'));
  ok(lH > 0.45, `困難：沒有旋轉的普通球，將近一半會主動拉上旋（${pct(lH)}）`);
  ok(lE > 0.72 && lE > lH && lH > lN, `越難越常主動拉上旋（普通 ${pct(lN)} → 困難 ${pct(lH)} → 極難 ${pct(lE)}）`);
}

console.log('R-11 退台');
{
  // 玩家在後面打側上旋拉球：球離桌越遠偏越多，R-11 退台時左右要跑得到（ROB.xFar）
  let reached = 0;
  for (let k = 1; k <= 40; k++) {
    let st = k; E.setRng(() => ((st = (st * 1664525 + 1013904223) >>> 0) / 4294967296));
    const g = E.createGame('hard', {});
    g.phase = 'rally'; g.hitter = 'r'; g.recvBounced = true; g.lastShot.r = 'loop';
    g.pad.x = g.pad.tx = 0.3; g.pad.z = g.pad.tz = 3.0;
    Object.assign(g.ball, { x: 0.3, y: 0.1, z: 3.0, vx: 0, vy: -1.6, vz: 4.5, spinTop: 0.6, spinSide: 0 });
    g.pad.vz = -2.5; g.pad.vx = 2.5; g.time = 0;
    g.pad.hist = [{ x: 0.05, z: 3.45, t: -0.3 }, { x: 0.3, z: 3.2, t: -0.1 }, { x: 0.3, z: 3.0, t: 0 }];
    E._test.playerHit(g);
    for (let f = 0; f < 600 && g.hitter === 'p' && g.phase === 'rally'; f++) { g.events.length = 0; E.update(g, 1 / 60); }
    if (g.hitter === 'r') reached++;
  }
  E.setRng(Math.random);
  ok(reached >= 36, `困難：玩家退台打完美的側上旋拉球，R-11 退台跑得到（${reached}/40 球）`);
  // R-11 退台對拉中、玩家也在後面：打完留在後面，不會跑回桌邊
  const g = E.createGame('hard', {});
  g.phase = 'rally'; g.hitter = 'r'; g.robot.z = -3.0; g.pad.z = g.pad.tz = 3.0;
  Object.assign(g.ball, { x: 0, y: 0.4, z: -1, vx: 0, vy: 1, vz: 5, spinTop: 0.8, spinSide: 0 });
  for (let f = 0; f < 20; f++) E.update(g, 1 / 60);
  ok(g.robot.z < -2.9, `退台對拉時 R-11 留在後面（z ${g.robot.z.toFixed(2)}）`);
  ok(E.DIFFS.easy.rFar < E.DIFFS.normal.rFar && E.DIFFS.normal.rFar < E.DIFFS.hard.rFar, '難度越高，R-11 越常主動退台拉球（DIFFS.rFar）');
}

console.log('玩家退台回球');
{
  // 退台反拉上旋：退台時來球旋轉只剩 FAR.kick 的影響，不會一半都飛出端線；從桌面以下撈球也會先高過自己的桌邊
  let n = 0, inTable = 0, long = 0, side = 0, lowN = 0, lowSide = 0, sd = 9;
  E.setRng(() => { sd = (sd * 16807) % 2147483647; return sd / 2147483647; });
  for (const z of [2.2, 2.8, 3.4]) for (const y of [-0.4, -0.2, 0, 0.2]) for (const push of [0, 0.5, 1.5]) for (const inTop of [0.5, 0.9]) for (let k = 0; k < 4; k++) {
    const t = E.createGame('hard'); t.phase = 'rally'; t.hitter = 'r'; t.recvBounced = true;
    const x = (k - 1.5) * 0.25;
    Object.assign(t.ball, { x, y, z, vx: 0, vy: -2, vz: 4, spinTop: inTop, spinSide: 0 });
    Object.assign(t.pad, { x, z, vx: 0, vz: -push, hist: [] });
    E._test.playerHit(t); n++;
    let res = null;
    for (let i = 0; i < 3000 && !res; i++) { const ev = []; E.stepBall(t.ball, 1 / 1000, ev); for (const e of ev) if (!res) res = e.type === 'bounce' ? (e.side === 'r' ? 'in' : 'own') : e.type === 'side' ? 'side' : e.type === 'floor' || e.type === 'far' ? 'long' : e.type === 'net' ? 'net' : null; }
    if (res === 'in') inTable++; else if (res === 'long') long++; else if (res === 'side') side++;
    if (y < 0) { lowN++; if (res === 'side') lowSide++; }
  }
  E.setRng(Math.random);
  ok(inTable / n > 0.9 && long / n < 0.08, `困難：退台反拉上旋，${inTable}／${n} 球落在對面桌上、${long} 球出端線（要 9 成以上進、出界少於 8%）`);
  ok(lowSide === 0, `退台從桌面以下撈球（${lowN} 球）會先高過自己的桌邊，不會撞到桌子`);
}

console.log('玩家近台回球');
{
  // 球速調快、球路變平時，同樣的旋轉偏差會讓落點飄更多：非完美時機的一般回球和輕扣，掛網、出界都要維持在少數
  let n = 0, net = 0, long = 0, sd = 5;
  E.setRng(() => { sd = (sd * 16807) % 2147483647; return sd / 2147483647; });
  for (const push of [0.2, 0.7, 1.2]) for (const y of [0.1, 0.14, 0.18, 0.24]) for (const inTop of [-0.7, -0.35, 0, 0.35]) for (const z of [1.4, 1.6, 1.8]) for (let k = 0; k < 4; k++) {
    const t = E.createGame('hard'); t.phase = 'rally'; t.hitter = 'r'; t.recvBounced = true;
    Object.assign(t.ball, { x: 0.1, y, z, vx: 0.2, vy: 2.2, vz: 4.5, spinTop: inTop, spinSide: 0 });
    Object.assign(t.pad, { x: 0.1, z, vx: 0, vz: -push, hist: [] });
    E._test.playerHit(t); n++;
    let res = null;
    for (let i = 0; i < 3000 && !res; i++) { const ev = []; E.stepBall(t.ball, 1 / 1000, ev); for (const e of ev) if (!res) res = e.type === 'bounce' ? 'in' : e.type === 'net' ? 'net' : e.type === 'floor' || e.type === 'far' ? 'long' : null; }
    if (res === 'net') net++; else if (res === 'long') long++;
  }
  E.setRng(Math.random);
  ok(net / n < 0.05 && long / n < 0.05, `困難：近台沒抓到完美時機的 ${n} 球，掛網 ${net} 球、出界 ${long} 球（各少於 5%）`);
}

console.log(fails ? `\n${fails} 項失敗` : '\n全部通過');
process.exit(fails ? 1 : 0);
