// 得分、失分的演出測試：不開瀏覽器，檢查 cheer.js 的動作表，和 index.html 的 playerPose() 真的演出來的樣子
//   1. 哪一種分：普通、精彩（扣殺得分或來回超過 8 拍）、拿下整局；連線時房主和加入者看到的一樣
//   2. 每個造型都有自己的六種動作，遮住名字也分得出是誰
//   3. 真的演一遍：從揮拍接過去、接回準備姿勢都不會跳動；手臂不會拉長、手不會穿過頭；踩著的腳不會滑；下一球發球前演完
//   4. 玩家：普通得分、失分時球拍照樣跟著手指；從背後看得出來在高興還是難過
//   5. 一發球就收掉、暫停時停住、擦網重發不演；「減少動態效果」、2D 立繪、兩人共用一台用簡化版
//   6. 鏡頭：精彩得分輕輕推近、發球前回到原位；結束畫面看得到贏的人，不會被卡片擋住
// 執行：node cheer.test.js
const fs = require('fs');
const path = require('path');
const E = require('./engine.js'), SK = require('./skins.js'), V = require('./view3d.js'), ON = require('./online.js');
let fails = 0;
const ok = (cond, msg) => { console.log((cond ? '  通過  ' : '  失敗  ') + msg); if (!cond) fails++; };
const rand = (a) => () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const done = () => { console.log(fails ? `\n${fails} 項失敗` : '\n全部通過'); process.exit(fails ? 1 : 0); };
let CH = null;
try { CH = require('./cheer.js'); } catch (e) { ok(false, `有 cheer.js：${e.message.split('\n')[0]}`); done(); }
const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8');
const IDS = SK.list.map((s) => s.id), KINDS = ['win', 'great', 'game', 'lose', 'pity', 'lost'], NAME = { win: '得分', great: '精彩得分', game: '拿下整局', lose: '失分', pity: '可惜的失分', lost: '輸掉整局' };
const nameOf = (id) => (id === 'player' ? '玩家' : SK.byId[id].name), cm = (v) => (v * 100).toFixed(1);

// ---------------- 1. 哪一種分 ----------------
console.log('哪一種分');
{
  const pt = (o) => Object.assign({ kind: 'point', winner: 'p', hitter: 'p', reason: 'miss', rally: 4, shot: 'drive', over: false, gameOver: false }, o), both = (o) => [CH.kindOf(pt(o), 'p'), CH.kindOf(pt(o), 'r')].join();
  ok(both({}) === 'win,lose', '普通得分：一邊得分、一邊失分');
  ok(both({ shot: 'smash' }) === 'great,pity', '扣殺得分：精彩得分、可惜的失分');
  ok(both({ shot: 'smash', hitter: 'r', reason: 'out' }) === 'win,lose', '對方扣殺出界：普通得分');
  ok(both({ rally: 8 }) === 'win,lose' && both({ rally: 9 }) === 'great,pity' && both({ rally: 9, hitter: 'r', reason: 'net' }) === 'great,pity', '來回超過 8 拍才算精彩，第 9 拍掛網也算');
  ok(both({ gameOver: true }) === 'game,lost' && both({ gameOver: true, over: true, shot: 'smash' }) === 'game,lost' && both({ winner: 'r', gameOver: true }) === 'lost,game', '拿下整局');
  // 連線：房主的事件轉成加入者的視角，同一個人要演同一種
  const host = E.createGame('normal', { mode: 'pvp', bestOf: 3 }); let same = 0, all = 0;
  for (const winner of ['p', 'r']) for (const hitter of ['p', 'r']) for (const reason of ['miss', 'out', 'net', 'double']) for (const rally of [3, 12]) for (const shot of ['smash', 'loop']) for (const gameOver of [false, true]) {
    const e = pt({ winner, hitter, reason, rally, shot, gameOver, over: gameOver, games: { p: 1, r: 0 }, gameNo: 1 });
    const view = E.createGame('normal', { mode: 'pvp' }), [m] = ON.applySnapshot(view, JSON.parse(JSON.stringify(ON.snapshot(host, [e], false))));
    all++; if (CH.kindOf(e, 'p') === CH.kindOf(m, 'r') && CH.kindOf(e, 'r') === CH.kindOf(m, 'p')) same++;
  }
  ok(all === 128 && same === all, `連線：房主和加入者看到的是同一個人得分、同一種演出（${same} / ${all} 種情況）`);
}

