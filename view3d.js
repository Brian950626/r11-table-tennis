// 3D 畫面：用 WebGL2 把 models/ 裡的模型（用 Blender 做的）畫出來。
// 鏡頭跟 index.html 的 proj() 算出來的位置完全一樣，所以準星、火花這些照樣畫在上面那張 2D 畫布，對得起來。
// 前半是純計算（鏡頭、骨架、解碼），不碰 DOM，view3d.test.js 會直接 require；後半的 create() 才用到 WebGL。
// 沒有 WebGL2、模型載不到、顯示卡中途罷工時 create() 或 draw() 會回報，index.html 就改用原本的 2D 畫面。
(function (root) {
  'use strict';
  const HX = 0.7625, HZ = 1.37, NET_H = 0.1525, NET_X = HX + 0.1525, FLOOR = -0.76;

  // ---------------- 向量（陣列 [x, y, z]） ----------------
  const add = (a, b, k) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const len = (a) => Math.hypot(a[0], a[1], a[2]);
  const unit = (a) => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const arr = (p) => [p.x, p.y, p.z];
  const smooth = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
  const angle = (a, b, ax) => Math.atan2(dot(cross(a, b), ax), dot(a, b)); // 繞著 ax，從 a 轉到 b 要轉多少
  const spin = (a, ax, t) => add(a.map((x) => x * Math.cos(t)), cross(ax, a), Math.sin(t)); // a 繞著（跟它垂直的）ax 轉 t
  const arc = (from, to, v) => { const ax = cross(from, to), c = dot(from, to); return add(add(v.map((x) => x * c), cross(ax, v), 1), ax, dot(ax, v) / Math.max(1 + c, 0.02)); }; // from 用最短的弧轉到 to，v 跟著轉多少
  // 三個互相垂直的方向：第一個照 a，第二個盡量靠近 b
  function frame(a, b) {
    const x = unit(a);
    let y = add(b, x, -dot(b, x));
    if (len(y) < 1e-4) { const t = Math.abs(x[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0]; y = add(t, x, -dot(t, x)); }
    y = unit(y);
    return [x, y, cross(x, y)];
  }

  // ---------------- 鏡頭 ----------------
  // c：{ x, y, z, sp, cp, f, cx0, cy0, W, H, rot }，跟 index.html 的 cam、sp、cp、f、cx0、cy0 一樣。回傳 4×4（直行排列）
  function cameraMatrix(c, near, far) {
    const n = near || 0.15, F = far || 40, A = (F + n) / (F - n), B = (-2 * F * n) / (F - n);
    const DX = [1, 0, 0, -c.x], D = [0, -c.sp, -c.cp, c.y * c.sp + c.z * c.cp], U = [0, c.cp, -c.sp, -c.y * c.cp + c.z * c.sp];
    const kx = (2 * c.f) / c.W, ky = (2 * c.f) / c.H, ox = (2 * c.cx0) / c.W - 1, oy = 1 - (2 * c.cy0) / c.H;
    const m = new Float32Array(16);
    for (let i = 0; i < 4; i++) {
      m[i * 4] = kx * (c.rot ? U[i] : DX[i]) + ox * D[i];
      m[i * 4 + 1] = ky * (c.rot ? -DX[i] : U[i]) + oy * D[i];
      m[i * 4 + 2] = A * D[i] + (i === 3 ? B : 0);
      m[i * 4 + 3] = D[i];
    }
    return m;
  }
  // 平行光的影子鏡頭：剛好裝得下球場裡會動的範圍。L 是往光源的方向
  function lightMatrix(L, box) {
    const [w, u, v] = frame(L, [0, 0, -1]), lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    for (let k = 0; k < 8; k++) {
      const p = [box[k & 1 ? 3 : 0], box[k & 2 ? 4 : 1], box[k & 4 ? 5 : 2]], q = [dot(p, v), dot(p, u), -dot(p, w)];
      for (let i = 0; i < 3; i++) { lo[i] = Math.min(lo[i], q[i]); hi[i] = Math.max(hi[i], q[i]); }
    }
    const m = new Float32Array(16), ax = [v, u, w.map((x) => -x)];
    for (let r = 0; r < 3; r++) {
      const s = 2 / (hi[r] - lo[r]);
      for (let i = 0; i < 3; i++) m[i * 4 + r] = ax[r][i] * s;
      m[12 + r] = -(hi[r] + lo[r]) / (hi[r] - lo[r]);
    }
    m[15] = 1;
    return m;
  }

  // ---------------- 模型資料 ----------------
  // models/*.js：META 是目錄（每一段從第幾個位元組開始），DATA 是 base64；新的人物（目錄裡有 z）改成 unpack 的格式
  function decode(models) {
    const out = {}; let b = null;
    for (const id of Object.keys(models.META)) {
      const m = models.META[id];
      if (!m.n) { out[id] = m; continue; }
      if (m.z) { out[id] = unpack(m, models.DATA); continue; }
      if (!b) { const s = atob(models.DATA); b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i); }
      const u8 = (o, k) => new Uint8Array(b.buffer, o, k), n = m.n;
      out[id] = Object.assign({}, m, {
        pos: new Uint16Array(b.buffer, m.pos, n * 3), nrm: new Int8Array(b.buffer, m.nrm, n * 2), pal: u8(m.pal, n), ao: u8(m.ao, n), u: u8(m.u, n),
        bone: u8(m.bone, n * 4), wt: u8(m.wt, n * 4), idx: new Uint16Array(b.buffer, m.idx, m.t * 3),
      });
    }
    return out;
  }
  // models/build.py 的 squeeze()：一欄一欄排，一個字元是一個數字，記的是「跟上一個頂點差多少」。z：從第幾個字元開始、位置的三個倍率、每一欄用幾個位元組
  function unpack(m, s) {
    const n = m.n, z = m.z; let at = z[0], col = 4;
    const read = (n) => {
      const v = new Int32Array(n);
      for (let p = 0, c = z[col++]; p < c; p++) for (let i = 0; i < n; i++) { const q = s.charCodeAt(at++); v[i] += (q < 127 ? q - 32 : q - 66) << (8 * p); }
      return v;
    };
    const fill = (A, size, k, mul, v) => { let a = 0; const lo = A instanceof Int8Array ? -127 : 0, hi = A instanceof Uint16Array ? 65535 : lo ? 127 : 255; for (let i = 0; i < n; i++) { a += v[i] & 1 ? -(v[i] + 1) / 2 : v[i] / 2; A[i * size + k] = clamp(a * mul, lo, hi); } };
    const out = Object.assign({}, m, { idx: new Uint16Array(m.t * 3), pos: new Uint16Array(n * 3), nrm: new Int8Array(n * 2), pal: new Uint8Array(n), ao: new Uint8Array(n), u: new Uint8Array(n), bone: new Uint8Array(n * 4), wt: new Uint8Array(n * 4), uv: new Uint16Array(n * 2) });
    for (let i = 0, seen = 0, v = read(m.t * 3); i < v.length; i++) { out.idx[i] = seen - v[i]; if (!v[i]) seen++; } // 0 = 第一次出現的頂點
    for (let k = 0; k < 3; k++) fill(out.pos, 3, k, z[1 + k], read(n));
    for (let k = 0; k < 2; k++) fill(out.nrm, 2, k, 2, read(n));
    fill(out.pal, 1, 0, 1, read(n)); fill(out.ao, 1, 0, 8, read(n)); fill(out.u, 1, 0, 2, read(n));
    for (let k = 0; k < 4; k++) { const v = read(n); for (let i = 0; i < n; i++) out.bone[i * 4 + k] = v[i]; }
    const left = new Int32Array(n).fill(255); // 權重加起來是 255，第一個是剩下的
    for (let k = 1; k < 4; k++) { const v = read(n); for (let i = 0; i < n; i++) { out.wt[i * 4 + k] = v[i] * 8; left[i] -= v[i] * 8; } }
    for (let i = 0; i < n; i++) out.wt[i * 4] = left[i];
    for (let k = 0; k < 2; k++) fill(out.uv, 2, k, 16, read(n));
    for (const key of Object.keys(m.moves || {})) { const d = out['move.' + key] = new Int8Array(n * 3); for (let k = 0; k < 3; k++) fill(d, 3, k, 2, read(n)); }
    return out;
  }
  // 合成一條頂點資料，每個頂點 20 位元組：位置 u16×3、法線 i8×2、顏色 u8、遮蔽 u8、光澤 u8、空 1、骨頭 u8×4、權重 u8×4；有貼圖的再加 4 位元組：貼圖座標 u16×2
  function interleave(m) {
    const n = m.n, size = m.uv ? 24 : 20, buf = new ArrayBuffer(n * size), dv = new DataView(buf);
    for (let i = 0; i < n; i++) {
      const o = i * size;
      for (let k = 0; k < 3; k++) dv.setUint16(o + k * 2, m.pos[i * 3 + k], true);
      dv.setInt8(o + 6, m.nrm[i * 2]); dv.setInt8(o + 7, m.nrm[i * 2 + 1]);
      dv.setUint8(o + 8, m.pal[i]); dv.setUint8(o + 9, m.ao[i]); dv.setUint8(o + 10, m.u[i]);
      for (let k = 0; k < 4; k++) { dv.setUint8(o + 12 + k, m.bone[i * 4 + k]); dv.setUint8(o + 16 + k, m.wt[i * 4 + k]); }
      if (m.uv) { dv.setUint16(o + 20, m.uv[i * 2], true); dv.setUint16(o + 22, m.uv[i * 2 + 1], true); }
    }
    return buf;
  }

  // ---------------- 表情（新的人物：臉是真的網格，眼皮、嘴巴會動） ----------------
  // 每種表情存的是每個頂點要移動多少，照比例加起來。st：{ mood, focus, blink, look, t（毫秒）, reduced }
  // 回傳每種表情現在的比例；慢慢追過去，眨眼快一點
  function mood(st, was) {
    const w = { happy: st.mood === 'happy' ? 1 : 0, sad: st.mood === 'sad' ? 1 : 0, focus: st.focus && st.mood !== 'happy' && st.mood !== 'sad' ? 1 : 0, shut: st.blink && st.mood !== 'happy' ? 1 : 0, look: st.look || 0 };
    const dt = was ? clamp((st.t - was.t) / 1000, 0, 0.1) : 0;
    if (was && !st.reduced) for (const k of Object.keys(w)) w[k] = was[k] + (w[k] - was[k]) * (1 - Math.exp(-dt * (k === 'shut' ? 45 : k === 'look' ? 30 : 11)));
    w.t = st.t;
    return w;
  }
  // 照比例算出每個頂點的位置，寫進 dv（interleave 的格式）。眼珠（m.iris 那一色）繞著眼球轉，才會貼著眼白
  function shapeFace(m, w, dv, size) {
    const on = Object.keys(m.moves).filter((k) => Math.abs(w[k]) > 0.004).map((k) => [m['move.' + k], m.moves[k] * w[k]]), { n, min, pos, pal, iris, eyes } = m;
    const q = [0, 0, 0], big = m.size, R = 0.055, a = (-w.look * 0.0021) / R, c = Math.cos(a), s = Math.sin(a);
    for (let i = 0; i < n; i++) {
      for (let k = 0; k < 3; k++) { const j = i * 3 + k; let v = min[k] + (pos[j] / 65535) * big[k]; for (let t = 0; t < on.length; t++) v += on[t][0][j] * on[t][1]; q[k] = v; }
      if ((pal[i] & 31) === iris) { const e = eyes[q[0] > 0 ? 0 : 1], x = q[0] - e[0], z = q[2] - e[2] - R; q[0] = e[0] + x * c - z * s; q[2] = e[2] + R + x * s + z * c; }
      for (let k = 0; k < 3; k++) dv.setUint16(i * size + k * 2, clamp(Math.round(((q[k] - min[k]) / big[k]) * 65535), 0, 65535), true);
    }
  }

  // 把持拍的前臂和手（右手肘以下）的三角形排到最後面，才能單獨畫：身體擋住球拍時要先畫這一段
  function armLast(m) {
    const mine = [ID.foreR, ID.handR, TWR, WRR], w = (i) => { let s = 0; for (let k = 0; k < 4; k++) if (mine.includes(m.bone[i * 4 + k])) s += m.wt[i * 4 + k]; return s; };
    const rest = [], arm = [];
    for (let i = 0; i < m.idx.length; i += 3) { const t = m.idx.subarray(i, i + 3); (w(t[0]) + w(t[1]) + w(t[2]) > 382 ? arm : rest).push(t[0], t[1], t[2]); } // 382 = 三個頂點加起來超過一半
    return { idx: new Uint16Array(rest.concat(arm)), from: rest.length };
  }

  // ---------------- 骨架 ----------------
  // 骨頭的順序跟 models/people.py 的 BONES 一樣。模型站直、手臂往下張開（rest），
  // poseBones 把 index.html 的 playerPose() 算出來的關節位置換成每根骨頭的 3×4 矩陣（一根 12 個數字，一列一列排）
  const BONES = ['pelvis', 'chest', 'head', 'armL', 'foreL', 'handL', 'armR', 'foreR', 'handR', 'thighL', 'shinL', 'footL', 'thighR', 'shinR', 'footR'];
  const ID = {}; BONES.forEach((n, i) => { ID[n] = i; });
  const CHAIN0 = BONES.length, FISTL = 31; // FISTL：左手握拳（models/people.py 的 hand_fist），跟張開的左手只顯示一個
  // 新的人物（models/vroid.py）多出來的骨頭：TW 前臂中段（手腕轉的角度的一半）、WR 手腕（轉到底，方向跟前臂一樣）、HBL 左手背（不管張開還是握拳都在）、SW 袖子（跟著上臂擺，不跟著自轉）
  // SK0 開始的 SKN 根是裙子：腰下面一圈，從正前面往右手邊數，一片一根
  const TWR = 32, TWL = 33, WRR = 34, WRL = 35, HBL = 36, SWR = 37, SWL = 38, SK0 = 39, SKN = 12, MAX_BONES = SK0 + SKN, OWN = { TWR, TWL, WRR, WRL, HBL, SWR, SWL, SK0, SKN };
  function makeRig(r) {
    const m = (v) => [-v[0], v[1], v[2]], fwd = [0, 0, -1], up = [0, 1, 0], right = [1, 0, 0], down = [0, -1, 0];
    const arm = unit(sub(r.hand, r.shoulder)), hipR = [r.hipX, r.hip[1], 0], kneeR = [r.hipX, r.knee, 0], ankR = [r.hipX, r.ankle, 0];
    const R = {
      pelvis: [r.hip, right, up], chest: [r.sc, right, up], head: [r.neck, up, fwd],
      armR: [r.shoulder, arm, fwd], foreR: [r.elbow, arm, fwd], handR: [r.hand, arm, fwd],
      armL: [m(r.shoulder), m(arm), fwd], foreL: [m(r.elbow), m(arm), fwd], handL: [m(r.hand), m(arm), fwd],
      thighR: [hipR, down, fwd], shinR: [kneeR, down, fwd], footR: [ankR, up, fwd],
      thighL: [m(hipR), down, fwd], shinL: [m(kneeR), down, fwd], footL: [m(ankR), up, fwd],
    };
    return { bones: BONES.map((n) => ({ o: R[n][0], f: frame(R[n][1], R[n][2]) })), upper: len(sub(r.elbow, r.shoulder)), fore: len(sub(r.hand, r.elbow)), blade: r.blade };
  }
  // 新的人物自己的手臂：肩膀比較窄、手腕會彎會轉。r 是 models/vroid.py 的 rig()：肩膀、手肘、手腕的位置，兩隻手的中心、拍柄（或手指）的方向、手心的方向
  // 身體和腿的關節位置跟共用的骨架一樣
  function ownRig(rig, r) {
    const m = (v) => [-v[0], v[1], v[2]], fwd = [0, 0, -1], arm = unit(sub(r.elbow, r.shoulder)), bones = rig.bones.slice(), mid = mix(r.elbow, r.wrist, 0.5);
    const axes = [[1, 0, 0], [0, 1, 0], [0, 0, 1]], hand = (h) => ({ o: h.o, f: frame(h.y, h.palm) });
    for (const [k, c] of [['R', (v) => v], ['L', m]]) {
      bones[ID['arm' + k]] = { o: c(r.shoulder), f: frame(c(arm), fwd) }; bones[ID['fore' + k]] = { o: c(r.elbow), f: frame(c(arm), fwd) };
      const palm = c(r.palm), i = k === 'R' ? 0 : 1;
      bones[[TWR, TWL][i]] = { o: c(mid), f: frame(c(arm), palm) }; bones[[WRR, WRL][i]] = { o: c(r.wrist), f: frame(c(arm), palm) };
      bones[[SWR, SWL][i]] = { o: c(r.shoulder), f: axes };
    }
    bones[ID.handR] = hand(r.handR); bones[ID.handL] = bones[HBL] = hand(r.handL);
    const inHand = (b, v) => b.f.map((x) => dot(v, x)), grip = (b, c) => ({ at: inHand(b, sub(c(r.wrist), b.o)), arm: inHand(b, c(arm)), palm: inHand(b, c(r.palm)) }); // 手腕的位置、前臂和手心的方向，用手的座標表示
    (r.skirt || []).forEach((q, i) => { const o = q.slice(0, 3), a = (i / SKN) * 2 * Math.PI; bones[SK0 + i] = { o, f: frame(q.slice(3), [Math.sin(a), 0, -Math.cos(a)]) }; });
    return Object.assign({}, rig, { bones, own: { sho: r.shoulder[0], arm, skirt: !!r.skirt, gripR: grip(bones[ID.handR], (v) => v), gripL: grip(bones[ID.handL], m) }, upper: len(sub(r.elbow, r.shoulder)), lower: len(sub(r.wrist, r.elbow)), fore: len(sub(r.handR.o, r.elbow)) });
  }
  function setBone(out, rig, b, at, f, stretch) {
    const R = rig.bones[b], o = b * 12, s = stretch || 1;
    for (let i = 0; i < 3; i++) {
      let t = at[i];
      for (let j = 0; j < 3; j++) {
        const v = f[0][i] * s * R.f[0][j] + f[1][i] * R.f[1][j] + f[2][i] * R.f[2][j];
        out[o + i * 4 + j] = v; t -= v * R.o[j];
      }
      out[o + i * 4 + 3] = t;
    }
  }
  const mulPoint = (M, b, p) => { const o = b * 12; return [0, 4, 8].map((k) => M[o + k] * p[0] + M[o + k + 1] * p[1] + M[o + k + 2] * p[2] + M[o + k + 3]); };
  const mulDir = (M, b, p) => { const o = b * 12; return [0, 4, 8].map((k) => M[o + k] * p[0] + M[o + k + 1] * p[1] + M[o + k + 2] * p[2]); };

  // 球拍一定要看得清楚：照姿勢直接擺，從鏡頭看拍面常常側成一條線（拍柄剛好正對著眼睛）。知道眼睛在哪裡（o.eye）時把球拍轉過來一點：
  //   拍柄順著前臂，手腕才自然；手搆不到時順著整隻手臂往外伸；太正對著眼睛時往旁邊歪
  //   拍面繞著拍柄轉，至少看得到 SEE 的寬度（1 = 正對著眼睛）
  // 拍面中心不動（擊球的位置不變），手腕和手肘跟著移。都是慢慢追上去，才不會抖、紅黑面也不會閃來閃去
  const SEE = 0.6;
  // bl 拍面中心、old 從手腕到拍面中心、f 拍面本來的方向、sh 肩膀、el 手肘
  function showPaddle(rig, bl, old, f, sh, el, eye, st, k) {
    const arm = sub(bl, sh), v = unit(sub(bl, eye));
    const L = len(old), D = len(arm), R = rig.upper + rig.fore, far = smooth((D * D + L * L - R * R) / (2 * D * L) / 0.8); // 手搆不搆得到
    const lag = (w) => 1 - Math.pow(1 - k, 3 * w), max = Math.sqrt(1 - SEE * SEE);
    const grip = unit(add(add(unit(sub(bl, el)), unit(old), 0.5), [0, 1, 0], 0.4)), want = unit(mix(grip, unit(arm), far));
    // 拍柄拆成「往眼睛的方向多少」c 和「往旁邊的哪個方向」dir；越正對著眼睛，dir 轉得越慢，才不會一下子翻到另一邊
    let c = dot(want, v); const flat = add(want, v, -c), l = len(flat);
    let dir = l > 1e-4 ? unit(flat) : frame(v, [0, 1, 0])[1]; c = clamp(c, -max, max);
    if (st.dir) { const was = unit(add(st.dir, v, -dot(st.dir, v))); dir = spin(was, v, angle(was, dir, v) * lag(smooth(l / SEE))); c = st.c + (c - st.c) * lag(1); }
    st.dir = dir; st.c = c;
    const y = add(dir.map((x) => x * Math.sqrt(1 - c * c)), v, c);
    // 拍面：看到哪一面（face），要明顯轉過去才換。m 是繞著拍柄轉到最正對眼睛的方向，th 是離它多遠
    const fv = dot(f, v), face = !st.face || fv * st.face < -SEE ? (fv < 0 ? -1 : 1) : st.face;
    const m = unit(add(v, y, -c)).map((x) => x * face), most = Math.acos(clamp(SEE / Math.sqrt(1 - c * c), 0, 1)), fp = add(f, y, -dot(f, y));
    let th = clamp(angle(m, fp, y), -most, most);
    if (st.face) { if (st.face !== face) st.th += st.th > 0 ? -Math.PI : Math.PI; th = st.th + (th - st.th) * lag(smooth(len(fp) / 0.5)); }
    st.face = face; st.th = th;
    return { y, n: spin(m, y, th), wrist: add(bl, y, -L) };
  }
  // 手肘：從肩膀 a 到手腕 t，往 pole 的方向凸；搆不到時上臂和前臂一起拉長一點
  function elbow(a, t, l1, l2, pole) {
    const d = sub(t, a), D = Math.max(len(d), Math.abs(l1 - l2) + 0.01), s = Math.max(1, D / ((l1 + l2) * 0.998)), u = unit(d);
    const q = ((l1 * l1 - l2 * l2) * s * s + D * D) / (2 * D), h = Math.sqrt(Math.max(0, l1 * l1 * s * s - q * q));
    return add(add(a, u, q), unit(add(pole, u, -dot(pole, u))), h);
  }

  // K：playerPose() 的結果；K.cheer 是得分、失分的演出（cheer.js）要頭和兩隻手朝哪裡，照 w（持拍手是 wr）混進來。o：{ look 眼睛看的地方, yaw 頭最多轉幾度, tilt 頭最多抬幾度, down 頭最多低幾度, neck 脖子跟胸口最多差幾度, hb 正手 0～反手 1, hold 拿著球 0～1, eye 鏡頭的位置（給了才會把球拍轉過來）, st 每個人自己的狀態, k 平滑的速度 0～1 }
  function poseBones(rig, K, o, out) {
    const M = out || new Float32Array(MAX_BONES * 12), s = K.s, st = o.st || {}, k = o.k === undefined ? 1 : o.k, own = rig.own;
    const hip = arr(K.hip), hL = arr(K.hipL), hR = arr(K.hipR), up = [0, 1, 0];
    let sL = arr(K.shL), sR = arr(K.shR);
    const sc = mix(sL, sR, 0.5), spine = unit(sub(sc, hip)), right = unit(sub(sR, sL));
    if (own) { sR = add(sc, right, own.sho); sL = add(sc, right, -own.sho); } // 肩膀比較窄：手的位置不變，手肘重新算
    setBone(M, rig, ID.pelvis, hip, frame(sub(hR, hL), mix(up, spine, 0.5)));
    const F = frame(right, spine);
    setBone(M, rig, ID.chest, sc, F);
    // 頭：以球桌的方向為準，往看的地方轉。真人揮拍時身體在下面轉，頭幾乎不動（擊球前後每秒只轉約 90 度，朝右 20～25 度、低頭 17 度），剩下的角度是眼睛在看
    // 所以小角度整個轉過去，越大轉得越少，最多 yaw 度；脖子跟胸口最多差 neck 度
    const neck = add(sc, F[1], 0.07), body = unit([right[2], 0, -right[0]]), fwd = [0, 0, -s], rt = [s, 0, 0]; // body：胸口的正前方（水平）
    const to = unit(sub(o.look || add(neck, body, 3), neck)), D = Math.PI / 180, lim = (a, d, v) => (a === undefined ? d : a) * D * Math.tanh(v / ((a === undefined ? d : a) * D));
    const at = Math.atan2(dot(body, rt), dot(body, fwd)), raw = Math.atan2(dot(to, rt), dot(to, fwd)), want = raw * (Math.abs(raw) > Math.PI / 2 ? 1 + Math.cos(raw) : 1), el = Math.asin(clamp(to[1], -1, 1)); // 球在背後：不要整個回頭
    const yw1 = lim(o.yaw, 50, want), pt1 = el > 0 ? lim(o.tilt, 22, el) : lim(o.down, 31, el);
    if (st.yw === undefined) { st.yw = yw1; st.pt = pt1; }
    st.yw += (yw1 - st.yw) * k; st.pt += (pt1 - st.pt) * k;
    const nk = (o.neck || 65) * D, yw = clamp(st.yw - at, -nk, nk) + at, pt = st.pt;
    const flat = add(fwd.map((v) => v * Math.cos(yw)), rt, Math.sin(yw)), face = add(flat.map((v) => v * Math.cos(pt)), up, Math.sin(pt));
    const crown = unit(add(add(up, face, -dot(up, face)), F[1], 0.35)); // 頭跟著上身斜一點點
    const headAt = (c, f) => { const x = unit(f), u = unit(add(c, x, -dot(c, x))); return [u, x, cross(u, x)]; }, Q = K.cheer, mem = st.mem = Q ? st.mem || { h: {}, l: {}, r: {}, o: {} } : null; // mem：往哪一邊轉，中途不會換邊
    setBone(M, rig, ID.head, neck, Q ? Q.mix(headAt(crown, face), headAt(arr(Q.crown), arr(Q.face)), Q.w, mem.h) : headAt(crown, face));
    // 手臂：手肘往外凸的反方向就是前臂彎過去的方向
    const limb = (names, a, j, e, pole, l1, l2) => {
      const d1 = sub(j, a), d2 = sub(e, j), b = pole.map((v) => -v);
      setBone(M, rig, ID[names[0]], a, frame(d1, b), len(d1) / l1);
      setBone(M, rig, ID[names[1]], j, frame(d2, b), len(d2) / l2);
    };
    const bl = arr(K.blade), hold = o.hold || 0;
    let eR = arr(K.elR), eL = arr(K.elL), wR = arr(K.handR), old = sub(bl, wR), f = arr(K.dirs.face);
    const wL = add(arr(K.handL), up, -0.034 * hold); // 球放在手掌上面，手要低一點
    const pole = (p, a, j, e) => (p ? arr(p) : (() => { const m = mix(a, e, 0.5), q = sub(j, m), ax = unit(sub(e, a)); const r = add(q, ax, -dot(q, ax)); return len(r) > 1e-3 ? unit(r) : [0, -1, 0]; })());
    const pR = pole(K.poleR, sR, eR, wR);
    if (Q && Q.wr) { old = add([0, 0, 0], arr(Q.pad), len(old)); f = arr(Q.side); } // 沒有演出時球拍該朝哪裡：下面再跟演出的方向混在一起
    let y = unit(old), n = frame(y, f)[1];
    if (o.eye) { const p = showPaddle(rig, bl, old, f, sR, eR, o.eye, st, k); y = p.y; n = p.n; }
    // 持拍手：拍子的方向和拍面。紅面朝正手那邊，換反手時整隻手翻過去
    const q = cross(y, n), a = smooth(((o.hb === undefined ? (K.fh ? 0 : 1) : o.hb) - 0.5) * 1.6 + 0.5) * Math.PI; // 中間側著的那一下轉快一點
    const red = add(n.map((v) => v * Math.cos(a)), q, -Math.sin(a)); // 手心翻成手背：從拍頭看過去轉半圈
    let H = [y, red, cross(y, red)];
    if (Q && Q.wr) H = Q.mix(H, Q.R, Q.wr, mem.r);
    if (o.eye || Q && Q.wr) { wR = add(bl, H[0], -len(sub(bl, wR))); eR = elbow(sR, wR, rig.upper, rig.fore, pR); } // 拍面中心不動，手腕和手肘跟著拍子轉
    const pL = pole(K.poleL, sL, eL, wL);
    if (own) eL = elbow(sL, wL, rig.upper, rig.fore, pL);
    else { limb(['armR', 'foreR'], sR, eR, wR, pR, rig.upper, rig.fore); limb(['armL', 'foreL'], sL, eL, wL, pL, rig.upper, rig.fore); }
    setBone(M, rig, ID.handR, wR, H);
    // 另一隻手：平常手心朝內，拿球時手心朝上
    const palm = mix(unit(add(right, body, 0.6)), up, hold);
    let open = frame(mix(sub(wL, eL), add(body, right, 0.4), hold * 0.7), palm);
    if (Q) { // 演出時前臂會朝向各個方向，剛好對著手心時上面的算法會翻面：改成從「往前伸、手心朝內」照前臂最短的弧轉過去
      const f = unit(sub(wL, eL)), ax = cross(body, f), l = len(ax), n = l < 1e-4 ? right : spin(right, unit(ax), Math.atan2(l, dot(body, f)));
      open = Q.mix(open, frame(f, n), Math.max(smooth(Q.w / 0.4), smooth((Math.abs(dot(f, unit(palm))) - 0.55) / 0.3) * smooth(Q.w / 0.12)), mem.o);
    }
    const HL = Q ? Q.mix(open, Q.L, Q.w, mem.l) : open;
    setBone(M, rig, ID.handL, wL, HL);
    M.copyWithin(FISTL * 12, ID.handL * 12, ID.handL * 12 + 12);
    if (own) {
      // 手腕的位置由手決定，手肘再從肩膀和手腕算出來。前臂轉的角度：先把手腕的彎扣掉（手用最短的弧轉到跟前臂同一個方向），剩下的才是前臂在轉；
      // 從「自然垂下、手心朝身體」算起，轉到底的在手腕，前臂中段轉一半
      const whole = (names, a, w, hand, g, side, pole, key) => {
        const of = (q) => add(add(hand[0].map((v) => v * q[0]), hand[1], q[1]), hand[2], q[2]);
        const wr = add(w, of(g.at), 1), j = elbow(a, wr, rig.upper, rig.lower, pole), b = pole.map((v) => -v), d = unit(sub(wr, j));
        setBone(M, rig, ID[names[0]], a, frame(sub(j, a), b), len(sub(j, a)) / rig.upper);
        setBone(M, rig, ID[names[1]], j, frame(d, b), len(sub(wr, j)) / rig.lower);
        const n0 = spin(frame(d, b)[1], d, (-side * Math.PI) / 2), was = st[key]; let t = angle(n0, arc(of(g.arm), d, of(g.palm)), d);
        if (was !== undefined) { t += 2 * Math.PI * Math.round((was - t) / (2 * Math.PI)); if (Math.abs(t) > 3.3) t -= Math.sign(t) * 2 * Math.PI; } // 轉超過半圈才換邊，不會來回跳
        st[key] = t;
        const turned = (q) => { const n = spin(n0, d, q); return [d, n, cross(d, n)]; };
        setBone(M, rig, names[2], mix(j, wr, 0.5), turned(t / 2)); setBone(M, rig, names[3], wr, turned(t)); // 換邊時中段一次轉過去：手臂是圓的看不出來，慢慢轉反而會扭細
        // 袖子：從站直時的方向，用最短的弧轉到上臂現在的方向
        const from = add(add(F[0].map((v) => v * side * own.arm[0]), F[1], own.arm[1]), F[2], own.arm[2]), to = unit(sub(j, a));
        setBone(M, rig, names[4], a, F.map((v) => arc(from, to, v)));
      };
      whole(['armR', 'foreR', TWR, WRR, SWR], sR, wR, H, own.gripR, 1, pR, 'twR'); whole(['armL', 'foreL', TWL, WRL, SWL], sL, wL, HL, own.gripL, -1, pL, 'twL');
      M.copyWithin(HBL * 12, ID.handL * 12, ID.handL * 12 + 12);
    }
    for (let i = 0, h = (Q && Q.fist ? ID.handL : FISTL) * 12; i < 12; i++) M[h + i] = i % 4 === 3 ? wL[i >> 2] : 0; // 不用的那隻手縮成一點
    // 腿：膝蓋往前凸
    const leg = (names, a, j, e, toe) => {
      const m = mix(a, e, 0.5), ax = unit(sub(e, a)); let p = sub(j, m); p = add(p, ax, -dot(p, ax)); if (len(p) < 0.01) p = toe;
      setBone(M, rig, ID[names[0]], a, frame(sub(j, a), p));
      setBone(M, rig, ID[names[1]], j, frame(sub(e, j), p));
      const f = unit(toe), u = unit(add(up, f, -dot(up, f))); // toe：腳尖的方向，腳跟離地時朝下
      setBone(M, rig, ID[names[2]], e, [u, f, cross(u, f)]);
    };
    leg(['thighR', 'shinR', 'footR'], hR, arr(K.kneeR), arr(K.ankR), arr(K.dirs.toeR));
    leg(['thighL', 'shinL', 'footL'], hL, arr(K.kneeL), arr(K.ankL), arr(K.dirs.toeL));
    if (own && own.skirt) skirt(M, rig, [[hR, unit(sub(arr(K.kneeR), hR))], [hL, unit(sub(arr(K.kneeL), hL))]], st.skirt = st.skirt || [], k);
    return { M, hand: { o: wR, f: H }, s, look: clamp((yw - want) / D / 8, -3.5, 3.5) * (Q ? 1 - Q.w : 1) - (Q ? Q.ey * Q.w : 0) }; // look：頭沒轉到的角度由眼睛補，在臉的圖上要偏幾公分（圖是從正面看的，右邊是自己的左手邊）
  }

  // 裙子：腰下面一圈布，每一片決定往外掀幾度、往外墊高多少。平常往下垂（一半照重力、一半跟著骨盆），大腿抬到那個方向時跟著大腿掀起來，
  // 再整片墊高到剛好蓋住大腿（身體往前傾時裙頭會低到大腿旁邊，只照角度掀，腿會穿出來）；兩條腿中間沒有東西頂著，會垂下來擋住。
  // thighs：兩條大腿的 [大腿根, 方向]。was：上一格每一片的角度和墊高，放下來時慢一點，看起來才像布
  const DRAPE = [0.10, 0.20, 0.30, 0.37], thick = (s) => 0.121 - 0.125 * s; // 沿著裙子量幾個地方（公尺）；離大腿根 s 公尺的地方大腿多粗，加上布離腿 1.3 公分
  function skirt(M, rig, thighs, was, k) {
    const D = Math.PI / 180, ease = (i, v) => (was[i] = was[i] > v ? was[i] + (v - was[i]) * Math.min(1, k * 1.5) : v);
    for (let i = 0; i < SKN; i++) {
      const R = rig.bones[SK0 + i], a = (i / SKN) * 2 * Math.PI, w = mulDir(M, ID.pelvis, [Math.sin(a), 0, -Math.cos(a)]), out = unit([w[0], 0, w[2]]), d = mulDir(M, ID.pelvis, R.f[0]), o = mulPoint(M, ID.pelvis, R.o);
      const rest = Math.acos(clamp(-R.f[0][1], -1, 1)), base = Math.max(8 * D, rest + (Math.atan2(dot(d, out), -d[1]) - rest) * 0.45); let t = base, lift = 0;
      for (const [, q] of thighs) {
        const l = Math.hypot(q[0], q[2]), c = l > 1e-5 ? (q[0] * out[0] + q[2] * out[2]) / l : 0; // 大腿在這一片的方向上抬了幾度
        t = Math.max(t, base + Math.max(0, Math.atan2(l * c, -q[1]) - base) * smooth((c - 0.25) / 0.7));
      }
      t = ease(i, t);
      const dir = add([0, -Math.cos(t), 0], out, Math.sin(t)), nor = add([0, Math.sin(t), 0], out, Math.cos(t));
      for (const [hip, q] of thighs) for (const s of DRAPE) {
        const c = sub(add(o, dir, s), hip), along = dot(c, q), m = add(c, q, -along), n = add(nor, q, -dot(nor, q)), A = Math.max(0.2, dot(n, n)), r = thick(clamp(along, 0.05, 0.42));
        const near = -dot(m, n) / A, far = Math.max(0, len(add(m, n, near)) - (0.14 + s) * 0.27); // 往外墊高 near 時離大腿的中心最近；這一片管左右各 15 度
        if (far < r) { const up = near + Math.sqrt((r * r - far * far) / A); lift = Math.max(lift, up * smooth((dot(add(c, nor, up), q) - 0.04) / 0.12)); } // 大腿根後面沒有腿，不用墊
      }
      setBone(M, rig, SK0 + i, add(o, nor, ease(SKN + i, lift)), frame(dir, out));
    }
  }

  // ---------------- 會飄的東西：馬尾、圍巾、尾巴 ----------------
  // 每一節被拉回「跟著身體時該在的位置」，慢半拍、會晃；長度不變
  function makeChains(list) {
    let id = CHAIN0;
    return (list || []).map((c) => {
      const n = c.joints.length - 1, first = id; id += n;
      const L = []; for (let i = 0; i < n; i++) L.push(len(sub(c.joints[i + 1], c.joints[i])));
      return { parent: c.parent, joints: c.joints, stiff: c.stiff || 1, wave: c.wave || 0, bend: Math.cos(((c.bend || 45) * Math.PI) / 180), first, n, L, x: null, v: null };
    });
  }
  function stepChains(chains, M, dt, t, calm) {
    for (const c of chains) {
      const T = c.joints.map((j) => mulPoint(M, c.parent, j));
      if (c.wave && !calm) for (let i = 1; i <= c.n; i++) { // 一直輕輕飄（圍巾、尾巴）
        const a = (c.wave * i) / c.n, w = [Math.sin(t / 340 - i * 0.9) * a * 0.5, Math.sin(t / 210 - i * 1.1) * a, Math.cos(t / 280 - i * 0.8) * a * 0.6];
        T[i] = add(T[i], w, 1);
      }
      if (!c.x || calm || len(sub(c.x[0], T[0])) > 0.6) { // 第一格、整個人換位置、減少動態效果：直接擺好（一節一節接上去，飄的那一點才不會把它拉長）
        c.x = [T[0].slice()]; c.v = T.map(() => [0, 0, 0]);
        for (let i = 1; i <= c.n; i++) c.x[i] = add(c.x[i - 1], unit(sub(T[i], T[i - 1])), c.L[i - 1]);
      }
      else {
        const steps = Math.ceil(dt / 0.009), h = dt / steps; // 間隔是 0 的那一格（暫停再繼續）：一步都不算，不然會除以 0，之後整場都看不到
        for (let q = 0; q < steps; q++) {
          c.x[0] = T[0].slice();
          for (let i = 1; i <= c.n; i++) {
            const goal = add(c.x[i - 1], sub(T[i], T[i - 1]), 1), kk = (260 * c.stiff) / Math.sqrt(i), dd = 2 * Math.sqrt(kk) * 0.4, old = c.x[i];
            const acc = sub(goal, old).map((g, a) => g * kk - c.v[i][a] * dd);
            const v = add(c.v[i], acc, h), nx = add(old, v, h), rest = unit(sub(T[i], T[i - 1]));
            let dir = unit(sub(nx, c.x[i - 1]));
            const co = dot(dir, rest); // 甩得再快，也不會離原本的方向超過 bend 度
            if (co < c.bend) { const q2 = add(dir, rest, -co), l = len(q2); dir = l < 1e-6 ? rest : add(rest.map((g) => g * c.bend), q2, Math.sqrt(1 - c.bend * c.bend) / l); }
            c.x[i] = add(c.x[i - 1], dir, c.L[i - 1]);
            c.v[i] = sub(c.x[i], old).map((g) => clamp(g / h, -12, 12));
          }
        }
        c.x[0] = T[0].slice();
      }
      for (let i = 0; i < c.n; i++) {
        const a = c.joints[i], d = sub(c.joints[i + 1], a), ref = Math.abs(unit(d)[2]) < 0.8 ? [0, 0, 1] : [1, 0, 0];
        const R = { bones: [{ o: a, f: frame(d, ref) }] }, tmp = new Float32Array(12);
        setBone(tmp, R, 0, c.x[i], frame(sub(c.x[i + 1], c.x[i]), mulDir(M, c.parent, ref)));
        M.set(tmp, (c.first + i) * 12);
      }
    }
  }

  // ---------------- 著色器 ----------------
  const HEAD = '#version 300 es\nprecision highp float;\nprecision highp int;\n';
  // 影子：燈在正上方。每個像素把四個取樣點轉不同的角度，邊緣才不會一階一階的
  const SHADOW = `const vec3 SUN = vec3(.2132, .9693, .1163); uniform highp sampler2DShadow uShadow; uniform mat4 uLight; uniform float uSoft;
float shadowAt(vec3 P, float bias) {
  vec3 q = (uLight * vec4(P, 1.)).xyz * .5 + .5; q.z -= bias;
  if (q.x <= 0. || q.y <= 0. || q.x >= 1. || q.y >= 1.) return 1.;
  float a = 6.2832 * fract(52.9829 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))), k = 0.;
  vec2 e = vec2(cos(a), sin(a)) * uSoft / 1024., f = vec2(-e.y, e.x) * .55;
  k += texture(uShadow, q + vec3(e, 0.)); k += texture(uShadow, q + vec3(f, 0.));
  k += texture(uShadow, q - vec3(e * .75, 0.)); k += texture(uShadow, q - vec3(f * 1.3, 0.));
  return k * .25;
}
`;
  // 有骨架的模型。同一個頂點程式也用來畫影子（uEdge.x < 0）和外框（uEdge.x > 0：往法線方向推出去，只畫背面）
  const VS_BODY = HEAD + `layout(location=0) in vec3 aPos; layout(location=1) in vec2 aOct; layout(location=2) in vec4 aMat; layout(location=3) in uvec4 aBone; layout(location=4) in vec4 aWt; layout(location=5) in vec2 aUV;
uniform mat4 uVP; uniform vec3 uMin, uSize, uCamX, uCamY; uniform vec4 uBone[${MAX_BONES * 3}]; uniform vec4 uPal[64]; uniform vec2 uFlat; uniform vec4 uEdge;
out vec3 vP; out vec3 vN; out vec3 vQ; out vec3 vBase; out vec3 vShade; out vec3 vA; out vec2 vUV;
const float LINE[8] = float[8](0., .25, .5, .75, 1., 1.25, 1.5, 2.);
void main() {
  vec3 p = uMin + aPos * uSize, n = vec3(aOct, 1. - abs(aOct.x) - abs(aOct.y));
  if (n.z < 0.) n.xy = (1. - abs(n.yx)) * vec2(n.x >= 0. ? 1. : -1., n.y >= 0. ? 1. : -1.);
  vec4 r0 = vec4(0.), r1 = vec4(0.), r2 = vec4(0.), h = vec4(p, 1.);
  for (int i = 0; i < 4; i++) { int b = int(aBone[i]) * 3; float w = aWt[i]; r0 += uBone[b] * w; r1 += uBone[b + 1] * w; r2 += uBone[b + 2] * w; }
  vec3 P = vec3(dot(r0, h), dot(r1, h), dot(r2, h)), N = normalize(vec3(dot(r0.xyz, n), dot(r1.xyz, n), dot(r2.xyz, n)));
  P.y = uFlat.x + (P.y - uFlat.x) * uFlat.y;
  int code = int(aMat.x * 255. + .5), id = code & 31;
  vP = P; vN = N; vQ = p; vUV = aUV; vBase = uPal[id * 2].rgb; vShade = uPal[id * 2 + 1].rgb; vA = vec3(aMat.y, aMat.z, uPal[id * 2].a);
  gl_Position = uVP * vec4(P, 1.);
  if (vA.z > 5.5 && vA.z < 6.5) gl_Position = vec4(2., 2., 2., 1.); // 這一格顏色不畫（玩家背後的 1 和 2 做在同一個模型裡）
  if (uEdge.x > 0.) {
    vec2 d = vec2(dot(N, uCamX), dot(N, uCamY));
    gl_Position.xy += d / max(length(d), .25) * uEdge.yz * uEdge.x * LINE[code >> 5] * gl_Position.w;
    if (LINE[code >> 5] == 0. && uPal[id * 2].a != 7.) gl_Position = vec4(2., 2., 2., 1.); // 新的臉：五官附近是 0、旁邊不是，丟掉的話中間的三角形會被拉得很長
  }
}`;
  // 看穿：玩家站在鏡頭和球桌中間時，擋住球桌的部分變半透明，才看得到球。
  // 從眼睛經過這一點往下看，落在桌面的哪裡：離桌邊越裡面越透明，邊界才不會像刀切的
  const GHOST = `uniform float uGhost;
float ghost(vec3 P, vec3 E) {
  vec3 D = P - E; if (uGhost <= 0. || D.y > -.001 || E.y < -D.y) return 1.; // 沒有往下看，或這一點比桌面低
  vec2 q = abs(E.xz - D.xz * E.y / D.y);
  return 1. - uGhost * (1. - smoothstep(${(HX - 0.16).toFixed(3)}, ${(HX + 0.01).toFixed(3)}, q.x)) * (1. - smoothstep(${(HZ - 0.24).toFixed(3)}, ${(HZ + 0.02).toFixed(3)}, q.y));
}
// 身體擋住球拍時，球拍和手腕周圍也變透明（uPad：拍面中心和半徑，半徑 0 = 不用；uGrip：手腕，移到跟拍面一樣遠）。只有比球拍靠近鏡頭的部分才會
uniform vec4 uPad; uniform vec3 uGrip, uFwd;
float hole(vec3 P, vec3 E) {
  if (uPad.w <= 0.) return 1.;
  float d = dot(uPad.xyz - E, uFwd), k = dot(P - E, uFwd);
  vec3 q = E + (P - E) * d / k - uPad.xyz, g = uGrip - uPad.xyz; // 從眼睛經過這一點，看到球拍那麼遠時離拍面中心多遠
  float r = length(q - g * clamp(dot(q, g) / max(dot(g, g), 1e-5), 0., 1.));
  return 1. - 1.2 * uGhost * (1. - smoothstep(uPad.w, uPad.w * 1.5, r)) * smoothstep(0., .07, d - k);
}
`;
  const FS_TOON = HEAD + SHADOW + GHOST + `in vec3 vP; in vec3 vN; in vec3 vQ; in vec3 vBase; in vec3 vShade; in vec3 vA; in vec2 vUV; out vec4 o;
uniform vec3 uEye, uKey, uRim, uCamX, uCamY; uniform float uInk, uTape, uNew; uniform sampler2D uFace, uTex; uniform vec3 uHead; uniform vec4 uTint;
// 材質：0 布、1 皮膚、2 頭髮、3 亮面、4 不打光、5 臉（貼 2D 的表情）、6 不畫；新的人物：7 臉、8 眼睛和睫毛
void main() {
  vec4 tx = texture(uTex, vUV); // 沒有貼圖的模型是一張全白的圖。透明的部分顏色已經乘過透明度
  float al = min(ghost(vP, uEye), hole(vP, uEye));
  if (uPad.w > 0.) al = mix(al, 1., smoothstep(.24, .35, vQ.x)); // 持拍的前臂和手不變透明
  if (uInk > 0.) { o = vec4(mix(vShade * vShade * tx.rgb * tx.rgb * .55, vec3(1., .97, .90), uTape), mix(1., al, .62)); return; } // 外框線留得比較清楚，看得出人在哪裡
  vec3 N = normalize(vN), V = normalize(uEye - vP);
  float ao = vA.x, m = vA.z, nv = max(dot(N, V), 0.), k = dot(N, uKey) * .5 + .5, sh = mix(1., shadowAt(vP + N * .014, .0012), smoothstep(-.05, .4, dot(N, SUN))); // 燈在正上方，直的面不算影子，胸前才不會整片暗掉
  sh = mix(sh, 1., .6 * uNew); // 新的人物衣服是白的、皺褶畫在貼圖上：影子淡一點，不然頭髮的影子落在肩膀上像髒髒的一塊
  bool skin = m > .5 && m < 1.5, hair = m > 1.5 && m < 2.5, shiny = m > 2.5 && m < 3.5, plain = m > 3.5 && m < 4.5, face = m > 4.5 && m < 5.5;
  k *= mix(face ? .9 : mix(.62, .84, uNew), 1., smoothstep(.15, .95, ao));
  float soft = skin ? .07 : face ? .12 : .035, t = smoothstep(.47 - soft, .47 + soft, k);
  vec3 base = vBase * tx.rgb, shade = vShade * tx.rgb;
  if (m > 7.5 && m < 8.5) { o = vec4(base * mix(.9, 1., mix(1., sh, .35)) * uTint.rgb, tx.a) * al; return; } // 眼睛、睫毛、眉毛：不分亮暗面。疊上去時顏色要先乘過透明度，看穿時才會跟著變淡
  if (m > 6.5 && m < 7.5) { // 臉：大致是亮的，邊緣和下巴才有柔和的影子
    vec3 c = mix(shade, base, mix(1., smoothstep(.16, .46, k), .85));
    c *= mix(.93, 1., mix(1., sh, .35)); c += pow(1. - nv, 3.) * .08;
    o = vec4(c * uTint.rgb, al); return;
  }
  if (face) {
    t = mix(1., smoothstep(.2, .42, k), .8);
    vec3 q = vQ - uHead; vec2 uv = vec2(-q.x / .0089 + 13.5, -q.y / .00857 + 18.) / vec2(27., 36.);
    vec4 f = texture(uFace, uv); float on = 1. - smoothstep(-.045, -.02, q.z);
    vec3 c = mix(shade, base, t); c = mix(c, f.rgb / max(f.a, .001), f.a * on);
    c *= mix(.9, 1., mix(1., sh, .35)); c += pow(1. - nv, 3.) * .10;
    o = vec4(c * uTint.rgb, al); return;
  }
  if (hair) {
    base = mix(mix(shade, base, .82), base * 1.05, smoothstep(.45, .8, vA.y));
    float y = vA.y - .705 + .05 * dot(N, uCamX) * dot(N, uCamX), r = (1. - smoothstep(.012, .026, abs(y))) * smoothstep(.25, .7, nv);
    vec3 c = mix(shade, base, t);
    c = mix(c, min(base * 1.12 + .22, vec3(1.)), r * (.35 + .45 * t));
    base = c; shade = c;
  }
  t *= mix(1., sh, hair ? .5 : .9);
  vec3 c = mix(shade, base, t);
  c *= mix(vec3(1.), mix(vec3(.90, .92, .97), vec3(1.), sh), hair ? .5 : 1.);
  float rim = smoothstep(.58, .86, 1. - nv) * smoothstep(-.15, .55, dot(N, uRim));
  c += rim * mix(vec3(.24, .30, .33), base, .35) * (hair ? mix(.55, .12, uNew) : .7); // 新的頭髮一束一束，每一束的邊都亮會很碎
  if (shiny) { vec3 H = normalize(uKey + V); c += pow(max(dot(N, H), 0.), 46.) * .55 * t; }
  if (plain) c = base;
  o = vec4(c * uTint.rgb, al);
}`;
  // 球桌腳、圍板這些不會動的東西：柔和的漸層，不是動畫的兩階色
  const FS_PROP = HEAD + SHADOW + `in vec3 vP; in vec3 vN; in vec3 vQ; in vec3 vBase; in vec3 vShade; in vec3 vA; out vec4 o;
uniform vec3 uEye; uniform vec4 uTint;
void main() {
  vec3 N = normalize(vN), V = normalize(uEye - vP); float ao = vA.x, m = vA.z, sh = shadowAt(vP + N * .01, .001);
  if (m > 3.5) { o = vec4(vBase * mix(.55, 1., ao), 1.); return; }
  vec3 amb = mix(vec3(.20, .27, .33), vec3(.60, .60, .60), N.y * .5 + .5) * ao;
  float d = max(dot(N, normalize(vec3(.12, .9, .42))), 0.);
  vec3 c = mix(vShade, vBase, smoothstep(-.3, .9, N.y * .5 + N.z * .5)) * (amb + vec3(.86, .80, .72) * d * mix(.35, 1., sh));
  vec3 H = normalize(normalize(vec3(-.2, .8, -.35)) + V); float gl = pow(max(dot(N, H), 0.), m > 2.5 ? 60. : 14.);
  c += vec3(1., .95, .88) * gl * (m > 2.5 ? .75 : .06) * ao * sh + pow(1. - max(dot(N, V), 0.), 4.) * vec3(.10, .16, .18) * ao;
  o = vec4(c * uTint.rgb, 1.);
}`;
  const FS_NONE = HEAD + 'void main() {}';
  // 一整片的平面：地板（uTop = 0）和桌面（uTop = 1）。線直接算出來，遠近都是平滑的
  const VS_PLANE = HEAD + `layout(location=0) in vec2 aPos; uniform mat4 uVP; uniform vec4 uRect; uniform float uY; out vec3 vP;
void main() { vP = vec3(mix(uRect.x, uRect.z, aPos.x), uY, mix(uRect.y, uRect.w, aPos.y)); gl_Position = uVP * vec4(vP, 1.); }`;
  const BACKZ = -8, BACKW = 14, BACKH = 9;
  const FS_PLANE = HEAD + SHADOW + `in vec3 vP; out vec4 o; uniform vec3 uEye; uniform float uTop; uniform sampler2D uBack, uFloor; uniform vec4 uTint, uBall;
float under() { return 1. - uBall.w * (1. - smoothstep(uBall.z * .55, uBall.z * 1.35, length(vP.xz - uBall.xy))); } // 球正下方的影子
float line(float d, float w) { float a = fwidth(d) * .75; return 1. - smoothstep(w - a, w + a, abs(d)); }
vec3 back(vec3 P, vec3 R, float lod) { // 遠處的燈和看台在亮面上的倒影
  float t = (${BACKZ.toFixed(1)} - P.z) / min(R.z, -.02); vec3 h = P + R * t;
  return textureLod(uBack, vec2(h.x / ${(BACKW * 2).toFixed(1)} + .5, (h.y - (${FLOOR.toFixed(2)})) / ${BACKH.toFixed(1)}), lod).rgb;
}
void main() {
  vec3 V = normalize(uEye - vP), R = reflect(-V, vec3(0., 1., 0.)); float sh = shadowAt(vP, uTop > .5 ? .0006 : .0012), fr = pow(1. - V.y, 4.);
  if (uTop > .5) {
    vec2 a = abs(vP.xz);
    vec3 c = mix(vec3(.085, .245, .52), vec3(.125, .365, .70), smoothstep(-1.5, 1.6, vP.z));
    c *= .93 + .11 * exp(-dot(vP.xz - vec2(.1, -.15), vP.xz - vec2(.1, -.15)) * .9);
    c = mix(c, vec3(.95, .965, .99), max(max(step(${(HX - 0.02).toFixed(4)}, a.x), step(${(HZ - 0.02).toFixed(4)}, a.y)), line(vP.x, .0018) * .85));
    c *= mix(.52, 1., sh) * mix(vec3(.62, .68, .82), vec3(1.), smoothstep(0., .13, abs(vP.z) + .03));
    c = c * under() + back(vP, R, 4.5) * (.10 + .75 * fr);
    o = vec4(c * uTint.rgb, 1.); return;
  }
  // 地板：比賽區是紅褐色地墊，外面一圈深一點
  float in1 = max(abs(vP.x) - 2.75, max(-4.05 - vP.z, vP.z - 5.2));
  vec3 L = texture(uFloor, vec2((vP.x + 7.) / 14., (8. - vP.z) / 14.)).rgb;
  vec3 c = mix(vec3(.37, .155, .110), vec3(.17, .092, .085), smoothstep(-.01, .01, in1));
  c = mix(c, vec3(.86, .74, .64), line(in1 + .03, .02) * .45);
  c *= L * 1.55 * mix(.55, 1., sh) * under();
  float fz = -4.1; vec3 refl = back(vP, R, 5.);
  if (vP.z > fz) { float t = (fz - vP.z) / min(R.z, -.02), hy = vP.y + R.y * t; refl = mix(vec3(.05, .24, .30), refl, smoothstep(${(FLOOR + 0.62).toFixed(2)}, ${(FLOOR + 0.8).toFixed(2)}, hy)); }
  c += refl * (.03 + .55 * fr) * mix(.7, 1., sh);
  o = vec4(c * uTint.rgb, 1.);
}`;
  // 遠景：Blender 算好的看台照片，貼在很後面的一面牆上
  const VS_BACK = HEAD + `layout(location=0) in vec2 aPos; uniform mat4 uVP; out vec2 vUV;
void main() { vUV = vec2(aPos.x * 2. - .5, aPos.y * 1.6 - .1); gl_Position = uVP * vec4((vUV.x - .5) * ${(BACKW * 2).toFixed(1)}, ${FLOOR.toFixed(2)} + vUV.y * ${BACKH.toFixed(1)}, ${BACKZ.toFixed(1)}, 1.); }`;
  const FS_BACK = HEAD + `in vec2 vUV; out vec4 o; uniform sampler2D uBack; uniform vec4 uTint; void main() { o = vec4(texture(uBack, vUV).rgb * uTint.rgb, 1.); }`;
  // 球網：網目用算的，遠看會自己變成一片半透明；上緣的白帶
  const VS_NET = HEAD + `layout(location=0) in vec2 aPos; uniform mat4 uVP; uniform vec2 uSway; out vec2 vS;
void main() { vS = vec2((aPos.x * 2. - 1.) * ${NET_X.toFixed(4)}, aPos.y * ${(NET_H - 0.004).toFixed(4)});
  float k = sin(aPos.x * 3.14159) * aPos.y; gl_Position = uVP * vec4(vS.x, vS.y, uSway.x * k, 1.); }`;
  const FS_NET = HEAD + `in vec2 vS; out vec4 o; uniform vec4 uTint;
void main() {
  vec2 g = vS / .0145, w = fwidth(g), d = abs(fract(g) - .5); vec2 a = smoothstep(vec2(.5) - .07 - w, vec2(.5) - .07 + w * .5, d);
  float m = max(a.x, a.y), far = clamp(max(w.x, w.y) * 1.1 - .25, 0., 1.); m = mix(m, .34, far);
  float tape = smoothstep(${(NET_H - 0.0175).toFixed(4)}, ${(NET_H - 0.0165).toFixed(4)}, vS.y);
  o = mix(vec4(vec3(.05, .09, .14), m * .8 + .10), vec4(.95, .965, .98, 1.), tape); o.rgb *= uTint.rgb;
}`;
  // 球：一張永遠面向鏡頭的圓，用算的畫出立體感和旋轉的花紋
  const VS_BALL = HEAD + `layout(location=0) in vec2 aPos; uniform mat4 uVP; uniform vec3 uAt; uniform vec4 uSizePx; out vec2 vC;
void main() { vC = (aPos * 2. - 1.) * uSizePx.w; gl_Position = uVP * vec4(uAt, 1.); gl_Position.xy += vC * uSizePx.x * uSizePx.yz * gl_Position.w; }`;
  const FS_BALL = HEAD + `in vec2 vC; out vec4 o; uniform mat3 uSpin; uniform vec4 uCol, uCol2;
void main() {
  float r = length(vC), aa = fwidth(r);
  float glow = exp(-r * r * .42) * (1. - smoothstep(2.4, 3.2, r));
  vec3 g = uCol.a > 0. ? uCol.rgb : vec3(1., .94, .82); float ga = glow * (uCol.a > 0. ? .62 : .34);
  float inBall = 1. - smoothstep(1. - aa, 1. + aa, r), ring = uCol.a > 0. ? (1. - smoothstep(1.22 - aa, 1.22 + aa, r)) * smoothstep(1. - aa, 1., r) : 0.;
  vec3 n = vec3(vC, sqrt(max(0., 1. - min(r * r, 1.)))), b = uSpin * n;
  vec3 c = mix(vec3(.80, .77, .74), vec3(1.), smoothstep(-.5, .6, dot(n, normalize(vec3(-.35, .8, .5)))));
  c += pow(max(dot(n, normalize(vec3(-.3, .62, .75))), 0.), 24.) * .25;
  if (uCol.a > 0.) { float a = atan(b.y, b.z), st = abs(sin(a * 1.5)); c = mix(c, uCol.rgb, smoothstep(.62, .82, st) * (1. - smoothstep(.82, 1., abs(b.x))) * .95); }
  vec3 rc = vC.x < 0. ? uCol2.rgb : uCol.rgb;
  vec3 k = mix(g, rc, ring); float al = max(ga, ring * .95);
  k = mix(k, c, inBall); al = mix(al, 1., inBall);
  o = vec4(k * al, al);
}`;
  // 線（軌跡、球的尾巴）：頂點自己帶顏色，v 是離中心線多遠（-1～1）
  const VS_LINE = HEAD + `layout(location=0) in vec4 aPos; layout(location=1) in vec4 aCol; uniform mat4 uVP; out vec4 vCol; out float vV;
void main() { vCol = aCol; vV = aPos.w; gl_Position = uVP * vec4(aPos.xyz, 1.); }`;
  const FS_LINE = HEAD + `in vec4 vCol; in float vV; out vec4 o; uniform float uCore;
void main() { float d = abs(vV), a = max(1. - smoothstep(uCore - fwidth(d), uCore + fwidth(d), d), .30 * (1. - d) * (1. - d)); o = vec4(vCol.rgb, 1.) * (vCol.a * a); }`;
  // 最後蓋一層暗角
  const VS_FULL = HEAD + `layout(location=0) in vec2 aPos; out vec2 vUV; void main() { vUV = aPos * 2. - 1.; gl_Position = vec4(vUV, 0., 1.); }`;
  const FS_POST = HEAD + `in vec2 vUV; out vec4 o; uniform vec4 uTint; void main() { float r = length(vUV * vec2(.86, .8)); o = vec4(0., .012, .03, smoothstep(.62, 1.35, r) * .62 * uTint.a); }`;

  const hex = (h) => { const n = parseInt(h.slice(1), 16); return h.length === 4 ? [((n >> 8) & 15) / 15, ((n >> 4) & 15) / 15, (n & 15) / 15] : [(n >> 16) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255]; };
  const rgb = (s) => s.split(',').map((v) => Number(v) / 255);

  // ---------------- 畫 ----------------
  // o：{ drawFace(ctx, id, state) 把臉畫到貼圖上 }。沒有 WebGL2 時回傳 null
  function create(canvas, base, o) {
    const gl = canvas.getContext('webgl2', { antialias: true, alpha: false, depth: true, stencil: false, powerPreference: 'high-performance' });
    if (!gl) return null;
    const data = decode(base), rig = makeRig(data.rig), rigs = {};
    const prog = (vs, fs) => {
      const p = gl.createProgram(), sh = [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]].map(([k, src]) => { const s = gl.createShader(k); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s); return s; });
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error('3D 著色器：' + (gl.getShaderInfoLog(sh[0]) || gl.getShaderInfoLog(sh[1]) || gl.getProgramInfoLog(p)));
      const u = {}, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
      for (let i = 0; i < n; i++) { const a = gl.getActiveUniform(p, i), k = a.name.replace(/\[0\]$/, ''); u[k] = gl.getUniformLocation(p, a.name); }
      return { p, u };
    };
    const P = {
      toon: prog(VS_BODY, FS_TOON), prop: prog(VS_BODY, FS_PROP), depth: prog(VS_BODY, FS_NONE), plane: prog(VS_PLANE, FS_PLANE), back: prog(VS_BACK, FS_BACK),
      net: prog(VS_NET, FS_NET), ball: prog(VS_BALL, FS_BALL), line: prog(VS_LINE, FS_LINE), post: prog(VS_FULL, FS_POST),
    };
    const quadVao = gl.createVertexArray();
    gl.bindVertexArray(quadVao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    const quad = () => { gl.bindVertexArray(quadVao); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); };
    const meshes = {};
    function upload(m) {
      const vao = gl.createVertexArray(), { idx, from } = m.solid === undefined ? armLast(m) : { idx: m.idx, from: m.idx.length }, size = m.uv ? 24 : 20, buf = interleave(m), vbo = gl.createBuffer();
      gl.bindVertexArray(vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, vbo); gl.bufferData(gl.ARRAY_BUFFER, buf, m.moves ? gl.DYNAMIC_DRAW : gl.STATIC_DRAW);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
      const at = (l, n, type, off, norm) => { gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, n, type, norm, size, off); };
      at(0, 3, gl.UNSIGNED_SHORT, 0, true); at(1, 2, gl.BYTE, 6, true); at(2, 4, gl.UNSIGNED_BYTE, 8, true); at(4, 4, gl.UNSIGNED_BYTE, 16, true);
      gl.enableVertexAttribArray(3); gl.vertexAttribIPointer(3, 4, gl.UNSIGNED_BYTE, size, 12);
      if (m.uv) at(5, 2, gl.UNSIGNED_SHORT, 20, true);
      gl.bindVertexArray(null);
      return { vao, vbo, buf, n: idx.length, arm: from, solid: m.solid === undefined ? idx.length : m.solid * 3, min: m.min, size: m.size };
    }
    const mesh = (id) => meshes[id] || (meshes[id] = upload(data[id]));
    const palettes = {};
    function palette(key, colors) {
      if (palettes[key]) return palettes[key];
      const a = new Float32Array(64 * 4);
      colors.forEach(([b, s, m], i) => { a.set([...hex(b), m], i * 8); a.set([...hex(s), 0], i * 8 + 4); });
      return (palettes[key] = a);
    }
    // 貼圖：遠景、地板的光（還沒載入時先用一個顏色頂著）、臉
    const tex = (unitN, w, h, px, mip) => {
      const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unitN); gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, px);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, mip ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
      if (mip) gl.generateMipmap(gl.TEXTURE_2D);
      return t;
    };
    const T = { back: tex(1, 1, 1, new Uint8Array([12, 34, 44, 255]), true), floor: tex(2, 1, 1, new Uint8Array([165, 160, 155, 255]), true), white: tex(5, 1, 1, new Uint8Array([255, 255, 255, 255])) };
    // 新的人物自己的貼圖（臉、眼睛、衣服、頭髮在同一張）。顏色先乘上透明度，睫毛的邊緣縮小時才不會混到別的顏色
    const skins = {};
    function loadSkin(id) {
      return new Promise((ok, no) => {
        const im = new Image();
        im.onload = () => {
          if (gl.isContextLost()) { ok(); return; }
          const t = tex(5, 1, 1, null);
          gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, im); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
          gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
          const an = gl.getExtension('EXT_texture_filter_anisotropic'); if (an) gl.texParameterf(gl.TEXTURE_2D, an.TEXTURE_MAX_ANISOTROPY_EXT, 4);
          skins[id] = t; ok();
        };
        im.onerror = () => no(new Error('tex ' + id)); im.src = data[id].tex;
      });
    }
    const image = (name, t, unitN) => {
      const src = data[name] && data[name].src; if (!src) return;
      const im = new Image();
      im.onload = () => { if (gl.isContextLost()) return; gl.activeTexture(gl.TEXTURE0 + unitN); gl.bindTexture(gl.TEXTURE_2D, t); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, im); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); gl.generateMipmap(gl.TEXTURE_2D); };
      im.src = src;
    };
    image('back', T.back, 1); image('floor', T.floor, 2);
    const FACE = 256;
    function makeFace() {
      const c = document.createElement('canvas'); c.width = c.height = FACE;
      return { c, x: c.getContext('2d'), key: '', t: tex(3, FACE, FACE, null, true) };
    }
    // 新的人物：表情有變才重算臉的頂點。每個人自己一份，兩個人用同一個造型時表情才不會一樣
    function moveFace(F, id, st) {
      const m = data[id + '.face'];
      if (F.id !== id) { F.id = id; F.mesh = upload(m); F.w = null; F.key = ''; }
      F.w = mood(st, F.w);
      const key = Object.keys(m.moves).map((k) => Math.round(F.w[k] * 60)).join() + ',' + Math.round(F.w.look * 12);
      if (key === F.key) return;
      F.key = key;
      shapeFace(m, F.w, new DataView(F.mesh.buf), m.uv ? 24 : 20);
      gl.bindBuffer(gl.ARRAY_BUFFER, F.mesh.vbo); gl.bufferSubData(gl.ARRAY_BUFFER, 0, F.mesh.buf);
    }
    function paintFace(F, id, st) {
      if (data[id + '.face']) { moveFace(F, id, st); return; }
      const key = [id, st.mood, st.blink, st.focus, Math.round(st.look * 3), st.mood === 'sad' && !st.reduced ? Math.floor(st.t / 60) : 0].join();
      gl.activeTexture(gl.TEXTURE3); gl.bindTexture(gl.TEXTURE_2D, F.t);
      if (key === F.key) return;
      F.key = key;
      const x = F.x; x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, FACE, FACE);
      x.setTransform(FACE / 27, 0, 0, FACE / 36, (FACE * 13.5) / 27, (FACE * 84) / 36); // 畫布剛好放得下臉（skins.js 的座標：x ±13.5、y -84～-48）
      if (o && o.drawFace) o.drawFace(x, id, st);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
      gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, F.c);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
      gl.generateMipmap(gl.TEXTURE_2D);
    }
    // 影子圖
    const SM = 1024, shadowTex = gl.createTexture(), shadowFb = gl.createFramebuffer();
    gl.activeTexture(gl.TEXTURE4); gl.bindTexture(gl.TEXTURE_2D, shadowTex);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, SM, SM);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.bindFramebuffer(gl.FRAMEBUFFER, shadowFb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shadowTex, 0);
    gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    const LIGHT = lightMatrix(unit([0.22, 1, 0.12]), [-2.6, FLOOR, -4.4, 2.6, 1.15, 4.7]);

    // 線的頂點：每幀重新填
    const lineBuf = gl.createBuffer(), lineVao = gl.createVertexArray();
    let LV = new Float32Array(8 * 6000), ln = 0;
    gl.bindVertexArray(lineVao); gl.bindBuffer(gl.ARRAY_BUFFER, lineBuf); gl.bufferData(gl.ARRAY_BUFFER, LV.byteLength, gl.DYNAMIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 32, 0); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 4, gl.FLOAT, false, 32, 16);
    gl.bindVertexArray(null);
    function vert(p, v, c, a) { if ((ln + 1) * 8 > LV.length) { const n = new Float32Array(LV.length * 2); n.set(LV); LV = n; } LV.set([p[0], p[1], p[2], v, c[0], c[1], c[2], a], ln * 8); ln++; }
    // 一條面向鏡頭的帶子：pts 每點 [x, y, z]，w(i) 是一半的寬度（公尺），a(i) 是透明度
    function ribbon(pts, w, col, a, eye) {
      const n = pts.length; if (n < 2) return;
      const start = ln; let L0, R0, a0;
      for (let i = 0; i < n; i++) {
        const t = sub(pts[Math.min(n - 1, i + 1)], pts[Math.max(0, i - 1)]); let s = cross(t, sub(eye, pts[i])); const l = len(s);
        if (l < 1e-9) s = [1, 0, 0]; else s = s.map((v) => v / l);
        const k = w(i), L = add(pts[i], s, k), R = add(pts[i], s, -k), al = a(i);
        if (ln > start || i > 0) { vert(L0, -1, col, a0); vert(R0, 1, col, a0); vert(L, -1, col, al); vert(L, -1, col, al); vert(R0, 1, col, a0); vert(R, 1, col, al); }
        L0 = L; R0 = R; a0 = al;
      }
    }

    let VP = null, eye = [0, 0, 0], fwd = [0, 0, -1], camX = [1, 0, 0], camY = [0, 1, 0], W = 1, H = 1, tint = [1, 1, 1, 1], lost = false;
    canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); lost = true; });
    const use = (p) => {
      gl.useProgram(p.p); const u = p.u;
      if (u.uVP) gl.uniformMatrix4fv(u.uVP, false, VP);
      if (u.uEye) gl.uniform3fv(u.uEye, eye);
      if (u.uCamX) gl.uniform3fv(u.uCamX, camX); if (u.uCamY) gl.uniform3fv(u.uCamY, camY);
      if (u.uShadow) gl.uniform1i(u.uShadow, 4); if (u.uLight) gl.uniformMatrix4fv(u.uLight, false, LIGHT);
      if (u.uBack) gl.uniform1i(u.uBack, 1); if (u.uFloor) gl.uniform1i(u.uFloor, 2); if (u.uFace) gl.uniform1i(u.uFace, 3); if (u.uTex) gl.uniform1i(u.uTex, 5);
      if (u.uTint) gl.uniform4fv(u.uTint, tint);
      return u;
    };
    const KEY = unit([-0.40, 0.56, 0.72]), RIM = unit([0.35, 0.45, -0.82]);
    function setModel(u, id, M, own) { const m = own || mesh(id); gl.uniform3fv(u.uMin, m.min); gl.uniform3fv(u.uSize, m.size); if (M) gl.uniform4fv(u.uBone, M); gl.bindVertexArray(m.vao); return m; }
    const drawM = (m, arm) => gl.drawElements(gl.TRIANGLES, arm ? m.n - m.arm : m.solid, gl.UNSIGNED_SHORT, arm ? m.arm * 2 : 0); // arm：只畫持拍的前臂和手

    // 一個人：{ skin, M 骨頭矩陣, hand, face, ghost, flat, colors }
    const IDENT = new Float32Array(MAX_BONES * 12); for (let i = 0; i < MAX_BONES; i++) { IDENT[i * 12] = IDENT[i * 12 + 5] = IDENT[i * 12 + 10] = 1; }
    const paddleM = new Float32Array(12);
    function paddleMatrix(h) { // 球拍的座標：y 往拍頭、-z 是紅面，原點在手心
      const [y, r, q] = h.f;
      for (let i = 0; i < 3; i++) paddleM.set([-q[i], y[i], -r[i], h.o[i]], i * 4);
      return paddleM;
    }
    const NOFLAT = [0, 1];
    function partsOf(p) {
      const m = data[p.skin], face = p.skin + '.face', F = p.tex && p.tex.id === p.skin ? p.tex.mesh : null;
      return [[m.base, p.M], [p.skin, p.M], [face, p.M, F]].filter(([id]) => data[id]);
    }
    // part：'arm' 只畫球拍和拿著它的前臂、'body' 不畫球拍，沒寫就全部畫
    function drawPerson(p, u, part) {
      gl.uniform2fv(u.uFlat, p.flat || NOFLAT);
      if (u.uPal) { gl.uniform4fv(u.uPal, palette(p.key || p.skin, p.colors || data[p.skin].colors)); gl.activeTexture(gl.TEXTURE5); gl.bindTexture(gl.TEXTURE_2D, skins[p.skin] || T.white); }
      for (const [id, M, own] of partsOf(p)) {
        const m = setModel(u, id, M, own);
        if (part !== 'clear') drawM(m, part === 'arm'); else if (m.solid < m.n) gl.drawElements(gl.TRIANGLES, m.n - m.solid, gl.UNSIGNED_SHORT, m.solid * 2);
      }
      if (part === 'clear') return;
      if (u.uPal) gl.bindTexture(gl.TEXTURE_2D, T.white);
      if (p.hand && data.paddle && part !== 'body') {
        if (u.uPal) gl.uniform4fv(u.uPal, palette('paddle', data.paddle.colors));
        if (u.uTape) gl.uniform1f(u.uTape, part === 'arm' ? 1 : 0); // 自己的球拍邊緣是亮的（像拍緣的護邊），疊在深色的東西上也看得到
        drawM(setModel(u, 'paddle', paddleMatrix(p.hand)));
        if (u.uTape) gl.uniform1f(u.uTape, 0);
      }
    }

    function shadowPass(S) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, shadowFb); gl.viewport(0, 0, SM, SM);
      gl.clear(gl.DEPTH_BUFFER_BIT); gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND);
      gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.5, 2); gl.disable(gl.CULL_FACE);
      const u = (gl.useProgram(P.depth.p), P.depth.u);
      gl.uniformMatrix4fv(u.uVP, false, LIGHT); gl.uniform4f(u.uEdge, 0, 0, 0, 0); gl.uniform2fv(u.uFlat, NOFLAT);
      if (data.table) drawM(setModel(u, 'table', IDENT));
      for (const p of S.people || []) drawPerson(p, u);
      gl.disable(gl.POLYGON_OFFSET_FILL); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    }
    function toon(p) {
      const u = use(P.toon), ghost = p.ghost || 0, see = ghost && p.hand && data.paddle, ink = p.line === 0 ? 0 : p.line || 1.3;
      gl.uniform3fv(u.uKey, KEY); gl.uniform3fv(u.uRim, RIM); gl.uniform1f(u.uSoft, 1.4); gl.uniform3fv(u.uHead, data.rig.head); gl.uniform1f(u.uNew, rigs[p.skin] ? 1 : 0);
      if (p.face) paintFace(p.tex, p.faceId || p.skin, p.face);
      const paint = (part) => { // 先上色，再畫外框線
        gl.uniform1f(u.uInk, 0); gl.uniform4f(u.uEdge, 0, 0, 0, 0); gl.cullFace(gl.BACK); drawPerson(p, u, part);
        if (ink) {
          gl.uniform1f(u.uInk, 1); gl.uniform4f(u.uEdge, ink, 2 / W, 2 / H, 0); gl.cullFace(gl.FRONT);
          gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(3, 12); // 往後推一點：衣服的皺褶裡才不會冒出黑色碎線
          drawPerson(p, u, part); gl.cullFace(gl.BACK); gl.disable(gl.POLYGON_OFFSET_FILL);
        }
        if (part === 'arm' || !data[p.skin + '.face']) return;
        gl.uniform1f(u.uInk, 0); gl.uniform4f(u.uEdge, 0, 0, 0, 0); gl.disable(gl.CULL_FACE); // 眼珠、睫毛、眉毛是半透明的，最後疊上去
        premul(); gl.depthMask(false); drawPerson(p, u, 'clear'); gl.depthMask(true); gl.enable(gl.CULL_FACE); gl.disable(gl.BLEND);
      };
      gl.uniform1f(u.uGhost, 0); gl.uniform4f(u.uPad, 0, 0, 0, 0);
      if (!ghost) { paint(); return; }
      if (see) { // 自己的球拍一定要看得到：球拍和前臂先畫好，身體再蓋上去，擋住的地方是透明的
        paint('arm');
        const { o, f: [y] } = p.hand, at = add(o, y, 0.13), wr = sub(add(o, y, -0.05), eye), k = dot(sub(at, eye), fwd) / dot(wr, fwd);
        gl.uniform4f(u.uPad, at[0], at[1], at[2], 0.1); gl.uniform3fv(u.uGrip, add(eye, wr, k)); gl.uniform3fv(u.uFwd, fwd);
      }
      const part = see ? 'body' : undefined;
      gl.uniform1f(u.uInk, 0); gl.uniform4f(u.uEdge, 0, 0, 0, 0); // 半透明的人先只畫深度，才不會看到身體裡面
      gl.colorMask(false, false, false, false); drawPerson(p, u, part); gl.colorMask(true, true, true, true); gl.depthFunc(gl.LEQUAL);
      gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE);
      gl.uniform1f(u.uGhost, ghost); paint(part);
      gl.disable(gl.BLEND); gl.depthFunc(gl.LESS);
    }
    function props(list) {
      const u = use(P.prop); gl.uniform1f(u.uSoft, 1.2); gl.uniform2fv(u.uFlat, NOFLAT); gl.uniform4f(u.uEdge, 0, 0, 0, 0);
      for (const id of list) if (data[id]) { gl.uniform4fv(u.uPal, palette(id, data[id].colors)); drawM(setModel(u, id, IDENT)); }
    }
    function plane(top, rect, shade) {
      const u = use(P.plane); gl.uniform4fv(u.uBall, shade && !!shade.table === !!top ? [shade.x, shade.z, shade.r, shade.a] : [0, 0, 1, 0]); gl.uniform1f(u.uSoft, top ? 1.6 : 2.6); gl.uniform1f(u.uTop, top ? 1 : 0); gl.uniform4fv(u.uRect, rect); gl.uniform1f(u.uY, top ? 0 : FLOOR); quad();
    }
    const premul = () => { gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.ONE, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE); };
    function flushLines(core) {
      if (!ln) return;
      const u = use(P.line); gl.uniform1f(u.uCore, core);
      gl.bindBuffer(gl.ARRAY_BUFFER, lineBuf); gl.bufferData(gl.ARRAY_BUFFER, LV.subarray(0, ln * 8), gl.DYNAMIC_DRAW);
      premul(); gl.depthMask(false); gl.disable(gl.CULL_FACE); gl.bindVertexArray(lineVao); gl.drawArrays(gl.TRIANGLES, 0, ln);
      gl.depthMask(true); gl.enable(gl.CULL_FACE); gl.disable(gl.BLEND); ln = 0;
    }
    function ball(b) {
      const u = use(P.ball);
      gl.uniform3fv(u.uAt, b.at); gl.uniform4f(u.uSizePx, b.px, 2 / W, 2 / H, 3.2); gl.uniformMatrix3fv(u.uSpin, false, b.spin || [1, 0, 0, 0, 1, 0, 0, 0, 1]);
      const c = b.col ? rgb(b.col) : [1, 1, 1], c2 = b.col2 ? rgb(b.col2) : c;
      gl.uniform4f(u.uCol, c[0], c[1], c[2], b.col ? 1 : 0); gl.uniform4f(u.uCol2, c2[0], c2[1], c2[2], 1);
      premul(); gl.depthMask(false); if (b.over) gl.disable(gl.DEPTH_TEST);
      quad(); gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND);
    }

    // S：{ cam（index.html 的鏡頭）, people: [...], me（最後畫、會看穿的人在 people 裡的編號）, ball, lines(part, ribbon, eye), sway 網子晃多少, top 俯視, bare 只畫人和球（動作檢視）, bg 這時的底色 }
    function draw(S) {
      if (lost || gl.isContextLost()) return false;
      const c = S.cam; W = c.W; H = c.H;
      VP = cameraMatrix(c); eye = [c.x, c.y, c.z]; fwd = [0, -c.sp, -c.cp]; camX = c.rot ? [0, 0, 0] : [1, 0, 0]; camY = [0, c.cp, -c.sp];
      if (c.rot) { camX = [0, c.cp, -c.sp]; camY = [-1, 0, 0]; }
      tint = S.tint || [1, 1, 1, 1];
      gl.activeTexture(gl.TEXTURE4); gl.bindTexture(gl.TEXTURE_2D, shadowTex);
      gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, T.back); gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, T.floor);
      gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK); gl.frontFace(gl.CCW);
      shadowPass(S);
      gl.viewport(0, 0, canvas.width, canvas.height); gl.clearColor(...(S.bg || [0.012, 0.03, 0.045]), 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      const people = S.people || [], meP = S.me === undefined ? null : people[S.me];
      gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE);
      if (!S.bare) { if (!S.top) { use(P.back); quad(); } gl.enable(gl.DEPTH_TEST); const sh = S.ball && S.ball.shade; plane(0, [-14, S.top ? -6 : BACKZ, 14, S.top ? 6 : c.z - 0.25], sh); plane(1, [-HX, -HZ, HX, HZ], sh); }
      gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE);
      if (!S.bare) props(S.top ? ['table'] : ['arena', 'table']);
      for (const p of people) if (p !== meP) toon(p);
      const b = S.ball, far = b && b.at[2] < 0;
      if (S.lines) { S.lines(-1, ribbon, eye); flushLines(0.34); }
      if (b && far) ball(b);
      if (!S.bare) { const u = use(P.net); gl.uniform2f(u.uSway, S.sway || 0, 0); gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE); gl.depthMask(false); gl.disable(gl.CULL_FACE); quad(); gl.enable(gl.CULL_FACE); gl.depthMask(true); gl.disable(gl.BLEND); }
      if (S.top) { ribbon([[-NET_X, NET_H, 0], [NET_X, NET_H, 0]], () => 0.0085, [0.95, 0.965, 0.98], () => 0.95, eye); flushLines(0.86); }
      if (S.lines) { S.lines(1, ribbon, eye); flushLines(0.34); }
      if (meP) toon(meP);
      if (b && !far) ball(b); // 過網之後球畫在玩家前面，永遠看得到
      if (!S.bare && !S.top) { const u = use(P.post); gl.uniform4fv(u.uTint, [1, 1, 1, S.dim === undefined ? 1 : S.dim]); gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE); gl.disable(gl.CULL_FACE); quad(); gl.disable(gl.BLEND); }
      gl.bindVertexArray(null);
      return true;
    }
    return {
      gl, rig, draw, makeFace,
      add(pack) { // 再加一個造型（models/<造型>.js）。有貼圖的要等圖片解開
        const d = decode(pack); Object.assign(data, d);
        for (const id of Object.keys(d)) if (d[id].rig) rigs[id] = ownRig(rig, d[id].rig);
        return Promise.all(Object.keys(d).filter((id) => d[id].tex && !skins[id]).map(loadSkin));
      },
      rigOf: (id) => rigs[id] || rig,
      has: (id) => !!data[id], chains: (id) => makeChains(data[id] && data[id].chains), colors: (id) => data[id] && data[id].colors,
      get lost() { return lost || gl.isContextLost(); },
    };
  }

  const API = { cameraMatrix, lightMatrix, decode, interleave, armLast, makeRig, ownRig, mood, shapeFace, poseBones, makeChains, stepChains, mulPoint, mulDir, frame, create, BONES, ID, CHAIN0, MAX_BONES, FISTL, OWN };
  if (typeof module !== 'undefined' && module.exports) { module.exports = API; return; }
  root.R11View3D = API;
})(typeof window !== 'undefined' ? window : this);
