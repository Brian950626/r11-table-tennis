// 造型測試：用一個假的畫布把每個造型的每種表情都畫一遍（整個角色、選單縮圖、全身模式的上半身和褲裙、3D 模型旁邊的表情效果），確認
//   1. 每個造型的 id 不重複，名稱、說明、手臂顏色都有填
//   2. 每個造型的打法（style）在 engine.js 的 STYLES 裡，說明裡有寫出打法
//   3. 畫的時候不會出錯
//   4. 沒有畫到頭頂上方太高的地方（會被計分板擋到）
//   5. save() 和 restore() 有成對出現
// 還有選單的小圖：3D 畫面開著時用拍好的 3D 人物（models/thumbs.js），關掉或下載失敗時用 skins.js 畫
// 執行：node skins.test.js
const fs = require('fs');
const path = require('path');
const SK = require('./skins.js');
const E = require('./engine.js');
let fails = 0;
const ok = (cond, msg) => { console.log((cond ? '  通過  ' : '  失敗  ') + msg); if (!cond) fails++; };
const TOP_LIMIT = -104; // 公分；頭頂不要畫到比這更高

// 假的 Canvas 2D 畫布：不真的畫圖，只記錄畫到的最高位置
function mockCanvas() {
  let m = [1, 0, 0, 1, 0, 0], minY = Infinity, depth = 0, bad = null, clip = null;
  const none = () => [Infinity, Infinity, -Infinity, -Infinity], box = none(); // 真的塗到顏色的範圍；有 clip() 時不算，因為外面會被裁掉
  let path = none();
  const paint = () => { if (clip === null) for (let i = 0; i < 4; i++) box[i] = i < 2 ? Math.min(box[i], path[i]) : Math.max(box[i], path[i]); };
  const stack = [];
  const T = (x, y) => [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]];
  const mul = (n) => {
    const [a, b, c, d, e, f] = m;
    m = [a * n[0] + c * n[1], b * n[0] + d * n[1], a * n[2] + c * n[3], b * n[2] + d * n[3], a * n[4] + c * n[5] + e, b * n[4] + d * n[5] + f];
  };
  const k = () => Math.sqrt(Math.abs(m[0] * m[3] - m[1] * m[2]));
  const pt = (x, y) => {
    if (!Number.isFinite(x) || !Number.isFinite(y)) { bad = bad || `座標不是數字 (${x}, ${y})`; return; }
    const p = T(x, y); if (p[1] < minY) minY = p[1]; grow(p, 0);
  };
  const round = (x, y, r) => { if (!Number.isFinite(r) || r < 0) { bad = bad || `半徑不對 (${r})`; return; } const p = T(x, y); if (p[1] - r * k() < minY) minY = p[1] - r * k(); grow(p, r * k()); };
  const grow = (p, r) => { path[0] = Math.min(path[0], p[0] - r); path[1] = Math.min(path[1], p[1] - r); path[2] = Math.max(path[2], p[0] + r); path[3] = Math.max(path[3], p[1] + r); };
  const grad = { addColorStop() {} };
  const ctx = {
    save() { stack.push(m.slice()); depth++; }, restore() { m = stack.pop() || m; depth--; if (clip !== null && depth < clip) clip = null; },
    translate(x, y) { mul([1, 0, 0, 1, x, y]); }, scale(x, y) { mul([x, 0, 0, y, 0, 0]); },
    rotate(a) { const c = Math.cos(a), s = Math.sin(a); mul([c, s, -s, c, 0, 0]); },
    setTransform(a, b, c, d, e, f) { m = [a, b, c, d, e, f]; }, transform(a, b, c, d, e, f) { mul([a, b, c, d, e, f]); },
    beginPath() { path = none(); }, closePath() {}, fill: paint, stroke: paint, clip() { if (clip === null) clip = depth; }, setLineDash() {},
    moveTo: pt, lineTo: pt,
    quadraticCurveTo(cx, cy, x, y) { pt(cx, cy); pt(x, y); },
    bezierCurveTo(a, b, c, d, x, y) { pt(a, b); pt(c, d); pt(x, y); },
    arcTo(x1, y1, x2, y2) { pt(x1, y1); pt(x2, y2); },
    arc(x, y, r) { round(x, y, r); },
    ellipse(x, y, rx, ry) { round(x, y, Math.max(rx, ry)); },
    rect(x, y, w, h) { pt(x, y); pt(x + w, y + h); }, fillRect(x, y, w, h) { path = none(); pt(x, y); pt(x + w, y + h); paint(); },
    fillText(s, x, y) { path = none(); pt(x, y); paint(); }, measureText() { return { width: 10 }; },
    createLinearGradient() { return grad; }, createRadialGradient() { return grad; },
  };
  return { ctx, result: () => ({ minY, depth, bad, box }) };
}

