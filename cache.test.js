// 快取測試：index.html 載入每個 .js 時都帶 ?v=內容的雜湊，檔案一改網址就變，瀏覽器不會拿舊的快取檔配新的 index.html
// （GitHub Pages 每個檔案各自快取 10 分鐘，曾經發生 index.html 是新的、engine.js 還是舊的，選「極難」卻變成普通）。
// 還有新版本提醒：網頁一直開著時，網站更新了就在選單、暫停、結束畫面顯示「有新版本，點一下更新」。
// 執行：node cache.test.js　改完 .js 後更新版本號：node cache.test.js --fix
const fs = require('fs');
const path = require('path');
let fails = 0;
const ok = (cond, msg) => { console.log((cond ? '  通過  ' : '  失敗  ') + msg); if (!cond) fails++; };

// FNV-1a 32 位元，取 8 個十六進位字。換行統一成 \n，Windows 上 checkout 成 CRLF 也一樣
function hashOf(file) {
  const text = fs.readFileSync(path.join(__dirname, file), 'utf8').replace(/\r\n/g, '\n');
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) { h ^= text.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
  return h.toString(16).padStart(8, '0');
}

const htmlPath = path.join(__dirname, 'index.html');
let html = fs.readFileSync(htmlPath, 'utf8');
const re = /<script src="([\w-]+\.js)(?:\?v=([0-9a-f]+))?"><\/script>/g;
const tags = [...html.matchAll(re)];

// 3D 模型（models/*.js）打開 3D 畫面時才下載，版本號寫在 index.html 的 MODELS：共用的 base 一個，玩家和每個造型各一個，還有選單的小圖 thumbs
const reModels = /const MODELS = \{([^}]*)\};/;
const skinIds = require('./skins.js').list.map((s) => s.id), wantModels = ['base', 'player', ...skinIds, 'thumbs'];
const fileOf = (id) => `models/${id}.js`;
// 動作檢視（開發工具）：網址有 ?motion 才下載，版本號寫在 index.html 的 MOTION
const TOOL = 'tools/motion.js', reTool = /const MOTION = '([0-9a-f]*)';/;

if (process.argv.includes('--fix')) {
  html = html.replace(re, (m, file) => `<script src="${file}?v=${hashOf(file)}"></script>`);
  html = html.replace(reModels, () => `const MODELS = { ${wantModels.filter((id) => fs.existsSync(path.join(__dirname, fileOf(id)))).map((id) => `${id}: '${hashOf(fileOf(id))}'`).join(', ')} };`);
  html = html.replace(reTool, () => `const MOTION = '${hashOf(TOOL)}';`);
  fs.writeFileSync(htmlPath, html);
  console.log('已更新 index.html 的版本號：' + tags.map((t) => `${t[1]}?v=${hashOf(t[1])}`).join('、') + '，還有 3D 模型和動作檢視');
  process.exit(0);
}

console.log('快取版本號');
ok(tags.length >= 5, `index.html 載入 ${tags.length} 個本地 .js 檔`);
for (const t of tags) {
  const want = hashOf(t[1]);
  ok(t[2] === want, `${t[1]} 的版本號和內容一致（${t[2] || '沒有版本號'}${t[2] === want ? '' : `，應該是 ${want}；執行 node cache.test.js --fix`}）`);
}

console.log('\n3D 模型的版本號');
const listed = {};
for (const m of ((html.match(reModels) || [])[1] || '').matchAll(/(\w+): '([0-9a-f]+)'/g)) listed[m[1]] = m[2];
for (const id of wantModels) {
  const have = fs.existsSync(path.join(__dirname, fileOf(id))), want = have ? hashOf(fileOf(id)) : '沒有這個檔案';
  ok(have && listed[id] === want, `${fileOf(id)}（${listed[id] || '沒有列在 MODELS'}${listed[id] === want ? '' : `，應該是 ${want}；執行 node cache.test.js --fix`}）`);
}
const extra = fs.readdirSync(path.join(__dirname, 'models')).filter((f) => f.endsWith('.js') && !wantModels.includes(f.slice(0, -3)));
ok(!extra.length && Object.keys(listed).length === wantModels.length, extra.length ? `models/ 裡有沒用到的檔案：${extra.join('、')}` : '玩家和每個造型都有模型，沒有多出來的檔案');
{ // 小圖裡記著拍的時候模型是哪一版
  const from = fs.existsSync(path.join(__dirname, fileOf('thumbs'))) ? require('./' + fileOf('thumbs')).from : {}, old = skinIds.filter((id) => !fs.existsSync(path.join(__dirname, fileOf(id))) || from[id] !== hashOf(fileOf(id)));
  ok(!old.length, old.length ? `選單的小圖是舊的，跟現在的模型不一樣：${old.join('、')}（跑 python tools/thumbs.py，再跑 node cache.test.js --fix）` : '選單的小圖是用現在的模型拍的');
}

