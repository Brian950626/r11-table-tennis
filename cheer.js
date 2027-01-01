// 得分、失分的演出：每個造型和玩家各有六種動作。只有動作的資料和時間，不碰畫面也不碰物理，瀏覽器和 Node.js 都能跑。
//
// 怎麼用（index.html）：onPoint() 呼叫 point()，每一格 playerPose() 呼叫 step() 拿到這一格要擺的姿勢，
// 照 C.w（0～1）跟原本的姿勢混在一起，所以從揮拍接過來、接回準備姿勢都不會跳。
//   win 得分　great 精彩得分（扣殺得分，或來回超過 8 拍）　game 拿下整局
//   lose 失分　pity 可惜的失分（對方精彩得分）　lost 輸掉整局
// 得分後的空檔一樣是 1.55 秒：演出在那之前就接回準備姿勢；離開空檔時（發球、新的一局）馬上收掉。
//
// 新增造型：在 SHOWS 加一份，六種都要有（lose 沒寫就用 pity 的一半，lost 沒寫就用 pity）。cheer.test.js 會真的演一遍檢查。
(function (root) {
  'use strict';
  const E = typeof module !== 'undefined' && module.exports ? require('./engine.js') : root.PingPong;
  const GAP = 1.55; // 得分後到可以發球的秒數（engine.js 的 point()）
  const LONG = 8; // 來回超過幾拍算精彩（發球也算一拍）

  // 這一分 who 要演哪一種。e 是引擎的 point 事件；連線時兩邊都用自己的視角算，結果一樣
  function kindOf(e, who) {
    const won = e.winner === who;
    if (e.gameOver) return won ? 'game' : 'lost';
    const kill = e.shot === 'smash' && e.hitter === e.winner && (e.reason === 'miss' || e.reason === 'double');
    return e.rally > LONG || kill ? (won ? 'great' : 'pity') : won ? 'win' : 'lose';
  }

  // ---------------- 動作表 ----------------
  // 一個姿勢（自己的視角；度、公尺）：
  //   kn 膝蓋彎　lean 上身前傾（負的往後仰）　roll 上身往右歪　turn 上身往右轉，hipk 骨盆跟著轉幾成　sx、sz 重心往右、往後　sh 脊椎伸長（吸氣）
  //   hp 抬頭　hy 頭往右轉　hr 頭往右歪　ey 眼睛往右看（公分）
  //   fl、fr 左腳、右腳站的地方 [右, 後, 腳尖往右轉幾弧度]　ul、ur 那隻腳抬起來 [右, 上, 後, 腳跟抬幾弧度]　al、ar 同樣，只在跳起來的時候
  //   face 表情（skins.js 的 mood；沒寫的話得分是 happy、失分是 sad）　shut 閉著眼睛
  //   l、r 左手、右手（持拍手）的手腕 [從哪裡算, 右, 上, 前]，le、re 手肘往哪邊凸　lh、lp 左手的手指、手心朝哪裡　rp、rf 球拍、拍面朝哪裡　fist 左手握拳
  //     從哪裡算：b 肩膀（跟著上身轉和前傾）、w 肩膀（上下是垂直的）、h 脖子（跟著頭）、p 骨盆
  //   沒有 r 的：持拍手照原本的樣子，玩家的球拍才會一直跟著手指
  const SHOULDER = 0.19, CHEST = 0.5, UPPER = 0.29, FORE = 0.27, HIPX = 0.1, ANKLE = 0.07; // 骨架的尺寸（公尺），跟 index.html 的 playerPose 一樣
  const STAND = { fl: [-0.34, -0.15, 0], fr: [0.34, 0.04, 0.5] }; // 沒有寫腳站哪裡的：腳留在比賽的位置
  const P = (...list) => Object.assign({}, ...list);
  const UP = { kn: 8, lean: 4, fl: [-0.15, -0.03, -0.12], fr: [0.15, 0.03, 0.3] }; // 站直
  const DOWN = { r: ['w', 0.1, -0.5, 0.1], re: [0.5, 0, -0.8], rp: ['w', 0.25, -0.55, 0.8], rf: ['w', -0.35, 0.5, 0.75] }; // 持拍手垂在旁邊
  const HANG = { l: ['w', -0.06, -0.53, 0.05], le: [-0.4, 0, -0.9], lh: ['w', 0, -1, 0.15], lp: ['w', 1, 0, 0] }; // 空著的手垂在旁邊
  // 一段演出。pose：主要的姿勢；keys：[第幾秒, 跟主要的姿勢哪裡不一樣]，中間平滑地轉過去，演完停在最後一個。其他欄位：
  //   hops 跳：[第幾秒離地, 跳多高, 在空中往右轉幾度]　loop 從第幾秒開始重複（最後一個 key 要跟那一秒的一樣）　still「減少動態效果」時擺哪一個 key（預設最後一個）
  //   in 幾秒接過來（預設到第一個 key）　hold 第幾秒開始接回去　room（game 才有）這個姿勢伸到離桌面多高、往旁邊伸多寬，結束畫面照它決定人要多大
  const show = (pose, keys, more) => P({ keys: keys.map(([t, c]) => [t, P(pose, c)]) }, more);
  const SHOWS = {
    // 經典（桌球社王牌）：乾淨俐落
    classic: (() => {
      const W = P(UP, DOWN, { kn: 12, lean: 6, hp: -4, turn: 8, fist: 1, l: ['b', 0.05, -0.12, 0.27], le: [-0.5, -0.8, 0.1], lh: ['b', 0.1, 0.95, 0.05], lp: ['b', 0.6, 0, -0.8] });
      const G = P(UP, { lean: -5, hp: 14, fist: 1, l: ['b', -0.1, -0.1, 0.27], le: [-0.6, -0.8, 0], lh: ['b', -0.1, 1, 0], lp: ['b', 0.6, 0, -0.8], r: ['w', 0.1, 0.53, 0.06], re: [0.8, 0, 0.3], rp: ['w', 0.05, 1, 0.05], rf: ['w', -0.1, 0, 1], al: [0.02, -0.03, 0.1, 0.5], ar: [0, 0.05, 0.16, 0.7] });
      const LOW = { kn: 26, lean: 13, hp: -4, l: ['b', -0.1, -0.3, 0.2], lh: ['b', 0.1, 0.5, 0.85], r: ['w', 0.16, -0.22, 0.24], rp: ['w', 0.1, 0.5, 0.85], rf: ['w', -0.15, -0.3, 0.95] };
      const L = P(UP, DOWN, { kn: 8, lean: 9, hp: -26, roll: -3, l: ['p', -0.2, 0.13, 0], le: [-0.9, 0.1, -0.5], lh: ['w', 0.75, -0.45, 0.4], lp: ['w', 0.6, 0.3, -0.5] });
      const V = P(G, { fist: 0, lean: -4, hp: 8, l: ['w', -0.3, 0.38, 0.14], le: [-0.9, -0.3, 0], lh: ['w', -0.15, 1, 0.1], lp: ['w', 0.1, 0, 1] });
      return {
        win: show(W, [[0.22, { kn: 20, turn: -2, hp: 4, l: ['b', -0.07, -0.31, 0.2], lh: ['b', 0.1, 0.5, 0.85] }], [0.38, { kn: 8, l: ['b', 0.04, -0.08, 0.27] }], [0.52, {}], [0.7, { hp: -22 }], [0.88, {}]]), // 胸前握拳、點頭
        great: show(G, [[0.24, LOW], [0.44, {}], [0.74, { kn: 14, l: ['b', -0.1, -0.17, 0.27] }], [0.92, { kn: 9 }]], { hops: [[0.3, 0.17]] }), // 舉拍過頭小跳
        pity: show(L, [[0.34, { hp: 6, lean: -1, roll: 0, sh: 0.02 }], [0.64, { sh: -0.02 }], [0.9, {}]]), // 叉腰、低頭吐氣
        lose: show(P(L, HANG, { lean: 7, hp: -17, roll: 0 }), [[0.34, { hp: 0, lean: 3, sh: 0.01 }], [0.6, { sh: -0.01 }], [0.85, {}]]),
        game: show(V, [[0.24, P(LOW, { l: ['w', -0.24, -0.2, 0.24], lp: ['w', 0.9, 0, -0.3] })], [0.5, {}], [0.76, { l: ['w', -0.39, 0.33, 0.14], lh: ['w', -0.5, 1, 0.1] }], [1.02, { l: ['w', -0.23, 0.41, 0.14], lh: ['w', 0.15, 1, 0.1] }], [1.28, { l: ['w', -0.39, 0.33, 0.14], lh: ['w', -0.5, 1, 0.1] }]], { loop: 0.76, still: 1, room: [1.47, 0.72] }), // 舉拍、揮手致意
      };
    })(),
    // 櫻（傲嬌）：高興被看到會不好意思，馬上別過頭
    sakura: (() => {
      const W = P(UP, { face: 'idle', shut: 1, lean: -3, turn: -14, hy: 46, hp: 12, l: ['p', -0.21, 0.13, 0], le: [-0.9, 0.1, -0.5], lh: ['w', 0.75, -0.45, 0.4], lp: ['w', 0.6, 0.3, -0.5], r: ['p', 0.22, 0.12, 0.02], re: [0.9, 0.1, -0.4], rp: ['w', 0.15, -0.9, 0.25], rf: ['w', 0.1, 0.2, 1], fl: [-0.1, -0.05, -0.1], fr: [0.14, 0.05, 0.5] });
      const G = P(UP, { lean: 0, hp: 10, fist: 1, l: ['h', -0.085, -0.07, 0.17], le: [-0.8, -0.7, 0], lh: ['w', 0.25, 0.95, 0], lp: ['w', 0.7, 0, -0.6], r: ['h', 0.1, -0.08, 0.17], re: [0.8, -0.7, 0], rp: ['w', 0.95, 0.35, 0.1], rf: ['w', -0.2, 0, 1], fl: [-0.08, 0, -0.1], fr: [0.08, 0, 0.1], al: [0, 0.1, 0.22, 1], ar: [0, 0.06, 0.2, 0.9] });
      const L = P(UP, { kn: 14, lean: 12, turn: 10, hy: -42, hp: -2, fist: 1, l: ['w', -0.17, -0.5, -0.06], le: [-0.6, 0, -0.9], lh: ['w', -0.15, -1, 0], lp: ['w', 0.2, 0, -1], r: ['w', 0.17, -0.5, -0.02], re: [0.6, 0, -0.9], rp: ['w', 0.35, -0.8, 0.5], rf: ['w', 0, 0.5, 0.85], fl: [-0.09, -0.02, -0.1], fr: [0.1, 0.02, 0.15] });
      const V = P(UP, { face: 'idle', shut: 1, lean: -5, turn: 12, hy: -22, hp: 14, l: ['b', 0.27, -0.19, 0.19], le: [-0.7, -0.8, 0.2], lh: ['b', 1, 0.12, 0.05], lp: ['b', 0, -0.1, -1], r: ['b', -0.22, -0.26, 0.24], re: [0.7, -0.8, 0.2], rp: ['w', -0.55, 0.85, 0.15], rf: ['w', 0.1, 0, 1], fl: [-0.1, -0.05, -0.1], fr: [0.14, 0.05, 0.5] });
      const LIFT = { ur: [0.02, 0.17, 0.02, 0.3], kn: 8, lean: 7 };
      return {
        win: show(W, [[0.28, { face: 'happy', shut: 0, turn: 0, hy: 0, hp: 0 }], [0.54, { hy: 52, hp: 14 }], [0.7, {}]]), // 叉腰、別過頭
        great: show(G, [[0.24, { kn: 24, lean: 8, hp: 0 }], [0.46, {}], [0.66, { hp: 4, kn: 10 }], [0.88, W]], { hops: [[0.3, 0.13]], still: 1, hold: 1.06 }), // 忍不住小跳，發現後馬上別過頭
        pity: show(L, [[0.28, P(LIFT, { hy: 0, hp: -6 })], [0.38, { hy: 0, hp: -10 }], [0.54, P(LIFT, { hy: -24 })], [0.64, { hy: -34 }], [0.8, {}]]), // 跺腳、別過頭
        lose: show(P(L, DOWN, HANG, { kn: 8, lean: 5, turn: 4, hy: -32, hp: 2, fist: 0 }), [[0.3, { hy: 0, hp: -8 }], [0.58, {}]]),
        game: show(V, [[0.44, { hy: 0, hp: 4, turn: 4 }], [0.72, {}], [2.3, {}], [2.6, { shut: 0, hy: 2, hp: 5 }], [3.3, { shut: 0, hy: 2, hp: 5 }], [3.6, {}]], { loop: 0.72 }), // 抱胸、抬下巴（偶爾偷看一眼）
      };
    })(),
    // 焰（熱血）：什麼都很大力
    blaze: (() => {
      const W = { kn: 36, lean: -27, turn: -40, hy: 26, hp: 24, fist: 1, fl: [-0.33, -0.16, -0.9], fr: [0.3, 0.14, 0.15], sz: -0.02, sx: 0.02, l: ['b', -0.1, -0.16, 0.3], le: [-0.6, -0.8, -0.5], lh: ['b', 0.1, 0.95, 0.1], lp: ['b', 0.7, 0, -0.7], r: ['b', 0.24, -0.32, 0.06], re: [0.5, -0.1, -0.9], rp: ['w', 0.7, -0.5, 0.3], rf: ['w', 0.2, 0.3, 0.9] };
      const G = { kn: 40, lean: -27, hp: 46, fist: 1, fl: [-0.37, -0.1, -0.4], fr: [0.37, 0.02, 0.5], sz: -0.14, l: ['b', -0.27, 0.03, 0.14], le: [-0.6, -0.9, 0], lh: ['w', 0.15, 1, 0.1], lp: ['w', 0.9, 0, -0.3], r: ['b', 0.27, 0.03, 0.14], re: [0.6, -0.9, 0], rp: ['w', 0.25, 1, 0.1], rf: ['w', -0.3, 0, 1] };
      const L = P(UP, { kn: 26, lean: -12, hp: 24, l: ['h', -0.15, 0.2, 0], le: [-1, 0.2, 0.2], lh: ['h', 0.75, 0.55, 0], lp: ['h', 0.7, -0.7, 0], r: ['h', 0.16, 0.2, 0], re: [1, 0.2, 0.2], rp: ['h', -0.35, 0.9, -0.2], rf: ['h', 0.1, 0, 1], fl: [-0.24, -0.06, -0.25], fr: [0.24, 0.04, 0.4] });
      const V = { kn: 12, lean: -8, hp: 22, fist: 1, fl: [-0.2, 0, -0.2], fr: [0.2, 0, 0.3], l: ['b', -0.16, -0.26, 0.22], le: [-0.8, -0.4, -0.5], lh: ['b', 0.1, 0.9, 0.3], lp: ['b', 0.7, 0, -0.7], r: ['w', 0.06, 0.55, 0.05], re: [0.8, 0, 0.3], rp: ['w', 0, 1, 0.05], rf: ['w', -0.1, 0, 1], al: [-0.05, 0.3, -0.08, 0.2], ar: [0.05, 0, 0.18, 0.9] };
      return {
        win: show(W, [[0.22, { kn: 32, lean: 15, turn: -12, hy: 4, hp: -10, l: ['b', -0.12, -0.34, 0.2], lh: ['b', 0.1, 0.4, 0.9] }], [0.42, { lean: -30, hp: 28 }], [0.58, {}], [0.74, { l: ['b', -0.1, -0.22, 0.29], lean: -24 }], [0.88, {}]]), // 大力握拳、往後仰
        great: show(G, [[0.24, { kn: 48, lean: 28, hp: -24, sz: 0, l: ['b', -0.02, -0.28, 0.26], lh: ['w', 0.2, 0.6, 0.75], r: ['b', 0.02, -0.28, 0.26], rp: ['w', -0.3, 0.8, 0.5] }], [0.44, { lean: -30, hp: 50 }], [0.58, {}], [0.66, { lean: -24 }], [0.74, {}], [0.82, { lean: -24 }], [0.9, {}]], { still: 2 }), // 雙拳、仰天大吼
        pity: show(L, [[0.34, { lean: 6, hp: -8, kn: 30 }], [0.6, {}], [0.88, { lean: -9, hp: 20 }]]), // 抱頭後仰
        lose: show(P(L, DOWN, { kn: 14, lean: -4, hp: 8 }), [[0.36, { lean: 3, hp: -4 }], [0.62, {}]]),
        game: show(V, [[0.24, { kn: 44, lean: 20, hp: -10, l: ['b', -0.14, -0.34, 0.12], r: ['w', 0.16, -0.24, 0.2], rp: ['w', 0.1, 0.5, 0.85], rf: ['w', -0.15, -0.5, 0.85] }], [0.5, {}], [0.9, {}], [1.2, { kn: 24, lean: -3, hp: 14, r: ['w', 0.1, 0.42, 0.14] }], [1.44, {}]], { hops: [[0.3, 0.26]], loop: 0.9, room: [1.47, 0.52] }), // 跳起來指天空
      };
    })(),
    // 喵喵（變化多端）：貓掌
    neko: (() => {
      const PAW = { lh: ['w', 0.1, -0.15, 1], lp: ['w', 0.1, -1, -0.1] }, DIP = { lh: ['w', 0.1, -0.85, 0.55], lp: ['w', 0.1, -0.55, -0.85] };
      const W = P(UP, DOWN, PAW, { kn: 10, lean: 3, roll: -12, hr: -18, hy: 8, hp: 3, fist: 1, l: ['h', -0.21, 0.06, 0.17], le: [-0.9, -0.5, 0.1], r: ['b', 0, -0.24, 0.29], re: [0.8, -0.6, -0.1], rp: ['w', -0.35, 0.9, 0.25], rf: ['w', 0, -0.25, 1], fl: [-0.06, -0.04, -0.15], fr: [0.13, 0.03, 0.4], ul: [0, 0, 0, 0.55] });
      const G = P(UP, PAW, { lean: 0, hr: 12, hp: 6, fist: 1, l: ['h', -0.18, 0.05, 0.17], le: [-0.8, -0.7, 0.1], r: ['h', 0.2, 0.02, 0.17], re: [0.8, -0.7, 0.1], rp: ['w', 0.1, 0.95, 0.3], rf: ['w', 0, -0.3, 0.95], fl: [-0.08, 0, -0.1], fr: [0.08, 0, 0.1], al: [0, 0.04, 0.08, 0.5], ar: [0.02, 0.1, 0.24, 1.1] });
      const L = { kn: 96, lean: 38, hp: -38, l: ['h', -0.12, 0.2, 0.05], le: [-1, -0.2, 0.4], lh: ['h', 0.5, 0.85, 0.1], lp: ['h', 0.8, -0.5, -0.2], r: ['h', 0.14, 0.18, 0.05], re: [1, -0.2, 0.4], rp: ['h', -0.1, 0.9, -0.5], rf: ['h', 0.2, 0.4, 0.9], fl: [-0.13, -0.02, -0.1], fr: [0.13, 0.02, 0.15], sz: 0.05 };
      const V = P(G, { lean: -6, hr: 0, hp: 16, l: ['w', -0.24, 0.36, 0.2], le: [-0.9, -0.3, 0], lh: ['w', 0, 0.1, 1], lp: ['w', 0, -1, 0], r: ['w', 0.24, 0.36, 0.2], re: [0.9, -0.3, 0], rp: ['w', 0.05, 0.8, 0.6], rf: ['w', 0, -0.6, 0.8], al: [-0.03, 0.14, 0.14, 0.9], ar: [0.03, 0.14, 0.14, 0.9] });
      const TUCK = { l: ['b', 0.02, -0.2, 0.25], r: ['b', -0.02, -0.22, 0.25], hr: 0, hp: 0 }, LD = P(DIP, { l: ['h', -0.18, 0.02, 0.18], hr: -10 }), RD = { r: ['h', 0.2, -0.02, 0.18], rp: ['w', 0.05, 0.55, 0.85], rf: ['w', 0, -0.85, 0.55], hr: 12 };
      return {
        win: show(W, [[0.3, {}], [0.44, DIP], [0.58, {}], [0.72, DIP], [0.86, {}]]), // 臉旁貓掌招一下
        great: show(G, [[0.22, P(TUCK, { kn: 30, lean: 10 })], [0.46, TUCK], [0.68, { kn: 14 }], [0.82, LD], [0.96, { hr: 12 }]], { hops: [[0.27, 0.23, 360]] }), // 轉一圈、雙貓掌
        pity: show(L, [[0.42, {}], [0.6, { hp: -33, kn: 92 }], [0.78, {}]]), // 縮起來摀頭
        lose: show(P(L, { kn: 46, lean: 22, hp: -24, sz: 0.02 }, DOWN, { l: ['h', -0.12, 0.2, 0.05] }), [[0.38, {}], [0.66, { hp: -20 }]]),
        game: show(V, [[0.4, P(TUCK, { kn: 92, lean: 24, hp: 12 })], [0.54, P(TUCK, { kn: 96, lean: 26, hp: 10 })], [0.9, {}], [1.3, P(G, { kn: 10 })], [1.55, P(G, LD)], [1.85, P(G, RD)], [2.15, P(G, LD)]], { hops: [[0.66, 0.28]], loop: 1.55, still: 3 }), // 蹲低後高高跳
      };
    })(),
    // 影（沉默）：動作少，停得很穩
    kage: (() => {
      const W = P(UP, DOWN, { face: 'idle', lean: 2, turn: 46, hipk: 1, hy: -34, hp: -8, l: ['h', -0.42, -0.05, -0.03], le: [-0.1, -1, -0.35], lh: ['h', -0.85, 0.35, -0.3], lp: ['h', -0.2, -0.5, -0.8], fl: [-0.12, -0.1, 0.5], fr: [0.14, 0.08, 1] });
      const G = { face: 'idle', kn: 30, lean: 8, turn: -30, hy: 30, hp: -10, r: ['w', 0.44, -0.3, 0.12], re: [0.3, 0.2, -0.9], rp: ['w', 0.8, -0.5, 0.25], rf: ['w', 0.1, 0.35, 0.9], l: ['h', -0.03, -0.05, 0.17], le: [-0.8, -0.6, 0.2], lh: ['h', 0.8, 0.3, 0.1], lp: ['h', 0, 0, -1], fl: [-0.32, -0.12, -0.5], fr: [0.34, 0.1, 0.7] };
      const L = P(UP, DOWN, { lean: 10, hp: -22, l: ['h', -0.07, 0.035, 0.185], le: [-0.6, -0.9, 0.2], lh: ['h', 0.95, 0.25, -0.1], lp: ['h', 0, 0, -1], fist: 1 });
      const V = P(UP, HANG, { face: 'idle', lean: 0, turn: -40, hipk: 1, hy: 30, hp: 2, r: ['b', 0.2, -0.06, 0.14], re: [0.7, -0.9, 0.1], rp: ['b', -0.35, 0.72, -0.55], rf: ['b', 0.25, 0.4, 0.85], fl: [-0.12, 0.06, -0.7], fr: [0.14, -0.06, -0.2] });
      return {
        win: show(W, [[0.32, { turn: 26, hy: -18, l: ['h', -0.08, -0.05, 0.16], lh: ['h', 0.6, 0.3, -0.5] }], [0.54, { l: ['h', -0.41, 0.07, -0.05], lh: ['h', -0.7, 0.65, -0.3] }], [0.78, {}]]), // 撥圍巾、側身
        great: show(G, [[0.24, { kn: 34, lean: 13, turn: -56, hy: 46, r: ['b', -0.14, -0.2, 0.26], rp: ['w', -0.75, 0.25, 0.5], rf: ['w', -0.5, -0.3, 0.8] }], [0.43, {}]], { idle: 0 }), // 球拍一揮停住
        pity: show(L, [[0.34, { hp: -8, l: ['h', -0.06, -0.05, 0.185] }], [0.58, {}]]), // 低頭、圍巾遮嘴
        lose: show(P(L, HANG, { lean: 7, hp: -18, fist: 0 }), [[0.5, {}]]),
        game: show(V, [[0.34, { turn: -8, hy: 0, hp: -6 }], [0.66, {}]]), // 球拍靠肩、回頭
      };
    })(),
    // 靜（冷靜）：有禮貌，幅度小
    shizuka: (() => {
      const W = P(UP, { face: 'idle', kn: 6, lean: 1, hp: -7, l: ['h', -0.155, 0.075, 0.165], le: [-0.8, -0.9, 0.1], lh: ['h', 0.62, 0.72, -0.1], lp: ['h', 0.6, -0.4, -0.75], r: ['b', -0.02, -0.33, 0.22], re: [0.8, -0.4, -0.5], rp: ['w', -0.5, 0.75, 0.3], rf: ['w', 0.1, -0.1, 1], fl: [-0.08, 0, -0.08], fr: [0.08, 0, 0.12] });
      const G = P(W, { face: 'happy', lean: 2, hp: -12, hr: 6, l: ['b', 0.15, -0.22, 0.22], le: [-0.8, -0.7, 0], lh: ['b', 0.9, 0.4, 0.2], lp: ['b', 0, 0.1, -1], r: ['b', -0.15, -0.28, 0.2], re: [0.8, -0.6, -0.2], rp: ['w', 0, 0.98, 0.15], rf: ['w', 0, 0, 1] });
      const L = P(W, { face: 'sad', lean: 3, hr: 13, hp: -6, hy: -10, l: ['h', -0.01, -0.02, 0.15], le: [-0.4, -1, 0.3], lh: ['h', 0.3, 0.9, -0.1], lp: ['h', 0.3, 0.2, -0.9], fist: 1, r: ['b', -0.3, -0.33, 0.2], re: [0.8, -0.5, -0.2], rp: ['w', -0.95, 0.2, 0.2], rf: ['w', 0, 0.2, 1], fl: [-0.09, 0, -0.1], fr: [0.1, 0.02, 0.3] });
      const V = P(W, { lean: 2, hp: -2, hr: 5, l: ['p', -0.05, 0.03, 0.17], le: [-0.8, 0, -0.4], lh: ['w', 0.75, -0.65, 0.1], lp: ['w', 0, 0, -1], r: ['p', 0.06, 0.05, 0.18], re: [0.8, 0, -0.4], rp: ['w', -0.55, -0.82, 0.2], rf: ['w', 0, 0, 1], fl: [-0.07, 0, -0.05], fr: [0.07, 0, 0.1] });
      const BOW = { shut: 1, lean: 24, hp: -22, hr: 0, l: ['p', -0.05, 0.03, 0.2], r: ['p', 0.06, 0.05, 0.23], rp: ['w', -0.55, -0.78, 0.34] };
      return {
        win: show(W, [[0.34, { hp: -3, l: ['h', -0.165, 0.055, 0.18] }], [0.48, { hp: 0, l: ['h', -0.15, 0.085, 0.16] }], [0.7, { shut: 1, hp: -20 }], [0.9, {}]]), // 推眼鏡、點頭
        great: show(G, [[0.42, { hp: 0, hr: 0, sh: 0.01 }], [0.72, {}]]), // 把球拍抱在胸前
        pity: show(L, [[0.42, { hr: 4, hp: 4, hy: 0 }], [0.72, {}]]), // 手托下巴想
        lose: show(P(W, { face: 'sad', r: ['b', -0.08, -0.34, 0.22], rp: ['w', -0.6, 0.7, 0.35], lean: 5, hp: -19 }, HANG), [[0.34, { hp: -6 }], [0.62, {}]]),
        game: show(V, [[0.44, {}], [1.3, {}], [1.8, BOW], [2.3, BOW], [2.9, {}]], { still: 0 }), // 端正站好、鞠躬
      };
    })(),
    // 颯（運動少女）：停不下來
    kaze: (() => {
      const W = { kn: 10, lean: 4, hp: 14, turn: 14, fist: 1, fl: [-0.12, 0, -0.1], fr: [0.12, 0, 0.1], l: ['w', -0.03, 0.54, 0.08], le: [-0.8, 0, 0.3], lh: ['w', 0, 1, 0], lp: ['w', 0.5, 0, 0.85], r: ['w', 0.18, -0.36, -0.1], re: [0.5, 0, -0.9], rp: ['w', 0.5, -0.4, 0.75], rf: ['w', -0.2, 0.6, 0.75], al: [0, 0.06, 0.24, 1], ar: [0, 0.34, -0.12, 0.3] };
      const G = { kn: 10, lean: -6, hp: 22, fist: 1, fl: [-0.12, 0, -0.1], fr: [0.12, 0, 0.1], l: ['w', -0.17, 0.52, 0.06], le: [-0.8, 0, 0.3], lh: ['w', -0.2, 1, 0], lp: ['w', 0.5, 0, 0.85], r: ['w', 0.17, 0.52, 0.06], re: [0.8, 0, 0.3], rp: ['w', 0.2, 1, 0.05], rf: ['w', -0.2, 0, 1], al: [0.02, 0.16, 0.26, 1.2], ar: [-0.02, 0.22, 0.26, 1.2] };
      const L = { kn: 50, lean: 54, hp: -6, l: ['p', -0.17, -0.2, 0.3], le: [-0.8, 0.2, -0.3], lh: ['w', 0.1, -0.85, 0.5], lp: ['w', 0.2, -0.3, -0.9], r: ['p', 0.17, -0.2, 0.3], re: [0.8, 0.2, -0.3], rp: ['w', 0.35, -0.85, 0.4], rf: ['w', 0, 0.4, 0.9], fl: [-0.22, -0.02, -0.25], fr: [0.22, 0.02, 0.3], sz: 0.1 };
      const V = { kn: 14, lean: -13, hp: 20, l: ['w', -0.47, 0.25, -0.02], le: [-0.2, -0.9, -0.4], lh: ['w', -0.9, 0.5, 0], lp: ['w', 0.1, 0.3, 1], r: ['w', 0.47, 0.25, -0.02], re: [0.2, -0.9, -0.4], rp: ['w', 0.85, 0.55, 0.05], rf: ['w', -0.2, 0.1, 1], fl: [-0.12, -0.3, 0], fr: [0.12, 0.18, 0.2], ur: [0, 0.1, 0.1, 0.9] };
      const LOW = { kn: 32, lean: 14, hp: 0, l: ['b', -0.1, -0.26, 0.2], lh: ['b', 0.1, 0.5, 0.85] }, PUFF = { lean: 51, hp: -2, sh: 0.015 };
      return {
        win: show(W, [[0.22, P(LOW, { turn: -8 })], [0.46, {}], [0.74, { kn: 20, l: ['w', -0.06, 0.4, 0.16] }], [0.9, {}]], { hops: [[0.28, 0.2]] }), // 跳起來揮拳
        great: show(G, [[0.2, P(LOW, { r: ['w', 0.16, -0.22, 0.24], rp: ['w', 0.1, 0.5, 0.85], rf: ['w', -0.15, -0.5, 0.85] })], [0.44, {}], [0.62, { kn: 22, l: ['w', -0.2, 0.42, 0.14], r: ['w', 0.2, 0.42, 0.14] }], [0.82, {}], [1.04, { kn: 16 }]], { hops: [[0.24, 0.16], [0.68, 0.14]], hold: 1.1 }), // 雙手高舉連跳
        pity: show(L, [[0.4, {}], [0.66, PUFF], [0.92, {}], [1.18, PUFF], [1.44, {}]], { loop: 0.92 }), // 撐膝喘氣
        lose: show(P(L, { kn: 32, lean: 32, hp: -16, sz: 0.05, l: ['p', -0.17, -0.12, 0.2], r: ['p', 0.17, -0.12, 0.2] }), [[0.4, {}], [0.7, { lean: 30, hp: -12 }]]),
        game: show(V, [[0.36, {}], [0.7, { lean: -16 }], [1, { kn: 8, lean: -9, ur: [0, 0, 0, 0], fl: [-0.12, -0.12, 0], fr: [0.12, 0.08, 0.2] }], [1.3, { kn: 16, lean: -6, ur: [0, 0, 0, 0], fl: [-0.12, -0.12, 0], fr: [0.12, 0.08, 0.2], l: ['w', -0.43, 0.3, 0.02], r: ['w', 0.43, 0.3, 0.02] }], [1.6, { kn: 8, lean: -9, ur: [0, 0, 0, 0], fl: [-0.12, -0.12, 0], fr: [0.12, 0.08, 0.2] }]], { loop: 1, still: 2, room: [1.16, 0.88] }), // 像衝過終點線
      };
    })(),
    // 眠（愛睏）：全部慢半拍
    nemu: (() => {
      const W = P(UP, HANG, { face: 'idle', kn: 16, lean: 12, roll: 5, hr: 13, hp: -6, r: ['b', 0.13, -0.08, 0.27], re: [0.7, -0.9, 0], rp: ['w', 0.12, 0.97, 0.1], rf: ['w', -0.1, 0, 1] });
      const G = P(UP, { lean: -8, roll: 9, hr: 10, hp: 14, l: ['h', -0.02, 0.5, 0.02], le: [-1, 0.1, 0], lh: ['w', 0.6, 0.7, 0], lp: ['w', 0.2, 0.3, 1], r: ['h', 0.08, 0.47, 0.02], re: [1, 0.1, 0], rp: ['w', -0.5, 0.85, 0], rf: ['w', 0, 0, 1], ul: [0, 0, 0, 0.5], ur: [0, 0, 0, 0.5], fl: [-0.1, 0, -0.1], fr: [0.1, 0, 0.1] });
      const L = P(UP, { kn: 28, lean: 30, hp: -42, l: ['w', 0.03, -0.53, 0.1], le: [-0.5, 0, -0.8], lh: ['w', 0, -1, 0], lp: ['w', 0.2, 0, -1], r: ['w', -0.02, -0.53, 0.1], re: [0.5, 0, -0.8], rp: ['w', 0.05, -1, 0.1], rf: ['w', 0, 0.1, 1], sz: 0.04, fl: [-0.14, 0, 0.08], fr: [0.14, 0.02, 0] });
      const V = P(UP, { face: 'idle', shut: 1, lean: 4, roll: -6, hr: -24, hp: -8, l: ['h', -0.14, 0.02, 0.06], le: [-0.7, -0.9, 0.2], lh: ['h', 0.3, 0.9, 0], lp: ['h', 0.95, -0.2, 0], r: ['b', -0.2, -0.3, 0.2], re: [0.8, -0.6, -0.2], rp: ['w', -0.45, 0.85, 0.2], rf: ['w', 0, 0, 1] });
      return {
        win: show(W, [[0.5, { hr: 6, hp: 0 }], [0.8, {}]], { in: 0.5 }), // 懶懶舉一下拍
        great: show(G, [[0.38, { lean: 4, roll: 0, hr: 0, hp: 0, l: ['h', -0.16, 0.3, 0.08], r: ['h', 0.2, 0.28, 0.08], rp: ['w', -0.2, 1, 0], ul: [0, 0, 0, 0], ur: [0, 0, 0, 0] }], [0.72, {}], [1.02, { roll: 4 }]], { still: 1 }), // 伸大懶腰
        pity: show(L, [[0.36, { kn: 12, lean: 12, hp: -12, sh: 0.01 }], [0.7, {}]]), // 整個人垮下去
        lose: show(P(L, { kn: 16, lean: 17, hp: -26, sz: 0.02 }), [[0.5, {}]]),
        game: show(V, [[0.5, {}], [1.9, { hr: -30, hp: -26, lean: 9, sh: -0.02 }], [2.5, { hr: -31, hp: -29, lean: 10, sh: -0.02 }], [2.7, { shut: 0, hr: -18, hp: 0, lean: 2, sh: 0.01 }], [3.1, {}]], { loop: 0.5 }), // 靠著手打瞌睡：慢慢點頭，突然驚醒
      };
    })(),
    // 玩家：鏡頭在背後，靠手臂、肩膀和頭。普通得分、失分和可惜的失分沒有 r：球拍照樣跟著手指
    player: (() => {
      const W = { kn: 24, lean: 17, hp: 2, turn: 6, fist: 1, l: ['b', -0.2, 0.03, 0.12], le: [-0.8, -0.9, -0.2], lh: ['w', 0.05, 1, 0.1], lp: ['w', 0.9, 0, -0.3] };
      const G = P(UP, { kn: 8, lean: -5, hp: 16, fist: 1, l: ['w', -0.19, 0.51, 0.06], le: [-0.9, 0, 0.3], lh: ['w', -0.2, 1, 0], lp: ['w', 0.5, 0, 0.85], r: ['w', 0.17, 0.52, 0.06], re: [0.9, 0, 0.3], rp: ['w', 0.15, 1, 0.05], rf: ['w', -0.1, 0, 1], al: [0, 0.03, 0.12, 0.6], ar: [0, 0.07, 0.18, 0.9] });
      const LOW = { kn: 32, lean: 20, hp: -4, l: ['b', -0.14, -0.3, 0.16], lh: ['b', 0.1, 0.4, 0.9], lp: ['b', 0.7, 0, -0.5], r: ['w', 0.18, -0.2, 0.26], rp: ['w', 0.1, 0.5, 0.85], rf: ['w', -0.15, -0.5, 0.85] };
      const V = P(G, { kn: 8, lean: -3, hp: 6, l: ['b', -0.12, -0.08, 0.27], le: [-0.6, -0.8, 0], lh: ['b', -0.05, 1, 0], lp: ['b', 0.6, 0, -0.8], r: ['w', 0.12, 0.53, 0.06], rp: ['w', 0.1, 1, 0.05], fl: [-0.16, -0.02, -0.15], fr: [0.16, 0.02, 0.4] });
      const B = { kn: 46, lean: 50, hp: -40, l: ['p', -0.17, -0.2, 0.28], le: [-0.9, 0.2, -0.2], lh: ['w', 0.1, -0.85, 0.5], lp: ['w', 0.2, -0.3, -0.9], r: ['p', 0.17, -0.2, 0.28], re: [0.9, 0.2, -0.2], rp: ['w', 0.35, -0.85, 0.4], rf: ['w', 0, 0.4, 0.9], fl: [-0.22, -0.02, -0.25], fr: [0.22, 0.02, 0.3], sz: 0.1 };
      return {
        win: show(W, [[0.2, { kn: 34, lean: 25, hp: -4, turn: 0, l: ['b', -0.14, -0.32, 0.16], lh: ['b', 0, 0.3, 0.95] }], [0.36, { kn: 20, l: ['b', -0.2, 0.06, 0.11] }], [0.5, { kn: 28, l: ['b', -0.2, -0.05, 0.14] }], [0.64, {}]]), // 左手握拳往上拉
        great: show(G, [[0.24, LOW], [0.48, {}], [0.7, { kn: 18, l: ['w', -0.24, 0.42, 0.14], r: ['w', 0.22, 0.43, 0.14] }], [0.88, {}]], { hops: [[0.28, 0.16]] }), // 雙手高舉小跳
        lose: show(P(HANG, { kn: 26, lean: 26, hp: -36, sh: -0.02 }), [[0.3, { lean: 19, hp: -6, sh: 0.015 }], [0.58, {}]]), // 肩膀垮下、低頭
        pity: show({ kn: 22, lean: 4, hp: 20, l: ['h', -0.12, 0.17, -0.15], le: [-1, 0.25, 0], lh: ['h', 0.93, 0.3, -0.05], lp: ['h', 0, 0.1, 1] }, [[0.26, { lean: 14, hp: 0, l: ['h', -0.3, 0.14, -0.04] }], [0.46, {}], [0.6, { l: ['h', -0.09, 0.2, -0.15] }], [0.74, { l: ['h', -0.13, 0.155, -0.15], hp: 17 }], [0.88, { hp: 14, lean: 6 }]]), // 抓後腦、往後仰
        lost: show(B, [[0.5, {}], [1.1, { lean: 48, hp: -36, sh: 0.015 }], [1.7, {}]], { loop: 0.5 }), // 雙手撐膝、低頭
        game: show(V, [[0.24, LOW], [0.5, { l: ['b', -0.1, -0.24, 0.22], r: ['w', 0.14, 0.3, 0.16] }], [0.72, {}], [1.3, {}], [1.6, { kn: 18, l: ['b', -0.1, -0.2, 0.26], r: ['w', 0.14, 0.45, 0.12] }], [1.84, {}]], { hops: [[0.3, 0.2, 180]], loop: 1.3, still: 2, room: [1.47, 0.5] }), // 轉身面向鏡頭、舉拍
      };
    })(),
  };
  for (const id of Object.keys(SHOWS)) { const S = SHOWS[id]; if (!S.lost) S.lost = S.pity; } // 輸掉整局：同一個動作，擺久一點

  // ---------------- 時間軸 ----------------
  const BREATH = { hz: 0.55, up: 0.008, side: 0.006 }; // 剛打完一球在喘：擺好姿勢後肩膀跟著呼吸上下、重心左右移（公尺），才不會像定格
  const rad = Math.PI / 180, G0 = 9.8, IN = 0.24, HOLD = 1.04, OUT = 0.42, CUT = 0.12; // CUT：可以發球了還沒演完，幾秒內收掉
  const clamp = (v, a, b) => (v < a ? a : v > b ? b : v), smooth = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };
  const DELAY = { leg: 0, trunk: 0.02, head: 0.04, arm: 0.05 }; // 動作從腳往手傳：上身、頭、手慢一點點
  const vec = (x, y, z) => ({ x, y, z }), add = (a, b, k) => vec(a.x + b.x * k, a.y + b.y * k, a.z + b.z * k), lerp = (a, b, t) => vec(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t);
  const dot = (a, b) => a.x * b.x + a.y * b.y + a.z * b.z, cross = (a, b) => vec(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x), unit = (a) => { const l = Math.hypot(a.x, a.y, a.z) || 1; return vec(a.x / l, a.y / l, a.z / l); };
  // 方向 a 轉到 b 的 t 成：沿著最短的弧轉，兩個方向差很多時也不會在中間縮成一點
  function turn(a, b, t) {
    a = unit(a); b = unit(b); const c = clamp(dot(a, b), -1, 1), g = Math.acos(c);
    if (g < 1e-3) return b;
    let n = cross(a, b); if (Math.hypot(n.x, n.y, n.z) < 1e-3) n = Math.abs(a.y) < 0.9 ? cross(a, vec(0, 1, 0)) : vec(1, 0, 0); // 剛好反方向：從旁邊繞過去
    return add(vec(a.x * Math.cos(g * t), a.y * Math.cos(g * t), a.z * Math.cos(g * t)), cross(unit(n), a), Math.sin(g * t));
  }

  // 手從 a 移到 b，走到第 t 成：走直線，會太靠近肩膀或頭（balls：[中心, 半徑]）時繞過去，手肘才不會一下子翻過來、手也不會穿過頭。out：剛好對著中心時往哪邊繞
  function reach(a, b, t, out, balls) {
    let p = lerp(a, b, t); const d = add(b, a, -1), l = dot(d, d);
    if (t <= 0 || t >= 1 || l < 1e-6) return p;
    for (const [c, r] of balls) {
      const u = clamp(dot(add(c, a, -1), d) / l, 0, 1), q = add(lerp(a, b, u), c, -1), near = Math.hypot(q.x, q.y, q.z); // 直線離中心最近的地方
      if (near >= r || u <= 0 || u >= 1) continue;
      const way = unit(add(q, unit(add(out, d, -dot(out, d) / l)), 0.06)), k = dot(q, way);
      p = add(p, way, (Math.sqrt(k * k + r * r - near * near) - k) * Math.min(1, 6 * u * (1 - u)) * 4 * t * (1 - t));
    }
    return p;
  }
  // 手和球拍的方向：三個互相垂直的軸 [沿著手指或拍柄, 手心或拍面, 兩個的外積]，每個軸是 [x, y, z]
  function axes(y, n) {
    y = unit(y); n = add(n, y, -dot(n, y)); if (dot(n, n) < 1e-6) n = cross(y, Math.abs(y.y) < 0.9 ? vec(0, 1, 0) : vec(1, 0, 0));
    n = unit(n); const q = cross(y, n); return [[y.x, y.y, y.z], [n.x, n.y, n.z], [q.x, q.y, q.z]];
  }
  const quat = ([a, b, c]) => {
    const r = (v) => Math.sqrt(Math.max(0, v)) / 2, sg = (v) => (v < 0 ? -1 : 1), w = r(1 + a[0] + b[1] + c[2]), x = r(1 + a[0] - b[1] - c[2]), y = r(1 - a[0] + b[1] - c[2]), z = r(1 - a[0] - b[1] + c[2]);
    if (w >= x && w >= y && w >= z) return [w, x * sg(b[2] - c[1]), y * sg(c[0] - a[2]), z * sg(a[1] - b[0])];
    if (x >= y && x >= z) return [w * sg(b[2] - c[1]), x, y * sg(b[0] + a[1]), z * sg(c[0] + a[2])];
    if (y >= z) return [w * sg(c[0] - a[2]), x * sg(b[0] + a[1]), y, z * sg(c[1] + b[2])];
    return [w * sg(a[1] - b[0]), x * sg(c[0] + a[2]), y * sg(c[1] + b[2]), z];
  };
  // 從方向 A 轉到 B 的 t 成（四元數，等速轉）。兩邊差快 180 度時往哪一邊轉差一點點就會換邊，手會一下子翻過去：
  // 給了 mem 就記住一開始往哪一邊轉，轉到底（t 是 0 或 1）才重新選
  function mix(A, B, t, mem) {
    if (t <= 0 || t >= 1) { if (mem) mem.q = null; return t <= 0 ? A : B; }
    const p = quat(A), q = quat(B), [a, b, c, d] = p, [e, f, g, h] = q; let r = [a * e + b * f + c * g + d * h, a * f - b * e - c * h + d * g, a * g + b * h - c * e - d * f, a * h - b * g + c * f - d * e]; // 從 A 看 B 轉了多少
    const ref = (mem && mem.q) || [1, 0, 0, 0]; if (r[0] * ref[0] + r[1] * ref[1] + r[2] * ref[2] + r[3] * ref[3] < 0) r = r.map((v) => -v);
    if (mem) mem.q = r;
    const n = Math.hypot(r[1], r[2], r[3]), k = Math.atan2(n, r[0]) * t, m = n < 1e-6 ? 0 : Math.sin(k) / n, [i, x0, y0, z0] = [Math.cos(k), r[1] * m, r[2] * m, r[3] * m];
    const w = a * i - b * x0 - c * y0 - d * z0, x = a * x0 + b * i + c * z0 - d * y0, y = a * y0 - b * z0 + c * i + d * x0, z = a * z0 + b * y0 - c * x0 + d * i;
    return [[1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y)], [2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x)], [2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y)]];
  }

  // 跳：離地後第 u 秒。回傳 [骨盆比站著高多少, 在空中的進度（0～1；沒離地是 null）]。離地前先蹲，落地後膝蓋再彎一下吸收
  function hopAt(u, h) {
    const T = Math.sqrt(8 * h / G0), v = Math.sqrt(2 * G0 * h), dip = 0.35 * h + 0.03, land = 0.45 * h + 0.02;
    const curve = (x, d, y0, y1, v0, v1) => { const s = clamp(x / d, 0, 1), r = 1 - s; return y0 * r * r * (1 + 2 * s) + y1 * s * s * (3 - 2 * s) + d * s * r * (v0 * r - v1 * s); }; // 兩頭的高度和速度都接得上
    if (u <= -0.19 || u >= T + 0.34) return [0, null];
    if (u < -0.07) return [-dip * smooth((u + 0.19) / 0.12), null];
    if (u < 0) return [curve(u + 0.07, 0.07, -dip, 0, 0, v), null];
    if (u < T) return [v * u - G0 * u * u / 2, u / T];
    return [u < T + 0.09 ? curve(u - T, 0.09, 0, -land, -v, 0) : -land * (1 - smooth((u - T - 0.09) / 0.25)), null];
  }
  const airTime = (h) => Math.sqrt(8 * h / G0);
  // 在空中轉身轉了幾成：頭尾各兩成的時間加速、減速，中間等速
  const spinAt = (x) => { const r = 0.2, k = 2 * r * (1 - r); x = clamp(x, 0, 1); return x < r ? x * x / k : x > 1 - r ? 1 - (1 - x) * (1 - x) / k : (x - r / 2) / (1 - r); };

  // 第 t 秒在哪兩個 key 中間：[前一個, 後一個, 進度]
  function between(S, t) {
    const K = S.keys, n = K.length - 1, end = K[n][0];
    if (S.loop !== undefined && t > end) t = S.loop + (t - S.loop) % (end - S.loop);
    if (t <= K[0][0]) return [K[0][1], K[0][1], 0];
    for (let i = 1; i <= n; i++) if (t < K[i][0]) return [K[i - 1][1], K[i][1], smooth((t - K[i - 1][0]) / (K[i][0] - K[i - 1][0]))];
    return [K[n][1], K[n][1], 0];
  }
  const num = (q, k, d) => { const a = q[0][k] === undefined ? d || 0 : q[0][k], b = q[1][k] === undefined ? d || 0 : q[1][k]; return a + (b - a) * q[2]; };
  const ZERO = [0, 0, 0, 0], list = (q, k, d) => { const a = q[0][k] || d || ZERO, b = q[1][k] || d || ZERO; return a.map((x, i) => x + (b[i] - x) * q[2]); };
  const toe = (u) => 0.13 * Math.sin(u[3]) - 0.07 * (1 - Math.cos(u[3])); // 腳跟抬起來，腳踝高多少

  // ---------------- 鏡頭 ----------------
  // 只換「怎麼畫」（index.html 的 direct()）：滑鼠、觸控的換算和引擎照樣用原本的鏡頭，不影響操作。
  // 精彩得分、拿下一局：往得分的人輕輕推近，下一球發球前回到原位。p、r 放大幾倍（R-11 離得遠，多推一點）；from 第幾秒開始、in 推多久、out 回來多久、cut 提早發球時幾秒內回來
  const PUSH = { p: 1.1, r: 1.18, from: 0.1, in: 0.6, out: 0.5, cut: 0.2 };
  // 放大 k 倍，原本在畫面上 B 的東西移到 (X, Y)。2D 的背景是一張圖，外面沒有東西，所以還是要蓋滿整個畫面；free：3D 沒有這個限制
  function zoomTo(B, k, X, Y, W, H, free) { const x = X - k * B.x, y = Y - k * B.y; return free ? { k, x, y } : { k, x: clamp(x, W - k * W, 0), y: clamp(y, H - k * H, 0) }; }
  // 結束畫面：鏡頭在贏的人正前方，人放在卡片旁邊。card：wide 卡片在右邊（不然在下面），left、top 卡片的位置（像素）；at 人站的地方 [x, z]；room 見上面
  function podium(W, H, card, at, room) {
    const [high, half] = room || [1.1, 0.5], wide = card.wide, y = wide ? 0.5 : 0.2, X = wide ? card.left / 2 : W / 2, Y = wide ? H * 0.52 : card.top - 14; // 離桌面 y 公尺的地方放在 (X, Y)
    const s = Math.max(60, Math.min(wide ? H * 0.417 : W * 0.68, (Y - 14) / (high - y), (X - 6) / half)), d = 2.9, a = (wide ? 7 : 6) * rad, sp = Math.sin(a), cp = Math.cos(a); // s 一公尺幾像素
    return { x: at[0], y: y + d * sp, z: at[1] + d * cp, sp, cp, f: s * d, cx0: X, cy0: Y, W, H, rot: false };
  }

  // 直的畫面，得分的大字放哪裡：R-11 旁邊比較空的那一邊，不蓋到臉、也不擋到玩家的動作。opp：R-11 在畫面上 { x 左右, top 頭頂, m 一公尺幾像素 }。
  // 回傳像素：bl 左邊、bw 寬、bt 上面（比分的下面是 118）、bf 字的大小（一行放不下就分兩行）
  function beside(W, opp, text) {
    const half = opp.m * 0.5 + 8, l = opp.x - half - 8, r = W - 8 - opp.x - half, bw = Math.round(clamp(Math.max(l, r), 90, W * 0.5));
    const n = [...text].reduce((a, c) => a + (c.charCodeAt(0) < 256 ? 0.56 : 1.06), 0), one = bw / n;
    return { bl: l >= r ? 8 : W - 8 - bw, bw, bt: Math.round(Math.max(118, opp.top - 30)), bf: Math.round(clamp(one >= 24 ? one : bw / (n / 2 + 0.8), 20, 42)) };
  }

  // 兩個人的演出。point：得分了；step：playerPose() 每一格叫一次，回傳這一格要擺的姿勢（沒在演是 null）
  function create() {
    const on = { p: null, r: null };
    let near = null; // 鏡頭正在推近的那一分
    const api = {
      still: false, // 暫停中：停在現在的樣子
      turn, mix, axes, reach,
      get: (who) => on[who],
      front: false, // 結束畫面的鏡頭已經換到正面
      clear() { on.p = on.r = near = null; api.front = false; },
      // ids：兩邊各是誰（造型的 id 或 'player'）
      point(e, ids) {
        for (const who of ['p', 'r']) api.start(who, ids[who], kindOf(e, who), e.over ? Infinity : e.gameOver ? GAP + E.BREAK_SECS - 0.6 : 0);
        near = kindOf(e, e.winner) === 'win' ? null : { who: e.winner, t: 0, cut: 0, end: e.over ? Infinity : (e.gameOver ? GAP + E.BREAK_SECS : GAP) - 0.05 };
      },
      // 鏡頭推近多少：{ who 得分的人, w 0 原位～1 推到底 }，不用推是 null。提早發球就馬上回來
      zoom(dt, phase) {
        if (!near) return null;
        if (!api.still) { near.t += dt; if (phase !== 'dead' && phase !== 'break' && phase !== 'over') near.cut += dt / PUSH.cut; }
        if (near.cut >= 1 || near.t >= near.end) { near = null; return null; }
        return { who: near.who, w: smooth((near.t - PUSH.from) / PUSH.in) * (1 - smooth((near.t - near.end) / PUSH.out + 1)) * (1 - smooth(near.cut)) };
      },
      start(who, id, kind, hold) {
        const S = (Object.prototype.hasOwnProperty.call(SHOWS, id) ? SHOWS[id] : SHOWS.classic)[kind], hops = (S.hops || []).slice(), turned = hops.reduce((a, h) => a + (h[2] || 0), 0);
        hold = hold || S.hold || HOLD;
        if (turned % 360 && hold < 99) hops.push([hold - 0.72, 0.16, 360 - turned]); // 轉過身的，下一局開始前再跳一下轉回來
        on[who] = { id, kind, show: S, hops, hold, t: 0, cut: 0, happy: kind === 'win' || kind === 'great' || kind === 'game' };
      },
      // o：calm「減少動態效果」或俯視的簡化版（只擺一個姿勢，不跳、不重複）；flat 2D 的立繪（上身一直正對鏡頭）
      step(who, dt, phase, o) {
        const A = on[who]; if (!A) return null;
        if (!api.still) { A.t += dt; if (phase !== 'dead' && phase !== 'break' && phase !== 'over') A.cut += dt / CUT; }
        const S = A.show, t = A.t, calm = !!(o && o.calm), flat = !!(o && o.flat);
        if (A.cut >= 1 || t >= A.hold + OUT) { on[who] = null; return null; }
        const w = smooth((t - 0.02) / (calm ? 0.4 : S.in || Math.max(IN, S.keys[0][0] - 0.02))) * (1 - smooth((t - A.hold) / OUT)) * (1 - smooth(A.cut));
        const still = S.keys[S.still === undefined ? S.keys.length - 1 : S.still][1], part = (d) => (calm ? [still, still, 0] : between(S, t - d)), leg = part(DELAY.leg), body = part(DELAY.trunk), head = part(DELAY.head), arm = part(DELAY.arm);
        // 跳和轉身
        let up = 0, air = null, spin = 0;
        if (!calm) for (const [t0, h, deg] of A.hops) { const [y, a] = hopAt(t - t0, h); up += y; if (a !== null) air = a; if (deg) spin += deg * spinAt((t - t0) / airTime(h)); }
        else if (api.front) for (const [, , deg] of A.hops) spin += deg || 0; // 簡化版不跳也不轉身：結束畫面換鏡頭的時候直接轉好
        spin = flat ? 0 : (((spin + 180) % 360) + 360) % 360 - 180; if (spin === -180) spin = 180;
        const k = flat ? 0 : rad, sp = spin * rad, hop = air === null ? 0 : Math.sin(Math.PI * air);
        const tr = num(body, 'turn') * k, pel = num(leg, 'turn') * num(leg, 'hipk', 0.75) * k, sx = num(leg, 'sx'), sz = num(leg, 'sz');
        const fl = list(leg, 'fl', STAND.fl), fr = list(leg, 'fr', STAND.fr), lift = (a, b) => { const u = list(leg, a), v = list(leg, b); return u.map((x, i) => x + v[i] * hop); }, ul = lift('ul', 'al'), ur = lift('ur', 'ar');
        // 骨盆的高度：膝蓋彎多少、兩腳離骨盆多遠（餘弦定理），踩著的那隻腳決定
        const l2 = 0.3785 + 0.3784 * Math.cos(Math.max(6, num(leg, 'kn')) * rad), tall = (q, u, s) => Math.sqrt(Math.max(0.05, l2 - (q[0] - sx - Math.cos(pel) * HIPX * s) ** 2 - (q[1] - sz - Math.sin(pel) * HIPX * s) ** 2)) + u[1] + toe(u);
        const br = 2 * Math.PI * BREATH.hz * t, puff = calm ? 0 : 1;
        const c = Math.cos(sp), n = Math.sin(sp), around = (x, z) => [x * c - z * n, x * n + z * c]; // 轉身：整個人繞著自己轉
        const [hx, hz] = around(sx + BREATH.side * Math.cos(br) * puff, sz), foot = (q, u) => { const a = around(u[0], u[2]); return { at: q, up: [a[0], u[1], a[1]], heel: u[3] }; };
        return {
          w, wr: arm[0].r ? w : 0, grip: !!arm[0].r, // 蓋過原本的姿勢多少：全身、持拍手；持拍手要不要演
          hip: vec(hx, E.FLOOR + ANKLE + Math.min(tall(fl, ul, -1), tall(fr, ur, 1)) + up, hz), leg2: Math.max(0.7056, l2), // 腿伸到多長（平方）
          step: leg[0].fl && t < A.hold, L: foot(fl, ul), R: foot(fr, ur), jump: Math.max(0, air === null ? 0 : up), air, spin: sp, around,
          yaw: tr + sp, pel: pel + sp, lean: num(body, 'lean') * rad, roll: num(body, 'roll') * rad * (flat ? 0.3 : 1), sh: num(body, 'sh') + BREATH.up * Math.sin(br) * puff,
          idle: S.idle === undefined ? 0.4 : S.idle, ey: num(head, 'ey') + (flat ? num(head, 'hy') * 0.08 : 0), fist: !!(arm[2] > 0.5 ? arm[1] : arm[0]).fist, mood: (head[2] > 0.5 ? head[1] : head[0]).face || (A.happy ? 'happy' : 'sad'), shut: !!(head[2] > 0.5 ? head[1] : head[0]).shut, happy: A.happy,
          // 頭的方向：yaw 是上身轉到哪裡，頭再轉 hy；抬頭、歪頭不受上身影響
          head(yaw) {
            const a = yaw + num(head, 'hy') * rad, p = num(head, 'hp') * rad, r = num(head, 'hr') * rad, f = vec(Math.sin(a), 0, -Math.cos(a)), g = vec(Math.cos(a), 0, Math.sin(a)), y = vec(0, 1, 0);
            const face = add(vec(f.x * Math.cos(p), 0, f.z * Math.cos(p)), y, Math.sin(p)), top = add(vec(-f.x * Math.sin(p), 0, -f.z * Math.sin(p)), y, Math.cos(p));
            return { face, crown: add(vec(top.x * Math.cos(r), top.y * Math.cos(r), top.z * Math.cos(r)), g, Math.sin(r)), side: add(vec(g.x * Math.cos(r), 0, g.z * Math.cos(r)), top, -Math.sin(r)) };
          },
          // 兩隻手現在該在哪裡、朝哪裡。B：上身的方向 b、w、h、p（各三個軸：右、上、前）和 shL、shR、neck、hip 的位置
          hands(B) {
            const from = (q) => (q.length > 3 ? [B[q[0]], q[1], q[2], q[3]] : [B.b, q[0], q[1], q[2]]), way = (q) => { const [A, x, y, z] = from(q); return add(add(add(vec(0, 0, 0), A[0], x), A[1], y), A[2], z); };
            const at = (q, sh) => { const v = way(q); return add(q[0] === 'h' ? B.neck : q[0] === 'p' ? B.hip : sh, v, 1); };
            const skull = add(add(B.neck, B.h[1], 0.185), B.h[2], 0.02), spot = (name, sh) => reach(at(arm[0][name], sh), at(arm[1][name], sh), arm[2], add(B.w[2], B.w[0], name === 'l' ? -1 : 1), [[sh, 0.25], [skull, 0.17]]), dir = (name) => turn(way(arm[0][name]), way(arm[1][name]), arm[2]);
            const hand = (a, b) => mix(axes(way(arm[0][a]), way(arm[0][b])), axes(way(arm[1][a]), way(arm[1][b])), arm[2]);
            const out = { l: spot('l', B.shL), le: dir('le'), L: hand('lh', 'lp') }; // le：手肘往哪邊凸；L、R：手和球拍的方向（axes）
            return arm[0].r ? Object.assign(out, { r: spot('r', B.shR), re: dir('re'), R: hand('rp', 'rf') }) : out;
          },
        };
      },
    };
    return api;
  }

  const API = { kindOf, SHOWS, GAP, PUSH, zoomTo, podium, beside, create };
  if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.R11Cheer = API;
})(this);
