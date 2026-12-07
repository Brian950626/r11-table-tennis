// 快取測試：index.html 載入每個 .js 時都帶 ?v=內容的雜湊，檔案一改網址就變，瀏覽器不會拿舊的快取檔配新的 index.html
// （GitHub Pages 每個檔案各自快取 10 分鐘，曾經發生 index.html 是新的、engine.js 還是舊的，選「極難」卻變成普通）。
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

if (process.argv.includes('--fix')) {
  html = html.replace(re, (m, file) => `<script src="${file}?v=${hashOf(file)}"></script>`);
  fs.writeFileSync(htmlPath, html);
  console.log('已更新 index.html 的版本號：' + tags.map((t) => `${t[1]}?v=${hashOf(t[1])}`).join('、'));
  process.exit(0);
}

console.log('快取版本號');
ok(tags.length >= 5, `index.html 載入 ${tags.length} 個本地 .js 檔`);
for (const t of tags) {
  const want = hashOf(t[1]);
  ok(t[2] === want, `${t[1]} 的版本號和內容一致（${t[2] || '沒有版本號'}${t[2] === want ? '' : `，應該是 ${want}；執行 node cache.test.js --fix`}）`);
}
console.log(fails ? `\n${fails} 項失敗` : '\n全部通過');
process.exit(fails ? 1 : 0);