// ---------------- 演一遍 ----------------
const base = V.decode(require('./models/base.js')), rig = V.makeRig(base.rig);
const src = (html.match(/ {2}const v3 = [\s\S]*? {2}function playerPose\(p, now\) \{[\s\S]*?\n {2}\}\n/) || [])[0];
const clampTo = (v, a, b) => (v < a ? a : v > b ? b : v), at = (q) => [q.x, q.y, q.z], dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const JOINTS = ['hip', 'neck', 'head', 'shL', 'shR', 'elL', 'elR', 'handL', 'handR', 'blade', 'kneeL', 'kneeR', 'ankL', 'ankR'];
const GAP = 1.55; // 得分後到可以發球：引擎的秒數，不能改
// 一分：第 0 秒有人擊球，第 hit 秒得分，接著真的用引擎跑到下一球發球。回傳每一格的姿勢（t 是得分後幾秒）
//   o：only 只算這個人（比較快）、id R-11 的造型、kind 贏的人演哪一種、winner、last 整場打完（不是多局制的一局）、show: false 不演（拿來比較）、dt、secs、calm、flat 2D 的立繪、top 兩人共用一台、tick 每一格之前叫
function act(o) {
  const dt = o.dt || 1 / 60, winner = o.winner || 'p', loser = winner === 'p' ? 'r' : 'p', big = o.kind === 'game', pvp = !!o.top;
  const g = E.createGame('normal', { rng: rand(3), first: o.first || 'p', bestOf: big && !o.last ? 3 : 1, mode: pvp ? 'pvp' : undefined }), cheer = CH.create();
  const P = new Function('E', 'game', 'reduced', 'isLocalPvp', 'isPvp', 'clamp', 'FLOOR', 'HX', 'HZ', 'cheer', src + '\nreturn { playerPose, lastStroke, feetOf, poseOf };')(E, g, !!o.calm, () => pvp, () => pvp, clampTo, E.FLOOR, E.HX, E.HZ, cheer);
  const far = pvp ? g.pad2 : { x: g.robot.x, y: 0.2, z: g.robot.z, swing: 0, body: null, square: !!o.flat };
  const X = { p: o.x === undefined ? 0.25 : o.x, r: 0.1 }; g.pad.x = g.pad.tx = X.p; if (pvp) { g.pad2.x = g.pad2.tx = X.r; }
  g.score[winner] = big ? 10 : 2; g.score[loser] = 2; g.events.length = 0;
  const S = { g, cheer, P, far, out: [], t: 0, serveAt: null }, bones = { p: {}, r: {} };
  const hit = o.hit === undefined ? 0.45 : o.hit, N = Math.round((hit + (o.secs || 1.9)) / dt), still = 0.6; // 先站 0.6 秒再擊球
  for (let i = -Math.round(still / dt); i < N; i++) {
    const t = (i + 1) * dt; S.t = t - hit;
    if (i === -Math.round(still / dt)) { g.phase = 'rally'; g.hitter = winner; g.rallyHits = o.kind === 'great' ? 9 : 4; g.lastShot[winner] = 'loop'; }
    if (i < 0 || t < hit) Object.assign(g.ball, { x: 0.3, y: 0.3, z: winner === 'p' ? -2.2 : 2.2, vx: 0, vy: 0, vz: 0 }); // 球停在輸的人後面
    if (i === 0) { (winner === 'p' ? g.pad : pvp ? g.pad2 : g.robot).swing = 1; P.lastStroke[winner] = 'loop'; }
    if (t >= hit && S.point === undefined) { S.point = i; E._test.point(g, winner, 'miss'); }
    if (o.tick) o.tick(S, dt);
    E.update(g, dt);
    for (const e of g.events) {
      if (e.kind === 'point' && o.show !== false) cheer.point(e, { p: 'player', r: pvp ? 'player' : o.id });
      if (e.kind === 'serveReady' && S.serveAt === null) S.serveAt = S.t;
    }
    g.events.length = 0;
    if (!pvp) { Object.assign(far, { x: g.robot.x, y: g.robot.y, z: g.robot.z, swing: g.robot.swing }); E.updateBody(far, dt); }
    const now = (t + 10) * 1000, f = { t: S.t, phase: g.phase, ball: at(g.ball), ready: i >= 0 };
    for (const [w, p] of [['p', g.pad], ['r', far]]) {
      if (o.only && o.only !== w) continue;
      const K = P.playerPose(p, now), F = P.feetOf.get(p), Q = bones[w];
      f[w] = { K, on: [F.L.k >= 1, F.R.k >= 1], pad: at({ x: p.x, y: p.y, z: p.z }) };
      if (o.bones !== false && !o.flat) { Q.M = V.poseBones(rig, K, { look: at(K.look), hb: K.hb, hold: K.hold, yaw: 30, tilt: 12, down: 20, st: Q.st || (Q.st = {}), k: 1 - Math.exp(-dt * 14), eye: [0, 1.9, 4.9] }, Q.M).M; f[w].fist = V.mulDir(Q.M, V.FISTL, [1, 0, 0]).some((v) => Math.abs(v) > 0.01); f[w].head = axis(Q.M, V.ID.head); f[w].hL = axis(Q.M, f[w].fist ? V.FISTL : V.ID.handL); f[w].hR = axis(Q.M, V.ID.handR); f[w].toe = [V.ID.footL, V.ID.footR].map((b, k) => V.mulPoint(Q.M, b, [k ? 0.1 : -0.1, 0, -0.13])); }
    }
    if (i >= 0) S.out.push(f);
  }
  return S;
}
const axis = (M, b) => [[0, 1, 0], [0, 0, -1], [1, 0, 0]].map((v) => { const q = V.mulDir(M, b, v), l = Math.hypot(...q) || 1; return q.map((x) => x / l); }); // 這根骨頭的上方、前方、右方
const turned = (A, B) => Math.max(...[0, 1, 2].map((i) => Math.acos(clampTo(A[i][0] * B[i][0] + A[i][1] * B[i][1] + A[i][2] * B[i][2], -1, 1)) * 180 / Math.PI));
const when = (S, t) => S.out.find((f) => f.t >= t) || S.out[S.out.length - 1];
// 一個人演的兩種：贏的時候看 win／great／game，輸的時候看 lose／pity／lost
const PAIR = { win: 'win', great: 'great', game: 'game', lose: 'win', pity: 'great', lost: 'game' }, won = (k) => k === 'win' || k === 'great' || k === 'game';
const plain = {}; // 沒有演出時的樣子，跟造型無關，同樣的條件只算一次
const perform = (id, kind, o) => {
  const same = o && o.show === false && !o.tick && JSON.stringify([id === 'player', PAIR[kind], won(kind), o]);
  if (same && plain[same]) return plain[same];
  const me = id === 'player' ? 'p' : 'r', foe = me === 'p' ? 'r' : 'p', S = act(Object.assign({ id: id === 'player' ? 'classic' : id, kind: PAIR[kind], winner: won(kind) ? me : foe, only: me }, o)); S.me = me; if (same) plain[same] = S; return S;
};

