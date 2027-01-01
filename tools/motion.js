// 動作檢視（開發工具）：重複播放一個動作，從背後、側面、正面看，做動作的時候用。一般玩家打開遊戲不會下載這個檔案。
//
// 用法：index.html?motion=<動作>&who=<p|r>&skin=<造型>（畫面下方的面板也可以切換）
//   motion：下面 ACTIONS 的 id（idle、hop、step、fh、bh、smash、chop、block、serve；得分和失分的演出 win、great、game、lose、pity、lost；還有 rally 對打）
//   who：p 玩家、r R-11　　skin：造型的 id（classic、sakura…）
//   view：back 背後、side 側面（持拍手那一邊）、front 正面、game 比賽時的鏡頭　　speed：1、0.5、0.25、0（停住）
//   ui=0：不顯示面板　bare=1：只畫人，沒有球、球桌和地上的線（都是 filmstrip.py 拍圖用）
//
// 動作不是另外畫的：每一輪都用真的引擎餵一顆球，讓球拍打出那一種球，姿勢用 index.html 的 playerPose()，所以看到的就是比賽時的樣子。
// 要加動作：在 ACTIONS 加一行；做好的動作把 todo 拿掉（view3d.test.js 會檢查有沒有真的在動）。
//
// 上半部（create、rehearse）是純計算、不碰畫面，view3d.test.js 會直接 require；下半部的 open() 才用到網頁。
(function (root) {
  'use strict';
  const node = typeof module !== 'undefined' && module.exports;
  const E = node ? require('../engine.js') : root.PingPong, Bot = node ? require('../bot.js') : root.R11Bot;

  // 餵的球：落在離網 land 公尺，飛 tf 秒（遊戲時間）；top 是上旋
  const MID = { land: 0.8, tf: 0.45 }, HIGH = { land: 0.8, tf: 0.62 }, FAST = { land: 0.95, tf: 0.3, top: 0.8 };
  // kind：hit 擊球、serve 發球、point 打到得分、idle 站著、hop 對方擊球時墊步、step 左右跑、rally 對打
  // x：球來的左右位置（自己的視角，正的是持拍手那邊）　secs：一輪幾秒　span、tall：畫面要拍到幾公尺寬、幾公尺高（沒寫是 2）
  // win：看的人得分（kind 是 point 時，id 就是 cheer.js 的哪一種演出）
  // mix：玩家怎麼揮（bot.js）　diff：R-11 怎麼打（engine.js 的 DIFFS）　todo：還沒有做動作　note：現在的樣子，面板上會顯示
  const ACTIONS = [
    { id: 'idle', name: '站著等', kind: 'idle', secs: 3 },
    { id: 'hop', name: '分腿墊步', kind: 'hop', x: 0.1, ball: MID, secs: 3.2, mix: {}, diff: {} },
    { id: 'step', name: '換位移動', kind: 'step', secs: 2.8, span: 2.8 },
    { id: 'fh', name: '正手拉', kind: 'hit', x: 0.2, ball: MID, mix: { loop: 1 }, diff: { attack: 1 } },
    { id: 'bh', name: '反手拉', kind: 'hit', x: -0.55, ball: MID, mix: { loop: 1 }, diff: { attack: 1 } },
    { id: 'smash', name: '扣殺', kind: 'hit', x: 0.2, ball: HIGH, span: 2.5, mix: { smash: 1 }, diff: { smash: 1, smashY: -9 }, note: '現在跟正手拉同一套動作，只有收拍往前下方' },
    { id: 'chop', name: '下旋', kind: 'hit', x: 0.2, ball: MID, mix: { chop: 1 }, diff: { spin: 1 }, note: '現在身體跟正手拉一樣，只有拍子從上往下切' },
    { id: 'block', name: '擋球', kind: 'hit', x: 0.1, ball: FAST, force: true, note: '現在身體跟正手拉一樣，只是收拍很短', noteR: '現在身體跟正手拉一樣，只是收拍很短。R-11 比賽中不會擋球，連線對手才會' },
    { id: 'serve', name: '發球', kind: 'serve', secs: 3.6, note: '球有拋，但手一直跟著球，看起來沒拋；揮拍跟正手拉一樣' },
    { id: 'win', name: '得分', kind: 'point', win: true, secs: 4.8, span: 2.5, tall: 2.7 },
    { id: 'great', name: '精彩得分', kind: 'point', win: true, secs: 4.8, span: 2.5, tall: 2.7, note: '扣殺得分，或來回超過 8 拍' },
    { id: 'game', name: '拿下整局', kind: 'point', win: true, secs: 7.6, span: 2.5, tall: 2.7 },
    { id: 'lose', name: '失分', kind: 'point', win: false, secs: 4.8, span: 2.5, tall: 2.7 },
    { id: 'pity', name: '可惜的失分', kind: 'point', win: false, secs: 4.8, span: 2.5, tall: 2.7, note: '被扣殺，或來回超過 8 拍' },
    { id: 'lost', name: '輸掉整局', kind: 'point', win: false, secs: 7.6, span: 2.5, tall: 2.7 },
    { id: 'rally', name: '對打', kind: 'rally', span: 2.8 },
  ];
  const SMASH = ACTIONS.find((a) => a.id === 'smash'), LOOP = ACTIONS.find((a) => a.id === 'fh'); // 得分、失分都是一球打過去，對面接不到：精彩的和可惜的是扣殺，其他是正手拉
  // R-11 只打指定的球：不失誤、不變化、不退台
  const PLAIN = { rErr: 0, rErrK: 0, rSpinErr: 0, rNoise: 0, rFar: 0, smash: 0, drop: 0, corner: 0, attack: 0, spin: 0 };
  const MOVE = { at: 0.4, secs: 0.35, half: 1.4, x: 0.6 }; // 左右跑：第 0.4 秒起跑，手指 0.35 秒滑到另一邊；半輪後跑回來
  const MID_X = -0.3, MID_Z = -0.3; // 轉台的中心離引擎裡的身體多遠（往左、往球桌）：這樣整個人加球拍才會在畫面中間
  const other = (w) => (w === 'p' ? 'r' : 'p'), smooth = (t) => { t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t); };
  const seeded = (a) => () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

  // 從對面餵一顆球給 to
  function feed(g, to, x, f) {
    const s = to === 'p' ? 1 : -1, b = g.ball, top = f.top || 0;
    b.x = s * x; b.y = 0.25; b.z = -s * 1.55;
    Object.assign(b, E.aimVelocity(b, s * x, s * f.land, f.tf, { top, side: 0 }), { spinTop: top, spinSide: 0, spin: top ? 'top' : 'none' });
    Object.assign(g, { phase: 'rally', hitter: other(to), recvBounced: false, netTouched: false, netHit: false, rallyHits: 1, lastPerfect: false, hint: null, sweet: null });
    g.lastShot[g.hitter] = 'drive'; g.robot.plan = null;
    if (to === 'p') { g.hint = E.predictBounce(g, 'p'); g.sweet = E.predictSweet(g, 'p'); } else E._test.planRobot(g);
  }

  // 一個動作。每一格：先 step(dt)，再 E.update(game, dt)，算姿勢之前 look(lastStroke)
  //   game 這一局　loop 第幾輪（第 0 輪是暖身：人剛從原地開始）　t 這一輪過了幾秒　since 離重點（擊球、得分、起跑；墊步是對方擊球）幾秒，還沒到是 null
  function create(id, who, opts) {
    const o = Object.assign({ diff: 'normal', style: 'classic', seed: 1 }, opts), A = ACTIONS.find((a) => a.id === id) || ACTIONS.find((a) => a.id === 'fh');
    const me = who === 'r' ? 'r' : 'p', s = me === 'p' ? 1 : -1, K = A.kind, rally = K === 'rally', secs = A.secs || 3.2;
    const shot = K === 'hit' || K === 'hop' ? A : K === 'point' ? (/^(great|pity)$/.test(A.id) ? SMASH : LOOP) : null, big = A.id === 'game' || A.id === 'lost', hitter = K === 'hop' || K === 'point' && !A.win ? other(me) : me; // 誰打這一球
    const rnd = rally ? seeded(o.seed) : () => 0.5; // 固定的亂數，每一輪、每次打開都一樣
    const g = E.createGame(o.diff, { rng: rnd, style: rally ? o.style : 'classic', first: K === 'serve' ? me : K === 'idle' ? other(me) : 'p', bestOf: big ? 5 : 1 });
    if (!rally) g.diff = Object.assign({}, g.diff, PLAIN, shot && shot.diff, K === 'point' ? hitter === 'r' ? null : { rSpeed: 0.15 } : null);
    const bot = rally ? Bot.create({ rng: rnd, mix: { smash: 0.12, chop: 0.06, loop: 0.35, far: 0.25 } })
      : shot && (hitter === 'p' || K === 'hop') ? Bot.create({ rng: rnd, mix: Object.assign({ smash: 0, chop: 0, loop: 0, far: 0 }, shot.mix) }) : null;
    // 玩家站的地方：要打球就站在球來的位置；R-11 得分時站遠一點，才接不到
    const home = { x: shot && hitter === 'p' ? shot.x : K === 'point' ? -0.45 : 0, z: E.PAD.restZ }, aim = { x: home.x, z: home.z };
    const mid = me === 'p' ? home.x : hitter === 'r' && shot ? shot.x / 2 : 0;
    let n0 = 0, n1 = 0; // 這一輪開始時打了幾下：重點是誰擊球、被看的人
    const m = {
      id: A.id, who: me, game: g, loop: 0, t: 0, since: null, type: A.force && me === 'r' ? A.id : null, secs: rally ? Infinity : secs, span: A.span || 2, tall: A.tall || 2,
      center: [s * (0.55 * mid - 0.1 + MID_X), s * (E.PAD.restZ + E.BODY.back + MID_Z)], follow: rally, // 轉台的中心（世界座標 x、z）；對打時跟著人走
      ball: K !== 'step', // 左右跑時球在對手手上，轉台上不用畫
      step(dt) {
        m.t += dt;
        if (m.t >= m.secs) { m.loop++; begin(); }
        if (K === 'serve' && me === 'p' && m.t >= 0.8) E.serve(g);
        if (K === 'step') run();
        if ((K === 'hit' || K === 'serve' || K === 'hop') && g.totalHits[me] > (K === 'hop' ? n1 : n0) && (g.phase === 'rally' || g.phase === 'serve')) { // 打完了：對面站著不動，球過網後這一球就結束
          if (me === 'p') g.robot.plan = null; else g.hint = g.sweet = null;
          if (s * g.ball.z < 0) { g.phase = 'dead'; g.timer = 1e9; }
        }
        if (rally && g.phase === 'serveWait' && g.score.p + g.score.r > 8) g.score.p = g.score.r = 0; // 永遠打不完
        hand(dt);
      },
      look(last) {
        if (m.type && last) last[me] = m.type;
        const n = K === 'point' ? g.score.p + g.score.r : g.totalHits[K === 'hop' ? hitter : me];
        if (K === 'idle') m.since = m.t;
        else if (K === 'step') m.since = m.t >= MOVE.at ? m.t - MOVE.at : null;
        else if (n > n0) { if (m.at === null || rally) m.at = m.t; if (rally) n0 = n; } // 拿下整局後下一局從 0:0 開始，n 會變小：at 已經記下來了
        if (m.at !== null) m.since = m.t - m.at;
      },
      at: null,
    };
    function begin() {
      m.t = 0; m.since = m.at = null;
      if (K === 'idle' && m.loop || rally) return;
      g.score.p = g.score.r = 0; if (big) { g.score[hitter] = 10; Object.assign(g.match, { games: { p: 0, r: 0 }, gameNo: 1, history: [] }); g.gameWinner = null; g.first = 'p'; } // 再一分就拿下這一局
      n0 = K === 'point' ? g.score.p + g.score.r : g.totalHits[K === 'hop' ? hitter : me]; n1 = g.totalHits[me];
      if (K === 'serve' || K === 'idle') { E._test.resetForServe(g); g.timer = K === 'serve' ? 0.8 : 1e9; }
      else if (shot) feed(g, hitter, shot.x, shot.ball);
      else { Object.assign(g, { phase: 'rally', hitter: 'p', hint: null, sweet: null }); g.robot.plan = null; } // 輪到 R-11 接球時它才會跑
    }
    // 左右跑：球停在對面的球拍上。玩家是手指帶著球拍滑過去，R-11 用它自己跑步的速度
    function run() {
      const t = m.t, back = t >= MOVE.half, k = smooth((t - MOVE.at - (back ? MOVE.half : 0)) / MOVE.secs), x = MOVE.x * (back ? 1 - 2 * k : 2 * k - 1);
      const b = g.ball, q = me === 'p' ? g.robot : g.pad;
      Object.assign(b, { x: q.x, y: 0.2, z: q.z + s * 0.05, vx: 0, vy: 0, vz: 0, spinTop: 0, spinSide: 0 });
      if (me === 'p') home.x = aim.x = x;
      else { g.robot.react = 0; g.robot.plan = { x: s * (k > 0 === back ? -MOVE.x : MOVE.x), y: 0.2, z: E.ROB.zRest, path: null, xLim: E.ROB.xMax }; }
    }
    // 玩家的手指。觀戰模式的網頁每一格會把拍子帶回中間，所以目標自己記著
    function hand(dt) {
      const p = g.pad, coming = g.hitter === 'r' && (g.phase === 'rally' || g.phase === 'serve');
      p.tx = aim.x; p.tz = aim.z;
      if (!coming) { const k = 1 - Math.exp(-dt * 4); p.tx += (home.x - p.tx) * k; p.tz += (home.z - p.tz) * k; } // 打完先收拍再走回去
      if (bot && (coming || rally)) bot.step(g, dt);
      aim.x = p.tx; aim.z = p.tz;
      if (coming && K === 'point') p.tx -= 0.28 * Math.min(1, Math.max(0, (p.z - g.ball.z) / 0.5)); // 往旁邊揮，扣到角落，R-11 才搆不到
    }
    begin();
    return m;
  }

  // 排練：不畫畫面，算出第 loop 輪的重點（擊球、得分、起跑、對方擊球）在第幾格。filmstrip.py 用它對時間；算完要再開一次新的才能播
  function rehearse(id, who, dt, loop, opts) {
    const m = create(id, who, opts);
    for (let i = 1; i < 6000; i++) {
      m.step(dt); E.update(m.game, dt); m.game.events.length = 0; m.look();
      if ((m.loop === loop || m.follow) && m.since !== null) return i;
    }
    return null;
  }

  // ---------------- 畫面 ----------------
  const VIEWS = [{ id: 'back', name: '背後', p: 0, r: 180 }, { id: 'side', name: '側面', p: -90, r: 90 }, { id: 'front', name: '正面', p: 180, r: 0 }, { id: 'game', name: '比賽' }]; // 要轉幾度，那一面才朝著鏡頭
  const SPEEDS = [[1, '1×'], [0.5, '½×'], [0.25, '¼×'], [0, '停']];
  const STAGE = 3.2, FAR = 9, TILT = 7 * Math.PI / 180; // 轉台離球桌遠一點（球桌的影子才不會落在人身上）、鏡頭離人幾公尺（遠才不會變形）、往下看幾度
  const ROOM = { head: 0.33, hip: 0.2, shL: 0.12, shR: 0.12, elL: 0.08, elR: 0.08, handL: 0.1, handR: 0.1, blade: 0.13, kneeL: 0.1, kneeR: 0.1, ankL: 0.17, ankR: 0.17 }; // 裁圖時每個關節旁邊留幾公尺
  const CSS = `
.game.motion > :not(canvas):not(.mo) { display: none !important; }
.game.motion #cv { cursor: default; }
.mo { position: absolute; left: 0; right: 0; bottom: 0; z-index: 9; display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; padding: 10px max(12px, var(--sl)) 12px; background: rgba(12, 16, 36, 0.94); border-top: 1px solid var(--line); font-size: 14px; }
.mo h1 { margin: 0; font-size: 17px; font-weight: 900; }
.mo-head { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 10px; flex: 1 1 100%; min-height: 26px; }
.mo-todo { background: var(--accent); color: var(--accent-fg); font-weight: 900; font-size: 12px; border-radius: 999px; padding: 2px 10px; }
.mo-note { color: var(--muted); font-size: 13px; }
.mo-head a { margin-left: auto; color: var(--teal); font-weight: 700; }
.mo select, .mo button { height: 40px; border: 1px solid var(--line); background: var(--panel-2); color: var(--fg); font: inherit; font-weight: 700; }
.mo select { border-radius: 10px; padding: 0 8px; }
.mo-seg { display: flex; }
.mo-seg button { padding: 0 12px; border-left-width: 0; }
.mo-seg button:first-child { border-left-width: 1px; border-radius: 10px 0 0 10px; }
.mo-seg button:last-child { border-radius: 0 10px 10px 0; }
.mo-seg button[aria-pressed="true"] { background: var(--accent); border-color: var(--accent); color: var(--accent-fg); }
.mo-seg button:disabled { opacity: 0.4; }`;

  // api：index.html 的 openMotion() 給的東西。回傳的 step、now、draw 由主迴圈每一格呼叫
  function open(api) {
    const { SK, V3, d3, gameEl, ctx } = api, q = new URLSearchParams(location.search), el = (tag, cls, text) => Object.assign(document.createElement(tag), { className: cls || '', textContent: text || '' });
    const one = (v, list, d) => (list.includes(v) ? v : d);
    const S = {
      motion: one(q.get('motion'), ACTIONS.map((a) => a.id), 'fh'), who: one(q.get('who'), ['p', 'r'], 'p'), skin: api.skin(q.get('skin')),
      view: one(q.get('view'), VIEWS.map((v) => v.id), 'back'), speed: q.has('speed') ? one(Number(q.get('speed')), SPEEDS.map((v) => v[0]), 1) : 1,
    };
    const bare = q.get('bare') === '1';
    let m = null, real = null, virt = 0, cam = null, put = null, buf = null, panel = null;
    const act = () => ACTIONS.find((a) => a.id === S.motion);
    const turntable = () => S.view !== 'game' && d3.live; // 2D 的人是照比賽的鏡頭畫的，轉不過去
    function play() { m = create(S.motion, S.who, { style: SK.byId[S.skin].style }); api.play(m.game); api.fresh(); api.wipe(); } // 人也回到原位，才不會從上一個動作的地方跑過來

    // ---- 面板 ----
    const paints = [];
    function seg(label, list, key) {
      const box = el('div', 'mo-seg'); box.setAttribute('role', 'group'); box.setAttribute('aria-label', label);
      for (const [v, name] of list) {
        const b = el('button', '', name); b.type = 'button'; b.addEventListener('click', () => set({ [key]: v })); box.append(b);
        paints.push(() => { b.setAttribute('aria-pressed', S[key] === v ? 'true' : 'false'); if (key === 'view') b.disabled = v !== 'game' && !d3.live; });
      }
      return box;
    }
    function drop(label, list, key) {
      const box = el('select'); box.setAttribute('aria-label', label);
      for (const [v, name] of list) box.append(Object.assign(el('option', '', name), { value: v }));
      box.addEventListener('change', () => set({ [key]: box.value })); paints.push(() => { box.value = S[key]; });
      return box;
    }
    function build() {
      document.head.append(el('style', '', CSS)); gameEl.classList.add('motion');
      // 網頁原本的操控（拖曳、鍵盤）都不要作用
      for (const k of ['pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'keydown', 'keyup']) window.addEventListener(k, (e) => e.stopImmediatePropagation(), true);
      if (q.get('ui') === '0') return;
      panel = el('div', 'mo');
      const head = el('div', 'mo-head'), h = el('h1'), todo = el('span', 'mo-todo', '尚未製作'), note = el('span', 'mo-note'), home = Object.assign(el('a', '', '回遊戲'), { href: location.pathname });
      head.append(h, todo, note, home);
      paints.push(() => {
        const a = act(); h.textContent = `${S.who === 'p' ? '玩家' : 'R-11'}　${a.name}`; todo.hidden = !a.todo;
        note.textContent = [(S.who === 'r' && a.noteR) || a.note, d3.live ? '' : d3.want ? '3D 模型下載中' : '2D 畫面只有比賽的角度'].filter(Boolean).join('　');
      });
      panel.append(head, drop('動作', ACTIONS.map((a) => [a.id, a.name]), 'motion'), drop('造型', SK.list.map((k) => [k.id, k.name]), 'skin'),
        seg('看誰', [['p', '玩家'], ['r', 'R-11']], 'who'), seg('角度', VIEWS.map((v) => [v.id, v.name]), 'view'), seg('速度', SPEEDS, 'speed'));
      gameEl.append(panel);
    }
    const paint = () => { for (const f of paints) f(); };
    function set(o) {
      const a = S.motion + S.who + S.skin;
      Object.assign(S, o); if ('skin' in o) S.skin = api.skin(o.skin);
      if (S.motion + S.who + S.skin !== a) play();
      paint();
      try { const u = new URL(location.href); for (const k of Object.keys(S)) u.searchParams.set(k, S[k]); history.replaceState(null, '', u.pathname + u.search); } catch (e) { /* 有些瀏覽器用 file:// 打開時不讓改網址 */ }
    }

    // ---- 轉台：鏡頭不動，把人轉過來。世界座標繞著中心 C 轉 a 度，放到 z = STAGE ----
    function turn(a, C) {
      const c = Math.cos(a), n = Math.sin(a), v = ([x, y, z]) => [x * c + z * n, y, z * c - x * n], at = ([x, y, z]) => { const r = v([x - C[0], y, z - C[1]]); r[2] += STAGE; return r; };
      return {
        v, at,
        bones(M) { // 一根骨頭 3 排，每排 [x、y、z 軸, 位移]
          if (!buf || buf.length !== M.length) buf = new Float32Array(M.length);
          for (let i = 0; i < M.length; i += 12) for (let k = 0; k < 4; k++) {
            const x = M[i + k] - (k === 3 ? C[0] : 0), z = M[i + 8 + k] - (k === 3 ? C[1] : 0);
            buf[i + k] = x * c + z * n; buf[i + 4 + k] = M[i + 4 + k]; buf[i + 8 + k] = z * c - x * n + (k === 3 ? STAGE : 0);
          }
          return buf;
        },
        spin: (q) => { const r = [0, 1, 2].map((k) => v([q[k], q[3 + k], q[6 + k]])); return [0, 1, 2].flatMap((i) => r.map((x) => x[i])); }, // 球的花紋（spinMatrix）
      };
    }
    function fit() { // 人站在面板上面那塊的中間，照寬或高縮放到剛好
      const { W, H } = api.size(), free = H - (panel ? panel.offsetHeight : 0), px = Math.min(W / m.span, (free - 16) / m.tall), sp = Math.sin(TILT), cp = Math.cos(TILT);
      return { x: 0, y: E.FLOOR + m.tall / 2 - 0.22 + FAR * sp, z: STAGE + FAR * cp, sp, cp, f: px * FAR, cx0: W / 2, cy0: free / 2 + 4, W, H };
    }
    function project(x, y, z) { // 世界座標 → 畫面上的位置，現在是哪個鏡頭都對
      if (!cam) return api.proj(x, y, z);
      const p = put.at([x, y, z]), dx = p[0] - cam.x, dy = p[1] - cam.y, dz = p[2] - cam.z, d = -dy * cam.sp - dz * cam.cp;
      return { x: cam.cx0 + (cam.f * dx) / d, y: cam.cy0 - (cam.f * (dy * cam.cp - dz * cam.sp)) / d, s: cam.f / d };
    }
    // 地上每半公尺一條線、球桌的外框：看得出腳有沒有滑、離桌多遠
    function floor(part, ribbon, eye) {
      if (part > 0) return;
      const line = (a, b, w, col, al) => ribbon([put.at(a), put.at(b)], () => w, col, () => al, eye), C = m.center, r = 1.5, lo = (c) => Math.ceil((c - r) * 2) / 2;
      for (let x = lo(C[0]); x <= C[0] + r; x += 0.5) line([x, E.FLOOR, C[1] - r], [x, E.FLOOR, C[1] + r], 0.012, [0.55, 0.62, 0.9], 0.5);
      for (let z = lo(C[1]); z <= C[1] + r; z += 0.5) line([C[0] - r, E.FLOOR, z], [C[0] + r, E.FLOOR, z], 0.012, [0.55, 0.62, 0.9], 0.5);
      const s = S.who === 'p' ? 1 : -1, X = E.HX, Z = s * E.HZ;
      for (const [a, b] of [[[-X, 0, Z], [X, 0, Z]], [[-X, 0, Z], [-X, 0, 0]], [[X, 0, Z], [X, 0, 0]], [[-X, 0, Z], [-X, E.FLOOR, Z]], [[X, 0, Z], [X, E.FLOOR, Z]]]) line(a, b, 0.018, [0.25, 0.9, 0.8], 0.45);
    }
    function draw(now, dt) {
      m.look(api.lastStroke);
      const on = d3.live + '|' + d3.want; if (on !== draw.on) { draw.on = on; paint(); } // 3D 好了或換回 2D：面板跟著改
      if (d3.live) api.swap();
      cam = put = null;
      if (!turntable()) return false;
      api.updateOpponent(dt);
      const P = S.who === 'p' ? api.me3d(now, dt) : api.opp3d(now, dt), body = S.who === 'p' ? api.game().pad.body : api.opp().body, b = api.game().ball, B = api.ball3d(dt);
      if (m.follow) { const k = 1 - Math.exp(-dt * 3); const s = S.who === 'p' ? 1 : -1; m.center[0] += (body.x + s * MID_X - m.center[0]) * k; m.center[1] += (body.z + s * MID_Z - m.center[1]) * k; }
      put = turn(VIEWS.find((v) => v.id === S.view)[S.who] * Math.PI / 180, m.center); cam = fit();
      const at = project(b.x, b.y, b.z), { W, H } = api.size();
      const drawn = d3.view.draw({
        cam, bare: true, bg: [0.17, 0.2, 0.34], people: [Object.assign({}, P, { M: put.bones(P.M), hand: { o: put.at(P.hand.o), f: P.hand.f.map(put.v) }, ghost: 0 })],
        ball: m.ball && !bare && { at: put.at([b.x, b.y, b.z]), px: Math.max(2, 0.02 * at.s), spin: B.spin && put.spin(B.spin), col: B.col, col2: B.col2 }, lines: bare ? null : floor,
      });
      if (!drawn) { cam = null; return false; } // 顯示環境壞了：讓網頁照平常的方式處理
      ctx.clearRect(0, 0, W, H);
      if (S.who === 'r' && S.view === 'front') { // 閃光、冒汗那些畫在頭旁邊的表情
        const h = V3.mulPoint(P.M, V3.ID.head, [0, 1.695, -0.02]), O = project(h[0], h[1], h[2]), k = O.s / 108;
        ctx.save(); ctx.translate(O.x, O.y + 66 * k); ctx.scale(k, k); SK.drawMood(ctx, SK.byId[d3.skin], P.face); ctx.restore();
      }
      return true;
    }
    // 這個人（含頭髮和球拍）現在在畫面上的範圍 [左, 上, 右, 下]，filmstrip.py 裁圖用。算的是關節的位置，再加上身體的粗細
    function box(who) {
      const K = api.pose(who === 'p' ? api.game().pad : api.opp()), X = [], Y = [];
      if (!K) return null;
      for (const k of Object.keys(ROOM)) { const q = K[k], P = project(q.x, q.y, q.z), r = ROOM[k] * P.s; X.push(P.x - r, P.x + r); Y.push(P.y - r, P.y + r); }
      return [Math.min(...X), Math.min(...Y), Math.max(...X), Math.max(...Y)];
    }

    build(); play(); paint();
    return (API.live = {
      step(g, dt) { const n = m.loop; m.step(dt); if (m.loop !== n) api.wipe(); },
      now(t) { if (real === null) { real = t; virt = t; } virt += (t - real) * S.speed; real = t; return virt; }, // 慢動作：整個遊戲的時間一起變慢
      draw, box, set, restart: play,
      info: () => Object.assign({ loop: m.loop, t: m.t, since: m.since, is3d: d3.live, ready: !d3.live || d3.skin === S.skin, turntable: !!cam }, S),
    });
  }

  const API = { ACTIONS, VIEWS, create, rehearse, open, live: null };
  if (node) module.exports = API; else root.R11Motion = API;
})(this);
