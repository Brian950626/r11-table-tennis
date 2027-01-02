// 3D 畫面測試：不開瀏覽器，只檢查算得出來的部分
//   1. 每個造型（和玩家）的模型檔：資料完整、三角形數量和檔案大小在上限內
//   2. 3D 的鏡頭跟 index.html 的 proj() 投影到同一個像素（準星、火花畫在另一張畫布上，差一點就對不起來）
//   3. 骨頭跟著姿勢走：關節對得準、手腳不會被拉長或壓扁、球拍的紅面朝對的方向、拍面不會側成一條線
//      真的打幾局檢查 index.html 的 playerPose()（2D 和 3D 共用）：揮拍順、球拍不會沉進球桌、手機直拿、兩人共用一台時球拍不會跑出畫面（followCamera），2D 的球拍有一圈看得清楚的邊
//   4. 會飄的頭髮、圍巾、尾巴：長度不變、不會甩過頭、「減少動態效果」時不晃
//   5. 骨頭的順序跟做模型的程式（models/people.py、models/vroid.py）一樣；不支援 WebGL2 時 create() 回傳 null
//   6. 動作檢視（tools/motion.js）：每個動作真的用引擎打出那一種球、每一輪都一樣；還沒有動作的才標「尚未製作」
//   7. 活人的樣子：站著等時會動但不發抖、對方擊球時墊步、踩著的腳不會滑、收拍後多過頭一點再穩住、重心在腳上、頭和眼睛跟著球；「減少動態效果」時待機和墊步停掉
//   8. 每個人自己的身體（models/vroid.py）：手腕、前臂、袖子和身體的接縫、上衣、裙子，會動的臉
// 執行：node view3d.test.js
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const V = require('./view3d.js');
const SK = require('./skins.js');
const CH = require('./cheer.js');
let fails = 0;
const ok = (cond, msg) => { console.log((cond ? '  通過  ' : '  失敗  ') + msg); if (!cond) fails++; };
const read = (f) => fs.readFileSync(path.join(__dirname, f), 'utf8');
const rand = (a) => () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; // 固定的亂數，每次跑都一樣
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const LIMIT = { person: 22000, base: 200, skin: 175 }; // 一個人幾個三角形（每格要畫三、四遍）、共用檔和每個造型壓縮後幾 KB：手機才跑得動、下載不會太久

// ---------------- 1. 模型 ----------------
console.log('模型');
const packs = {};
for (const id of ['base', 'player', ...SK.list.map((s) => s.id)]) {
  try { packs[id] = V.decode(require(`./models/${id}.js`)); } catch (e) { ok(false, `models/${id}.js 讀不出來：${e.message}`); }
}
const base = packs.base || {}, rig = V.makeRig(base.rig);
for (const id of ['table', 'arena', 'paddle']) ok(base[id] && base[id].n > 0, `共用的模型有 ${id}`);
ok(!Object.keys(base).some((k) => base[k].bone && !['table', 'arena', 'paddle'].includes(k)), '共用檔裡只有球場、球桌、球拍，人物都在自己的檔案');
ok(['back', 'floor'].every((k) => /^data:image\/webp;base64,/.test((base[k] || {}).src || '')), '遠景和地板的光都有圖片');
const me = packs.player || {};
ok(me.player && me.player2 && me.player2.colors.length === me.player.colors.length && !me.player2.pos, '玩家 2 是同一個模型換顏色，顏色的數量一樣');
if (me.player && me.player2) {
  const diff = me.player.colors.map((c, i) => c.join() !== me.player2.colors[i].join()), mat = (k) => me[k].colors.filter((c) => c[2] === 6).length, seen = new Set([...me.player.pal].map((c) => c & 31));
  ok(diff.filter((d, i) => d && seen.has(i)).length >= 5 && mat('player') === 1 && mat('player2') === 1, `玩家 2 的球衣、鞋底、頭髮換成別的顏色，背號只看得到一個（不同的顏色 ${diff.filter(Boolean).length} 種）`);
}