console.log('造型清單');
const ids = SK.list.map((s) => s.id);
ok(ids.length > 0 && new Set(ids).size === ids.length, `id 沒有重複（${ids.join('、')}）`);
for (const s of SK.list) {
  const filled = s.name && s.title && s.desc && s.arm && typeof s.arm.color === 'string' && typeof s.torso === 'function' && typeof s.head === 'function';
  ok(!!filled, `${s.title || s.id}：名稱、說明、手臂顏色、torso、head 都有`);
  const style = E.STYLES[s.style];
  ok(!!style && s.desc.includes(`打法「${style.name}」`), `${s.title || s.id}：打法 ${s.style} 存在，說明裡有寫「打法「${style ? style.name : '？'}」」`);
}

console.log('每種表情都畫一遍');
const states = [
  { mood: 'idle' }, { mood: 'idle', blink: true }, { mood: 'idle', focus: true, look: 3.5 }, { mood: 'idle', focus: true, look: -3.5 },
  { mood: 'happy' }, { mood: 'sad' }, { mood: 'idle', serving: true, freeHand: [20, -30] },
];
for (const s of SK.list) {
  let worst = Infinity, error = null, unbalanced = false, bad = null;
  for (const extra of states) for (const t of [0, 333, 777, 1500, 4200]) for (const bob of [0, 0.8]) for (const reduced of [false, true]) for (const how of ['full', 'bust', 'upper', 'bottoms', 'mood']) {
    const mc = mockCanvas();
    const st = Object.assign({ t, bob, mood: 'idle', focus: false, blink: false, look: 0, serving: false, freeSide: -1, freeHand: null, reduced, k: 2 }, extra);
    try { if (how === 'full' || how === 'bust') SK.draw(mc.ctx, s, st, { bust: how === 'bust' }); else if (how === 'mood') SK.drawMood(mc.ctx, s, st); else SK.drawPart(mc.ctx, s, st, how); } catch (e) { error = error || e.message; continue; }
    const r = mc.result();
    worst = Math.min(worst, r.minY); if (r.depth !== 0) unbalanced = true; bad = bad || r.bad;
  }
  ok(!error, `${s.title}：畫的時候沒有出錯${error ? '（' + error + '）' : ''}`);
  ok(!bad, `${s.title}：座標和半徑都是正常數字${bad ? '（' + bad + '）' : ''}`);
  ok(worst >= TOP_LIMIT, `${s.title}：最高畫到 y = ${worst.toFixed(1)} 公分（不能高過 ${TOP_LIMIT}）`);
  ok(!unbalanced, `${s.title}：save() 和 restore() 成對`);
  ok(!!(s.pal && s.pal.skin && s.pal.skin.base && s.pal.legs && s.pal.legs.shoe && s.pal.legs.main), `${s.title}：有全身模式的顏色（皮膚、褲裙、鞋子）`);
}