// ---------------- 2. 動作表 ----------------
console.log('\n動作表');
const everyone = [...IDS, 'player'], main = {}; // main：每一種演到最大的那一格（得分後 0.9 秒內離準備姿勢最遠的）
{
  const miss = everyone.filter((id) => !KINDS.every((k) => CH.SHOWS[id] && CH.SHOWS[id][k]));
  ok(!miss.length, `8 個造型和玩家都有自己的六種動作${miss.length ? '，缺 ' + miss.join('、') : ''}`);
  // 手指和手心（拍柄和拍面）差不多同一個方向時，手掌朝哪裡就算不準，會突然翻面
  const unit = (q) => { const v = q.slice(-3), l = Math.hypot(...v); return v.map((x) => x / l); }, flat = [];
  for (const id of everyone) for (const k of KINDS) for (const [t, q] of CH.SHOWS[id][k].keys) for (const [a, b] of [['lh', 'lp'], ['rp', 'rf']]) if (q[a] && Math.abs(unit(q[a]).reduce((s, x, i) => s + x * unit(q[b])[i], 0)) > 0.8) flat.push(`${nameOf(id)}${NAME[k]}第 ${t} 秒 ${a}`);
  ok(!flat.length, `每個姿勢的手指和手心、拍柄和拍面都不是同一個方向${flat.length ? '：' + flat.join('、') : ''}`);
  ok(!CH.create().get('p') && CH.create().step('p', 0.1, 'dead', {}) === null, '沒有得分時不演');
  // 自己的視角、相對骨盆的姿勢：手、手肘、頭、膝蓋，加上臉朝哪裡
  const shape = (f) => { const K = f.K, s = K.s, h = K.hip, p = (q) => [s * (q.x - h.x), q.y - E.FLOOR, s * (q.z - h.z)], d = (v) => [s * v[0] * 0.2, v[1] * 0.2, s * v[2] * 0.2]; return [K.handL, K.handR, K.blade, K.elL, K.elR, K.neck, K.head, K.kneeL, K.kneeR, K.ankL, K.ankR].map(p).concat([d(f.head[1]), d(f.head[0])]); };
  const diff = (a, b) => Math.sqrt(a.reduce((t, x, i) => t + dist(x, b[i]) ** 2, 0) / a.length);
  // 雙手放下、站著不動的樣子：看一個動作演得多大
  const relax = { kn: 8, lean: 4, fl: [-0.15, -0.03, -0.12], fr: [0.15, 0.03, 0.3], l: ['w', -0.06, -0.53, 0.05], le: [-0.4, 0, -0.9], lh: ['w', 0, -1, 0.15], lp: ['w', 1, 0, 0], r: ['w', 0.1, -0.5, 0.1], re: [0.5, 0, -0.8], rp: ['w', 0.25, -0.55, 0.8], rf: ['w', -0.35, 0.5, 0.75] };
  CH.SHOWS.stand = { win: { keys: [[0.3, relax]] } };
  const calm = {}; for (const me of ['p', 'r']) { const S = act({ id: 'stand', kind: 'win', winner: 'r', secs: 1, tick: (q) => { if (me === 'p' && q.t > 0.02 && !calm.on) { calm.on = 1; q.cheer.start('p', 'stand', 'win'); } } }); calm[me] = shape(when(S, 0.7)[me]); }
  delete CH.SHOWS.stand;
  for (const id of everyone) for (const kind of KINDS) {
    const S = perform(id, kind), rest = shape(act({ id, kind: 'win', show: false, secs: 1.2 }).out.slice(-1)[0][S.me]);
    const A = S.out.filter((f) => f.t > 0.2 && f.t < (kind === 'game' ? 1.5 : 1)).map((f) => shape(f[S.me])), far = A.map((x) => diff(x, rest));
    main[id + kind] = { A, far: Math.max(...far), big: Math.max(...S.out.filter((f) => f.t > 0.45 && f.t < 1).map((f) => shape(f[S.me])).map((x) => diff(x, calm[S.me]))), top: A[far.indexOf(Math.max(...far))] };
  }
  for (const kind of ['win', 'great', 'pity', 'game']) {
    let near = 9, who = '';
    for (const a of IDS) for (const b of IDS) { if (a >= b) continue; const d = diff(main[a + kind].top, main[b + kind].top); if (d < near) { near = d; who = `${nameOf(a)}和${nameOf(b)}`; } }
    ok(near > 0.12, `${NAME[kind]}：8 個造型兩兩都不一樣，遮住名字也分得出是誰（最像的是${who}，關節平均差 ${cm(near)} 公分）`);
  }
  for (const id of everyone) {
    const f = (k) => main[id + k].big;
    ok(KINDS.every((k) => main[id + k].far > 0.06) && f('pity') > f('lose') * 1.15, `${nameOf(id)}：每一種都看得出有動作，普通失分（離站著不動 ${cm(f('lose'))} 公分）比可惜的失分（${cm(f('pity'))} 公分）小`);
  }
}