// own：人物自己的骨架，有的話才可以用手腕、袖子、裙子那些骨頭
function check(name, m, colors, chains, own) {
  const segs = (chains || []).reduce((s, c) => s + c.joints.length - 1, 0), bones = V.CHAIN0 + segs, bad = [], there = (b) => b < bones || b === V.FISTL || own && b > V.FISTL && b < (own.skirt ? V.MAX_BONES : V.OWN.SK0);
  if (m.n > 65535) bad.push('頂點太多');
  if (m.idx.some((i) => i >= m.n)) bad.push('三角形用到不存在的頂點');
  if (m.pal.some((c) => (c & 31) >= colors.length)) bad.push('用到沒有定義的顏色');
  if (colors.length > 32) bad.push('顏色超過 32 種');
  if (colors.some((c) => !/^#[0-9a-f]{3,6}$/i.test(c[0]) || !/^#[0-9a-f]{3,6}$/i.test(c[1]) || !Number.isInteger(c[2]))) bad.push('顏色寫錯');
  if (bones > V.FISTL) bad.push(`骨頭 ${bones} 根，超過 ${V.FISTL}`); // 再下去是左手握拳的那一根
  for (let i = 0; i < m.n; i++) {
    let w = 0; for (let k = 0; k < 4; k++) { w += m.wt[i * 4 + k]; if (m.wt[i * 4 + k] && !there(m.bone[i * 4 + k])) { bad.push('跟著不存在的骨頭'); i = m.n; break; } }
    if (i < m.n && w !== 255) { bad.push('骨頭的權重加起來不是 1'); break; }
  }
  if (!m.min.concat(m.size).every(Number.isFinite)) bad.push('大小不是數字');
  ok(!bad.length, `${name}：${m.n} 個頂點、${m.t} 個三角形${bad.length ? '（' + bad.join('、') + '）' : ''}`);
}
for (const id of ['table', 'arena', 'paddle']) if (base[id]) check(id, base[id], base[id].colors);
const people = [['player', '玩家', me.player]].concat(SK.list.filter((s) => packs[s.id]).map((s) => [s.id, s.title, packs[s.id][s.id]]));
for (const [id, name, m] of people) {
  if (!m) { ok(false, `${name}：沒有模型`); continue; }
  check(name, m, m.colors, m.chains, m.rig);
  const body = packs[id][id + '.face'], R = m.rig;
  ok(body && R, `${name}：有自己的身體和骨架，臉另外一份`);
  if (!body || !R) continue;
  check(`${name}的臉`, body, m.colors);
  ok(m.t + body.t <= LIMIT.person, `${name}：全身 ${m.t + body.t} 個三角形（上限 ${LIMIT.person}）`);
  const top = m.min[1] + m.size[1], low = Math.min(m.min[1], body.min[1]);
  ok(top > 1.62 && top < 1.95 && low > -0.02 && low < 0.02, `${name}：站直時腳踩在地上、頭頂高 ${top.toFixed(2)} 公尺`);
  // 上臂中段（離肩膀 11～15 公分）的袖子：有一部分跟著身體的話，舉手時袖口會扁掉、破掉
  const [c, d] = [0, 1].map((k) => (R.elbow[k] - R.shoulder[k]) / Math.hypot(R.elbow[0] - R.shoulder[0], R.elbow[1] - R.shoulder[1])); let n = 0, least = 1;
  for (let i = 0; i < m.n; i++) {
    const [x, y, z] = [0, 1, 2].map((j) => m.min[j] + m.pos[i * 3 + j] / 65535 * m.size[j] - R.shoulder[j]), t = x * c + y * d, w = { arm: 0, hair: 0 };
    if (t < 0.11 || t > 0.15 || Math.hypot(x - t * c, y - t * d, z) > 0.074) continue;
    for (let k = 0; k < 4; k++) { const b = m.bone[i * 4 + k]; if (b === V.ID.armR || b === V.ID.foreR || b === V.OWN.SWR) w.arm += m.wt[i * 4 + k] / 255; else if (m.wt[i * 4 + k] && (b === V.ID.head || b >= V.CHAIN0 && b < V.FISTL)) w.hair = 1; }
    if (!w.hair) { n++; least = Math.min(least, w.arm); }
  }
  ok(n >= 8 && least > 0.95, `${name}：袖子整圈跟著手臂，舉手時不會破掉（最少 ${(least * 100).toFixed(0)}%）`);
}
{
  // 玩家都是從背後看的。失分低頭時頭髮跟著頭翻起來，後腦沒有頭髮的話，看起來會像一張沒有五官的臉。
  // 從頭的正後方、比頭低 e 度的地方看過去，一格 3 公釐，最靠近鏡頭的是什麼：1 頭髮和頭帶、2 後腦的皮膚（y > 1.58，再下面是脖子）、3 脖子和耳朵
  const m = me.player, bare = (e) => {
    const s = Math.sin(e * Math.PI / 180), c = Math.cos(e * Math.PI / 180), N = 110, near = new Float32Array(N * N).fill(-9), hit = new Uint8Array(N * N), cell = (v) => Math.floor(v / 0.003 + N / 2);
    for (const M of [me['player.face'], m]) {
      const P = [], at = [], head = []; for (let i = 0; i < M.n; i++) { const [x, y, z] = [0, 1, 2].map((j) => M.min[j] + M.pos[i * 3 + j] / 65535 * M.size[j] - [0, 1.695, -0.02][j]); P.push([x, y * c + z * s, z * c - y * s]); at.push([x, y + 1.695]); head.push([0, 1, 2, 3].some((k) => M.bone[i * 4 + k] === V.ID.head && M.wt[i * 4 + k] > 60)); }
      for (let t = 0; t < M.t; t++) {
        const q = [0, 1, 2].map((k) => M.idx[t * 3 + k]), [A, B, C] = q.map((i) => P[i]), area = (B[0] - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (B[1] - A[1]); if (!q.every((i) => head[i]) || Math.abs(area) < 1e-12) continue;
        const mat = m.colors[M.pal[q[0]] & 31][2], skin = mat === 1 || mat === 7, kind = !skin ? 1 : at[q[0]][1] > 1.58 && Math.abs(at[q[0]][0]) < 0.085 ? 2 : 3, lo = (k) => Math.max(0, cell(Math.min(A[k], B[k], C[k]))), hi = (k) => Math.min(N - 1, cell(Math.max(A[k], B[k], C[k])));
        for (let i = lo(0); i <= hi(0); i++) for (let j = lo(1); j <= hi(1); j++) {
          const x = (i + 0.5 - N / 2) * 0.003 - A[0], y = (j + 0.5 - N / 2) * 0.003 - A[1], u = (x * (C[1] - A[1]) - (C[0] - A[0]) * y) / area, w = ((B[0] - A[0]) * y - x * (B[1] - A[1])) / area, z = A[2] + u * (B[2] - A[2]) + w * (C[2] - A[2]);
          if (u >= 0 && w >= 0 && u + w <= 1 && z > near[j * N + i]) { near[j * N + i] = z; hit[j * N + i] = kind; }
        }
      }
    }
    const n = [0, 0, 0, 0]; for (const k of hit) n[k]++; return n[1] > 2000 ? n[2] / (n[1] + n[2]) : 1;
  }, [low, lower] = m ? [20, 30].map(bare) : [1, 1];
  ok(low < 0.05 && lower < 0.08, `玩家低頭時，從背後看後腦都有頭髮（露出的皮膚佔 ${(low * 100).toFixed(1)}%、${(lower * 100).toFixed(1)}%）`);
}
for (const id of Object.keys(packs)) {
  const kb = zlib.gzipSync(read(`models/${id}.js`), { level: 9 }).length / 1024, max = id === 'base' ? LIMIT.base : LIMIT.skin;
  ok(kb <= max, `models/${id}.js 下載 ${kb.toFixed(0)} KB（上限 ${max}）`);
}

// ---------------- 2. 鏡頭 ----------------
console.log('\n鏡頭');
const html = read('index.html');
const src = (html.match(/ {2}function proj\(x, y, z\) \{[\s\S]*?\n {2}\}/) || [])[0];
ok(!!src, 'index.html 有 proj()');
const CAMS = {
  手機: { x: 0, y: 2.9, z: 4.9, pitch: 32, f: 700, cx0: 195, cy0: 300, W: 390, H: 844 },
  桌機: { x: 0.2, y: 2.1, z: 5.2, pitch: 22, f: 900, cx0: 640, cy0: 330, W: 1280, H: 800 },
  兩人直向: { x: 0, y: 4.2, z: 0, pitch: 90, f: 560, cx0: 195, cy0: 422, W: 390, H: 844 },
  兩人橫向: { x: 0, y: 4.2, z: 0, pitch: 90, f: 560, cx0: 422, cy0: 195, W: 844, H: 390, rot: true },
};
for (const name of Object.keys(CAMS)) {
  const c = CAMS[name], sp = Math.sin((c.pitch * Math.PI) / 180), cp = Math.cos((c.pitch * Math.PI) / 180);
  const proj = new Function('cam', 'sp', 'cp', 'f', 'cx0', 'cy0', src + '\nreturn proj;')(c, sp, cp, c.f, c.cx0, c.cy0);
  const M = V.cameraMatrix(Object.assign({ sp, cp }, c)); let worst = 0, order = true;
  for (const x of [-1.2, 0, 0.7]) for (const y of [-0.76, 0, 0.9]) for (const z of [-3.3, -1.37, 0, 1.6, 2.4]) {
    const q = [0, 1, 2, 3].map((r) => M[r] * x + M[4 + r] * y + M[8 + r] * z + M[12 + r]), P = proj(x, y, z);
    if (q[3] <= 0.2) continue;
    worst = Math.max(worst, Math.hypot(((q[0] / q[3] + 1) / 2) * c.W - P.x, ((1 - q[1] / q[3]) / 2) * c.H - P.y));
    if (Math.abs(q[2] / q[3]) > 1) order = false; // 深度要在範圍內，不然會被切掉
  }
  ok(worst < 0.05 && order, `${name}：3D 和 2D 投影到同一點（最多差 ${worst.toFixed(3)} 像素）`);
}
const box = [-2.6, -0.76, -4.4, 2.6, 1.15, 4.7], LM = V.lightMatrix([0.22, 1, 0.12], box); let inside = true;
for (let k = 0; k < 8; k++) { const p = [box[k & 1 ? 3 : 0], box[k & 2 ? 4 : 1], box[k & 4 ? 5 : 2]]; for (let r = 0; r < 3; r++) if (Math.abs(LM[r] * p[0] + LM[4 + r] * p[1] + LM[8 + r] * p[2] + LM[12 + r]) > 1.0001) inside = false; }
ok(inside, '影子的鏡頭裝得下整個比賽區');

// ---------------- 3. 骨架 ----------------
console.log('\n骨架');
const v3 = (a) => ({ x: a[0], y: a[1], z: a[2] }), R = base.rig, mir = (a) => [-a[0], a[1], a[2]], FLOOR = -0.76;
const rot = (p, o, ax, ay) => { // 繞著 o 先左右轉再前後彎
  let [x, y, z] = [p[0] - o[0], p[1] - o[1], p[2] - o[2]];
  [y, z] = [y * Math.cos(ax) - z * Math.sin(ax), y * Math.sin(ax) + z * Math.cos(ax)];
  [x, z] = [x * Math.cos(ay) + z * Math.sin(ay), -x * Math.sin(ay) + z * Math.cos(ay)];
  return [x + o[0], y + o[1], z + o[2]];
};
const dirTo = (a, b) => { const l = dist(a, b); return [0, 1, 2].map((i) => (b[i] - a[i]) / l); };
const along = (a, d, k) => [0, 1, 2].map((i) => a[i] + d[i] * k);
const perp = (d, r) => { const k = d[0] * r[0] + d[1] * r[1] + d[2] * r[2], q = [0, 1, 2].map((i) => r[i] - d[i] * k), l = Math.hypot(...q); return q.map((x) => x / l); };
// 做一個姿勢：身體往前彎 bend、轉 turn，手肘彎 el、膝蓋彎 kn（弧度）；y 以桌面為 0，跟 playerPose() 一樣
function pose(at, bend, turn, el, kn, swing) {
  const down = kn * 0.3, hip = [at[0], R.hip[1] + FLOOR - down, at[1]], drop = (p) => [p[0] + at[0], p[1] + FLOOR - down, p[2] + at[1]];
  const T = (p) => rot(drop(p), hip, -bend, turn), sR = T(R.shoulder), sL = T(mir(R.shoulder)), up = rig.upper, fo = rig.fore;
  const arm = (s, side) => { const d = perp([0, 1, 0], [side, 0, 0]).map((x, i) => x * Math.cos(swing) * 0.6 + [0, -0.8, -Math.sin(swing) * 0.6][i]), l = Math.hypot(...d), u = d.map((x) => x / l), e = along(s, u, up); const f = perp(u, [0, 0.3, -1]), h = along(e, [0, 1, 2].map((i) => u[i] * Math.cos(el) + f[i] * Math.sin(el)), fo); return [e, h, f.map((x) => -x)]; };
  const [eR, hR, pR] = arm(sR, Math.cos(turn)), [eL, hL, pL] = arm(sL, -Math.cos(turn));
  const leg = (side) => { const a = rot(drop([side * R.hipX, R.hip[1], 0]), hip, 0, turn), ank = [a[0] + side * 0.05, FLOOR + R.ankle, a[2]], th = R.hip[1] - R.knee, sh = R.knee - R.ankle, D = dist(a, ank), c = Math.min(D, th + sh - 1e-4), k = (th * th - sh * sh + c * c) / (2 * c), h = Math.sqrt(Math.max(0, th * th - k * k)), d = dirTo(a, ank), f = perp(d, [0, 0, -1]); return [a, along(along(a, d, k), f, h), ank]; };
  const [pRh, kR, aR] = leg(1), [pLh, kL, aL] = leg(-1), y = dirTo(eR, hR), face = perp(y, [0, 0, -1]);
  return { s: 1, hip: v3(hip), hipR: v3(pRh), hipL: v3(pLh), shR: v3(sR), shL: v3(sL), elR: v3(eR), handR: v3(hR), elL: v3(eL), handL: v3(hL), poleR: v3(pR), poleL: v3(pL), blade: v3(along(hR, y, R.blade)), kneeR: v3(kR), kneeL: v3(kL), ankR: v3(aR), ankL: v3(aL), fh: true, dirs: { face: v3(face), toeR: v3([0, 0, -1]), toeL: v3([0, 0, -1]) } };
}
const LINKS = [['armR', R.shoulder, 'shR'], ['armR', R.elbow, 'elR'], ['foreR', R.elbow, 'elR'], ['foreR', R.hand, 'handR'], ['handR', R.hand, 'handR'], ['armL', mir(R.shoulder), 'shL'], ['armL', mir(R.elbow), 'elL'], ['foreL', mir(R.hand), 'handL'],
  ['thighR', [R.hipX, R.hip[1], 0], 'hipR'], ['shinR', [R.hipX, R.knee, 0], 'kneeR'], ['footR', [R.hipX, R.ankle, 0], 'ankR'], ['thighL', [-R.hipX, R.hip[1], 0], 'hipL'], ['shinL', [-R.hipX, R.knee, 0], 'kneeL'], ['footL', [-R.hipX, R.ankle, 0], 'ankL'], ['pelvis', R.hip, 'hip']];
const lens = (M, b) => [0, 1, 2].map((c) => Math.hypot(M[b * 12 + c], M[b * 12 + 4 + c], M[b * 12 + 8 + c])); // 三個方向各縮放幾倍
let far = 0, worstLink = '', scaled = 0, broken = 0, count = 0;
for (const bend of [0, 0.4, 0.8]) for (const turn of [-1.2, 0, 1.2, Math.PI]) for (const el of [0.3, 1.2, 2]) for (const kn of [0.1, 0.8]) for (const sw of [-0.8, 0.6]) {
  const K = pose([0.3, 1.8], bend, turn, el, kn, sw), { M } = V.poseBones(rig, K, { look: [0, 0.2, -1], yaw: 50 }); count++;
  if (M.some((x) => !Number.isFinite(x))) { broken++; continue; }
  for (const [b, p, j] of LINKS) { const d = dist(V.mulPoint(M, V.ID[b], p), [K[j].x, K[j].y, K[j].z]); if (d > far) { far = d; worstLink = `${b} → ${j}`; } }
  for (let b = 0; b < V.CHAIN0; b++) for (const l of lens(M, b)) scaled = Math.max(scaled, Math.abs(l - 1));
}
ok(!broken, `${count} 種姿勢的骨頭都是正常數字`);
ok(far < 0.012, `每個關節都對得準（最多差 ${(far * 100).toFixed(1)} 公分${worstLink ? '，' + worstLink : ''}）`);
ok(scaled < 0.06, `手腳和身體沒有被拉長或壓扁（最多 ${(scaled * 100).toFixed(1)}%）`);
{
  const K = pose([0.3, 1.8], 0.4, 0, 1.2, 0.8, 0.6), red = (hb) => V.poseBones(rig, K, { hb }).hand.f[1], f = [K.dirs.face.x, K.dirs.face.y, K.dirs.face.z], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  ok(dot(red(0), f) > 0.99 && dot(red(1), f) < -0.99, '正手用紅面、反手翻過去用黑面打');
  const h = V.poseBones(rig, K, { hb: 0 }).hand; ok(dist(along(h.o, h.f[0], R.blade), [K.blade.x, K.blade.y, K.blade.z]) < 0.01, '球拍畫在引擎裡球拍的位置');
  const st = {}, head = (look) => { let r; for (let i = 0; i < 90; i++) r = V.poseBones(rig, K, { look, yaw: 40, st, k: 0.2 }); const M = r.M, b = V.ID.head, a = V.mulPoint(M, b, [0, 1.6, 0]), c = V.mulPoint(M, b, [0, 1.6, -1]); return Math.atan2(c[0] - a[0], -(c[2] - a[2])) * (180 / Math.PI); };
  const l = head([-3, 0, 0]), r = head([3, 0, 0]); ok(l < -10 && r > 10 && l > -41 && r < 41, `頭會看著球，但不會轉過頭（左 ${l.toFixed(0)} 度、右 ${r.toFixed(0)} 度，上限 40）`);
}

// 球拍一定看得清楚：給了眼睛的位置（o.eye）時，拍面不會側成一條線；拍面中心不動，手腕、手肘跟著移而且接得起來
{
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], arr = (p) => [p.x, p.y, p.z], deg = (a, b) => (Math.acos(Math.max(-1, Math.min(1, dot(a, b)))) * 180) / Math.PI;
  const spin = (a, ax, t) => { const k = dot(a, ax), c = [ax[1] * a[2] - ax[2] * a[1], ax[2] * a[0] - ax[0] * a[2], ax[0] * a[1] - ax[1] * a[0]]; return [0, 1, 2].map((i) => a[i] * Math.cos(t) + c[i] * Math.sin(t) + ax[i] * k * (1 - Math.cos(t))); };
  const EYES = { 從背後看: [[0.3, 2.1, 5.2], [-0.6, 1.6, 4.4], [0.9, 2.9, 4.9]], 從前面看: [[0, 1.7, -2.6], [1.2, 2.6, -3]] };
  const tilt = (K, t) => { K.dirs.face = v3(spin(arr(K.dirs.face), dirTo(arr(K.handR), arr(K.blade)), t)); return K; };
  for (const who of Object.keys(EYES)) {
    let thin = 1, off = 0, gap = 0, long = 0, bad = 0, n = 0;
    for (const eye of EYES[who]) for (const bend of [0.3, 0.8]) for (const turn of [-0.9, 0, 0.9]) for (const el of [0.2, 1.1, 2]) for (const sw of [-0.8, 0, 0.9]) for (const face of [0, 0.8, 1.57, 2.6]) for (const hb of [0, 1]) {
      const K = tilt(pose([0.3, 1.8], bend, turn, el, 0.6, sw), face), { M, hand } = V.poseBones(rig, K, { look: [0, 0.2, -1], hb, eye }), [y, red, q] = hand.f, bl = arr(K.blade); n++;
      if (!hand.o.concat(y, red, q).every(Number.isFinite) || Math.abs(dot(y, red)) > 1e-3 || Math.abs(Math.hypot(...y) - 1) > 1e-3 || Math.abs(Math.hypot(...red) - 1) > 1e-3) { bad++; continue; }
      thin = Math.min(thin, Math.abs(dot(red, dirTo(eye, bl)))); off = Math.max(off, dist(along(hand.o, y, dist(arr(K.handR), bl)), bl));
      gap = Math.max(gap, dist(V.mulPoint(M, V.ID.foreR, R.hand), hand.o), dist(V.mulPoint(M, V.ID.armR, R.elbow), V.mulPoint(M, V.ID.foreR, R.elbow)), dist(V.mulPoint(M, V.ID.armR, R.shoulder), arr(K.shR)));
      long = Math.max(long, dist(hand.o, arr(K.shR)) / (rig.upper + rig.fore));
    }
    ok(!bad && thin > 0.58, `${who}：${n} 種姿勢的拍面都看得到一半以上的寬度（最窄 ${thin.toFixed(2)}）`);
    ok(!bad && off < 0.005 && gap < 0.012, `${who}：拍面中心還是在引擎裡球拍的位置（差 ${(off * 100).toFixed(1)} 公分），手臂接得起來（差 ${(gap * 100).toFixed(1)} 公分）`);
    ok(long < 1.2, `${who}：手臂不會為了拿球拍被拉太長（最長 ${long.toFixed(2)} 倍）`);
  }
  // 手臂一直在動、拍柄橫過畫面，拍面轉一整圈（正面 → 背面 → 正面）：每一格都要接得順，看到的那一面跟姿勢要的一樣，側著晃動時紅黑面不會閃來閃去
  const play = (faceAt, eye) => {
    const st = {}, r = { jump: 0, flips: 0, wrong: 0 }; let py = null, pr = null, side = 0;
    for (let i = 0; i < 240; i++) {
      const t = i / 60, K = pose([0.3, 1.8], 0.5, 0.3 * Math.sin(t * 3), 1 + 0.6 * Math.sin(t * 5), 0.6, 0.6 * Math.sin(t * 4)), bl = arr(K.blade), v = dirTo(eye, bl), y = perp(v, [1, 0.4 * Math.sin(t * 4), 0]);
      K.handR = v3(along(bl, y, -R.blade)); K.dirs.face = v3(spin(v, y, faceAt(t)));
      const { hand } = V.poseBones(rig, K, { hb: 0, eye, st, k: 1 - Math.exp(-10 / 60) }), s = Math.sign(dot(hand.f[1], v)), want = dot(arr(K.dirs.face), v);
      if (py) r.jump = Math.max(r.jump, deg(py, hand.f[0]), deg(pr, hand.f[1]));
      if (side && s !== side) r.flips++; if (Math.abs(want) > 0.9 && s !== Math.sign(want)) r.wrong++;
      side = s; py = hand.f[0]; pr = hand.f[1];
    }
    return r;
  };
  const round = play((t) => t * Math.PI / 2, EYES.從背後看[0]), shake = play((t) => 1.57 + 0.3 * Math.sin(t * 40), EYES.從背後看[0]);
  ok(round.jump < 75, `拍面轉一圈時球拍不會一格之內跳開（最多 ${round.jump.toFixed(0)} 度）`);
  ok(round.flips === 2 && !round.wrong && !shake.flips, `看到的那一面跟姿勢要的一樣（轉一圈換面 ${round.flips} 次），側著晃動時紅黑面不會閃（${shake.flips} 次）`);
}
// 揮拍（index.html 的 strokeFK，2D 和 3D 共用）：關節角度慢慢變，拍子也要慢慢動，不能一格之內跳到別的地方
{
  // 姿勢的程式在 index.html 裡是連續的一段（從 v3 到 playerPose），整段拿過來跑
  const src = (html.match(/ {2}const v3 = [\s\S]*? {2}function playerPose\(p, now\) \{[\s\S]*?\n {2}\}\n/) || [])[0];
  ok(src, 'index.html 有 strokeFK() 和 playerPose()');
  if (src) {
    const E = require('./engine.js'), BOT = require('./bot.js'), { HX, HZ, FLOOR } = E;
    const load = new Function('E', 'game', 'reduced', 'isLocalPvp', 'isPvp', 'clamp', 'FLOOR', 'HX', 'HZ', 'cheer', src + '\nreturn { playerPose, strokeFK, STROKE, SEG, FOLLOW, lastStroke };');
    const poses = (game, cheer) => load(E, game, false, () => false, () => false, (v, a, b) => (v < a ? a : v > b ? b : v), FLOOR, HX, HZ, cheer || null);
    const { strokeFK, STROKE, SEG } = poses(null), JOINTS = Object.keys(SEG);
    for (const [hand, name] of [['fh', '正手'], ['bh', '反手']]) {
      let worst = 0, where = '';
      for (const turn of [1, 0.4]) for (const [a, b, part] of [['hit', 'end', '收拍'], ['end', 'ready', '還原'], ['ready', 'back', '引拍'], ['back', 'hit', '往前揮']]) for (const fol of part === '收拍' ? [0.4, 0.6, 0.7, 0.8, 0.9, 1] : [1]) { // fol：各種打法收拍的幅度
        const steps = []; let prev = null; const N = 400;
        for (let i = 0; i <= N; i++) {
          const q = {}; for (const j of JOINTS) q[j] = STROKE[hand][a][j] + (STROKE[hand][b][j] - STROKE[hand][a][j]) * fol * Math.sin(Math.min(1, i / N / (/leg|pel|tr/.test(SEG[j]) ? 1.25 : SEG[j] === 'wr' ? 0.8 : 1)) * Math.PI / 2); // 手腕先做完、腰慢一點，跟 playerPose() 一樣
          const B = strokeFK(q, turn).blade; if (prev) steps.push(Math.hypot(B.x - prev.x, B.y - prev.y, B.z - prev.z)); prev = B;
        }
        for (let i = 4; i < N - 4; i++) { const r = steps[i] / ((steps[i - 4] + steps[i + 4]) / 2 + 2e-4); if (r > worst) { worst = r; where = part; } } // 這一步比前後快幾倍
      }
      ok(worst < 1.6, `${name}揮拍時拍子一路順順地動，不會突然跳開（最快的一步是前後的 ${worst.toFixed(1)} 倍${worst < 1.6 ? '' : '，在' + where}）`);
    }
    // 真的打幾局，每一格都擺姿勢：球漏過去往下掉、往下收拍的時候，球拍也不能沉進球桌裡
    const low = { p: 9, r: 9 }, off = [], skins = Object.keys(CH.SHOWS).filter((k) => k !== 'player'); let frames = 0, shows = 0; // 每一分換一個造型演
    for (const [seed, diff, mix] of [[3, 'normal', { smash: 0.15, chop: 0.3, loop: 0.3 }], [8, 'hard', { smash: 0.1, chop: 0.1, loop: 0.4, far: 0.5 }], [21, 'expert', { smash: 0.3, chop: 0.2, loop: 0.2 }]]) {
      const g = E.createGame(diff, { rng: rand(seed + 1) }), bot = BOT.create({ rng: rand(seed), mix }), cheer = CH.create(), P = poses(g, cheer), r11 = { x: 0, y: 0.2, z: -E.PAD.restZ, swing: 0, body: { x: 0, z: -E.PAD.restZ - E.BODY.back, vx: 0, vz: 0, hand: 'fh', s: -1 } };
      for (let i = 0; i < 60 * 100 && g.phase !== 'over'; i++) {
        bot.step(g, 1 / 60); E.update(g, 1 / 60); frames++;
        const hits = g.events.filter((e) => e.kind === 'hit'); for (const e of g.events) if (e.kind === 'point') cheer.point(e, { p: 'player', r: skins[shows++ % skins.length] });
        g.events.length = 0; for (const e of hits) P.lastStroke[e.who] = P.FOLLOW[e.type] ? e.type : 'drive';
        Object.assign(r11, { x: g.robot.x, y: g.robot.y, z: g.robot.z, swing: g.robot.swing }); E.updateBody(r11, 1 / 60);
        for (const [who, p] of [['p', g.pad], ['r', r11]]) {
          const b = P.playerPose(p, i * 1000 / 60).blade;
          if (Math.abs(b.x) < HX && Math.abs(b.z) < HZ) low[who] = Math.min(low[who], b.y);
          if (who === 'p' && hits.some((e) => e.who === 'p')) off.push(Math.hypot(b.x - p.x, b.y - p.y, b.z - p.z));
        }
      }
    }
    off.sort((a, b) => a - b);
    ok(low.p > 0 && low.r > 0, `打了 ${(frames / 60).toFixed(0)} 秒、演了 ${shows} 次得分和失分，球拍伸在球桌上方時一直在桌面上面（拍面中心最低：玩家 ${(low.p * 100).toFixed(1)}、R-11 ${(low.r * 100).toFixed(1)} 公分）`);
    ok(off.length > 60 && off[off.length >> 1] < 0.02 && off[Math.floor(off.length * 0.95)] < 0.12, `擊球那一刻，畫面上的球拍就在引擎裡球拍的位置（${off.length} 次，一般差 ${(off[off.length >> 1] * 100).toFixed(1)} 公分）`);

    // 看得到自己的球拍：鏡頭（2D 和 3D 共用）要讓整支球拍一直在畫面裡。手機直拿時畫面窄，退到最後面的角落、很快地拉過去都要看得到
    const camSrc = (html.match(/ {2}const cam = [\s\S]*? {2}function followCamera\(dt\) \{[\s\S]*?\n {2}\}\n/) || [])[0], PAD = E.PAD, none = () => {};
    ok(camSrc, 'index.html 有 fitCamera() 和 followCamera()');
    const lens = (game, w, h, top, side) => new Function('E', 'game', 'clamp', 'HX', 'HZ', 'FLOOR', 'PAD', 'gameEl', 'isLocalPvp', 'd3', 'buildArena', 'buildTable', 'buildNet', 'getComputedStyle', camSrc + `\nW = ${w}; H = ${h}; fitCamera();\nreturn { cam, proj, followCamera };`)(
      E, game, (v, a, b) => (v < a ? a : v > b ? b : v), HX, HZ, FLOOR, PAD, { classList: { toggle: none } }, () => !!top, { live: true }, none, none, none, () => ({ getPropertyValue: () => ` ${side || 0}px` })); // side：橫拿時左右各被瀏海佔掉幾像素
    const watch = (game, sizes) => { // 同一場球給好幾種螢幕看：out 是拍面超出左右邊最多幾像素（負的是還有空間），gone 是看不到拍面中心多久，side 是鏡頭左右最多移多少，table 是桌角離左右邊最近幾像素
      const P = poses(game), S = sizes.map(([w, h]) => ({ w, name: `${w}×${h}`, C: lens(game, w, h), out: -Infinity, gone: 0, side: 0, table: Infinity, xs: [] })); let t = 0;
      return { S, P, see() {
        t += 1000 / 60; const b = P.playerPose(game.pad, t).blade;
        for (const v of S) {
          v.C.followCamera(1 / 60); const q = v.C.proj(b.x, b.y, b.z);
          v.out = Math.max(v.out, q.x + 0.08 * q.s - v.w, 0.08 * q.s - q.x); if (q.x < 0 || q.x > v.w) v.gone += 1 / 60;
          for (const x of [-HX, HX]) for (const z of [-HZ, HZ]) { const c = v.C.proj(x, 0, z); v.table = Math.min(v.table, c.x, v.w - c.x); }
          v.side = Math.max(v.side, Math.abs(v.C.cam.x)); v.xs.push(v.C.cam.x);
        }
      } };
    };
    const drag = (sizes, path) => { // 手指照 path 拖：[x, z, 幾秒拉到]
      const g = E.createGame('normal', { rng: rand(1) }), p = g.pad, W = watch(g, sizes); g.phase = 'rally'; g.hitter = 'p'; p.z = PAD.restZ; let at = [p.x, p.z];
      for (const [x, z, sec] of path) { const n = Math.round(sec * 60); for (let i = 1; i <= n; i++) { p.tx = at[0] + (x - at[0]) * i / n; p.tz = at[1] + (z - at[1]) * i / n; E.movePad(p, 1 / 60, PAD.zMin, PAD.zMax); E.updateBody(p, 1 / 60); W.see(); } at = [x, z]; }
      return W.S;
    };
    const PHONES = [[320, 568], [390, 844], [768, 1024]], WIDE = [[844, 390], [1280, 800]], px = (S) => S.map((v) => `${v.name} ${v.out > 0 ? `超出 ${v.out.toFixed(0)} 像素，看不到 ${v.gone.toFixed(1)} 秒` : `離邊 ${(-v.out).toFixed(0)} 像素`}`).join('、');
    for (const [name, sg] of [['右', 1], ['左', -1]]) {
      const S = drag(PHONES, [[0, PAD.restZ, 0.5], [sg * PAD.xMax, PAD.zMax, 0.18], [sg * PAD.xMax, PAD.zMax, 1]]);
      ok(S.every((v) => v.out <= 0 && v.table > 0), `手指很快拉到${name}後方的角落，整支球拍和整張球桌都在畫面裡（球拍 ${px(S)}）`);
    }
    {
      const g = E.createGame('hard', { rng: rand(734) }), bot = BOT.create({ rng: rand(733), mix: { smash: 0.1, chop: 0.1, loop: 0.4, far: 0.9 } }), W = watch(g, PHONES.concat(WIDE));
      for (let i = 0; i < 60 * 150 && g.phase !== 'over'; i++) { bot.step(g, 1 / 60); E.update(g, 1 / 60); for (const e of g.events) if (e.kind === 'hit') W.P.lastStroke[e.who] = W.P.FOLLOW[e.type] ? e.type : 'drive'; g.events.length = 0; W.see(); }
      const [S, wide] = [W.S.slice(0, PHONES.length), W.S.slice(PHONES.length)];
      ok(S.every((v) => v.out <= 0 && v.table > 0), `常常退台打一局，手機直拿時整支球拍和整張球桌一直在畫面裡（球拍 ${px(S)}；桌角離邊 ${S.map((v) => v.table.toFixed(0)).join('、')}）`);
      ok(wide.every((v) => v.out <= 0 && v.side === 0), `電腦和手機橫拿本來就看得到，鏡頭不左右移（${px(wide)}）`);
    }
    {
      const near = drag(PHONES, [[HX, 1.3, 0.3], [-HX, 2, 0.3], [HX, 1.62, 0.3], [0, 1.62, 0.5]]);
      ok(near.every((v) => v.side === 0), '在球桌的寬度裡打，鏡頭不左右移（跟以前一樣）');
      const swing = []; for (let i = 0; i < 6; i++) swing.push([1, 1.9, 0.2], [1.25, 1.7, 0.2]);
      const S = drag(PHONES, [[1.25, 1.7, 0.4], [1.25, 1.7, 0.6], ...swing]), move = S.map((v) => { const a = v.xs.slice(-144); return Math.max(...a) - Math.min(...a); });
      ok(move.every((m) => m < 0.05), `在旁邊連續揮拍，畫面不會跟著左右晃（最多 ${(Math.max(...move) * 100).toFixed(1)} 公分）`);
      const home = drag(PHONES, [[1.25, 3.9, 0.3], [1.25, 3.9, 0.5], [0, 1.62, 0.4], [0, 1.62, 2]]).map((v) => Math.abs(v.C.cam.x));
      ok(home.every((m) => m < 0.005), `回到球桌前 2 秒內，鏡頭移回正中間（差 ${(Math.max(...home) * 100).toFixed(1)} 公分）`);
    }
    // 兩人共用一台（俯視）：鏡頭不會跟著人，所以人最遠只能走到球拍還看得到的地方（pad.xMax、pad.zMax）
    {
      const out = { drag: [], rally: [], hits: 0, room: [] };
      for (const [w, h, nt = 0] of [[320, 568], [390, 844], [768, 1024], [1024, 1366], [844, 390], [852, 372, 59], [1024, 768], [1280, 800]]) { // 852×372：有瀏海的手機橫拿
        const name = `${w}×${h}${nt ? '（瀏海）' : ''}`;
        const g = E.createGame('hard', { mode: 'pvp', rng: rand(5) }), C = lens(g, w, h, true, nt), P = load(E, g, false, () => true, () => true, (v, a, b) => (v < a ? a : v > b ? b : v), FLOOR, HX, HZ), who = [[g.pad, 'p', 1], [g.pad2, 'r', -1]];
        let t = 0, worst = -Infinity;
        const see = () => { t += 1000 / 60; C.followCamera(1 / 60); for (const [p] of who) { const b = P.playerPose(p, t).blade, q = C.proj(b.x, b.y, b.z), r = 0.08 * q.s * (1 + 0.18 * p.swing); worst = Math.max(worst, q.x + r - (w - nt), nt + r - q.x, q.y + r - h, r - q.y); } };
        // 兩個人的手指都很快拉到自己後面的角落（左右都試），再拉回來
        for (const sx of [1, -1]) for (const [far, secs] of [[1, 0.8], [0, 0.6]]) for (let i = 1; i <= secs * 60; i++) {
          const k = far ? Math.min(1, i / 11) : Math.max(0, 1 - i / 11); g.phase = 'rally'; Object.assign(g.ball, { x: 0, y: 3, z: 0, vx: 0, vy: 0, vz: 0 });
          for (const [p, , sg] of who) { p.tx = sg * sx * 1.6 * k; p.tz = sg * (PAD.restZ + 3 * k); } E.update(g, 1 / 60); g.events.length = 0; see();
        }
        out.drag.push([name, worst]); out.room.push([name, g.pad.xMax, g.pad.zMax, g.pad2.xMax === g.pad.xMax && g.pad2.zMax === g.pad.zMax]);
        // 兩個人都站到能站的最後面對打，球快到時往前揮
        const x = E.createGame('hard', { mode: 'pvp', rng: rand(5) }); for (const k of Object.keys(g)) delete g[k]; Object.assign(g, x); who[0][0] = g.pad; who[1][0] = g.pad2; g.pad.auto = g.pad2.auto = true; worst = -Infinity; let wait = 0;
        for (let i = 0; i < 60 * 40; i++) {
          if (g.phase === 'serveWait' && (wait += 1 / 60) > 0.4) { E.serve(g, g.server); wait = 0; }
          for (const [p, me, sg] of who) { const to = g.hitter !== me && (g.sweet || g.hint), lim = (p.zMax || PAD.zMax) - sg * (p.az || 0), near = to && g.recvBounced && sg * (p.z - g.ball.z) < 0.5; p.tx = to ? to.x : p.tx * 0.97; p.tz = sg * (near ? lim - 0.3 : lim); }
          E.update(g, 1 / 60); for (const e of g.events) if (e.kind === 'hit') { out.hits++; P.lastStroke[e.who] = P.FOLLOW[e.type] ? e.type : 'drive'; } g.events.length = 0; see();
        }
        out.rally.push([name, worst]);
      }
      const say = (a) => a.map(([n, v]) => `${n} ${v > 0 ? '超出' : '離邊'} ${Math.abs(v).toFixed(0)}`).join('、');
      ok(out.drag.every(([, v]) => v <= 0), `兩人共用一台：手指很快拉到自己後面的角落，兩支球拍都整支看得到（像素：${say(out.drag)}）`);
      ok(out.rally.every(([, v]) => v <= 0) && out.hits > 300, `兩人共用一台：都站到最後面對打（${out.hits} 拍），兩支球拍一直看得到（像素：${say(out.rally)}）`);
      ok(out.room.every(([, x, z, same]) => same && x >= 1.05 && z >= HZ + E.FAR.far), `兩人共用一台：還是退得到拉球的地方，兩個人一樣遠（左右、離網幾公尺：${out.room.map(([n, x, z]) => `${n} ${(+x).toFixed(2)}、${(+z).toFixed(2)}`).join('；')}）`);
      const g = E.createGame('normal'); g.pad.xMax = g.pad.zMax = 1; lens(g, 390, 844).followCamera(1 / 60);
      ok(g.pad.xMax === PAD.xMax && g.pad.zMax === PAD.zMax, '從身後看的時候（跟 R-11 打、連線）鏡頭會跟著人，走動範圍不變');
    }

    // 2D 畫面：自己的球拍從背後看多半是黑的那一面，地板是深咖啡色，角落又更暗，沒有一圈亮邊就會看不見（3D 的亮邊在 view3d.js 的 uTape）
    {
      const src2 = (html.match(/ {2}const v3 = [\s\S]*? {2}function drawBlade\([\s\S]*?\n {2}\}\n/) || [])[0], art = (html.match(/ {2}const ART = \{[\s\S]*?\n {2}\};\n/) || [])[0], pal = (html.match(/ {2}const PL = \{[^\n]*\n/) || [])[0];
      ok(src2 && art && pal, 'index.html 有 drawPlayer()、drawBlade() 和 2D 的顏色');
      if (src2 && art && pal) {
        const { ART, PL } = new Function(art + pal + 'return { ART, PL };')(), seen = {};
        const lum = (h) => { const v = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
        const ratio = (x, y) => (Math.max(lum(x), lum(y)) + 0.05) / (Math.min(lum(x), lum(y)) + 0.05), hex = (c) => /^#[0-9a-f]{6}$/i.test(c);
        const g = E.createGame('hard', { rng: rand(6) }), bot = BOT.create({ rng: rand(12), mix: { smash: 0.1, chop: 0.1, loop: 0.35, far: 0.7 } }), C = lens(g, 740, 340); // 手機橫拿：球拍畫得最小
        let ops = [], path = ''; const c = new Proxy({}, { get: (o, k) => (k in o ? o[k] : k === 'fill' || k === 'stroke' ? () => ops.push({ k, path, color: o[k + 'Style'], w: o.lineWidth }) : k === 'beginPath' ? () => { path = ''; } : k === 'ellipse' ? () => { path = 'ellipse'; } : none) });
        const draw = new Function('E', 'game', 'reduced', 'isLocalPvp', 'isPvp', 'clamp', 'FLOOR', 'HX', 'HZ', 'cheer', 'ctx', 'cam', 'proj', 'PL', src2 + '\nreturn drawPlayer;')(E, g, false, () => false, () => false, (v, a, b) => (v < a ? a : v > b ? b : v), FLOOR, HX, HZ, null, c, C.cam, C.proj, PL);
        for (let i = 0; i < 60 * 60 && g.phase !== 'over'; i++) {
          bot.step(g, 1 / 60); E.update(g, 1 / 60); g.events.length = 0; C.followCamera(1 / 60); ops = []; draw(g.pad, i * 1000 / 60);
          const el = ops.filter((o) => o.path === 'ellipse'), k = el.map((o) => o.k).lastIndexOf('fill'), face = el[k].color, rim = el.slice(k + 1).filter((o) => o.k === 'stroke').pop() || { color: '', w: 0 }; // 最後畫的橢圓就是拍面，邊框畫在它上面
          seen[face] = { color: rim.color, w: Math.min(rim.w, seen[face] ? seen[face].w : 99), min: hex(rim.color) ? Math.min(...[ART.floorFar, ART.floorNear, ART.courtFar, ART.court, ART.topFar, ART.topNear, face].map((b) => ratio(rim.color, b))) : 0 };
        }
        for (const [name, face] of [['紅', PL.red], ['黑', PL.black]]) ok(seen[face] && seen[face].min >= 3 && seen[face].w >= 2, `2D 畫面：自己的球拍${name}色那一面有一圈看得清楚的邊（${seen[face] ? `跟地板、球桌、膠皮的對比最少 ${seen[face].min.toFixed(1)} 倍，至少要 3；最細 ${seen[face].w.toFixed(1)} 像素` : '沒有畫到'}）`);
      }
    }
  }
}

// ---------------- 4. 會飄的東西 ----------------
console.log('\n頭髮、圍巾、尾巴');
let any = 0;
for (const [id, name, m] of people) {
  if (!m || !m.chains || !m.chains.length) continue; any++;
  const run = (calm, dt) => {
    const C = V.makeChains(m.chains), M = new Float32Array(V.MAX_BONES * 12); let stretch = 0, over = -90, moved = 0, nan = false;
    for (let i = 0; i < 240; i++) { // 左右猛跑、急停、轉身，再站著不動
      const t = i * dt, go = t < 2.2, x = go ? Math.sin(t * 7) * 0.8 : 0, a = go ? Math.sin(t * 9) * 1.2 : 0, c = Math.cos(a), s = Math.sin(a);
      for (let b = 0; b < V.CHAIN0; b++) M.set([c, 0, s, x, 0, 1, 0, 0, -s, 0, c, 0], b * 12);
      V.stepChains(C, M, dt, t * 1000, calm);
      for (const k of C) for (let q = 1; q <= k.n; q++) {
        const T = V.mulPoint(M, k.parent, k.joints[q]), T0 = V.mulPoint(M, k.parent, k.joints[q - 1]);
        if (!k.x[q].every(Number.isFinite)) nan = true;
        if (calm) { moved = Math.max(moved, dist(k.x[q], T)); continue; }
        stretch = Math.max(stretch, Math.abs(dist(k.x[q], k.x[q - 1]) / k.L[q - 1] - 1));
        const r = dirTo(T0, T), d = dirTo(k.x[q - 1], k.x[q]), limit = k.wave ? 90 : (Math.acos(k.bend) * 180) / Math.PI; // 圍巾、尾巴本來就一直飄：只要不往回折
        over = Math.max(over, (Math.acos(Math.min(1, r[0] * d[0] + r[1] * d[1] + r[2] * d[2])) * 180) / Math.PI - limit);
      }
    }
    return { stretch, over, moved, nan };
  };
  const fast = run(false, 1 / 60), slow = run(false, 1 / 20), calm = run(true, 1 / 60);
  ok(!fast.nan && !slow.nan && fast.stretch < 0.02 && slow.stretch < 0.02 && fast.over < 1.5 && slow.over < 1.5, `${name}：猛跑急停時長度不變、不會甩過頭（60 格和 20 格都是；長度差 ${(Math.max(fast.stretch, slow.stretch) * 100).toFixed(0)}%）`);
  ok(calm.moved < 1e-4, `${name}：「減少動態效果」時不晃`);
  // 按「繼續」之後的第一格，時間間隔常常剛好是 0：除以 0 的話會變成 NaN，之後整場都看不到
  const C0 = V.makeChains(m.chains), M0 = new Float32Array(V.MAX_BONES * 12), fine = () => C0.every((k) => [...k.x, ...k.v].every((p) => p.every(Number.isFinite)));
  const step0 = (i, dt) => { for (let b = 0; b < V.CHAIN0; b++) M0.set([1, 0, 0, Math.sin(i / 9) * 0.3, 0, 1, 0, 0, 0, 0, 1, 0], b * 12); V.stepChains(C0, M0, dt, i * 16.7, false); };
  for (let i = 0; i < 40; i++) step0(i, 1 / 60);
  const was = JSON.stringify(C0.map((k) => k.x)); step0(39, 0); const held = fine() && JSON.stringify(C0.map((k) => k.x)) === was;
  for (let i = 40; i < 80; i++) step0(i, 1 / 60);
  ok(held && fine(), `${name}：時間間隔是 0 的那一格（暫停再繼續）停在原地，之後照樣會動`);
}
ok(any >= 3, `${any} 個造型有會飄的東西`);

// ---------------- 5. 其他 ----------------
// 身體擋住球拍時，球拍和持拍的前臂要先單獨畫一次：三角形重新排過，前臂和手排在最後面
console.log('\n持拍的前臂');
for (const [id, m] of people.filter((p) => p[2]).map((p) => [p[0], p[2]])) {
  if (typeof V.armLast !== 'function') { ok(false, 'view3d.js 有 armLast()'); break; }
  const { idx, from } = V.armLast(m), x = (i) => m.min[0] + (m.pos[i * 3] / 65535) * m.size[0], sum = (a) => a.reduce((s, v) => s + v, 0);
  const arm = [...idx.slice(from)], rest = [...idx.slice(0, from)], tri = (a) => { const s = new Set(); for (let i = 0; i < a.length; i += 3) s.add([a[i], a[i + 1], a[i + 2]].join()); return s; }, all = tri([...m.idx]), now = tri([...idx]), elbow = m.rig.elbow[0];
  ok(idx.length === m.idx.length && from % 3 === 0 && sum(idx) === sum(m.idx) && now.size === all.size && [...all].every((t) => now.has(t)), `${id}：重排後三角形一個都沒少`);
  ok(arm.every((i) => x(i) > elbow - 0.05) && !rest.some((i) => x(i) > elbow + 0.06) && arm.length > 900, `${id}：排在最後的 ${arm.length / 3} 個三角形剛好是右手的前臂和手`);
}
console.log('\n其他');
const py = (read('models/people.py').match(/BONES = \[([\s\S]*?)\]/) || [])[1] || '';
ok([...py.matchAll(/'(\w+)'/g)].map((x) => x[1]).join() === V.BONES.join(), '骨頭的順序跟 models/people.py 一樣');
let none; try { none = V.create({ getContext: () => null }, null); } catch (e) { none = e.message; }
ok(none === null, `沒有 WebGL2 時 create() 回傳 null，遊戲改用 2D${none ? '（' + none + '）' : ''}`);

// ---------------- 6. 動作檢視（開發工具：index.html?motion=動作） ----------------
console.log('\n動作檢視');
(() => {
  const E = require('./engine.js'), DT = 0.0165; let MO;
  try { MO = require('./tools/motion.js'); } catch (e) { ok(false, '讀得到 tools/motion.js（' + e.message.split('\n')[0] + '）'); return; }
  const IDS = ['idle', 'step', 'fh', 'bh', 'smash', 'chop', 'block', 'serve', 'win', 'lose'], SHOW = ['win', 'great', 'game', 'lose', 'pity', 'lost'], name = { p: '玩家', r: 'R-11' };
  const act = (id) => MO.ACTIONS.find((a) => a.id === id) || {};
  ok(IDS.every((id) => act(id).name), `任務書列的 ${IDS.length} 個動作都有`);
  // 照網頁的順序跑：工具出手 → 引擎 → 姿勢。姿勢用 index.html 的 playerPose()
  const src = (html.match(/ {2}const v3 = [\s\S]*? {2}function playerPose\(p, now\) \{[\s\S]*?\n {2}\}\n/) || [])[0];
  const play = (id, who, secs) => {
    const m = MO.create(id, who), g = m.game, rig = { x: 0, y: 0.2, z: g.robot.z, swing: 0, body: null }, cheer = CH.create(), out = { m, seen: [], starts: [], poses: [], x: [] };
    const { playerPose, lastStroke } = new Function('E', 'game', 'reduced', 'isLocalPvp', 'isPvp', 'clamp', 'FLOOR', 'HX', 'HZ', 'cheer', src + '\nreturn { playerPose, lastStroke };')(E, g, false, () => false, () => false, (v, a, b) => (v < a ? a : v > b ? b : v), E.FLOOR, E.HX, E.HZ, cheer);
    for (let i = 1; i * DT < secs; i++) {
      const loop = m.loop; m.step(DT); E.update(g, DT); rig.x = g.robot.x; rig.y = g.robot.y; rig.z = g.robot.z; rig.swing = g.robot.swing; E.updateBody(rig, DT);
      const me = who === 'p' ? g.pad : rig; if (m.loop !== loop) out.starts.push([me.x, me.z, me.body.x, me.body.z]);
      for (const e of g.events) {
        if (e.kind === 'hit') lastStroke[e.who] = e.type;
        if (e.kind === 'point') cheer.point(e, { p: 'player', r: 'classic' }); // 跟 index.html 的 onPoint() 一樣
        if (e.kind === 'hit' || e.kind === 'point') out.seen.push({ show: e.kind === 'point' ? cheer.get(who).kind : '', kind: e.kind, who: e.who || e.winner, type: e.type || e.reason, hand: e.who === 'r' ? rig.body.hand : g.pad.body.hand, loop: m.loop, t: Math.round(m.t * 1e4) });
      }
      g.events.length = 0; m.look(lastStroke);
      const K = playerPose(me, i * DT * 1000); out.x.push(me.body.x); out.poses.push({ loop: m.loop, t: m.t, since: m.since, at: [me.body.x, me.body.z], K: ['hip', 'head', 'shL', 'shR', 'elL', 'elR', 'handL', 'handR', 'kneeL', 'kneeR', 'ankL', 'ankR'].map((k) => [K[k].x, K[k].y, K[k].z]) });
    }
    return out;
  };
  const still = (P) => { let far = 0; for (const k of P[0].K.keys()) for (const q of P) far = Math.max(far, dist(q.K[k], P[0].K[k])); return far; }; // 每個關節最多動了幾公尺
  const WANT = { fh: ['loop', 'fh'], bh: ['loop', 'bh'], smash: ['smash', 'fh'], chop: ['chop', 'fh'], block: ['block', 'fh'], serve: ['serve', 'fh'] };
  for (const who of ['p', 'r']) {
    for (const id of [...new Set([...IDS, 'hop', ...SHOW])]) {
      if (!act(id).name) { ok(false, `有「${id}」這個動作`); continue; }
      const R = play(id, who, SHOW.includes(id) ? (/^(game|lost)$/.test(id) ? 24 : 16) : 16), last = R.m.loop, full = R.seen.filter((e) => e.loop >= 1 && e.loop < last), per = (n) => full.filter((e) => e.loop === n), loops = [...Array(Math.max(0, last - 1)).keys()].map((i) => i + 1);
      const jump = Math.max(0, ...R.starts.slice(1).map((a) => Math.hypot(...a.map((v, k) => v - R.starts[0][k])))); // 每一輪開始時，球拍和身體差多少（公尺）
      const same = loops.length >= 2 && loops.every((n) => JSON.stringify(per(n).map((e) => [e.t, e.type, e.hand])) === JSON.stringify(per(loops[0]).map((e) => [e.t, e.type, e.hand]))) && jump < 0.005;
      if (WANT[id]) {
        const good = loops.every((n) => { const h = per(n); return h.length === 1 && h[0].kind === 'hit' && h[0].who === who && (R.m.type || h[0].type) === WANT[id][0] && h[0].hand === WANT[id][1]; });
        ok(good && same, `${name[who]}的${act(id).name}：每一輪都打出一顆${WANT[id][1] === 'fh' ? '正手' : '反手'}的 ${WANT[id][0]}，時間都一樣${good && same ? `（${last} 輪）` : '：' + JSON.stringify(full.slice(0, 4)) + ` 每輪起點差 ${(jump * 100).toFixed(1)} 公分`}`);
      } else if (SHOW.includes(id)) {
        const win = /^(win|great|game)$/.test(id) ? who : who === 'p' ? 'r' : 'p', good = loops.every((n) => { const h = per(n); return h.length === 2 && h[0].kind === 'hit' && h[0].who === win && h[1].kind === 'point' && h[1].who === win && h[1].type === 'miss' && h[1].show === id; });
        const after = R.poses.filter((q) => q.loop === 1 && q.since >= 0.75 && q.since <= 1.5), ready = R.poses.filter((q) => q.loop === 1).slice(-20), far = after.length ? still([...ready, ...after].map((q) => ({ K: q.K.map(([x, y, z]) => [x - q.at[0], y, z - q.at[1]]) }))) : 9; // 跟這一輪最後（準備接下一球）比：待機本來就會動 4、5 公分，真的有演出才會超過 10 公分
        ok(good && same && after.length > 40, `${name[who]}的${act(id).name}：真的打到得分、演的是這一種，之後至少再看 1.5 秒${good && same ? '' : '：' + JSON.stringify(full.slice(0, 4))}`);
        ok(!!act(id).todo === far < 0.1, `${name[who]}的${act(id).name}：得分 0.75 秒後跟準備姿勢最多差 ${(far * 100).toFixed(1)} 公分，${act(id).todo ? '標「尚未製作」' : '已經做好，沒有標「尚未製作」'}`);
      } else if (id === 'hop') {
        const foe = who === 'p' ? 'r' : 'p', good = loops.every((n) => { const h = per(n); return h.length === 2 && h[0].kind === 'hit' && h[0].who === foe && h[1].kind === 'hit' && h[1].who === who; });
        const near = R.poses.filter((q) => q.loop === 2 && q.since !== null && q.since < 0.3), up = Math.max(...near.map((q) => Math.min(q.K[10][1], q.K[11][1]))) - Math.min(...near.map((q) => Math.min(q.K[10][1], q.K[11][1]))); // 兩隻腳都離地多高
        ok(good && same && up > 0.02, `${name[who]}的${act(id).name}：對方打一球過來，兩隻腳跳起 ${(up * 100).toFixed(1)} 公分，再把球打回去${good && same ? '' : '：' + JSON.stringify(full.slice(0, 4))}`);
      } else if (id === 'step') {
        ok(!full.length && loops.length >= 2 && jump < 0.005 && Math.max(...R.x) - Math.min(...R.x) > 0.55 && !act(id).todo, `${name[who]}的${act(id).name}：沒有球，身體左右跑 ${(Math.max(...R.x) - Math.min(...R.x)).toFixed(2)} 公尺`);
      } else {
        const far = still(R.poses.filter((q) => q.loop === 1));
        ok(!full.length && !!act(id).todo === far < 0.01, `${name[who]}的${act(id).name}：全身最多動 ${(far * 100).toFixed(1)} 公分，${act(id).todo ? '標「尚未製作」' : '已經做好，沒有標「尚未製作」'}`);
      }
    }
  }
  const two = ['p', 'p'].map((w) => play('rally', w, 25).seen.map((e) => [e.kind, e.who, e.type, e.t].join()));
  ok(two[0].filter((k) => /^hit,p/.test(k)).length > 5 && two[0].filter((k) => /^hit,r/.test(k)).length > 5 && two[0].some((k) => /^point/.test(k)) && two[0].join('|') === two[1].join('|'), `對打：兩邊都有來有往，重跑一次完全一樣（${two[0].length} 件事）`);
  E.setRng(Math.random);
})();
// ---------------- 7. 活人的樣子：待機、墊步、腳步、還原、視線 ----------------
// 數字的標準來自真的比賽影片（index.html 的 LIFE 上面有寫出處）
console.log('\n待機、墊步、腳步');
(() => {
  const E = require('./engine.js'), BOT = require('./bot.js'), MO = require('./tools/motion.js'), DT = 1 / 60, names = { p: '玩家', r: 'R-11' };
  const src = (html.match(/ {2}const v3 = [\s\S]*? {2}function playerPose\(p, now\) \{[\s\S]*?\n {2}\}\n/) || [])[0];
  if (!src) { ok(false, 'index.html 有 playerPose()'); return; }
  const clampTo = (v, a, b) => (v < a ? a : v > b ? b : v), cm = (v) => (v * 100).toFixed(1), at = (q) => [q.x, q.y, q.z], mid = (K) => [0, 1, 2].map((i) => (at(K.shL)[i] + at(K.shR)[i]) / 2);
  // 一場比賽，兩個人每一格都擺姿勢。calm：減少動態效果；flat：R-11 用 2D 的立繪；patch：改一段程式再跑（拿來比較）
  // show：得分、失分的演出也要演，R-11 是哪個造型（沒寫就不演，只看待機、腳步、視線）
  const stage = (g, o = {}) => {
    const cheer = o.show ? CH.create() : null;
    const P = new Function('E', 'game', 'reduced', 'isLocalPvp', 'isPvp', 'clamp', 'FLOOR', 'HX', 'HZ', 'cheer', (o.patch ? o.patch(src) : src) + '\nreturn { playerPose, lastStroke, FOLLOW, feetOf, GAZE: typeof GAZE === "undefined" ? null : GAZE };')(E, g, !!o.calm, () => !!o.top, () => !!o.top, clampTo, E.FLOOR, E.HX, E.HZ, cheer);
    const rig = { x: g.robot.x, y: 0.2, z: g.robot.z, swing: 0, body: null, square: !!o.flat }, S = { t: 0, rig, p: null, r: null, hits: [], points: [], GAZE: P.GAZE, feet: (w) => P.feetOf.get(w === 'p' ? g.pad : rig) };
    S.pose = (dt) => { // 引擎走完一格之後叫
      S.t += dt; S.hits = g.events.filter((e) => e.kind === 'hit'); S.points = g.events.filter((e) => e.kind === 'point'); g.events.length = 0;
      for (const e of S.hits) P.lastStroke[e.who] = P.FOLLOW[e.type] ? e.type : 'drive';
      if (cheer) for (const e of S.points) cheer.point(e, { p: 'player', r: o.show });
      Object.assign(rig, { x: g.robot.x, y: g.robot.y, z: g.robot.z, swing: g.robot.swing }); E.updateBody(rig, dt);
      S.p = P.playerPose(g.pad, S.t * 1000); S.r = P.playerPose(rig, S.t * 1000);
      return S;
    };
    return S;
  };
  const swings = (a) => { let n = 0, way = 0, top = a[0]; for (const v of a) { if (way >= 0 && v < top - 0.0008) { if (way) n++; way = -1; top = v; } else if (way <= 0 && v > top + 0.0008) { if (way) n++; way = 1; top = v; } else if (way >= 0 ? v > top : v < top) top = v; } return n; }; // 換了幾次方向（不到 0.8 公釐的不算）
  const corr = (a, b) => { const m = (x) => x.reduce((p, v) => p + v, 0) / x.length, ma = m(a), mb = m(b); let ab = 0, aa = 0, bb = 0; a.forEach((v, i) => { ab += (v - ma) * (b[i] - mb); aa += (v - ma) ** 2; bb += (b[i] - mb) ** 2; }); return ab / Math.sqrt(aa * bb || 1); };

  // ---- 1. 待機：站著等球時，呼吸、重心左右移、膝蓋微彈 ----
  {
    const wait = (first, o) => { // first 拿著球一直不發球，兩個人都站著等
      const g = E.createGame('normal', { first, rng: rand(4) }), S = stage(g, o), out = { p: [], r: [] }; g.timer = 1e9;
      for (let i = 0; i < 60 * 14; i++) { E.update(g, DT); S.pose(DT); if (i >= 120) for (const w of ['p', 'r']) out[w].push(S[w]); }
      return out;
    };
    const move = (A) => { // 每 0.15 秒看一次：相鄰兩次骨盆或肩膀動了多少
      const d = []; for (let i = 9; i < A.length; i += 9) d.push(Math.max(dist(at(A[i].hip), at(A[i - 9].hip)), dist(mid(A[i]), mid(A[i - 9]))));
      return { min: Math.min(...d), avg: d.reduce((a, b) => a + b, 0) / d.length };
    };
    const most = (A, f) => { let far = 0; for (const K of A) far = Math.max(far, dist(f(K), f(A[0]))); return far; };
    for (const [o, tag] of [[{}, '3D'], [{ flat: true }, '2D']]) {
      const A = wait('r', o), B = wait('p', o);
      for (const [w, W] of [['p', A], ['r', A], ['p', B], ['r', B]]) {
        if (w === 'p' && o.flat) continue;
        const K = W[w], m = move(K), secs = K.length * DT, turns = ['x', 'y', 'z'].map((k) => swings(K.map((q) => q.hip[k])) / secs), jerk = Math.max(...K.slice(1).map((q, i) => dist(at(q.hip), at(K[i].hip)))) / DT;
        const who = `${names[w]}（${tag}，${W === A === (w === 'r') ? '拿著球' : '等對方發球'}）`;
        ok(m.min > 0.002 && m.avg > 0.007, `${who}站著等：每 0.15 秒身體平均動 ${cm(m.avg)} 公分（最少 ${cm(m.min)}），看得出是活的`);
        ok(Math.max(...turns) < 4.2 && jerk < 0.3, `${who}不像在發抖：每秒換方向最多 ${Math.max(...turns).toFixed(1)} 次，最快每秒 ${cm(jerk)} 公分`);
        ok(most(K, (q) => at(q.blade)) < 0.0005 && most(K, (q) => at(q.ankL)) + most(K, (q) => at(q.ankR)) < 0.0005, `${who}待機只動身體：球拍動 ${cm(most(K, (q) => at(q.blade)))}、腳動 ${cm(most(K, (q) => at(q.ankL)) + most(K, (q) => at(q.ankR)))} 公分`);
      }
      const sync = ['x', 'y'].map((k) => Math.abs(corr(A.p.map((q) => q.hip[k]), A.r.map((q) => q.hip[k]))));
      ok(Math.max(...sync) < 0.5, `${tag}：兩個人的節奏錯開（左右、上下的相關 ${sync.map((v) => v.toFixed(2)).join('、')}，1 是一模一樣）`);
      const C = wait('r', Object.assign({ calm: true }, o));
      ok(['p', 'r'].every((w) => most(C[w], (q) => at(q.hip)) < 1e-6 && most(C[w], mid) < 1e-6), `${tag}：「減少動態效果」時不動`);
    }
    for (const w of ['p', 'r']) for (const id of ['win', 'lose']) { // 得分、失分後 1.5 秒
      const m = MO.create(id, w), g = m.game, S = stage(g, { show: 'classic' }), K = [];
      for (let i = 0; i < 60 * 12; i++) { m.step(DT); E.update(g, DT); S.pose(DT); m.look(null); if (m.loop === 1 && m.since !== null && m.since >= 0 && K.length < 91) K.push(S[w]); }
      const v = move(K);
      ok(K.length === 91 && v.min > 0.002, `${names[w]}${id === 'win' ? '得分' : '失分'}後 1.5 秒拍 10 格，每一格都跟前一格不一樣（最少動 ${cm(v.min)} 公分）`);
    }
  }
  // ---- 2. 分腿墊步：對方擊球時輕跳一下，落地時膝蓋彎下 ----
  {
    const off = { patch: (c) => c.replace(/(const LIFE = \{[\s\S]*?\n {2}\};)/, '$1 Object.assign(LIFE, { hop: 0 });') }; // 不跳：拿來比較
    const play = (d, sd, o) => { // 打 40 秒，每一格記下身體、腳、球拍
      const rng = rand(sd), g = E.createGame(d, { rng }), bot = BOT.create({ rng, mix: { smash: 0.1, chop: 0.05, loop: 0.3, far: 0.15 } }), S = stage(g, o), out = [];
      for (let i = 0; i < 60 * 40 && g.phase !== 'over'; i++) {
        if (g.phase === 'serveWait' && g.server === 'p') E.serve(g);
        bot.step(g, DT); E.update(g, DT); S.pose(DT); const f = { hit: S.hits.map((e) => e.who), phase: g.phase };
        for (const w of ['p', 'r']) { const b = (w === 'p' ? g.pad : S.rig).body, F = S.feet(w); f[w] = { y: S[w].hip.y, blade: at(S[w].blade), up: [F.L.k < 1, F.R.k < 1], v: Math.hypot(b.vx, b.vz) }; }
        out.push(f);
      }
      return out;
    };
    const med = (a) => a.slice().sort((x, y) => x - y)[a.length >> 1];
    for (const calm of [false, true]) for (const w of ['p', 'r']) {
      const foe = w === 'p' ? 'r' : 'p', lift = [], sink = [], moved = []; let n = 0, good = 0, same = true;
      for (const [d, sd] of [['normal', 21], ['hard', 22], ['expert', 23]]) {
        const A = play(d, sd, { calm }), B = play(d, sd, Object.assign({ calm }, off));
        A.forEach((f, i) => { const a = f[w].blade, b = B[i][w].blade; moved.push(dist(a, b)); if (String(f[w].up) !== String(B[i][w].up)) same = false; });
        A.forEach((f, i) => {
          if (!f.hit.includes(foe) || i < 20 || i + 30 >= A.length || A[i + 15].phase !== 'rally' || f[w].v > 1.2) return; // 正在跑就不用跳
          n++;
          let j0 = -5; while (j0 <= 8 && !(A[i + j0][w].up[0] && A[i + j0][w].up[1])) j0++; // 兩隻腳都離地
          const lands = (k) => { for (let j = j0; j <= 19; j++) if (!A[i + j][w].up[k]) return true; return false; }; // 落地後可以馬上再跨出去
          if (j0 <= 8 && lands(0) && lands(1)) good++;
          const dy = (j) => A[i + j][w].y - B[i + j][w].y; lift.push(Math.max(...[0, 2, 4, 6].map(dy))); sink.push(Math.min(...[12, 15, 18, 21, 24].map(dy)));
        });
      }
      if (calm) ok(n > 20 && same && Math.max(...lift.map(Math.abs), ...sink.map(Math.abs)) < 1e-6, `${names[w]}「減少動態效果」時不跳`);
      else {
        ok(n > 20 && good > n * 0.8, `${names[w]}：對方擊球前後 0.1 秒兩腳離地，0.3 秒內都落地了（${good} / ${n} 次）`);
        ok(med(lift) > 0.03 && med(sink) < -0.04, `${names[w]}：跳起來時骨盆高 ${cm(med(lift))} 公分，落地後膝蓋彎下、低 ${cm(-med(sink))} 公分`);
        ok(moved.sort((a, b) => a - b)[Math.floor(moved.length * 0.99)] < 0.002, `${names[w]}：墊步只動身體，球拍不動（99% 的時間差 ${cm(moved[Math.floor(moved.length * 0.99)])} 公分以內）`);
      }
    }
  }
  // ---- 3. 腳步：踩在地上的腳不會滑，人停下來腳也到位；近的小碎步，遠的交叉步；起步先傾、停下來煞住 ----
  {
    // 3D 畫面真的畫出來的腳掌前端在哪裡（模型站直時在腳踝前 13 公分的鞋底；腳跟離地時，踩著地的是這裡）
    const poseAt = {}, toes = (w, K) => {
      const q = poseAt[w] || (poseAt[w] = {}), M = (q.M = V.poseBones(rig, K, { look: [0, 0, 0], k: 1, st: q.st || (q.st = {}) }, q.M).M);
      return { L: V.mulPoint(M, V.ID.footL, [-R.hipX, 0, -0.13]), R: V.mulPoint(M, V.ID.footR, [R.hipX, 0, -0.13]) };
    };
    const knee = (h, k, a) => { const u = [0, 1, 2].map((i) => at(h)[i] - at(k)[i]), v = [0, 1, 2].map((i) => at(a)[i] - at(k)[i]); return Math.acos((u[0] * v[0] + u[1] * v[1] + u[2] * v[2]) / Math.hypot(...u) / Math.hypot(...v)) * 180 / Math.PI; };
    const q = (a, p) => a.slice().sort((x, y) => x - y)[Math.floor((a.length - 1) * p)];
    // 真的打幾局，每一格看踩著的那隻腳
    for (const [o, tag] of [[{}, ''], [{ calm: true }, '（減少動態效果）']]) {
      const slip = { p: [], r: [] }, bends = { p: [], r: [] }, air = { p: 0, r: 0 }, reach = { p: 0, r: 0 }, down = { p: 0, r: 0 };
      for (const [d, sd] of [['normal', 3], ['expert', 5], ['hard', 11]]) {
        const rng = rand(sd), g = E.createGame(d, { rng }), bot = BOT.create({ rng, mix: { smash: 0.12, chop: 0.06, loop: 0.35, far: 0.25 } }), S = stage(g, o), was = {};
        for (let i = 0; i < 60 * 50 && g.phase !== 'over'; i++) {
          if (g.phase === 'serveWait' && g.server === 'p') E.serve(g);
          bot.step(g, DT); E.update(g, DT); S.pose(DT);
          for (const w of ['p', 'r']) {
            const K = S[w], F = S.feet(w), T = toes(w + d + (o.calm ? 1 : 0), K), old = was[w];
            for (const k of ['L', 'R']) {
              const on = F[k].k === undefined ? F[k].t0 < 0 : F[k].k >= 1; // 踩在地上
              if (on) { down[w]++; if (old && old.on[k]) slip[w].push(Math.hypot(T[k][0] - old.T[k][0], T[k][2] - old.T[k][2])); if (Math.abs(T[k][1] - E.FLOOR) > 0.01) air[w]++; }
              bends[w].push(knee(K['hip' + k], K['knee' + k], K['ank' + k]));
            }
            was[w] = { T, on: { L: F.L.k === undefined ? F.L.t0 < 0 : F.L.k >= 1, R: F.R.k === undefined ? F.R.t0 < 0 : F.R.k >= 1 } };
          }
        }
      }
      for (const w of ['p', 'r']) {
        ok(slip[w].length > 5000 && q(slip[w], 0.999) < 0.002 && Math.max(...slip[w]) < 0.01, `${names[w]}${tag}打三局：腳踩在地上時不會滑（每格最多 ${(Math.max(...slip[w]) * 1000).toFixed(1)} 公釐，99.9% 在 ${(q(slip[w], 0.999) * 1000).toFixed(1)} 公釐以內）`);
        ok(air[w] < down[w] * 0.002, `${names[w]}${tag}踩著的腳，腳尖貼在地上（${air[w]} / ${down[w]} 格沒有）`);
        ok(q(bends[w], 0.999) < 172 && q(bends[w], 0.98) < 160, `${names[w]}${tag}跑起來膝蓋還是彎的：98% 在 ${q(bends[w], 0.98).toFixed(0)} 度以內，最直 ${Math.max(...bends[w]).toFixed(0)} 度（180 是打直）`);
      }
    }
    // 手指花 0.3 秒把球拍從 [x, z] 滑到另一個 [x, z]，停住
    const run = ([x0, z0], [x1, z1], o) => {
      const g = E.createGame('normal', { first: 'r', rng: rand(4) }), S = stage(g, o), out = []; g.timer = 1e9; g.pad.x = x0; g.pad.z = z0;
      for (let i = 0; i < 60 * 3.5; i++) {
        const k = clampTo((i / 60 - 1.5) / 0.3, 0, 1), e = k * k * (3 - 2 * k);
        g.pad.tx = x0 + (x1 - x0) * e; g.pad.tz = z0 + (z1 - z0) * e;
        E.update(g, DT); S.pose(DT); const F = S.feet('p'), b = g.pad.body, on = (f) => (f.k === undefined ? f.t0 < 0 : f.k >= 1);
        out.push({ t: i / 60 - 1.5, K: S.p, v: Math.hypot(b.vx, b.vz), x: S.p.hip.x, z: S.p.hip.z, L: on(F.L), R: on(F.R) });
      }
      return out;
    };
    const Z = E.PAD.restZ, stiff = { patch: (c) => c.replace(/(const LIFE = \{[\s\S]*?\n {2}\};)/, '$1 Object.assign(LIFE, { roll: 0, pitch: 0 });') }; // stiff：上身不傾，拿來比較
    for (const [name, from, to, cross] of [['往右一小步', [0.3, Z], [0.55, Z], false], ['往左一小步', [0.55, Z], [0.3, Z], false], ['往右', [-0.6, Z], [0.6, Z], false], ['往左', [0.6, Z], [-0.6, Z], false],
      ['往右跑到底', [-1.15, Z], [1.15, Z], true], ['往左跑到底', [1.15, Z], [-1.15, Z], true], ['退台', [0.3, Z], [0.3, 2.9], null], ['從遠台回來', [0.3, 2.9], [0.3, Z], null]]) {
      const A = run(from, to), flat = run(from, to, stiff), end = A[A.length - 1], i0 = A.findIndex((a) => a.t > 0 && a.v > 0.1), stop = A.findIndex((a, i) => i > i0 + 5 && a.v < 0.15), T = A[stop].t, d = Math.sign(to[0] - from[0]);
      const gone = Math.hypot(end.x - A[i0].x, end.z - A[i0].z), foot = (a, k) => [a.K['ank' + k].x, a.K['ank' + k].z], off = (a, k) => Math.hypot(foot(a, k)[0] - foot(end, k)[0], foot(a, k)[1] - foot(end, k)[1]);
      const done = A.findIndex((a, i) => i > i0 && A.slice(i).every((b) => b.L && b.R && off(b, 'L') < 0.03 && off(b, 'R') < 0.03));
      ok(done >= 0 && A[done].t - T < 0.3, `${name}（身體走 ${gone.toFixed(2)} 公尺）：停下來後 ${done < 0 ? '一直沒有' : Math.max(0, A[done].t - T).toFixed(2) + ' 秒'}收回站位`);
      const first = A.findIndex((a, i) => i > 60 && a.t > -0.01 && (!a.L || !a.R)), slid = first < 0 ? 9 : Math.hypot(A[first].x - A[i0 - 1].x, A[first].z - A[i0 - 1].z);
      ok(slid < 0.06, `${name}：身體才滑 ${cm(slid)} 公分，腳就出去了`);
      if (cross === null) continue;
      const over = Math.max(...A.slice(i0).map((a) => Math.max((foot(a, 'L')[0] - foot(end, 'L')[0]) * d, (foot(a, 'R')[0] - foot(end, 'R')[0]) * d)));
      ok(over < 0.06, `${name}：腳沒有跨過頭再收回來（最多超出 ${cm(over)} 公分）`);
      // 交叉：後面那隻腳落地的地方，超過前腳原本踩的地方
      const back = d > 0 ? 'L' : 'R', front = d > 0 ? 'R' : 'L', swap = A.some((a, i) => i > i0 && a[back] && !A[i - 1][back] && (foot(a, back)[0] - foot(A.slice(0, i).filter((b) => b[front]).pop(), front)[0]) * d > 0), steps = ['L', 'R'].map((k) => A.slice(1).filter((a, i) => !a[k] && A[i][k] && a.t > 0).length);
      ok(swap === cross, `${name}：${cross ? '用交叉步，後面那隻腳跨到前面' : '不用交叉步，兩隻腳沒有交叉'}（左腳 ${steps[0]} 步、右腳 ${steps[1]} 步）`);
      const tilt = A.map((a, i) => (mid(a.K)[0] - mid(flat[i].K)[0]) * d), go = Math.max(...tilt.slice(i0, stop)), brake = -Math.min(...tilt.slice(i0 + 6, stop + 20));
      if (!/一小步/.test(name)) ok(go > 0.04 && brake > 0.025 && tilt.indexOf(go) < tilt.indexOf(-brake), `${name}：起步時上身先往前傾 ${cm(go)} 公分，停下來時往回煞 ${cm(brake)} 公分`);
    }
  }
  // ---- 站得穩：擊球和等發球時重心要在腳上面，超過前腳的腳尖看起來會像快往前倒 ----
  { // 重心照人體各段的重量算（Dempster：頭頸 8%、軀幹 50%、手臂各 5%、大腿各 10%、小腿加腳各 6%）；腳尖在腳踝前面約 17 公分
    const PARTS = [[(K) => K.head, 8], [(K) => between(K.hip, between(K.shL, K.shR, 0.5), 0.45), 50], [(K) => between(K.shL, K.elL, 0.45), 2.7], [(K) => between(K.shR, K.elR, 0.45), 2.7], [(K) => between(K.elL, K.handL, 0.6), 2.3], [(K) => between(K.elR, K.handR, 0.6), 2.5], [(K) => between(K.hipL, K.kneeL, 0.43), 10], [(K) => between(K.hipR, K.kneeR, 0.43), 10], [(K) => between(K.kneeL, K.ankL, 0.5), 6], [(K) => between(K.kneeR, K.ankR, 0.5), 6]];
    const between = (a, b, t) => ({ x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, z: a.z + (b.z - a.z) * t }), sum = PARTS.reduce((t, x) => t + x[1], 0);
    const com = (K) => PARTS.reduce((t, x) => t + x[0](K).z * x[1], 0) / sum, R = {}, ahead = {};
    const over = (K, s0) => s0 * (Math.min(s0 * K.ankL.z, s0 * K.ankR.z) * s0 - com(K)) - 0.17; // 超過前腳腳尖幾公尺
    for (const [d, sd] of [['normal', 21], ['hard', 22], ['expert', 23]]) {
      const rng = rand(sd), g = E.createGame(d, { rng }), bot = BOT.create({ rng, mix: { smash: 0.1, chop: 0.05, loop: 0.3, far: 0.15 } }), S = stage(g);
      for (let i = 0; i < 60 * 40 && g.phase !== 'over'; i++) {
        if (g.phase === 'serveWait' && g.server === 'p') E.serve(g);
        bot.step(g, DT); E.update(g, DT); S.pose(DT);
        for (const w of ['p', 'r']) { const K = S[w], hit = S.hits.some((e) => e.who === w), k = hit ? names[w] + (K.fh ? '正手擊球' : '反手擊球') : g.phase === 'serveWait' ? names[w] + '等發球' : null; const s0 = w === 'p' ? 1 : -1; if (k) { (R[k] = R[k] || []).push(over(K, s0)); (ahead[k] = ahead[k] || []).push(s0 * ((K.ankL.z + K.ankR.z) / 2 - com(K)) * 100); } }
      }
    }
    const bad = Object.keys(R).map((k) => [k, Math.round(100 * R[k].filter((x) => x > 0).length / R[k].length)]);
    ok(bad.length === 6 && bad.every((x) => x[1] <= 12), `擊球和等發球時重心在腳上面，不會像快往前倒（重心超過前腳腳尖的比例：${bad.map((x) => x[0] + ' ' + x[1] + '%').join('、')}）`);
    // 真人（同一種算法）：重心在兩隻腳踝中間的前面 6 公分，中間一半的人是 1～14 公分
    const mid = Object.keys(ahead).map((k) => [k, ahead[k].sort((x, y) => x - y)[ahead[k].length >> 1]]);
    ok(mid.length === 6 && mid.every((x) => x[1] >= 1 && x[1] <= 14), `重心在腳踝前面多遠跟真人一樣（1～14 公分）：${mid.map((x) => x[0] + ' ' + x[1].toFixed(0)).join('、')}`);
  }
  // ---- 4. 還原：收拍後身體先多過頭一點再穩住，不是等速滑回去；球拍照樣回到手指的位置 ----
  {
    const plain = { patch: (c) => c.replace(/(const LIFE = \{[\s\S]*?\n {2}\};)/, '$1 Object.assign(LIFE, { back: null });') }; // 直接滑回去：拿來比較
    const swing = (id, w, o) => { // 第 1 輪擊球後每一格：[秒, 姿勢]
      const m = MO.create(id, w), g = m.game, S = stage(g, o), out = [], run = g.diff.rSpeed;
      for (let i = 0; i < 60 * 9; i++) { g.diff.rSpeed = m.since === null ? run : 0; m.step(DT); // R-11 打完先站著，才看得出是身體在晃
        E.update(g, DT); S.pose(DT); m.look(null); if (m.loop === 1 && m.since !== null) out.push([m.since, S[w]]); }
      return out;
    };
    for (const w of ['p', 'r']) for (const [id, name] of [['fh', '正手'], ['bh', '反手']]) {
      const s0 = w === 'p' ? 1 : -1, turn = (K) => Math.atan2(s0 * (K.shR.z - K.shL.z), s0 * (K.shR.x - K.shL.x)) * 180 / Math.PI, arm = (K) => -s0 * (K.handL.z - K.neck.z) * 100;
      const A = swing(id, w), B = swing(id, w, plain), C = swing(id, w, { calm: true }), when = (X, t) => X.find((a) => a[0] >= t)[1];
      const back = (X, f) => { const end = f(when(X, 1.5)), full = f(when(X, 0.2)) - end, over = Math.max(...X.filter((a) => a[0] > 0.3 && a[0] < 1.4).map((a) => (f(a[1]) - end) / -full)), left = Math.max(...X.filter((a) => a[0] > 1.15 && a[0] < 1.5).map((a) => Math.abs((f(a[1]) - end) / full))); return { full, over, left }; };
      const t = back(A, turn), h = back(A, arm), c = back(C, turn);
      ok(t.over > 0.15 && t.over < 0.45 && t.left < 0.06 && h.over > 0.12 && h.over < 0.45, `${names[w]}${name}收拍後：肩膀轉回來時多過頭 ${(t.over * 100).toFixed(0)}%（${Math.abs(t.over * t.full).toFixed(1)} 度）、空著的手 ${(h.over * 100).toFixed(0)}%，再穩住`);
      ok(c.over < 0.04, `${names[w]}${name}「減少動態效果」時直接回到準備姿勢（過頭 ${(c.over * 100).toFixed(0)}%）`);
      const gap = Math.max(...A.map((a, i) => (a[0] < 0.01 || a[0] > 0.62 ? dist(at(a[1].blade), at(B[i][1].blade)) : 0)));
      ok(gap < 0.001, `${names[w]}${name}：擊球那一刻和回到準備姿勢後，球拍的位置沒有跟著晃（差 ${cm(gap)} 公分）`);
    }
  }
  // ---- 5. 視線：球過來時跟著球，打出去後抬頭看對手。揮拍時頭要跟真人一樣穩（量比賽影片：頭朝右約 20 度、低頭約 17 度，剩下的角度是眼睛在看），不會被身體帶著甩 ----
  {
    const D = 180 / Math.PI, q = (a, p) => a.slice().sort((x, y) => x - y)[Math.floor((a.length - 1) * p)];
    for (const w of ['p', 'r']) {
      const foe = w === 'p' ? 'r' : 'p', s0 = w === 'p' ? 1 : -1, come = [], away = [], side = [], low = [], fast = [];
      const to = (from, t) => { const v = [(t[0] - from[0]) * s0, t[1] - from[1], (from[2] - t[2]) * s0]; return [Math.atan2(v[0], v[2]) * D, Math.asin(v[1] / Math.hypot(...v)) * D]; }; // [往自己的右邊幾度, 往上幾度]，正對球桌是 0
      for (const [d, sd] of [['normal', 21], ['hard', 22], ['expert', 23]]) {
        const rng = rand(sd), g = E.createGame(d, { rng }), bot = BOT.create({ rng, mix: { smash: 0.1, chop: 0.05, loop: 0.3, far: 0.15 } }), S = stage(g), st = {}, last = { p: -99, r: -99 }, log = [];
        for (let i = 0; i < 60 * 40 && g.phase !== 'over'; i++) {
          if (g.phase === 'serveWait' && g.server === 'p') E.serve(g);
          bot.step(g, DT); E.update(g, DT); S.pose(DT); for (const e of S.hits) last[e.who] = i;
          const K = S[w], b = g.ball, ball = [b.x, b.y, b.z], G = S.GAZE || { yaw: 50, tilt: 14, rate: 10 };
          const { M } = V.poseBones(rig, K, { look: K.look ? at(K.look) : ball, hb: K.hb, hold: K.hold, st, k: 1 - Math.exp(-DT * G.rate), yaw: G.yaw, tilt: G.tilt, down: G.down });
          const face = to(V.mulPoint(M, V.ID.head, [0, 1.6, 0]), V.mulPoint(M, V.ID.head, [0, 1.6, -1])), b2 = to(at(K.head), ball), him = to(at(K.head), at(S[foe].neck)); // 鼻子朝哪裡、球在哪裡、對手在哪裡
          log.push([face[0], last[w] === i && K.fh, face[1]]);
          if (g.phase !== 'rally' && g.phase !== 'serve') continue;
          if (g.hitter === foe && (i - last[foe]) * DT > 0.15 && (K.head.z - b.z) * s0 > 0.6) come.push(Math.abs(face[0] - b2[0])); // 球到身邊（不到 0.6 公尺）時只剩眼睛跟
          else if (g.hitter === w && (i - last[w]) * DT > 0.35) away.push(Math.abs(face[0] - him[0]));
        }
        log.forEach((x, i) => { if (!x[1] || i < 20 || i + 20 > log.length) return; side.push(x[0]); low.push(-x[2]); fast.push(Math.max(...log.slice(i - 18, i + 19).map((y, j) => Math.abs(y[0] - log[i - 19 + j][0]) / DT))); });
      }
      ok(side.length > 25 && q(side, 0.5) > 12 && q(side, 0.5) < 35 && q(low, 0.5) > 9 && q(low, 0.5) < 24, `${names[w]}正手擊球那一刻：頭朝右 ${q(side, 0.5).toFixed(0)} 度、低頭 ${q(low, 0.5).toFixed(0)} 度（真人中間一半 12～54、9～24）`);
      ok(q(fast, 0.5) < 220 && q(fast, 0.9) < 350, `${names[w]}揮正手時頭不會被身體帶著甩：擊球前後 0.3 秒最快每秒轉 ${q(fast, 0.5).toFixed(0)} 度（真人約 350）`);
      ok(q(come, 0.5) < 5 && q(come, 0.9) < 14, `${names[w]}球飛過來時頭跟著球：一半的時間差 ${q(come, 0.5).toFixed(0)} 度以內，90% 在 ${q(come, 0.9).toFixed(0)} 度以內（眼睛補剩下的）`);
      ok(q(away, 0.5) < 4 && q(away, 0.9) < 10, `${names[w]}打出去後看著對手：一半的時間差 ${q(away, 0.5).toFixed(0)} 度以內，90% 在 ${q(away, 0.9).toFixed(0)} 度以內`);
    }
    // 眼睛要往球的那一邊轉。臉的圖是從正面看的，圖的右邊是自己的左手邊
    const g = E.createGame('normal', { rng: rand(3) }), S = stage(g), eyes = (x) => {
      Object.assign(g, { phase: 'rally', hitter: 'p' }); const out = {};
      for (let i = 0; i < 40; i++) { Object.assign(g.ball, { x: g.robot.x + x, y: 0.2, z: g.robot.z + 1, vx: 0, vy: 0, vz: -4 }); S.pose(DT); }
      const K = S.r; out.flat = K.glance; out.deep = V.poseBones(rig, K, { look: at(K.look), yaw: 30 }).look; return out;
    }, l = eyes(-1.2), r = eyes(1.2);
    ok(l.flat < -1 && l.deep < -0.5 && r.flat > 1 && r.deep > 0.5, `R-11 的眼睛往球那邊轉：球在畫面左邊時往左 ${(-l.flat).toFixed(1)}（3D ${(-l.deep).toFixed(1)}）公分，在右邊時往右 ${r.flat.toFixed(1)}（3D ${r.deep.toFixed(1)}）公分`);
  }
  // ---- 6. 正手收拍：手肘彎著、手收在胸口前面（量比賽影片 63 球，範圍是中間一半的人），拍面往下蓋、不會翻來翻去 ----
  {
    const REAL = { 0.15: { front: [12, 33], low: [13, 40] }, 0.27: { front: [7, 30], low: [17, 44] } }; // 擊球後幾秒（收拍到底那一段）：手在右肩前面、比耳朵低幾公分
    const BEND = [49, 130]; // 手肘彎幾度：從側面看，模型算出來是 49～90，用手臂長度推是 107～130
    const bendOf = (K) => { const u = [0, 1, 2].map((i) => at(K.shR)[i] - at(K.elR)[i]), v = [0, 1, 2].map((i) => at(K.handR)[i] - at(K.elR)[i]); return 180 - Math.acos(u.reduce((t, x, i) => t + x * v[i], 0) / Math.hypot(...u) / Math.hypot(...v)) * 180 / Math.PI; };
    const med = (a) => a.sort((x, y) => x - y)[a.length >> 1], R = {}, turn = { p: 0, r: 0 }, cover = { p: [], r: [] };
    for (const [d, sd] of [['normal', 21], ['hard', 22], ['expert', 23]]) {
      const rng = rand(sd), g = E.createGame(d, { rng }), bot = BOT.create({ rng, mix: { smash: 0.05, chop: 0.05, loop: 0.4, far: 0.15 } }), S = stage(g), last = { p: null, r: null };
      for (let i = 0; i < 60 * 50 && g.phase !== 'over'; i++) {
        if (g.phase === 'serveWait' && g.server === 'p') E.serve(g);
        bot.step(g, DT); E.update(g, DT); S.pose(DT);
        for (const w of ['p', 'r']) {
          const K = S[w], s0 = w === 'p' ? 1 : -1, hit = S.hits.find((e) => e.who === w), f = at(K.dirs.face);
          if (hit) last[w] = K.fh && (hit.type === 'drive' || hit.type === 'loop') ? { i, f } : null;
          const a = last[w]; if (!a || i - a.i > 30) continue;
          turn[w] = Math.max(turn[w], Math.acos(Math.min(1, f.reduce((t, x, j) => t + x * a.f[j], 0))) * 180 / Math.PI); a.f = f;
          if (i - a.i === 12) cover[w].push(f[1]);
          for (const t of [0.15, 0.27]) if (i - a.i === Math.round(t * 60)) (R[w + t] = R[w + t] || []).push([-s0 * (K.handR.z - K.shR.z) * 100, (K.head.y - 0.01 - K.handR.y) * 100, bendOf(K)]);
        }
      }
    }
    for (const w of ['p', 'r']) {
      const m = [0.15, 0.27].map((t) => [t, [0, 1, 2].map((j) => med((R[w + t] || [[NaN, NaN, NaN]]).map((x) => x[j])))]), inside = (v, r) => v >= r[0] && v <= r[1];
      ok(cover[w].length > 25 && m.every(([t, v]) => inside(v[0], REAL[t].front) && inside(v[1], REAL[t].low) && inside(v[2], BEND)), `${names[w]}正手拉收拍像真人（${cover[w].length} 球）：${m.map(([t, v]) => `${t} 秒後手在肩膀前面 ${v[0].toFixed(0)} 公分（${REAL[t].front.join('～')}）、比耳朵低 ${v[1].toFixed(0)}（${REAL[t].low.join('～')}）、手肘彎 ${v[2].toFixed(0)} 度`).join('；')}`);
      ok(turn[w] < 30 && inside(-Math.asin(med(cover[w])) * 180 / Math.PI, [35, 65]), `${names[w]}收拍時拍面往前下方蓋（朝下 ${(-Math.asin(med(cover[w])) * 180 / Math.PI).toFixed(0)} 度），順順地轉過去（一格最多轉 ${turn[w].toFixed(0)} 度）`);
    }
    // 2D 的球拍只畫看得到的那一面：打完到還原，紅黑面不能閃來閃去（每一種球都一樣）
    const src3 = (html.match(/(?: {2}const bladeSide = .*\n)? {2}function drawBlade\([\s\S]*?\n {2}\}\n/) || [])[0];
    const blade2 = src3 && new Function('ctx', 'proj', 'cam', 'PL', 'vlerp', 'vnorm', 'vsub', 'vdot', src3 + '\nreturn drawBlade;');
    for (const w of ['p', 'r']) {
      const flips = []; let n = 0;
      for (const [d, sd] of [['normal', 21], ['hard', 22], ['expert', 23]]) {
        const sub = (a, b) => ({ x: a.x - b.x, y: a.y - b.y, z: a.z - b.z }), dot = (a, b) => a.x * b.x + a.y * b.y + a.z * b.z, unit = (a) => { const l = Math.hypot(a.x, a.y, a.z) || 1; return { x: a.x / l, y: a.y / l, z: a.z / l }; };
        const cam = { x: 0, y: 2.5, z: 5.05 }, ctx = { beginPath() {}, moveTo() {}, lineTo() {}, stroke() {}, ellipse() {}, fill() { ctx.red = ctx.fillStyle === 'red'; } };
        const draw = blade2 && blade2(ctx, (x, y, z) => ({ x: x * 300 / (cam.z - z), y: -y * 300 / (cam.z - z), s: 300 / (cam.z - z) }), cam, { red: 'red', black: 'black' }, (a, b, k) => ({ x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k, z: a.z + (b.z - a.z) * k }), unit, sub, dot);
        const rng = rand(sd), g = E.createGame(d, { rng }), bot = BOT.create({ rng, mix: { smash: 0.1, chop: 0.1, loop: 0.3, far: 0.15 } }), S = stage(g, { flat: true }); let last = null;
        for (let i = 0; draw && i < 60 * 50 && g.phase !== 'over'; i++) {
          if (g.phase === 'serveWait' && g.server === 'p') E.serve(g);
          bot.step(g, DT); E.update(g, DT); S.pose(DT);
          const K = S[w]; draw(K, K.handR, w === 'p');
          if (S.hits.find((e) => e.who === w)) { last = { i, fh: K.fh, red: ctx.red, flips: 0 }; n++; flips.push(last); }
          else if (last && i - last.i < 30 && K.fh === last.fh) { if (ctx.red !== last.red) { last.flips++; last.red = ctx.red; } } else last = null;
        }
      }
      const many = flips.filter((x) => x.flips > 0).length;
      ok(n > 40 && many <= n * 0.05, `2D：${names[w]}打完到還原，球拍的紅黑面不會閃來閃去（${n} 球裡 ${many} 球換過面）`);
    }
    // 擋球、發球還是手往前送，不能跟著拉球收；扣殺跟拉球一樣，手肘彎著。哪一種都不能讓拍子掉下去
    for (const w of ['p', 'r']) for (const [id, name, least] of [['block', '擋球', 0.05], ['serve', '發球', 0.1], ['smash', '扣殺', 0.1]]) {
      const m = MO.create(id, w), g = m.game, S = stage(g); let low = 9, arm = 180;
      for (let i = 0; i < 60 * 8; i++) { m.step(DT); E.update(g, DT); if (m.type) for (const e of g.events) if (e.kind === 'hit' && e.who === w) e.type = m.type; S.pose(DT); m.look(null); if (m.loop !== 1 || m.since === null) continue; if (m.since < 0.4) low = Math.min(low, S[w].blade.y); if (m.since > 0.14 && m.since < 0.28) arm = Math.min(arm, bendOf(S[w])); }
      ok(low > least, `${names[w]}${name}收拍時拍子不會掉下去（最低在桌面上 ${cm(low)} 公分）`);
      if (id === 'smash') ok(arm >= BEND[0], `${names[w]}扣殺收拍時手肘彎著，不是整隻手往前推直（手肘至少彎 ${arm.toFixed(0)} 度，真人 ${BEND.join('～')}）`);
    }
  }
})();
// ---------------- 8. 每個人自己的身體（models/vroid.py）：手腕、接縫、裙子、會動的臉 ----------------
// 球拍的位置由遊戲決定，每個人都一模一樣；手腕、前臂、裙子、表情照自己的骨架算
console.log('\n每個人自己的身體');
(() => {
  const E = require('./engine.js'), BOT = require('./bot.js'), O = V.OWN, heroes = people.filter((p) => p[2] && p[2].rig && packs[p[0]][p[0] + '.face']), vr = read('models/vroid.py');
  const names = vr.match(/^(TWR.*) = range\((\d+), (\d+)\)/m) || ['', '', 0, 0], sk = vr.match(/^SK0, SKN = (\d+), (\d+)/m) || [];
  ok(names[1].split(', ').every((n, i) => O[n] === +names[2] + i) && +names[3] === O.SK0 && +sk[1] === O.SK0 && +sk[2] === O.SKN, '手腕、袖子、裙子的骨頭編號跟 models/vroid.py 一樣');
  if (!heroes.length) return;
  // 真的打兩局，收集 R-11 的姿勢（揮拍、腳步、得分失分的演出都有）
  const copy = (v) => (Array.isArray(v) ? v.map(copy) : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, copy(x)])) : v);
  const src = (html.match(/ {2}const v3 = [\s\S]*? {2}function playerPose\(p, now\) \{[\s\S]*?\n {2}\}\n/) || [])[0], Ks = [];
  for (const [d, sd] of [['normal', 21], ['expert', 23]]) {
    const rng = rand(sd), g = E.createGame(d, { rng }), bot = BOT.create({ rng, mix: { smash: 0.15, chop: 0.15, loop: 0.3, far: 0.3 } }), cheer = CH.create(), rigR = { x: 0, y: 0.2, z: g.robot.z, swing: 0, body: null };
    const P = new Function('E', 'game', 'reduced', 'isLocalPvp', 'isPvp', 'clamp', 'FLOOR', 'HX', 'HZ', 'cheer', src + '\nreturn { playerPose, lastStroke, FOLLOW };')(E, g, false, () => false, () => false, (v, a, b) => (v < a ? a : v > b ? b : v), E.FLOOR, E.HX, E.HZ, cheer);
    for (let i = 0; i < 60 * 45 && g.phase !== 'over'; i++) {
      if (g.phase === 'serveWait' && g.server === 'p') E.serve(g);
      bot.step(g, 1 / 60); E.update(g, 1 / 60);
      for (const e of g.events) { if (e.kind === 'hit') P.lastStroke[e.who] = P.FOLLOW[e.type] ? e.type : 'drive'; if (e.kind === 'point') cheer.point(e, { p: 'player', r: 'classic' }); }
      g.events.length = 0; Object.assign(rigR, { x: g.robot.x, y: g.robot.y, z: g.robot.z, swing: g.robot.swing }); E.updateBody(rigR, 1 / 60);
      Ks.push(copy(P.playerPose(rigR, i * 1000 / 60)));
    }
  }
  // 每個人自己的得分、失分動作（舉手、張開手），從頭演到尾
  const shows = (id, who) => {
    const out = [], g = E.createGame('normal', { rng: rand(3) }), cheer = CH.create(), rigR = { x: 0, y: 0.2, z: g.robot.z, swing: 0, body: null }, me = who === 'p' ? g.pad : rigR;
    const { playerPose } = new Function('E', 'game', 'reduced', 'isLocalPvp', 'isPvp', 'clamp', 'FLOOR', 'HX', 'HZ', 'cheer', src + '\nreturn { playerPose };')(E, g, false, () => false, () => false, (v, a, b) => (v < a ? a : v > b ? b : v), E.FLOOR, E.HX, E.HZ, cheer);
    E.updateBody(rigR, 1 / 60); g.phase = 'dead';
    for (const kind of Object.keys(CH.SHOWS[id])) { cheer.start(who, id, kind, 0); for (let i = 0; i < 110; i++) { const K = playerPose(me, out.length * 100 + i * 1000 / 60); if (!(i % 5)) out.push(copy(K)); } }
    return out;
  };
  const D = 180 / Math.PI, dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], acos = (c) => Math.acos(Math.max(-1, Math.min(1, c))) * D, L = (a) => [-a[0], a[1], a[2]], X = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  const opts = (K, st) => ({ look: [K.look.x, K.look.y, K.look.z], hb: K.hb, hold: K.hold, eye: [0, 2.9, 4.9], st, k: 0.15, yaw: 30 });
  // 裙子上有沒有被腿穿破的洞：從前面（yaw 度）看過去，皮膚的上面和下面都是裙子。回傳幾平方公分
  const peek = (m) => {
    const w = (i, f) => [0, 1, 2, 3].reduce((s, k) => s + (f(m.bone[i * 4 + k]) ? m.wt[i * 4 + k] / 255 : 0), 0), legs = ['thighR', 'thighL', 'shinR', 'shinL'].map((b) => V.ID[b]), C = 0.005, NX = 220, NY = 180, near = new Float64Array(NX * NY), hit = new Uint8Array(NX * NY), q = new Float64Array(m.n * 3);
    const kind = Array.from({ length: m.n }, (_, i) => (w(i, (b) => b >= O.SK0 && b < O.SK0 + O.SKN) > 0.02 ? 1 : m.colors[m.pal[i] & 31][2] === 1 && w(i, (b) => legs.includes(b)) > 0.5 ? 2 : 0)), tris = [];
    for (let t = 0; t < m.t; t++) { const v = [0, 1, 2].map((k) => m.idx[t * 3 + k]); if (kind[v[0]] && v.every((i) => kind[i] === kind[v[0]])) tris.push(v); }
    const used = [...new Set(tris.flat())].map((i) => [i, [0, 1, 2].map((k) => m.min[k] + m.pos[i * 3 + k] / 65535 * m.size[k]), [0, 1, 2, 3].filter((k) => m.wt[i * 4 + k]).map((k) => [m.bone[i * 4 + k], m.wt[i * 4 + k] / 255])]);
    return (M, K, yaw) => {
      const c = Math.cos(yaw / D), s = Math.sin(yaw / D); near.fill(-9); hit.fill(0);
      for (const [i, p, bones] of used) { const a = [0, 0, 0]; for (const [b, k] of bones) { const r = V.mulPoint(M, b, p); for (let j = 0; j < 3; j++) a[j] += r[j] * k; } const x = a[0] - K.hip.x, z = a[2] - K.hip.z, far = s * x + c * z; q[i * 3] = (c * x - s * z) / C + NX / 2; q[i * 3 + 1] = ((a[1] + 0.11) * 0.978 - far * 0.208) / C + NY / 2; q[i * 3 + 2] = far * 0.978 + a[1] * 0.208; }
      for (const [a, b, d] of tris) {
        const ax = q[a * 3], ay = q[a * 3 + 1], bx = q[b * 3] - ax, by = q[b * 3 + 1] - ay, dx = q[d * 3] - ax, dy = q[d * 3 + 1] - ay, A = bx * dy - dx * by; if (Math.abs(A) < 1e-9) continue;
        for (let y = Math.max(0, Math.ceil(ay + Math.min(0, by, dy) - 0.5)); y <= Math.min(NY - 1, ay + Math.max(0, by, dy) - 0.5); y++) for (let x = Math.max(0, Math.ceil(ax + Math.min(0, bx, dx) - 0.5)); x <= Math.min(NX - 1, ax + Math.max(0, bx, dx) - 0.5); x++) {
          const px = x + 0.5 - ax, py = y + 0.5 - ay, u = (px * dy - dx * py) / A, v = (bx * py - px * by) / A; if (u < 0 || v < 0 || u + v > 1) continue;
          const z = q[a * 3 + 2] * (1 - u - v) + q[b * 3 + 2] * u + q[d * 3 + 2] * v, g = y * NX + x; if (z > near[g]) { near[g] = z; hit[g] = kind[a]; }
        }
      }
      let n = 0;
      for (let x = 0; x < NX; x++) for (let y = 1; y < NY - 1; y++) { const g = y * NX + x; if (hit[g] !== 2) continue; let below = false, above = false; for (let j = 1; j <= 20 && j <= y; j++) if (hit[g - j * NX] === 1 && near[g - j * NX] > near[g] - 0.03) below = true; for (let j = 1; j <= 40 && y + j < NY; j++) if (hit[g + j * NX] === 1) above = true; if (below && above) n++; }
      return n * C * C * 1e4;
    };
  };
  for (const [id, name, m] of heroes) {
    const F = packs[id][id + '.face'], r = m.rig, own = V.ownRig(rig, r), worst = { blade: 0, gap: 0, size: 0, twist: 0, thin: 1 }; let broken = 0;
    ok(/^data:image\/webp;base64,/.test(m.tex || '') && m.uv && m.uv.length === m.n * 2 && F.uv && F.uv.length === F.n * 2, `${name}：衣服、頭髮和臉有自己的貼圖`);
    // ---- 手臂 ----
    const sides = [['R', (v) => v], ['L', L]].map(([s, c]) => {
      const B = { arm: V.ID['arm' + s], fore: V.ID['fore' + s], tw: O['TW' + s], wr: O['WR' + s], hand: s === 'R' ? V.ID.handR : O.HBL, sw: O['SW' + s] }, el = c(r.elbow), wr = c(r.wrist), ax = dirTo(el, wr), l = dist(el, wr), skin = [];
      for (let i = 0; i < m.n; i++) { // 前臂的皮膚：在第幾段（手肘 0～手腕 9）、離中心線多遠
        const w = [0, 1, 2, 3].filter((k) => m.wt[i * 4 + k]).map((k) => [m.bone[i * 4 + k], m.wt[i * 4 + k] / 255]), p = [0, 1, 2].map((k) => m.min[k] + m.pos[i * 3 + k] / 65535 * m.size[k]), t = dot(p.map((x, k) => x - el[k]), ax) / l;
        if (w.every(([b]) => b === B.fore || b === B.tw || b === B.wr || b === B.hand) && t > 0.05 && t < 0.98) skin.push({ w, p, j: Math.floor(t * 10), far: dist(p, along(el, ax, t * l)) });
      }
      return { B, sh: c(r.shoulder), el, wr, ax, skin };
    });
    ok(sides.every((s) => s.skin.length > 60), `${name}：兩隻前臂各有 ${sides.map((s) => s.skin.length).join('、')} 個頂點`);
    const sA = {}, sB = {}, hole = r.skirt ? peek(m) : null, holes = []; let nth = 0;
    for (const K of Ks) {
      const A = V.poseBones(rig, K, opts(K, sA)), { M, hand } = V.poseBones(own, K, opts(K, sB)), at = (b, p) => V.mulPoint(M, b, p), long = dist([K.handR.x, K.handR.y, K.handR.z], [K.blade.x, K.blade.y, K.blade.z]);
      if (M.some((x) => !Number.isFinite(x))) { broken++; continue; }
      worst.blade = Math.max(worst.blade, dist(along(A.hand.o, A.hand.f[0], long), along(hand.o, hand.f[0], long)));
      if (hole && !(nth++ % 18)) holes.push(Math.max(...[0, 40, -40].map((yaw) => hole(M, K, yaw))));
      for (const { B, sh, el, wr, ax, skin } of sides) {
        const a = at(B.fore, el), w = at(B.hand, wr), u = dirTo(a, w), sum = new Float64Array(10), n = new Float64Array(10);
        worst.gap = Math.max(worst.gap, dist(at(B.arm, el), a), dist(at(B.fore, wr), w), dist(at(B.wr, wr), w), dist(at(B.arm, sh), at(B.sw, sh)), dist(at(B.arm, sh), at(V.ID.chest, sh))); // 前後兩根骨頭算出來要是同一點
        for (const b of [B.arm, B.fore, B.tw, B.wr, B.sw]) for (const k of lens(M, b)) worst.size = Math.max(worst.size, Math.abs(k - 1));
        const turn = acos((X.reduce((s, e) => s + dot(V.mulDir(M, B.wr, e), V.mulDir(M, B.hand, e)), 0) - 1) / 2), bend = acos(dot(V.mulDir(M, B.wr, ax), V.mulDir(M, B.hand, ax))); worst.twist = Math.max(worst.twist, turn - bend); // 手腕的皮膚到手：只有彎，沒有扭
        for (const v of skin) { const p = [0, 0, 0]; for (const [b, k] of v.w) { const q = at(b, v.p); for (let i = 0; i < 3; i++) p[i] += q[i] * k; } const t = dot(p.map((x, i) => x - a[i]), u); sum[v.j] += dist(p, along(a, u, t)) / v.far; n[v.j]++; }
        for (let j = 0; j < 10; j++) if (n[j]) worst.thin = Math.min(worst.thin, sum[j] / n[j]);
      }
    }
    ok(!broken && worst.blade < 1e-6, `${name}：打兩局（${Ks.length} 格），拍面中心跟共用的骨架在同一個位置（差 ${(worst.blade * 1000).toFixed(1)} 公釐）`);
    ok(worst.gap < 0.002, `${name}：肩膀、手肘、手腕都接得起來（最多差 ${(worst.gap * 1000).toFixed(1)} 公釐）`);
    ok(worst.size < 0.15, `${name}：手臂沒有被拉長或壓扁（最多 ${(worst.size * 100).toFixed(1)}%）`);
    ok(worst.twist < 5, `${name}：手腕只會彎，扭轉都在前臂（手腕最多扭 ${worst.twist.toFixed(1)} 度）`);
    ok(worst.thin > 0.6, `${name}：手翻過來時前臂不會像糖果紙一樣扭細（最細的地方還有原本的 ${(worst.thin * 100).toFixed(0)}%）`);
    // ---- 上衣的接縫：袖子和身體是分開的兩塊布，同一個位置的頂點要一起動。看這個人自己的得分、失分動作（舉手、張開手）和打球的動作 ----
    {
      const torso = [V.ID.chest, V.ID.pelvis, V.ID.armR, V.ID.armL, V.ID.foreR, V.ID.foreL, O.TWR, O.TWL, O.WRR, O.WRL, O.SWR, O.SWL], cloth = (i) => [0, 2, 3, 5].includes(m.colors[m.pal[i] & 31][2]) && [0, 1, 2, 3].every((k) => !m.wt[i * 4 + k] || torso.includes(m.bone[i * 4 + k]));
      const first = new Map(), twins = []; for (let i = 0; i < m.n; i++) if (cloth(i)) { const q = [0, 1, 2].map((k) => Math.round((m.min[k] + m.pos[i * 3 + k] / 65535 * m.size[k]) * 5000)).join(); if (first.has(q)) twins.push([first.get(q), i]); else first.set(q, i); }
      let gap = 0; const st = {};
      for (const K of [...shows(id, id === 'player' ? 'p' : 'r'), ...Ks.filter((_, i) => !(i % 25))]) {
        const { M } = V.poseBones(own, K, opts(K, st)), put = (i) => { const p = [0, 1, 2].map((k) => m.min[k] + m.pos[i * 3 + k] / 65535 * m.size[k]), a = [0, 0, 0]; for (let k = 0; k < 4; k++) { const w = m.wt[i * 4 + k] / 255; if (!w) continue; const r = V.mulPoint(M, m.bone[i * 4 + k], p); for (let j = 0; j < 3; j++) a[j] += r[j] * w; } return a; };
        for (const [a, b] of twins) gap = Math.max(gap, dist(put(a), put(b)));
      }
      ok(twins.length > 100 && gap < 0.006, `${name}：舉手、揮拍時袖子和身體的接縫不會裂開（最多差 ${(gap * 1000).toFixed(1)} 公釐）`);
    }
    // ---- 上衣：不能比共用的身體鼓太多（反手引拍時手和球拍收在身體前面，會沉進去）。紮進裙頭的部分要跟著骨盆（不然彎腰時會穿出來），放在短褲外面的下襬要跟著短褲 ----
    const waist = +(read('models/outfit.py').match(/^WAIST = ([\d.]+)/m) || [])[1], chest = (i) => [0, 1, 2, 3].reduce((s, k) => s + (m.bone[i * 4 + k] === V.ID.chest ? m.wt[i * 4 + k] / 255 : 0), 0), at0 = (i, k) => m.min[k] + m.pos[i * 3 + k] / 65535 * m.size[k], body = [...Array(m.n).keys()].filter((i) => chest(i) > 0.02 && m.colors[m.pal[i] & 31][2] === 0), front = Math.max(...body.filter((i) => chest(i) > 0.5 && at0(i, 1) > 1.1 && at0(i, 1) < 1.38).map((i) => -at0(i, 2)));
    const tail = r.skirt ? waist : 0.95; ok(body.length > 200 && front < 0.115 && body.every((i) => at0(i, 1) > tail), `${name}：上衣前面只凸出 ${(front * 100).toFixed(1)} 公分，${r.skirt ? '裙頭' : '下襬'}（${tail} 公尺）以下的部分跟著骨盆和腿`);
    // ---- 裙子：腰下面一圈，第 0 片在正前面，往右手邊數 ----
    if (r.skirt) {
      ok(holes.length > 250 && Math.max(...holes) < 1, `${name}：打兩局，大腿沒有把裙子穿破（看了 ${holes.length} 格的正面和兩側，破洞最大 ${Math.max(...holes).toFixed(1)} 平方公分）`);
      const cloth = [...Array(m.n).keys()].filter((i) => m.wt[i * 4] && [0, 1, 2, 3].some((k) => m.wt[i * 4 + k] && m.bone[i * 4 + k] >= O.SK0 && m.bone[i * 4 + k] < O.SK0 + O.SKN)), low = Math.min(...cloth.map((i) => at0(i, 1)));
      const across = (y) => Math.max(...cloth.filter((i) => Math.abs(at0(i, 1) - y) < 0.035).map((i) => at0(i, 0))) * 100, [hips, mid, hem] = [0.20, 0.10, 0].map((h) => across(low + h)); // 半寬（公分）
      ok(mid - hips > 1.2 && hem - mid > 1.2, `${name}：裙子是 A 字，越往下越寬（離裙襬 20、10、0 公分的地方半寬 ${hips.toFixed(1)}、${mid.toFixed(1)}、${hem.toFixed(1)} 公分），不會像燈籠`);
      const stand = (right, left) => { // 兩條大腿朝哪裡（右手邊幾度、往前幾度），人站直面向 -z
        const K = pose([0, 0], 0, 0, 0.6, 0.1, 0); for (const [s, [x, z]] of [['R', right], ['L', left]]) { const h = K['hip' + s], d = [Math.sin(x / D), 0, -Math.sin(z / D)], q = dirTo([0, 0, 0], [d[0], -Math.sqrt(Math.max(0.01, 1 - d[0] * d[0] - d[2] * d[2])), d[2]]); K['knee' + s] = v3(along([h.x, h.y, h.z], q, 0.395)); K['ank' + s] = v3(along([h.x, h.y, h.z], q, 0.79)); }
        return K;
      };
      const lift = (K, st, k) => { const { M } = V.poseBones(own, K, { st, k }); return r.skirt.map((q, i) => { const a = i / O.SKN * 2 * Math.PI, d = V.mulDir(M, O.SK0 + i, q.slice(3)); return Math.atan2(d[0] * Math.sin(a) - d[2] * Math.cos(a), -d[1]) * D; }); };
      const down = lift(stand([0, 0], [0, 0]), {}, 1), rest = r.skirt.map((q) => Math.acos(-q[4]) * D), raised = lift(stand([0, 65], [0, 0]), {}, 1), apart = lift(stand([40, 0], [-40, 0]), {}, 1);
      ok(down.every((t, i) => Math.abs(t - rest[i]) < 6), `${name}：站直時裙子自然往下垂（跟做好的樣子最多差 ${Math.max(...down.map((t, i) => Math.abs(t - rest[i]))).toFixed(0)} 度）`);
      ok(raised[0] >= 60 && Math.abs(raised[6] - down[6]) < 3, `${name}：大腿往前抬 65 度時前面的裙子跟著掀起 ${raised[0].toFixed(0)} 度，後面還是垂著`);
      ok(apart[3] >= 35 && apart[9] >= 35 && apart[0] < 30 && apart[6] < 30, `${name}：兩腳張開時中間的裙子垂下來擋著（前 ${apart[0].toFixed(0)} 度、後 ${apart[6].toFixed(0)} 度）`);
      const st = {}, seen = [lift(stand([0, 65], [0, 0]), st, 0.15)[0]]; for (let i = 0; i < 60; i++) seen.push(lift(stand([0, 0], [0, 0]), st, 0.15)[0]);
      ok(seen[1] > seen[0] * 0.6 && seen.every((t, i) => !i || t <= seen[i - 1] + 1e-6) && Math.abs(seen[60] - down[0]) < 1, `${name}：腿放下來時裙子慢慢落下，不是一格就貼回去（第 1 格還有 ${seen[1].toFixed(0)} 度，1 秒後回到 ${seen[60].toFixed(0)} 度）`);
    }
    // ---- 表情：臉是真的網格 ----
    const calm = { t: 0, mood: 'idle', focus: false, blink: false, look: 0, reduced: false }, run = (to, n, from) => { let w = V.mood(Object.assign({}, calm, from), null); for (let i = 1; i <= n; i++) w = V.mood(Object.assign({}, calm, to, { t: i * 1000 / 60 }), w); return w; };
    const one = run({ mood: 'happy' }, 1), late = run({ mood: 'happy' }, 60), wink = run({ blink: true }, 3), cut = V.mood(Object.assign({}, calm, { t: 16, mood: 'happy', reduced: true }), V.mood(calm, null));
    ok(one.happy > 0.05 && one.happy < 0.5 && late.happy > 0.99 && wink.shut > 0.85 && cut.happy === 1, `${name}：表情慢慢換（第 1 格 ${(one.happy * 100).toFixed(0)}%），眨眼快（3 格 ${(wink.shut * 100).toFixed(0)}%），「減少動態效果」時直接換好`);
    const flat = new DataView(V.interleave(F)), none = { happy: 0, sad: 0, focus: 0, shut: 0, look: 0 }, shaped = (w) => { const dv = new DataView(V.interleave(F)); V.shapeFace(F, Object.assign({}, none, w), dv, 24); return dv; };
    const pos = (dv, i) => [0, 1, 2].map((k) => dv.getUint16(i * 24 + k * 2, true) / 65535 * F.size[k]), all = [...Array(F.n).keys()], iris = all.filter((i) => (F.pal[i] & 31) === F.iris), moved = (w) => { const dv = shaped(w); return Math.max(...all.map((i) => dist(pos(dv, i), pos(flat, i)))) * 1000; }, side = (w) => { const dv = shaped(w); return iris.reduce((s, i) => s + pos(dv, i)[0] - pos(flat, i)[0], 0) / iris.length * 1000; };
    const far = Object.keys(F.moves).map((k) => [k, moved({ [k]: 1 })]);
    ok(moved({}) < 0.01 && ['happy', 'sad', 'focus', 'shut'].every((k) => far.some((x) => x[0] === k && x[1] > 3 && x[1] < 50)), `${name}：沒有表情時臉跟做好的一樣，每種表情都會動（最多 ${far.map((x) => x[0] + ' ' + x[1].toFixed(0)).join('、')} 公釐）`);
    ok(iris.length > 10 && side({ look: 3 }) < -2 && side({ look: -3 }) > 2 && Math.abs(side({ look: 3 })) < 12, `${name}：眼珠會往看的那一邊轉（看畫面右邊時往自己的左手邊移 ${(-side({ look: 3 })).toFixed(1)} 公釐）`);
  }
})();
console.log(fails ? `\n${fails} 項失敗` : '\n全部通過');
process.exit(fails ? 1 : 0);