// 選單的小圖：每個造型一張 WebP，左邊是平常的半身照，右邊上下兩塊是眨眼和開心的臉
console.log('選單的小圖（models/thumbs.js）');
let T = null; try { T = require('./models/thumbs.js'); } catch (e) { /* 還沒拍 */ }
if (!T) ok(false, '沒有 models/thumbs.js：跑 python tools/thumbs.py');
else {
  const have = Object.keys(T.pics), lack = ids.filter((id) => !T.pics[id]), more = have.filter((id) => !ids.includes(id));
  ok(!lack.length && !more.length, `每個造型都有，沒有多的${lack.length ? `（少了 ${lack.join('、')}，跑 python tools/thumbs.py）` : ''}${more.length ? `（多了 ${more.join('、')}）` : ''}`);
  const [x, y, w, h] = T.face, size = (id) => { // WebP 的檔頭：VP8X 的寬、高，和有沒有透明
    const b = Buffer.from((/^data:image\/webp;base64,(.+)$/.exec(T.pics[id]) || [])[1] || '', 'base64');
    return b.toString('latin1', 0, 4) === 'RIFF' && b.toString('latin1', 8, 16) === 'WEBPVP8X' && b.readUInt32LE(4) + 8 === b.length ? { w: b.readUIntLE(24, 3) + 1, h: b.readUIntLE(27, 3) + 1, clear: !!(b[20] & 16) } : {};
  };
  const odd = have.filter((id) => { const s = size(id); return s.w !== T.w + w || s.h < T.h || s.h < 2 * h || !s.clear; });
  ok(!odd.length && x >= 0 && y >= 0 && x + w <= T.w && y + h <= T.h, `每張都是透明背景的 WebP，放得下平常、眨眼、開心三種（${T.w}×${T.h}，臉 ${w}×${h}）${odd.length ? '：不對的有 ' + odd.join('、') : ''}`);
  ok(T.w >= 174 && T.view >= 186 && T.h > T.view, '夠清楚：選單最大一格是 174×186 像素；底下多留一點，上下晃的時候才不會露出邊');
  const kb = fs.statSync(path.join(__dirname, 'models/thumbs.js')).size / 1024;
  ok(kb < 14 * ids.length, `整個檔案 ${kb.toFixed(0)} KB（一個造型上限 14 KB，一打開選單就要下載）`);
}