// ---------------- 3. 真的演一遍 ----------------
console.log('\n演出');
{
  const DT = 1 / 240, bones = (K) => [[K.shL, K.elL, K.handL], [K.shR, K.elR, K.handR]].map((a) => dist(at(a[0]), at(a[1])) + dist(at(a[1]), at(a[2])));
  for (const id of everyone) {
    const bad = { jump: [0, ''], turn: [0, ''], arm: [0, ''], head: [9, ''], slip: [0, ''], low: [9, ''], left: [0, ''] }, worse = (k, v, w, less) => { if (less ? v < bad[k][0] : v > bad[k][0]) bad[k] = [v, w]; };
    for (const kind of KINDS) for (const hit of [0.45, 0.2]) {
      const o = { dt: DT, hit, secs: kind === 'game' || kind === 'lost' ? 5 : 1.7 }, S = perform(id, kind, o), N = perform(id, kind, Object.assign({ show: false }, o)), me = S.me; let was = null;
      S.out.forEach((f, i) => {
        const a = f[me], K = a.K, q = was && was[me], n = N.out[i][me], m = i && N.out[i - 1][me], where = `${NAME[kind]}第 ${f.t.toFixed(2)} 秒`;
        if (f.t > -0.05) {
          if (q) {
            for (const j of JOINTS) { const v = dist(at(K[j]), at(q.K[j])), plain = dist(at(n.K[j]), at(m.K[j])); worse('jump', v - plain, where + j); } // 揮拍本來就快，扣掉不演時也會動的部分
            for (const j of ['head', 'hL', 'hR']) worse('turn', turned(a[j], q[j]) - turned(n[j], m[j]), where + j);
            for (const k of [0, 1]) if (a.on[k] && q.on[k] && a.toe[k][1] < E.FLOOR + 0.003 && q.toe[k][1] < E.FLOOR + 0.003) worse('slip', Math.hypot(a.toe[k][0] - q.toe[k][0], a.toe[k][2] - q.toe[k][2]), where);
          }
          worse('arm', Math.max(...bones(K)) - Math.max(0.56 * 1.18 + 0.001, ...bones(n.K)), where);
          const u = a.head, nk = at(K.neck), c = nk.map((x, j) => x + u[0][j] * 0.185 + u[1][j] * 0.02); // 頭的中心
          worse('head', Math.min(dist(at(K.handL), c), dist(at(K.handR), c)), where, true);
          worse('low', Math.min(a.toe[0][1], a.toe[1][1]) - E.FLOOR, where, true);
        }
        if (S.serveAt !== null && f.t >= S.serveAt) for (const j of JOINTS) if (!/^(knee|ank)/.test(j)) worse('left', dist(at(K[j]), at(n.K[j])), where + j);
        was = f;
      });
      if (S.serveAt === null) worse('left', 9, `${NAME[kind]}沒有等到發球`);
    }
    const n = nameOf(id);
    ok(bad.jump[0] < 0.036 && bad.turn[0] < 12, `${n}：六種都接得順，不會跳動（最快每秒 ${(bad.jump[0] * 240).toFixed(1)} 公尺，${bad.jump[1]}；轉最快 1/240 秒 ${bad.turn[0].toFixed(0)} 度，${bad.turn[1]}）`);
    ok(bad.arm[0] <= 0 && bad.head[0] > 0.1, `${n}：手臂沒有拉長，手沒有穿過頭（離頭的中心最近 ${cm(bad.head[0])} 公分，${bad.head[1]}）`);
    ok(bad.slip[0] < 0.004 && bad.low[0] > -0.012, `${n}：踩著的腳不會滑（1/240 秒最多 ${cm(bad.slip[0])} 公分，${bad.slip[1]}），也不會陷進地板（最低 ${cm(bad.low[0])} 公分）`);
    ok(bad.left[0] < 0.006, `${n}：可以發球時已經回到準備姿勢（最多差 ${cm(bad.left[0])} 公分，${bad.left[1]}）`);
  }
  const a = perform('player', 'great'), b = perform('player', 'great', { show: false });
  ok(Math.abs(a.serveAt - GAP) < 0.04 && a.serveAt === b.serveAt, `得分後的空檔還是 ${GAP} 秒（${a.serveAt.toFixed(2)}）`);
  const big = perform('player', 'game', { secs: 6 }); ok(Math.abs(big.serveAt - GAP - E.BREAK_SECS) < 0.05, `多局制：一局打完的休息時間沒有變（${big.serveAt.toFixed(2)} 秒）`);
  // 整場打完：勝利的姿勢一直擺著（結束畫面後面看得到），而且還在動
  for (const id of ['player', 'classic', 'nemu']) for (const kind of ['game', 'lost']) {
    const S = perform(id, kind, { last: true, secs: 12 }), me = S.me, late = S.out.filter((f) => f.t > 5), rest = perform(id, kind, { last: true, secs: 12, show: false }).out.slice(-1)[0][me].K;
    const away = Math.min(...late.map((f) => Math.max(...JOINTS.map((j) => dist(at(f[me].K[j]), at(rest[j])))))), moves = Math.max(...JOINTS.map((j) => { const P = late.map((f) => at(f[me].K[j])); return Math.max(...P.map((p) => dist(p, P[0]))); }));
    ok(away > 0.2 && moves > 0.01, `整場打完：${nameOf(id)}${won(kind) ? '勝利' : '輸球'}的姿勢一直擺著（12 秒後還離準備姿勢 ${cm(away)} 公分），還在動（${cm(moves)} 公分）`);
  }
}