console.log('\n動作檢視（開發工具）');
{
  const text = (f) => fs.readFileSync(path.join(__dirname, f), 'utf8'), have = (html.match(reTool) || [])[1], want = hashOf(TOOL);
  ok(have === want, `${TOOL} 的版本號和內容一致（${have || '沒有 MOTION'}${have === want ? '' : `，應該是 ${want}；執行 node cache.test.js --fix`}）`);
  const load = (html.match(/ {2}function openMotion\(\) \{[\s\S]*?\n {2}\}\n/) || [''])[0], rest = html.replace(load, '').split('\n').filter((l) => !/^\s*(\/\/|const MOTION)/.test(l)).join('\n');
  ok(load.includes('`tools/motion.js?v=${MOTION}`') && !/tools\//.test(rest.replace(/ \/\/ .*/g, '')) && /if \(motionAsk\) openMotion\(\);/.test(rest) && /motionAsk = demo && q\.has\('motion'\)/.test(rest), '一般玩家不會下載：網址有 ?motion 才載入');
  ok(!/tools|playwright|pillow/i.test(text('package.json')), '開發工具不在 package.json 裡');
  ok(/^refs\/$/m.test(text('.gitignore')), 'refs/（拍出來的圖）不上傳');
}

// 新版本提醒：把 index.html 裡那一段拿出來，用假的時鐘、網路和畫面跑
async function newVersion() {
  console.log('\n新版本提醒');
  const page = html.replace(/\r\n?/g, '\n'), cut = (r) => (page.match(r) || [])[1] || '';
  const src = cut(/( {2}\/\/ -+ 新版本提醒 -+\n[\s\S]*?\n)(?= {2}\/\/ -+ )/), css = cut(/<style id="css">([\s\S]*?)<\/style>/), js = cut(/<script>([\s\S]*?)<\/script>/);
  ok(src && css && js, 'index.html 有新版本提醒');
  if (!src || !css || !js) return;
  const swap = (a, b) => { if (!page.includes(a)) throw new Error('找不到 ' + a); return page.replace(a, b); };
  const T1 = 'Sat, 26 Dec 2026 02:00:00 GMT', T2 = 'Sat, 26 Dec 2026 03:00:00 GMT', T0 = 'Sat, 26 Dec 2026 01:00:00 GMT';
  const local = (t) => { const d = new Date(t), z = (n) => String(n).padStart(2, '0'); return `${z(d.getMonth() + 1)}/${z(d.getDate())}/${d.getFullYear()} ${z(d.getHours())}:${z(d.getMinutes())}:${z(d.getSeconds())}`; };
  // 打開這一版的網頁；site 是網站現在的樣子，可以中途換
  const open = (o = {}) => {
    const el = (hidden) => ({ hidden, textContent: '', on: {}, addEventListener(k, f) { this.on[k] = f; } }), S = { gets: 0, reloads: 0, now: 1e12, tick: () => {}, on: {} };
    const els = { css: { textContent: css }, menu: el(false), pauseMenu: el(true), endMenu: el(true), bNew: el(true) };
    S.site = Object.assign({ body: page, at: T1, ok: true }, o.site); S.els = els; S.net = { role: null };
    S.doc = { currentScript: { textContent: js }, scripts: tags.map((t) => ({ getAttribute: () => `${t[1]}?v=${t[2]}` })).concat({ getAttribute: () => null }, { getAttribute: () => 'https://example.com/x.js?v=1' }), lastModified: local(o.mine || T1), hidden: false, addEventListener: (k, f) => { S.on[k] = f; } };
    const fetchIt = async (url, opt) => { S.gets++; S.url = url; S.opt = opt; if (S.site.down) throw new TypeError('Failed to fetch'); const n = S.site; return { ok: n.ok, status: n.ok ? 200 : 503, headers: { get: (k) => (k.toLowerCase() === 'last-modified' ? n.at : null) }, text: async () => n.body }; };
    const clock = { now: () => S.now, parse: Date.parse };
    new Function('$', 'document', 'location', 'fetch', 'net', 'Date', 'setInterval', src)((id) => els[id], S.doc, { protocol: o.file ? 'file:' : 'https:', href: 'https://example.com/r11/?room=1234#x', reload: () => { S.reloads++; } }, fetchIt, S.net, clock, (f) => { S.tick = f; return 1; });
    // 過幾秒（每秒跑一次，抓網頁是非同步的，要讓它跑完）
    S.pass = async (secs) => { for (let i = 0; i < secs; i++) { S.now += 1000; S.tick(); for (let k = 0; k < 6; k++) await null; } };
    S.show = () => !els.bNew.hidden;
    return S;
  };
  const seen = async (body, at = T2, before) => { const S = open(); if (before !== false) await S.pass(5); S.site = { body, at, ok: true }; await S.pass(200); return S.show(); };
  const NEW = swap('<b>簡單</b>', '<b>容易</b>');

  let S = open(); await S.pass(600);
  ok(!S.show() && S.gets >= 3, `網站沒有更新時不提醒（10 分鐘看了 ${S.gets} 次）`);
  ok(S.gets <= 8 && S.opt.cache === 'no-cache' && !S.url.includes('#'), '不會一直抓，而且會問伺服器有沒有變，不是直接拿瀏覽器的舊檔');
  ok(await seen(NEW), '只改了網頁上的文字也會提醒');
  ok(await seen(swap(`engine.js?v=${tags[0][2]}`, 'engine.js?v=00000000')), '改了 engine.js 會提醒');
  ok(!(await seen(page)) && !(await seen(page.replace(/\n/g, '\r\n'))), '重新上線但遊戲沒變（例如只改說明文件）不提醒');
  const old = (a, b) => seen(swap(a, b), T2, false);
  ok(await old('--accent: ', '--accent:  ') && await old("'use strict';", "'use strict'; ") && await old(`engine.js?v=${tags[0][2]}`, 'engine.js?v=00000000'), '一打開就是瀏覽器留著的舊網頁，也會提醒');
  ok(!(await seen(NEW, T0)), '抓到的反而比較舊（有些伺服器還沒換新）不提醒');
  S = open({ mine: 'Sat, 26 Dec 2026 02:00:02 GMT' }); await S.pass(5); S.site = { body: NEW, at: T2, ok: true }; await S.pass(200);
  ok(S.show(), '同一次上線，不同伺服器的更新時間會差幾秒，還是認得是同一版');
  const quiet = []; for (const site of [{ down: true }, { ok: false, body: NEW, at: T2 }, { ok: true, body: '<html><title>Wi-Fi 登入</title></html>', at: T2 }, { ok: true, body: '', at: T2 }]) { S = open(); await S.pass(5); S.site = site; await S.pass(300); quiet.push(S.show()); }
  ok(quiet.every((v) => !v), '沒有網路、伺服器出錯、被轉到 Wi-Fi 登入頁時不提醒，也不會出錯');
  S = open(); S.site.down = true; await S.pass(60); S.site = { body: swap(`engine.js?v=${tags[0][2]}`, 'engine.js?v=00000000'), at: T2, ok: true }; await S.pass(130);
  ok(S.show(), '一開始沒有網路，連上之後還是會提醒');

  S = open(); S.els.menu.hidden = true; await S.pass(300); const during = S.gets; S.site = { body: NEW, at: T2, ok: true }; S.els.endMenu.hidden = false; await S.pass(3);
  ok(during === 0 && S.gets === 1, `比賽中不抓，打完馬上看（比賽中 ${during} 次、打完 ${S.gets} 次）`);
  S = open(); await S.pass(5); S.site = { body: NEW, at: T2, ok: true }; S.doc.hidden = true; S.on.visibilitychange(); await S.pass(20); const away = S.gets; S.doc.hidden = false; S.els.menu.hidden = true; S.els.pauseMenu.hidden = false; S.on.visibilitychange(); await S.pass(2);
  ok(away === 1 && S.show(), '切到別的 App 時不抓，才離開 20 秒，切回來 2 秒內也會提醒');
  await S.pass(600); ok(S.gets === 2, '已經知道有新版就不再抓');
  S.net.role = 'host'; await S.pass(1); const inRoom = S.show(); S.net.role = null; await S.pass(1);
  ok(!inRoom && S.show(), '連線對戰中（或等人加入房間時）先不顯示，免得一按就斷線');
  const click = async () => { S.els.bNew.on.click(); for (let k = 0; k < 12; k++) await null; };
  S.site.down = true; await click(); const off = [S.reloads, S.els.bNew.textContent]; S.site.down = false; await click();
  ok(off[0] === 0 && /網路/.test(off[1]) && S.reloads === 1, `按下去：連得上才重新載入，沒有網路就說「${off[1]}」，遊戲還在`);
  S = open({ file: true }); await S.pass(300); ok(S.gets === 0, '直接打開檔案玩（file://）時不抓');
  const at = ['id="menu"', 'id="pauseMenu"', 'id="endMenu"', 'id="bNew"', 'id="recMenu"'].map((k) => page.indexOf(k));
  ok(at.every((v, i) => v > 0 && (!i || v > at[i - 1])), '提醒放在選單、暫停、結束畫面後面，成績前面（CSS 靠這個順序決定什麼時候看得到）');
}
newVersion().then(() => {
  console.log(fails ? `\n${fails} 項失敗` : '\n全部通過');
  process.exit(fails ? 1 : 0);
});