// 選單怎麼挑：把 index.html 裡那一段拿出來，用假的畫布和下載跑
async function menu() {
  const html = fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8').replace(/\r\n?/g, '\n');
  const src = (html.match(/ {2}\/\/ -+ skin pickers -+\n[\s\S]*?\n(?= {2}function start\(\) \{)/) || [''])[0];
  const any = () => new Proxy({}, { get: (o, k) => (k in o ? o[k] : () => {}), set: (o, k, v) => { o[k] = v; return true; } });
  const PICS = { w: 176, h: 194, view: 190, face: [40, 60, 96, 64], head: [88, 93, 3], from: {}, pics: Object.fromEntries(ids.map((id) => [id, 'data:' + id])) };
  // 一個打開的選單。log 是這一格畫了什麼：{ id, how: '2d' | 'pic', frame 哪一張, top 上緣在第幾個像素, k 放大幾倍 }
  function open(o) {
    const M = { log: [], asked: 0, now: 0, d3: { want: o.want !== false } };
    const canvas = () => { const c = { clientWidth: 88, clientHeight: 95, width: 0, height: 0, setAttribute() {} }, x = Object.assign(any(), { drawImage(im, ...a) { if (c.id) M.log.push({ id: c.id, how: 'pic', frame: im, top: x.m[5] + a[a.length === 2 ? 1 : 5] * x.m[3], k: x.m[3] }); }, setTransform(...m) { x.m = m; } }); c.getContext = () => x; return c; };
    const el = (tag) => (tag === 'canvas' ? canvas() : { dataset: {}, kids: [], on: {}, setAttribute() {}, append(...k) { this.kids.push(...k); if (this.dataset.skin) k[0].id = this.dataset.skin; }, addEventListener(k, f) { this.on[k] = f; }, closest: () => M.overlay });
    M.overlay = { hidden: false }; const box = el('div'), desc = el('p');
    const env = {
      $: (id) => (id === 'skinsMenu' ? box : desc), document: { createElement: el }, d3: M.d3, E: { setStyle() {} }, localStorage: { setItem() {} }, performance: { now: () => M.now },
      SK: Object.assign({}, SK, { draw: (c, sk) => M.log.push({ id: sk.id, how: '2d' }), drawMood() {} }),
      loadModel: (id) => { M.asked++; M.what = id; return o.load ? o.load() : Promise.resolve(PICS); },
      Image: class { set src(v) { Promise.resolve().then(() => (o.broken ? this.onerror : this.onload)(new Error('圖壞了'))); } },
    };
    const run = new Function(...Object.keys(env), `let skinId = 'classic', game = { robot: {} }, running = false, paused = false, reduced = ${!!o.reduced}, dpr = 2; const currentSkin = () => SK.byId[skinId];\n${src}\nreturn { buildPicker, drawThumbs };`)(...Object.values(env));
    run.buildPicker('skinsMenu', 'skinDescMenu');
    M.draw = (t) => { M.now = t; M.log = []; run.drawThumbs(t); return M.log; };
    M.wait = async () => { for (let i = 0; i < 20; i++) await null; };
    M.pick = (id) => box.kids.find((b) => b.dataset.skin === id).on.click();
    return M;
  }
  const all = (log, how) => log.length === ids.length && ids.every((id) => log.some((e) => e.id === id && e.how === how));
  ok(!!src, 'index.html 有選單小圖的程式'); if (!src) return;

  let M = open({}); M.draw(0); await M.wait();
  ok(M.what === 'thumbs' && all(M.draw(50), 'pic'), '3D 畫面開著：八個都用拍好的 3D 人物');
  for (let t = 100; t < 4000; t += 50) M.draw(t);
  ok(M.asked === 1, '只下載一次');
  M.d3.want = false; ok(all(M.draw(4050), '2d'), '3D 畫面關掉：換回 2D 的畫法，跟比賽時看到的一樣');
  M.d3.want = true; ok(all(M.draw(4100), 'pic') && M.asked === 1, '再打開就換回來，不用重新下載');
  M = open({ want: false }); M.draw(0); await M.wait(); ok(M.asked === 0 && all(M.draw(3000), '2d'), '一直用 2D 畫面的人不會下載');

  M = open({ load: () => new Promise(() => {}) }); M.draw(0); await M.wait();
  ok(M.draw(500).length === 0 && all(M.draw(4000), '2d'), '還在下載：先空著，不會先閃一下舊的樣子；等太久才先用 2D');
  for (const [o, why] of [[{ load: () => Promise.reject(new Error('沒有網路')) }, '下載失敗'], [{ broken: true }, '圖打不開']]) {
    M = open(o); M.draw(0); await M.wait(); ok(all(M.draw(50), '2d'), `${why}：用 2D 的畫法`);
    for (let t = 100; t < 2000; t += 50) { M.draw(t); await M.wait(); }
    const n = M.asked; M.d3.want = false; M.draw(2050); M.d3.want = true; M.draw(2100); await M.wait();
    ok(n === 1 && M.asked === 2, `${why}：不會一直重試，重新打開 3D 畫面才再試一次`);
  }

  // 表情和晃動
  const film = async (o) => { const m = open(o), frames = new Map(), ys = new Set(); let gap = -9; m.draw(0); await m.wait(); for (let t = 20; t < 12000; t += 20) for (const e of m.draw(t)) if (e.id === 'sakura' && e.how === 'pic') { frames.set(e.frame, (frames.get(e.frame) || 0) + 1); ys.add(e.top.toFixed(2)); gap = Math.max(gap, 190 - e.top - PICS.h * e.k); } return { m, frames, ys, gap }; };
  let f = await film({}); const [usual, blink] = [...f.frames.entries()].sort((a, b) => b[1] - a[1]).map((e) => e[0]), share = f.frames.get(blink) / 600;
  ok(f.frames.size === 2 && share > 0.01 && share < 0.08 && f.ys.size > 10, `會眨眼（${(share * 100).toFixed(1)}% 的時間）、會輕輕上下晃`);
  ok(f.gap <= 0, `晃到最上面時，底下不會露出邊（還多 ${(-f.gap).toFixed(1)} 像素）`);
  f.m.now = 12000; f.m.pick('sakura'); const look = (t, id) => f.m.draw(t).find((e) => e.id === id).frame;
  const smile = look(12100, 'sakura');
  ok(smile !== usual && smile !== blink && look(12100, 'neko') === look(12120, 'neko') && look(13500, 'sakura') !== smile, '選到的那一個會笑一下，再變回平常的樣子');
  f = await film({ reduced: true }); ok(f.frames.size === 1 && f.ys.size === 1, '「減少動態效果」：不眨眼、不晃');
}
menu().then(() => {
  console.log(fails ? `\n${fails} 項失敗` : '\n全部通過');
  process.exit(fails ? 1 : 0);
});
