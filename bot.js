// 測試機器人：代替玩家操控球拍（只設定 pad.tx／pad.tz 和按發球，跟真人用手指拖曳一樣）。
// selfplay.test.js、compare.js 和觀戰模式（index.html?demo）都用它。不碰畫面，瀏覽器和 Node.js 都能跑。
//
// 用法：const bot = R11Bot.create({ rng, mix }); 每幀先 bot.step(g, dt) 再 PingPong.update(g, dt)。
//   rng：亂數函式（預設 Math.random）
//   mix：各種球的機率 { smash, drop, loop }，預設 { smash: 0.15, drop: 0.07, loop: 0 }（跟以前的測試機器人一樣）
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

  function create(opts) {
    opts = opts || {};
    const rnd = opts.rng || Math.random;
    const mix = Object.assign({ smash: 0.15, drop: 0.07, loop: 0 }, opts.mix);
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
            style = r < mix.smash ? 'smash' : r < mix.smash + mix.drop ? 'drop' : r < mix.smash + mix.drop + mix.loop ? 'loop' : 'drive';
            plan = { x: x === null ? p.x : x + (rnd() - 0.5) * 0.18, z: zp };
          }
          p.tx = plan.x + (rnd() - 0.5) * 0.3;
          const dz = plan.z - g.ball.z, near = dz < 0.35 && g.ball.z > 0;
          if (style === 'loop') {
            // 拉球：先把拍子引到後面，球快到時再往前揮（速度在輕推和扣殺之間，引擎才會判成拉球）
            if (dz > 0.6 || g.ball.z <= 0) p.tz = plan.z + 0.22;
            else p.tz = Math.max(plan.z - 0.25, p.tz - 0.7 * dt);
          } else p.tz = style === 'smash' && near ? plan.z - 0.6 : style === 'drop' && near ? plan.z + 0.6 : plan.z;
        } else plan = null;
      },
    };
  }

  const API = { create, predictCross };
  if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.R11Bot = API;
})(this);
