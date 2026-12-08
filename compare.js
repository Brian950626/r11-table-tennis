// 自動對打數據比較：讓測試機器人（bot.js）和 R-11 打很多局，印出回合長度、球種、球速、過網高度、落點、擊球距離。
// 改版前先存一份，改完再跑一次對照，就知道球路和動作有沒有變得更像真的桌球。
//
// 執行：
//   node compare.js                       用預設（普通難度、均衡打法、每種設定 40 局）
//   node compare.js --diff hard --games 80 --style smash
//   node compare.js --save base.json      存下這次的數據
//   node compare.js --vs base.json        跟存下的數據並排比較
// 固定亂數種子，同樣的程式每次跑出來的數字都一樣。
'use strict';
const fs = require('fs');
const E = require('./engine.js');
const BOT = require('./bot.js');

function mulberry32(a) {
  return function () { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

const args = process.argv.slice(2);
const arg = (k, d) => { const i = args.indexOf('--' + k); return i >= 0 && args[i + 1] !== undefined ? args[i + 1] : d; };
const opt = { diff: arg('diff', 'normal'), style: arg('style', 'allround'), games: Number(arg('games', 40)), save: arg('save', ''), vs: arg('vs', '') };
if (!E.DIFFS[opt.diff]) { console.error(`沒有 ${opt.diff} 這個難度，可以用：${Object.keys(E.DIFFS).join('、')}`); process.exit(1); }
if (!E.STYLES[opt.style]) { console.error(`沒有 ${opt.style} 這個打法，可以用：${Object.keys(E.STYLES).join('、')}`); process.exit(1); }
const MIX = { smash: 0.12, chop: 0.06, loop: 0.35, far: 0.25 }; // 比較用的測試機器人：會拉球，比較像真人

// 收集一局的原始數據
function playGame(seed, acc) {
  const g = E.createGame(opt.diff, { rng: mulberry32(seed + 1), style: opt.style });
  const bot = BOT.create({ rng: mulberry32(seed), mix: MIX });
  const dt = 1 / 60;
  let prevZ = g.ball.z, live = false;
  for (let frame = 0; frame < 60 * 60 * 40 && g.phase !== 'over'; frame++) {
    bot.step(g, dt);
    E.update(g, dt);
    const b = g.ball;
    // 過網高度：一拍打出去後，球第一次越過網子那一刻離網頂多高（不算發球）
    if (live && (g.phase === 'rally') && prevZ !== 0 && (prevZ > 0) !== (b.z > 0)) { acc.net.push((b.y - E.NET_H) * 100); live = false; }
    prevZ = b.z;
    for (const e of g.events) {
      if (e.kind === 'hit') {
        const who = e.who;
        acc.shots[who][e.type] = (acc.shots[who][e.type] || 0) + 1;
        if (e.type !== 'serve') {
          acc.speed[who].push(e.speed);
          if (e.hand) acc.hand[who][e.hand] = (acc.hand[who][e.hand] || 0) + 1;
          // 擊球時離球桌端線多遠（公尺）
          const z = who === 'p' ? g.pad.z : -g.robot.z;
          acc.dist[who].push(Math.max(0, z - E.HZ));
          if (e.perfect) acc.perfect[who]++;
          live = true;
        }
      } else if (e.kind === 'bounce' && g.phase === 'rally') {
        acc.depth.push(Math.abs(e.z) / E.HZ);
      } else if (e.kind === 'point') {
        acc.rally.push(e.rally); acc.reason[e.reason] = (acc.reason[e.reason] || 0) + 1;
        acc.points[e.winner]++; live = false;
      }
    }
    g.events.length = 0;
  }
  acc.unfinished += g.winner ? 0 : 1;
}

function collect() {
  const acc = {
    shots: { p: {}, r: {} }, hand: { p: {}, r: {} }, speed: { p: [], r: [] }, dist: { p: [], r: [] }, perfect: { p: 0, r: 0 },
    net: [], depth: [], rally: [], reason: {}, points: { p: 0, r: 0 }, unfinished: 0,
  };
  for (let s = 1; s <= opt.games; s++) playGame(s * 977, acc);
  return acc;
}

const avg = (a) => (a.length ? a.reduce((x, y) => x + y, 0) / a.length : 0);
const pct = (a, q) => { if (!a.length) return 0; const s = a.slice().sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(q * s.length))]; };
const share = (n, all) => (all ? n / all : 0);

