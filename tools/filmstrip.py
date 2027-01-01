"""連續動作圖：打開遊戲、凍結時間，一格一格往前走並截圖，拼成一張圖，每格標上毫秒數。做動作的人（和 AI）用它看自己做的動作。

  python -m venv venv && venv/bin/pip install playwright pillow   # Windows 是 venv\\Scripts\\pip
  venv/bin/playwright install chromium                            # 已經有 Chromium 就不用，用 R11_CHROME 指定它在哪裡

  venv/bin/python tools/filmstrip.py fh                           # 玩家正手拉：側面、正面、背後各一排
  venv/bin/python tools/filmstrip.py bh --who r --view side       # R-11 反手拉，只看側面
  venv/bin/python tools/filmstrip.py win --who r --skin all --view front --frames 10   # 八個造型的得分動作放同一張，1.5 秒拍 10 格
  venv/bin/python tools/filmstrip.py fh --view game --size 1280x720        # 比賽時的鏡頭，只裁這個人（不裁加 --full）
  venv/bin/python tools/filmstrip.py demo --after win             # 真的比賽畫面（有計分板），玩家得分後 1.5 秒
  venv/bin/python tools/filmstrip.py fh --vs main                 # 改之前（main 那一版）和改之後對照，demo 也可以
  venv/bin/python tools/filmstrip.py smash --plain --bare         # 不加標籤、只畫人（給別人猜是什麼動作）
  venv/bin/python tools/filmstrip.py --current                    # 重拍現況圖 refs/current/

動作的名字寫在 tools/motion.js 的 ACTIONS。圖存在 refs/shots/（不上傳）。時間從重點算起：擊球、得分、起跑那一格是 0。
拍完會檢查每格的時間間隔、是不是 3D 畫面，不對就結束並回傳 1。同一個指令拍兩次，人和球會一模一樣。
"""
import argparse
import io
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont
from playwright.sync_api import Error, sync_playwright

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STEP = 33        # 每格幾毫秒：遊戲剛好走兩步（16.5 × 2）
FLAGS = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']  # 沒有顯示卡也能畫 3D
FONTS = ['/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc', '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', '/System/Library/Fonts/PingFang.ttc',
         '/System/Library/Fonts/STHeiti Medium.ttc', 'C:/Windows/Fonts/msjhbd.ttc', 'C:/Windows/Fonts/msjh.ttc']
VIEWS = {'side': '側面', 'front': '正面', 'back': '背後', 'game': '比賽的鏡頭'}
# 預設拍重點前後多少毫秒（照動作的種類），和那一格叫什麼
SPAN = {'hit': (-495, 495, '擊球'), 'serve': (-726, 495, '擊球'), 'point': (0, 1485, '得分'), 'hop': (-198, 594, '對方擊球'), 'step': (-66, 924, '起跑'), 'idle': (0, 990, '開始'), 'rally': (-495, 495, '擊球')}

# 在網頁的程式之前跑：固定的亂數；requestAnimationFrame 改成每 16.5 毫秒一次（Playwright 假時鐘的是 16 的倍數，33 毫秒會一下兩步、一下三步）
SETUP = """(([skin, flat]) => {
  window.__seed = () => { let a = 7; Math.random = () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };
  window.__seed(); window.__at = 0; window.__errors = []; window.__log = [];
  const now = performance.now.bind(performance), zero = now(); performance.now = () => now() - zero; // 時鐘裝好到暫停之間過了 1～3 毫秒，每次不一樣：從 0 算起，兩次才會相同
  addEventListener('error', (e) => window.__errors.push(String(e.message)));
  for (const k of ['drawElements', 'drawArrays']) { const P = WebGL2RenderingContext.prototype, f = P[k]; P[k] = function (...a) { if (!window.__skip) f.apply(this, a); }; } // 不用拍的那幾步照算、只是不畫，快很多
  window.requestAnimationFrame = (f) => setTimeout(() => { window.__at = performance.now(); f(window.__at); }, 16.5);
  try { localStorage.setItem('r11-skin', skin); localStorage.setItem('r11-3d', flat ? '0' : '1'); } catch (e) { /* 存不了就用預設的 */ }
})(%s)"""
# 真的比賽（?demo）：在引擎外面聽擊球和得分
LISTEN = """() => { const E = window.PingPong, u = E.update; E.update = (g, dt) => { const r = u(g, dt); for (const e of g.events) if (e.kind === 'hit' || e.kind === 'point') window.__log.push({ kind: e.kind, who: e.who || e.winner, type: e.type || e.reason, rally: g.rallyHits }); return r; }; }"""
STATE = "() => ({ at: window.__at, is3d: document.getElementById('game').classList.contains('is3d'), live: window.R11Motion && R11Motion.live ? R11Motion.live.info() : null, errors: window.__errors, log: window.__log })"