// ---------------- 4. 玩家 ----------------
console.log('\n玩家');
{
  for (const kind of ['win', 'lose', 'pity']) for (const x of [-0.5, 0.25, 0.7]) {
    const move = (S) => { const g = S.g; if (S.t > 0) { g.pad.tx = x + 0.25 * Math.sin(S.t * 4); g.pad.tz = 1.62 + 0.15 * Math.sin(S.t * 3); } }; // 手指還在動
    const A = perform('player', kind, { x, tick: move, secs: 1.5 }), B = perform('player', kind, { x, tick: move, secs: 1.5, show: false });
    const off = Math.max(...A.out.map((f, i) => dist(at(f.p.K.blade), at(B.out[i].p.K.blade))));
    ok(off < 0.004, `${NAME[kind]}（球拍在 ${x}）：球拍照樣跟著手指，跟沒有演出時差 ${cm(off)} 公分`);
  }
  // 從背後看：身體擋住的地方看不到，要看輪廓。own：自己的視角，x 往右、y 離地多高
  const own = (K, q) => [q.x - K.neck.x, q.y - E.FLOOR], peak = (k, f) => perform('player', k).out.filter((q) => q.t > 0.25 && q.t < 1).map((q) => f(q.p.K));
  const fist = peak('win', (K) => { const h = own(K, K.handL), e = own(K, K.elL), n = own(K, K.neck); return h[0] < -0.3 && e[0] < -0.25 && h[1] > n[1] - 0.12 ? h[1] : 0; });
  ok(Math.max(...fist) > 1.25, `得分：左手握拳拉到肩膀旁邊，在身體外面，從背後看得到（離地 ${Math.max(...fist).toFixed(2)} 公尺）`);
  const up = peak('great', (K) => Math.min(own(K, K.handL)[1], own(K, K.handR)[1]) - own(K, K.head)[1]);
  ok(Math.max(...up) > 0.18, `精彩得分：兩隻手都舉過頭（比頭高 ${cm(Math.max(...up))} 公分）`);
  const plain = perform('player', 'lose', { show: false }).out.filter((q) => q.t > 0.25 && q.t < 1)[20].p.K;
  const slump = peak('lose', (K) => own(K, K.head)[1] - own(K, K.neck)[1]), out = peak('lose', (K) => Math.abs(own(K, K.handL)[0]));
  ok(Math.min(...slump) < 0.075 && Math.min(...out) < 0.32, `失分：頭低到肩膀的高度（只高 ${cm(Math.min(...slump))} 公分，平常 ${cm(own(plain, plain.head)[1] - own(plain, plain.neck)[1])}），左手垂下來`);
  const hold = peak('pity', (K) => dist(at(K.handL), at(K.head))), elbow = peak('pity', (K) => -own(K, K.elL)[0]);
  ok(Math.min(...hold) < 0.24 && Math.max(...elbow) > 0.38, `可惜的失分：左手抓後腦，手肘往外張開（手腕離頭的中心 ${cm(Math.min(...hold))} 公分，手肘在外面 ${cm(Math.max(...elbow))} 公分）`);
  const win = perform('player', 'game', { last: true, secs: 3 }).out.slice(-1)[0].p;
  ok(win.head[1][2] > 0.8, '拿下整局：轉身面向鏡頭'); // 臉的方向，+z 是鏡頭那一邊
  ok(perform('player', 'win').out.some((f) => f.p.fist) && !perform('player', 'lose').out.some((f) => f.p.fist), '握拳的時候才是拳頭');
}