const SHOT = { drive: '平擊', loop: '拉球', smash: '扣殺', drop: '放短', chop: '削球', block: '擋球', edge: '擦邊', error: '失誤' };
const REASON = { miss: '沒接到', out: '出界', net: '掛網', ownSide: '打在自己這邊', double: '兩跳', serveFault: '發球失誤' };

// 把原始數據整理成一張「指標 → 數字」的表，存檔和比較都用它
function summarize(acc) {
  const S = {};
  const nPts = acc.rally.length;
  S['局數'] = opt.games; S['沒打完的局'] = acc.unfinished;
  S['每分平均拍數'] = avg(acc.rally); S['每分拍數（中位數）'] = pct(acc.rally, 0.5); S['最長回合'] = Math.max(0, ...acc.rally);
  S['5 拍以上的分數比例'] = share(acc.rally.filter((n) => n >= 5).length, nPts);
  S['玩家得分比例'] = share(acc.points.p, nPts);
  for (const who of ['p', 'r']) {
    const nm = who === 'p' ? '玩家' : 'R-11', sh = acc.shots[who], tot = Object.keys(sh).filter((k) => k !== 'serve').reduce((x, k) => x + sh[k], 0);
    for (const k of Object.keys(SHOT)) if (sh[k]) S[`${nm}｜${SHOT[k]}比例`] = share(sh[k], tot);
    const hn = acc.hand[who], ht = (hn.fh || 0) + (hn.bh || 0);
    if (ht) S[`${nm}｜反手比例`] = share(hn.bh || 0, ht);
    S[`${nm}｜平均球速 m/s`] = avg(acc.speed[who]); S[`${nm}｜最快球速 m/s`] = pct(acc.speed[who], 0.98);
    S[`${nm}｜擊球離端線平均 m`] = avg(acc.dist[who]); S[`${nm}｜擊球離端線最遠 m`] = pct(acc.dist[who], 0.95);
    S[`${nm}｜完美時機比例`] = share(acc.perfect[who], tot);
  }
  S['過網高度平均 cm'] = avg(acc.net); S['過網高度 10%～90% cm'] = `${pct(acc.net, 0.1).toFixed(1)}～${pct(acc.net, 0.9).toFixed(1)}`;
  S['落點深度平均（端線 = 1）'] = avg(acc.depth); S['落在後 1/3 的比例'] = share(acc.depth.filter((d) => d > 2 / 3).length, acc.depth.length);
  for (const k of Object.keys(acc.reason)) S[`失分原因｜${REASON[k] || k}`] = share(acc.reason[k], nPts);
  return S;
}

const fmt = (k, v) => {
  if (typeof v === 'string') return v;
  if (/比例|失分原因/.test(k)) return `${(v * 100).toFixed(1)}%`;
  return Number.isInteger(v) ? String(v) : v.toFixed(2);
};
const width = (s) => [...String(s)].reduce((n, ch) => n + (ch.charCodeAt(0) > 0x2e80 ? 2 : 1), 0);
const pad = (s, n) => s + ' '.repeat(Math.max(0, n - width(s)));

const cur = summarize(collect());
const head = `難度：${E.DIFFS[opt.diff].name}　R-11 打法：${E.STYLES[opt.style].name}　每種設定 ${opt.games} 局`;
let base = null;
if (opt.vs) {
  try { base = JSON.parse(fs.readFileSync(opt.vs, 'utf8')); } catch (e) { console.error(`讀不到 ${opt.vs}：${e.message}`); process.exit(1); }
}
console.log(head + (base ? `\n比較對象：${opt.vs}（${base.head}）` : ''));
const keys = base ? [...new Set([...Object.keys(base.data), ...Object.keys(cur)])] : Object.keys(cur);
const kw = Math.max(...keys.map(width)) + 2;
console.log(pad('指標', kw) + (base ? pad('之前', 14) + '現在' : '數值'));
for (const k of keys) {
  const now = k in cur ? fmt(k, cur[k]) : '—';
  console.log(pad(k, kw) + (base ? pad(k in base.data ? fmt(k, base.data[k]) : '—', 14) + now : now));
}
if (opt.save) { fs.writeFileSync(opt.save, JSON.stringify({ head, data: cur }, null, 1)); console.log(`\n已存到 ${opt.save}`); }