class Stop(Exception):
    pass


def chrome(p):
    """Playwright 自己的 Chromium，沒有的話用 R11_CHROME 或雲端環境裝好的那一個"""
    last = None
    for path in [os.environ.get('R11_CHROME'), None, '/opt/pw-browsers/chromium']:
        if path and not os.path.exists(path):
            continue
        try:
            return p.chromium.launch(executable_path=path, args=FLAGS)
        except Error as e:
            last = e
    raise Stop(f'找不到 Chromium：跑一次 playwright install chromium，或用 R11_CHROME 指定它在哪裡\n{last}')


class Game:
    """一個打開的遊戲，時間是凍結的，run() 才會往前走"""

    def __init__(self, browser, root, query, size, skin='classic', flat=False, reduced=False, scale=1):
        self.flat, self.half = flat, False
        self.page = browser.new_page(viewport={'width': size[0], 'height': size[1]}, device_scale_factor=scale, reduced_motion='reduce' if reduced else 'no-preference')
        self.page.clock.install(time=0)
        self.page.clock.pause_at(1)
        self.page.add_init_script(SETUP % f"['{skin}', {'true' if flat else 'false'}]")
        self.page.goto(Path(root, 'index.html').as_uri() + ('?' + query if query else ''))
        self.page.evaluate(LISTEN)

    def state(self):
        s = self.page.evaluate(STATE)
        if s['errors']:
            raise Stop('網頁出錯：' + '；'.join(s['errors']))
        return s

    def wait(self, motion):
        """等 3D 模型（和動作檢視）載入。時間是凍結的，下載照樣在跑"""
        for _ in range(600):
            s = self.state()
            if (s['is3d'] or self.flat) and (not motion or s['live'] and s['live']['ready']):
                return s
            if motion and s['live']:
                self.run(1, False)  # 換造型要走一格才會開始下載
            time.sleep(0.05)
        raise Stop('等了 30 秒還沒有 3D 畫面' + ('和動作檢視' if motion else ''))

    def jump(self, secs):
        """時間直接跳到開始後第幾秒"""
        self.page.clock.pause_at(secs)
        self.half = False

    def _step(self, steps):
        if steps > 1:
            self.page.clock.run_for(33 * (steps // 2))
        if steps % 2:  # 一步是 16.5 毫秒，假時鐘只收整數：輪流走 17 和 16
            self.page.clock.run_for(16 if self.half else 17)
            self.half = not self.half

    def run(self, steps, draw=True):
        """遊戲走幾步（一步 16.5 毫秒），只有最後一步真的畫出來"""
        if steps <= 0:
            return
        self.page.evaluate('() => { window.__skip = true; }')
        self._step(steps - 1)
        if draw:
            self.page.evaluate('() => { window.__skip = false; }')
        self._step(1)

    def shot(self):
        self.page.evaluate('() => document.fonts.ready.then(() => 0)')  # 字型下載好才拍，兩次才會一樣
        return Image.open(io.BytesIO(self.page.screenshot(animations='disabled'))).convert('RGB')

    def close(self):
        self.page.close()


def film(game, first, count, every, who=None):
    """從現在開始拍 count 格。回傳 [毫秒, 圖, 那個人在畫面上的範圍]，第一格要自己先走到"""
    out, last = [], None
    for k in range(count):
        if k:
            game.run(every // STEP * 2)
        s = game.state()
        if not game.flat and not s['is3d']:
            raise Stop(f'第 {k + 1} 格不是 3D 畫面')
        if last is not None and abs(s['at'] - last - every) > 1e-6:
            raise Stop(f'第 {k + 1} 格離上一格 {s["at"] - last} 毫秒，應該是 {every}')
        last = s['at']
        out.append([first + k * every, game.shot(), game.page.evaluate('(w) => R11Motion.live.box(w)', who) if who else None])
    return out


def crop(cells, scale, room=6):
    """每一格裁同一塊（所有格合起來的範圍），看得出人有沒有移動"""
    boxes = [c[2] for c in cells if c[2]]
    if not boxes:
        return
    W, H = cells[0][1].size
    b = [min(x[0] for x in boxes), min(x[1] for x in boxes), max(x[2] for x in boxes), max(x[3] for x in boxes)]
    b = [int(max(0, (b[0] - room) * scale)), int(max(0, (b[1] - room) * scale)), int(min(W, (b[2] + room) * scale)), int(min(H, (b[3] + room) * scale))]
    for c in cells:
        c[1] = c[1].crop(b)


def all_skins():
    """每個造型的 id，順序跟選單一樣（index.html 的 MODELS，第一個 base 是共用的）"""
    html = Path(HERE, 'index.html').read_text(encoding='utf-8')
    return re.findall(r"(\w+): '", re.search(r'const MODELS = \{([^}]*)\}', html).group(1))[1:]


def font(size):
    for f in FONTS:
        if os.path.exists(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default(size)


def sheet(rows, title, cols, width, plain, mark):
    """rows：[這一排的標題, 格子]。每格下面寫第幾格和毫秒，重點那一格加框"""
    gap, pad, cap = 6, 0 if plain else 14, 0 if plain else 24
    cw = min(max(c[1].width for _, r in rows for c in r), (width - pad * 2 + gap) // cols - gap)
    big, small, top = font(20), font(15), 0 if plain else 40
    blocks = []
    for name, r in rows:
        k = cw / r[0][1].width
        blocks.append((name, r, round(r[0][1].height * k)))
    H = top + pad + sum((0 if plain or not n else 28) + -(-len(r) // cols) * (h + cap + gap) + (0 if plain else 8) for n, r, h in blocks)
    out = Image.new('RGB', (pad * 2 + cols * (cw + gap) - gap, H), (18, 21, 40))
    d = ImageDraw.Draw(out)
    if not plain:
        d.text((pad, 10), title, font=big, fill=(238, 241, 251))
    y = top + (0 if plain else 4)
    for name, r, h in blocks:
        if name and not plain:
            d.text((pad, y), name, font=small, fill=(62, 230, 207))
            y += 28
        for i, (ms, im, _) in enumerate(r):
            x, yy = pad + i % cols * (cw + gap), y + i // cols * (h + cap + gap)
            out.paste(im.resize((cw, h), Image.LANCZOS) if im.size != (cw, h) else im, (x, yy))
            if plain:
                continue
            key = ms == 0 and mark
            if key:
                d.rectangle([x, yy, x + cw - 1, yy + h - 1], outline=(255, 182, 39), width=3)
            d.text((x + 2, yy + h + 3), f'第 {i + 1} 格　{ms:+d} ms' + (f'　{mark}' if key else ''), font=small, fill=(255, 182, 39) if key else (162, 170, 203))
        y += -(-len(r) // cols) * (h + cap + gap) + (0 if plain else 8)
    return out


def versions(o):
    """要拍哪幾版：[排的標題, 資料夾]。有 --vs 時，把那一版的檔案放到暫存資料夾（程式結束時自動刪掉）"""
    if not o.vs:
        return [('', HERE)]
    tar = subprocess.run(['git', 'archive', o.vs], cwd=HERE, capture_output=True)
    if tar.returncode:
        raise Stop(f'找不到 {o.vs} 這一版：{tar.stderr.decode().strip()}')
    o.old = tempfile.TemporaryDirectory(prefix='r11-old-')
    with tarfile.open(fileobj=io.BytesIO(tar.stdout)) as t:
        t.extractall(o.old.name, filter='data')
    if o.motion != 'demo' and not os.path.exists(os.path.join(o.old.name, 'tools', 'motion.js')):
        raise Stop(f'{o.vs} 那一版還沒有動作檢視（tools/motion.js），不能對照')
    return [(f'改之前（{o.vs}）', o.old.name), ('改之後', HERE)]


def plan(o, lo, hi):
    """照 --from、--to、--every、--frames 算出第一格在第幾毫秒、拍幾格、每格隔多久（都是 33 的倍數）"""
    lo, hi = o.start if o.start is not None else lo, o.to if o.to is not None else hi
    every = max(1, round((o.every or ((hi - lo) / (o.frames - 1) if o.frames and o.frames > 1 else STEP)) / STEP)) * STEP
    first = round(lo / STEP) * STEP
    return first, o.frames or int((hi - first) // every) + 1, every


def motion(browser, o):
    """一個動作：每個版本 × 造型 × 人 × 角度一排"""
    if o.skin == 'all' and o.who == 'p':
        raise Stop('造型是 R-11 的：加上 --who r')
    if o.bare and 'game' in (o.view or []):
        raise Stop('--bare 只能用在側面、正面、背後')
    views, scale = o.view or (['front'] if o.skin == 'all' else ['side', 'front', 'back']), o.scale or 1
    roots, rows, opened, info = versions(o), [], {}, None
    for view in views:
        size = o.size or ((390, 844) if view == 'game' or o.flat else (560, 440))
        zoom = scale * (2 if view == 'game' and not o.full and not o.size else 1)
        for who in ('p', 'r') if o.who == 'both' else (o.who,):
            for skin in o.skins:
                for name, root in roots:
                    key = (root, size, zoom)
                    if key not in opened:
                        opened[key] = Game(browser, root, f'motion={o.motion}&who={who}&skin={skin}&view={view}&ui=0' + ('&bare=1' if o.bare else ''), size, skin, o.flat, o.reduced, zoom)
                        opened[key].wait(True)
                    g = opened[key]
                    info = g.page.evaluate("(id) => { const a = R11Motion.ACTIONS.find((x) => x.id === id); return a && { name: a.name, kind: a.kind, todo: !!a.todo }; }", o.motion)
                    if not info:
                        raise Stop(f'沒有 {o.motion} 這個動作，有：' + '、'.join(g.page.evaluate('() => R11Motion.ACTIONS.map((a) => a.id)')) + '、demo')
                    first, count, every = plan(o, *SPAN[info['kind']][:2])
                    # 先排練一次，知道重點在第幾步；第 1 輪拍（第 0 輪是暖身），再從頭開始走到第一格
                    at = g.page.evaluate("([id, who, dt, n, style]) => R11Motion.rehearse(id, who, dt, n, { style })", [o.motion, who, 0.0165, 1, g.page.evaluate('(s) => R11Skins.byId[s] && R11Skins.byId[s].style', skin)])
                    go = at + first // STEP * 2
                    if not at or go < 1:
                        raise Stop(f'{o.motion} 找不到重點，或 --from 太早')
                    g.page.evaluate('(s) => R11Motion.live.set(s)', {'motion': o.motion, 'who': who, 'skin': skin, 'view': view})
                    g.wait(True)
                    g.jump(60 + 60 * len(rows))  # 每一排都從固定的時間開始，跑兩次才會一樣
                    g.page.evaluate('() => { __seed(); R11Motion.live.restart(); }')
                    g.run(go)
                    cells = film(g, first, count, every, None if o.full else who)
                    crop(cells, zoom)
                    who_name = '玩家' if who == 'p' else 'R-11'
                    skin_name = g.page.evaluate('(s) => R11Skins.byId[s].name', skin) if who == 'r' or view == 'game' else ''
                    rows.append(['　'.join(x for x in [name, who_name, skin_name, VIEWS[view] if not o.flat else '2D 畫面'] if x), cells])
    who_name = {'p': '玩家', 'r': 'R-11', 'both': '兩個人'}[o.who]
    return rows, f'{who_name}　{info["name"]}' + ('（尚未製作）' if info['todo'] else ''), info['name'] if info['kind'] == 'point' else SPAN[info['kind']][2], every


def match(browser, root, size, want, before=0, far=False, **how):
    """真的比賽（?demo，電腦對打）：停在 want(事件) 成立的那一步、再往前 before 步。先不畫、走一遍找出在第幾步，再重開一次走到那裡"""
    at = None
    for _ in range(2):
        g = Game(browser, root, 'demo' + ('=far' if far else ''), size, **how)
        g.wait(False)
        if at is not None:
            g.run(at - before)
            return g
        for n in range(1, 12000):
            g.run(1, False)
            if want(g.state()['log']):
                at = n
                break
        else:
            raise Stop('打了三分鐘還沒有等到')
        g.close()


def demo(browser, o):
    """真的比賽畫面：第 --nth 次得分（或擊球）前後。每個造型 × 版本一排"""
    first, count, every = plan(o, 0, 1485)
    kind, who = {'point': ('point', None), 'win': ('point', 'p'), 'lose': ('point', 'r'), 'hit': ('hit', 'p')}[o.after]
    rows, roots = [], versions(o)
    for skin in o.skins:
        for name, root in roots:
            g = match(browser, root, o.size or (390, 844), lambda log: sum(e['kind'] == kind and who in (None, e['who']) for e in log) >= o.nth, -first // STEP * 2,
                      o.far, skin=skin, flat=o.flat, reduced=o.reduced, scale=o.scale or 1)
            rows.append(['　'.join(x for x in [name, g.page.evaluate('(s) => R11Skins.byId[s].name', skin) if len(o.skins) > 1 else ''] if x), film(g, first, count, every)])
            g.close()
    return rows, '比賽畫面　' + {'point': '得分後', 'win': '玩家得分後', 'lose': '失分後', 'hit': '玩家擊球'}[o.after], {'hit': '擊球', 'lose': '失分'}.get(o.after, '得分'), every


def current(browser, o):
    """現況圖：兩種尺寸的對打畫面和選單、每個造型正面站著的樣子。直接存成一張一張，不拼起來"""
    out, done = os.path.join(HERE, 'refs', 'current'), []
    os.makedirs(out, exist_ok=True)

    def save(im, name):
        im.save(os.path.join(out, name + '.png'))
        done.append(name)
    for w, h in ((390, 844), (1280, 720)):
        g = Game(browser, HERE, '', (w, h), 'classic', scale=2)
        g.wait(False)
        g.run(40)
        save(g.shot(), f'menu-{w}x{h}')
        g.close()
        # 來回打了幾拍、玩家打到球的那一刻
        g = match(browser, HERE, (w, h), lambda log: log and log[-1]['kind'] == 'hit' and log[-1]['who'] == 'p' and log[-1]['rally'] >= 4, scale=2)
        save(g.shot(), f'play-{w}x{h}')
        g.close()
    g = None
    for skin in o.skins:
        q = f'motion=idle&who=r&skin={skin}&view=front&ui=0&bare=1'
        g = g or Game(browser, HERE, q, (720, 960), skin, scale=2)
        g.wait(True)
        g.page.evaluate('(s) => R11Motion.live.set(s)', {'skin': skin})
        g.wait(True)
        g.jump(60 * (len(done) + 1))
        g.page.evaluate('() => { __seed(); R11Motion.live.restart(); }')
        g.run(80)
        # 人放中間，四周留一點（馬尾、圍巾比身體寬）。每個造型站的姿勢一樣，所以裁出來一樣大
        x0, y0, x1, y1 = g.page.evaluate("() => R11Motion.live.box('r')")
        h, x, y = (y1 - y0) * 1.12, (x0 + x1) / 2, (y0 + y1) / 2
        save(g.shot().crop([round(v * 2) for v in (x - h * 3 / 8, y - h / 2, x + h * 3 / 8, y + h / 2)]), f'stand-{skin}')
    print(f'存了 {len(done)} 張到 refs/current/：' + '、'.join(done))


def main():
    a = argparse.ArgumentParser(description='連續動作圖（用法寫在檔案最上面）', formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    a.add_argument('motion', nargs='?', help='動作：tools/motion.js 的 ACTIONS，或 demo（真的比賽畫面）')
    a.add_argument('--who', choices=['p', 'r', 'both'], default='p', help='p 玩家、r R-11、both 兩個人')
    a.add_argument('--view', type=lambda v: v.split(','), help='側面 side、正面 front、背後 back、比賽的鏡頭 game，可以用逗號列好幾個')
    a.add_argument('--skin', default='classic', help='造型，可以用逗號列好幾個；all 全部')
    a.add_argument('--from', dest='start', type=int, metavar='MS', help='從重點前（負的）或後幾毫秒開始')
    a.add_argument('--to', type=int, metavar='MS', help='拍到重點後幾毫秒')
    a.add_argument('--every', type=int, metavar='MS', help=f'每格隔幾毫秒（{STEP} 的倍數），沒寫就是 {STEP}')
    a.add_argument('--frames', type=int, help='總共幾格，時間平均分')
    a.add_argument('--size', type=lambda v: tuple(int(x) for x in v.split('x')), help='視窗大小，例如 390x844、1280x720')
    a.add_argument('--scale', type=float, help='解析度倍數')
    a.add_argument('--full', action='store_true', help='不裁，拍整個畫面')
    a.add_argument('--plain', action='store_true', help='不加標籤')
    a.add_argument('--bare', action='store_true', help='只畫人：沒有球、球桌和地上的線')
    a.add_argument('--2d', dest='flat', action='store_true', help='原本的 2D 畫面（只有比賽的鏡頭）')
    a.add_argument('--reduced', action='store_true', help='打開「減少動態效果」')
    a.add_argument('--vs', metavar='版本', help='跟 git 的這一版對照，例如 main')
    a.add_argument('--after', choices=['point', 'win', 'lose', 'hit'], default='point', help='demo：得分、玩家得分、玩家失分、玩家擊球')
    a.add_argument('--nth', type=int, default=1, help='demo：第幾次')
    a.add_argument('--far', action='store_true', help='demo：常常退台對拉')
    a.add_argument('--cols', type=int, help='一排幾格，沒寫的話 10 格以內排成一排、更多就 8 格一排')
    a.add_argument('--width', type=int, default=2000, help='整張圖最寬幾像素')
    a.add_argument('--out', help='存到哪裡，預設 refs/shots/<名字>.png')
    a.add_argument('--current', action='store_true', help='重拍現況圖 refs/current/')
    o = a.parse_args()
    if not o.motion and not o.current:
        a.error('要拍哪個動作？例如 fh')
    if o.motion == 'demo' and (o.view or o.bare):
        a.error('demo 是真的比賽畫面，不能換角度（--view）、也不能只畫人（--bare）')
    if o.motion != 'demo' and (o.after != 'point' or o.nth != 1 or o.far):
        a.error('--after、--nth、--far 只能用在 demo')
    o.skins = all_skins() if o.skin == 'all' or o.current else o.skin.split(',')
    if o.flat:
        o.view = ['game']
    t = time.time()
    try:
        with sync_playwright() as p:
            b = chrome(p)
            if o.current:
                current(b, o)
                return 0
            rows, title, mark, every = (demo if o.motion == 'demo' else motion)(b, o)
            b.close()
    except Stop as e:
        print('沒有拍成：' + str(e), file=sys.stderr)
        return 1
    tags = [o.motion if o.motion != 'demo' else 'demo-' + o.after, o.who if o.motion != 'demo' else '', '' if o.skin == 'classic' else o.skin, '-'.join(o.view or []), '2d' if o.flat else '', 'x'.join(map(str, o.size or [])), 'vs' if o.vs else '', 'plain' if o.plain else '', 'bare' if o.bare else '']
    path = o.out or os.path.join(HERE, 'refs', 'shots', '_'.join(x for x in tags if x).replace(',', '-') + '.png')
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    n = len(rows[0][1])
    im = sheet(rows, f'{title}　每格 {every} 毫秒　' + ('2D' if o.flat else '3D'), min(o.cols or (n if n <= 10 else 8), n), o.width, o.plain, mark)
    im.save(path)
    moved = [round(max(ImageChops.difference(r[i][1], r[i + 1][1]).convert('L').getextrema()[1] for i in range(len(r) - 1))) if len(r) > 1 else 0 for _, r in rows]
    print(f'{os.path.relpath(path, HERE)}：{len(rows)} 排、每排 {len(rows[0][1])} 格，每格間隔都是 {every} 毫秒，{"2D" if o.flat else "全部是 3D"} 畫面（{im.width}×{im.height}，花 {time.time() - t:.0f} 秒）' + ('' if all(moved) else '　注意：有一排每一格都一模一樣'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
