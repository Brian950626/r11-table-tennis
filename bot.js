// 測試機器人：代替玩家操控球拍（只設定 pad.tx／pad.tz 和按發球，跟真人用手指拖曳一樣）。
// selfplay.test.js、compare.js 和觀戰模式（index.html?demo）都用它。不碰畫面，瀏覽器和 Node.js 都能跑。
//
// 用法：const bot = R11Bot.create({ rng, mix }); 每幀先 bot.step(g, dt) 再 PingPong.update(g, dt)。
//   rng：亂數函式（預設 Math.random）
//   mix：各種球的機率 { smash, chop, loop, far }（chop：擊球時往後拉，打下旋長球），預設 { smash: 0.15, chop: 0.07, loop: 0, far: 0 }
//     far：退台的機率：退到球落回桌面高度附近的地方再拉（對方的球越兇越常退）
(function (root) {
  'use strict';
  const E = typeof module !== 'undefined' && module.exports ? require('./engine.js') : root.PingPong;

  // 預測球彈過玩家這邊後，飛到 z = zp 時的左右位置
  function predictCross(g, zp) {
    const s = Object.assign({}, g.ball), ev = [];
    let bounced = false;
    for (let t = 0; t < 3; t += 1 / 480) {
      ev.length = 0; E.stepBall(s, 1 / 480, ev);
      for (const e of ev) {
        if (e.type === 'bounce' && e.side === 'p') { if (bounced) return null; bounced = true; }
        if (e.type === 'floor' || e.type === 'far') return null;
      }
      if (bounced && s.z >= zp) return s.x;
    }
    return null;
  }

  // 預測球彈過玩家這邊、過了最高點後，落回 y 這個高度時的位置（退台拉球的擊球點）
  function predictDescent(g, y) {
    const s = Object.assign({}, g.ball), ev = [];
    let bounced = false;
    for (let t = 0; t < 3; t += 1 / 480) {
      ev.length = 0; E.stepBall(s, 1 / 480, ev);
      for (const e of ev) {
        if (e.type === 'bounce' && e.side === 'p') { if (bounced) return null; bounced = true; }
        if (e.type === 'floor' || e.type === 'far') return null;
      }
      if (bounced && s.vy < 0 && s.y <= y) return { x: s.x, z: s.z };
    }
    return null;
  }

  function create(opts) {
    opts = opts || {};
    const rnd = opts.rng || Math.random;
    const mix = Object.assign({ smash: 0.15, chop: 0.07, loop: 0, far: 0 }, opts.mix);
    let waitT = 0, plan = null, style = 'drive';
    return {
      get style() { return style; },
      step(g, dt) {
        const p = g.pad;
        if (g.phase === 'serveWait' && g.server === 'p') {
          p.tx = (rnd() - 0.5) * 1.2; p.tz = 1.4 + rnd() * 0.6;
          waitT += dt; if (waitT > 0.5) { E.serve(g); waitT = 0; }
        }
        if ((g.phase === 'serve' || g.phase === 'rally') && g.hitter === 'r') {
          if (!plan) {
            let zp = 1.6, x = predictCross(g, zp);
            for (const z of [1.3, 1.0]) { if (x !== null) break; zp = z; x = predictCross(g, z); }
            const r = rnd();
            style = r < mix.smash ? 'smash' : r < mix.smash + mix.chop ? 'chop' : r < mix.smash + mix.chop + mix.loop ? 'loop' : 'drive';
            plan = { x: x === null ? p.x : x + (rnd() - 0.5) * 0.18, z: zp, nx: (rnd() - 0.5) * 0.13 };
            if (mix.far > 0 && g.phase === 'rally') {
              const b = g.ball, hot = (b.spinTop || 0) > 0.5 || Math.hypot(b.vx, b.vz) > 7;
              const d = rnd() < mix.far * (hot ? 2 : 1) ? predictDescent(g, 0.1) : null;
              if (d && d.z > E.HZ + E.FAR.far && d.z < E.PAD.zMax - 0.25) { style = 'loop'; plan = { x: d.x + (rnd() - 0.5) * 0.18, z: d.z, nx: plan.nx }; }
            }
          }
          p.tx = plan.x + plan.nx; // 每一拍的偏差抽一次就好（每一幀抽會讓拍子一直抖）
          const dz = plan.z - g.ball.z, near = dz < 0.35 && g.ball.z > 0;
          if (style === 'loop') {
            // 拉球：先把拍子引到後面，球快到時再往前揮（速度在輕推和扣殺之間，引擎才會判成拉球）
            if (dz > 0.6 || g.ball.z <= 0) p.tz = plan.z + 0.22;
            else p.tz = Math.max(plan.z - 0.25, p.tz - 0.7 * dt);
          } else p.tz = style === 'smash' && near ? plan.z - 0.6 : style === 'chop' && near ? plan.z + 0.6 : plan.z;
        } else plan = null;
      },
    };
  }

  const API = { create, predictCross, predictDescent };
  if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.R11Bot = API;
})(this);