// ---------------- 5. 收掉、暫停、簡化版 ----------------
console.log('\n收掉和簡化版');
{
  // 可以發球的第一格就按發球：馬上拋球，而且演出立刻收掉。故意讓演出還沒演完，看收得快不快
  for (const late of [false, true]) {
    let pressed = null, tossed = null;
    const S = act({ id: 'classic', kind: 'great', winner: 'p', dt: 1 / 120, secs: 2.1, tick: (q) => { if (q.g.phase === 'serveWait' && pressed === null) { pressed = q.t; if (late) q.cheer.start('p', 'player', 'great', 1); E.serve(q.g, 'p'); tossed = q.g.phase; } } });
    const gone = S.out.find((f) => f.t >= pressed + 0.16), hand = Math.max(...S.out.filter((f) => f.t > pressed + 0.16 && f.phase === 'toss').map((f) => dist(at(f.p.K.handL), f.ball))), jump = Math.max(...S.out.slice(1).map((f, i) => (f.t > pressed - 0.02 && f.t < pressed + 0.3 ? dist(at(f.p.K.handL), at(S.out[i].p.K.handL)) : 0)));
    ok(tossed === 'toss' && pressed < GAP + 0.03, `可以發球的第一格按發球，馬上就拋球${late ? '（演出還在演也一樣）' : ''}`);
    ok(gone && !S.cheer.get('p') && hand < 0.12 && jump < 0.14, `按了之後 0.16 秒內演出收掉，左手拿著球（最多離球 ${cm(hand)} 公分）`);
  }
  // 暫停：時間停住；擦網重發：不演
  const P = act({ id: 'classic', kind: 'great', winner: 'r', secs: 2.4, tick: (S) => { S.cheer.still = S.t > 0.5; if (S.t > 0.5) S.g.timer = 1; } }), a = when(P, 0.7).r.K, b = when(P, 2.2).r.K;
  ok(dist(at(a.handL), at(b.handL)) < 0.02 && !!P.cheer.get('r'), '暫停時演出停住，不會自己演完');
  const g = E.createGame('normal', { rng: rand(2) }); g.phase = 'serve'; g.netTouched = true; g.serveOwn = true; g.hitter = 'p';
  ok(html.includes("case 'let': ") && !/case 'let': [^\n]*cheer/.test(html) && /function onPoint\(e\) \{[\s\S]{0,200}cheer/.test(html), '得分時才演，擦網重發不演');
  // 簡化版
  const hops = (o, who) => { const S = act(Object.assign({ id: 'blaze', secs: 1.5 }, o)), N = act(Object.assign({ id: 'blaze', secs: 1.5, show: false }, o)), air = S.out.filter((f) => Math.min(f[who].K.ankL.y, f[who].K.ankR.y) > E.FLOOR + 0.1).length; return { air, far: Math.max(...S.out.map((f, i) => dist(at(f[who].K.handL), at(N.out[i][who].K.handL)))) }; };
  for (const [name, o] of [['「減少動態效果」', { calm: true }], ['兩人共用一台', { top: true, bones: false }]]) for (const w of ['p', 'r']) for (const winner of ['p', 'r']) {
    const r = hops(Object.assign({ kind: 'great', winner }, o), w);
    ok(r.air === 0 && r.far > 0.1, `${name}：${w === 'p' ? '近的人' : '遠的人'}${w === winner ? '得分' : '失分'}不跳，但還是有動作（左手最多動 ${cm(r.far)} 公分）`);
  }
  for (const id of IDS) {
    const C = act({ id, kind: 'great', winner: 'r', calm: true, secs: 1.5 }).out.filter((f) => f.t > 0.45 && f.t < 0.95), F = act({ id, kind: 'great', winner: 'r', flat: true, secs: 1.5 }).out;
    const sway = Math.max(...JOINTS.map((j) => Math.max(...C.map((f) => dist(at(f.r.K[j]), at(C[0].r.K[j])))))), lean = Math.max(...F.map((f) => { const K = f.r.K, m = [(K.shL.x + K.shR.x) / 2, (K.shL.y + K.shR.y) / 2]; return Math.max(Math.abs(m[0] - K.hip.x), Math.abs(K.shL.y - K.shR.y)); }));
    ok(sway < 0.03 && lean < 0.05, `${nameOf(id)}：「減少動態效果」時擺好就不晃（${cm(sway)} 公分）；2D 的立繪上身一直是正的（歪 ${cm(lean)} 公分）`);
  }
}

// ---------------- 6. 鏡頭 ----------------
console.log('\n鏡頭');
{
  const DT = 1 / 60, pt = (o) => Object.assign({ kind: 'point', winner: 'p', hitter: 'p', reason: 'miss', rally: 4, shot: 'loop', over: false, gameOver: false }, o);
  // 每一格推近多少（0 原位～1 推到底）。phase(t) 這時的階段
  const run = (o, secs, phase, still) => { const c = CH.create(), out = []; c.point(pt(o), { p: 'player', r: 'kage' }); for (let i = 1; i * DT <= secs; i++) { const t = i * DT; c.still = !!(still && still(t)); const Z = c.zoom(DT, phase ? phase(t) : 'dead'); out.push({ t, w: Z ? Z.w : 0, who: Z && Z.who }); } return out; };
  const top = (L) => Math.max(...L.map((q) => q.w)), step = (L) => Math.max(...L.map((q, i) => Math.abs(q.w - (i ? L[i - 1].w : 0)))), from = (L, t) => L.filter((q) => q.t >= t);
  ok(top(run({}, 2)) === 0 && CH.create().zoom(DT, 'rally') === null, '普通得分和比賽中鏡頭不動');
  const G = run({ rally: 12 }, 2), R = run({ winner: 'r', hitter: 'r', shot: 'smash' }, 2);
  ok(top(G) > 0.99 && top(R) > 0.99 && G.find((q) => q.w > 0.5).who === 'p' && R.find((q) => q.w > 0.5).who === 'r', '精彩得分：往得分的人推近');
  ok(top(from(G, GAP - 0.02)) === 0 && step(G) < 0.06, `下一球發球前就回到原位（${GAP} 秒），而且很慢（一格最多 ${(step(G) * 100).toFixed(1)}%）`);
  const B = run({ gameOver: true }, 6, (t) => (t < GAP ? 'dead' : t < GAP + E.BREAK_SECS ? 'break' : 'serveWait')), O = run({ gameOver: true, over: true }, 6, (t) => (t < GAP ? 'dead' : 'over'));
  ok(top(from(B, 3)) > 0.99 && top(from(B, GAP + E.BREAK_SECS - 0.02)) === 0 && Math.min(...from(O, 1).map((q) => q.w)) > 0.99, '拿下一局：下一局開始前回到原位；整場打完就停在贏的人');
  const S = run({ rally: 12 }, 2, (t) => (t < 0.8 ? 'dead' : 'serveWait')), P = run({ rally: 12 }, 3, null, (t) => t > 0.4 && t < 2);
  ok(top(from(S, 1.02)) === 0 && step(S) < 0.13, `提早發球：0.2 秒內回到原位（一格最多 ${(step(S) * 100).toFixed(1)}%）`);
  ok(Math.abs(P.find((q) => q.t > 1.9).w - P.find((q) => q.t > 0.45).w) < 1e-9 && top(from(P, 2)) > 0.99, '暫停時鏡頭也停住');
  // 放大以後還是蓋滿整個畫面，2D 的背景才不會露出邊邊
  let gap = 0; for (const [W, H] of [[390, 844], [1280, 720]]) for (const bx of [0.05, 0.3, 0.9]) for (const by of [0.1, 0.5, 0.95]) for (const k of [1, 1.15, 2.4]) for (const X of [0.2, 0.5]) for (const Y of [0.3, 0.6]) { const Z = CH.zoomTo({ x: bx * W, y: by * H }, k, X * W, Y * H, W, H); gap = Math.max(gap, Z.x, Z.y, W - (Z.k * W + Z.x), H - (Z.k * H + Z.y)); }
  ok(gap < 1e-6, '放大後蓋滿整個畫面');
  // 直的畫面，得分的大字在 R-11 旁邊：不蓋到 R-11（推近時大一點、手也會伸出去），不超出畫面，字不會太小
  let over = '', least = 99; for (const [W, m, top] of [[390, 99, 217], [390, 96, 135], [360, 90, 130], [375, 94, 136], [412, 105, 236], [768, 176, 131]]) for (let x = -1; x <= 1; x += 0.25) for (const text of ['得分！', '失分', '扣殺得分！', '輸了這局', '你贏得比賽！', '對手拿下第 1 局']) {
    const ox = W / 2 + x * m, b = CH.beside(W, { x: ox, top, m }, text); least = Math.min(least, b.bf);
    if (b.bl < 0 || b.bl + b.bw > W || (b.bl < ox + m * 0.42 && b.bl + b.bw > ox - m * 0.42) || b.bt < 110) over = `${W} 寬、R-11 在 ${x}：「${text}」`;
  }
  ok(!over && least >= 22, `直的畫面，得分的大字在 R-11 旁邊，不蓋到臉（最小 ${least} 像素）${over ? '，蓋到了：' + over : ''}`);
  const C = CH.create(); C.point(pt({ gameOver: true, over: true }), { p: 'player', r: 'kage' }); const calm = { calm: true }; let s0, s1; for (let i = 0; i < 60; i++) s0 = C.step('p', DT, 'over', calm).spin; C.front = true; s1 = C.step('p', DT, 'over', calm).spin;
  ok(s0 === 0 && Math.abs(Math.abs(s1) - Math.PI) < 1e-6, '「減少動態效果」時玩家贏了不跳起來轉身，換到結束畫面時已經面向鏡頭');
  // 結束畫面：贏的人（頭、手、球拍）在卡片旁邊，不會被擋住、也不會跑出畫面。card：卡片的左邊、上面在第幾個像素
  const SIZES = [['電腦', 1280, 720, true, 794, 105], ['大螢幕', 1920, 1080, true, 1434, 285], ['手機直拿', 390, 844, false, 16, 330], ['小手機', 360, 640, false, 16, 170], ['手機橫拿', 844, 390, true, 358, 16], ['小手機橫拿', 667, 375, true, 291, 16], ['平板直拿', 768, 1024, false, 169, 510], ['平板橫拿', 1024, 768, true, 549, 130]];
  const pose = {}; for (const id of everyone) { const Q = perform(id, 'game', { last: true, secs: 9 }); pose[id] = Q.out.filter((f) => f.t > 2).map((f) => f[Q.me]); }
  for (const [name, W, H, wide, left, tp] of SIZES) {
    let bad = '', small = 9999;
    for (const id of everyone) {
      const K0 = pose[id][0].K, c = CH.podium(W, H, { wide, left, top: tp }, [K0.hip.x, K0.hip.z], CH.SHOWS[id].game.room), see = ([x, y, z]) => { const dx = x - c.x, dy = y - c.y, dz = z - c.z, d = -dy * c.sp - dz * c.cp; return { x: c.cx0 + c.f * dx / d, y: c.cy0 - c.f * (dy * c.cp - dz * c.sp) / d, s: c.f / d }; };
      const out = (q, r) => { const a = see(q); return a.x - r * a.s < 0 || a.x + r * a.s > (wide ? left : W) || a.y - r * a.s < 0 || (!wide && a.y > tp); };
      for (const { K, head } of pose[id]) {
        const nk = at(K.neck), top = nk.map((x, j) => x + head[0][j] * 0.2); small = Math.min(small, see(nk).s);
        if (out(top, 0.15)) bad = `${nameOf(id)}的頭`; else if (out(at(K.blade), 0.08) && (wide || see(at(K.blade)).y < tp)) bad = `${nameOf(id)}的球拍`; else if (out(at(K.handL), 0.08) && (wide || see(at(K.handL)).y < tp)) bad = `${nameOf(id)}的左手`;
      }
      const look = see(at(K0.neck)); if (Math.abs(look.x - (wide ? left / 2 : W / 2)) > W * 0.1) bad = `${nameOf(id)}不在中間`;
    }
    ok(!bad, `結束畫面 ${name} ${W}×${H}：贏的人整個上半身都看得到，沒有被卡片擋住（一公尺至少 ${small.toFixed(0)} 像素）${bad ? '，看不到' + bad : ''}`);
  }
  // 只在畫的時候換鏡頭：滑鼠、觸控的換算用的 cam、f、cx0、cy0 不能動
  const code = (html.match(/ {2}function direct\(dt\) \{[\s\S]*?\n {2}\}\n/) || [''])[0];
  ok(code.length > 100 && !/\b(f|sp|cp|cx0|cy0|cam\.\w+|camBase\.\w+|camOff|camPan) [-+*]?= /.test(code) && !/fitCamera|placeCamera/.test(code), '鏡頭只在畫的時候換，不影響滑鼠和觸控');
  ok(/isLocalPvp\(\)\) return/.test(code) && /reduced/.test(code), '兩人共用一台和「減少動態效果」時不推近');
}
done();
