"""新人物的貼圖：一個造型一張圖（臉、眼睛、衣服、頭髮都在上面）。顏色和花樣在這裡畫，衣服的皺褶沿用底模手繪的明暗。

貼圖的顏色會乘上調色盤的亮面和暗面顏色（view3d.js），所以這裡畫的是「比亮面暗多少」，白色 = 不變。
"""
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from vroid import *


def rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) / 255


def load(name):
    """底模的貼圖 → 0～1 的陣列（高, 寬, 4）。名稱前面的 F00_ 或 M00_ 不用寫"""
    return np.asarray(vrm().image(f'{vrm().tag}_{name}'), float) / 255


def picture(a):
    """0～1 的陣列 → 圖"""
    a = np.clip(np.asarray(a, float), 0, 1)
    if a.shape[2] == 3:
        a = np.concatenate([a, np.ones(a.shape[:2] + (1,))], 2)
    return Image.fromarray(np.round(a * 255).astype(np.uint8), 'RGBA')


def blur(a, r):
    from scipy.ndimage import gaussian_filter
    a = np.asarray(a, float)
    return gaussian_filter(a, (r, r) + (0,) * (a.ndim - 2), mode='nearest')


def dyed(color, k, cool='#aeb9dc'):
    """布料的顏色加上皺褶的明暗 k（1 = 不變）：白色往藍灰色變暗，鮮豔的顏色往自己的深色變暗，才不會灰灰髒髒的"""
    c = rgb(color)
    sat = min(1.0, 1.6 * (c.max() - c.min()) / max(c.max(), 1e-3))
    return c * lerp(lerp(rgb(cool), np.maximum(c * 0.85, 0.12), sat), 1.0, np.clip(k, 0, 1)[..., None])


def over(a, color, mask):
    """把顏色照遮罩疊上去"""
    a[..., :3] += (np.asarray(color, float) - a[..., :3]) * np.clip(mask, 0, 1)[..., None]
    return a


class Sheet:
    """一張大貼圖，一塊一塊放進去。put() 回傳換算函數：原圖的座標（0～1）→ 大圖的座標"""

    def __init__(self, size=1024, gap=6):
        self.size, self.gap = size, gap
        self.im = Image.new('RGBA', (size, size), (255, 255, 255, 255))
        self.used = np.zeros((size // 4, size // 4), bool)  # 哪裡放過了，一格 4 像素
        self.white = self.put(np.ones((6, 6, 4)), 6, 6)(np.array([[0.5, 0.5]]))[0]

    def put(self, a, w, h, box=(0, 0, 1, 1)):
        """a：原圖（box 是要用的範圍：左、上、右、下），縮成 w × h 放進來，四周多留一圈一樣的顏色，遠看才不會混到隔壁的圖"""
        im = a if isinstance(a, Image.Image) else picture(a)
        W, H = im.size
        im = im.resize((w, h), Image.LANCZOS, box=(box[0] * W, box[1] * H, box[2] * W, box[3] * H))
        g = self.gap
        W4, H4, n = -(-(w + 2 * g) // 4), -(-(h + 2 * g) // 4), self.size // 4
        full = np.pad(np.cumsum(np.cumsum(self.used, 0), 1), ((1, 0), (1, 0)))
        free = full[H4:, W4:] - full[:-H4, W4:] - full[H4:, :-W4] + full[:-H4, :-W4] == 0 if W4 <= n and H4 <= n else np.zeros((1, 1), bool)
        assert free.any(), f'貼圖放不下：{w}×{h}，已經用掉 {self.used.mean() * 100:.0f}%'
        y4, x4 = np.argwhere(free)[0]  # 最上面、最左邊放得下的地方
        self.used[y4:y4 + H4, x4:x4 + W4] = True
        q = np.pad(np.asarray(im), ((g, g), (g, g), (0, 0)), 'edge')
        self.im.paste(Image.fromarray(q, 'RGBA'), (int(x4) * 4, int(y4) * 4))
        x0, y0 = int(x4) * 4 + g, int(y4) * 4 + g
        b, size = np.array(box, float), self.size
        return lambda uv: (vec(x0, y0) + (np.asarray(uv, float) - b[:2]) / (b[2:] - b[:2]) * vec(w, h)) / size


def baked(m, size, v=None):
    """貼圖上每個點對到模型的哪裡：(高, 寬, 3) 的座標和「有沒有用到」。size：(寬, 高)。用來照立體的位置上色"""
    W, H = size
    pos, hit = np.zeros((H, W, 3)), np.zeros((H, W), bool)
    uv, v = m['uv'] * vec(W, H) - 0.5, m['v'] if v is None else v
    for t in m['t']:
        a, b, c = uv[t]
        x0, x1 = int(max(0, math.floor(min(a[0], b[0], c[0]) - 1))), int(min(W - 1, math.ceil(max(a[0], b[0], c[0]) + 1)))
        y0, y1 = int(max(0, math.floor(min(a[1], b[1], c[1]) - 1))), int(min(H - 1, math.ceil(max(a[1], b[1], c[1]) + 1)))
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(d) < 1e-9 or x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        k1 = ((gx - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (gy - a[1])) / d
        k2 = ((b[0] - a[0]) * (gy - a[1]) - (gx - a[0]) * (b[1] - a[1])) / d
        e = 1.0 / max(1.0, math.sqrt(abs(d)))  # 邊緣多畫一點
        ok = (k1 >= -e) & (k2 >= -e) & (k1 + k2 <= 1 + e)
        q = v[t[0]] + k1[..., None] * (v[t[1]] - v[t[0]]) + k2[..., None] * (v[t[2]] - v[t[0]])
        inside = (k1 >= 0) & (k2 >= 0) & (k1 + k2 <= 1)
        new = ok & (inside | ~hit[y0:y1 + 1, x0:x1 + 1])
        pos[y0:y1 + 1, x0:x1 + 1][new] = q[new]
        hit[y0:y1 + 1, x0:x1 + 1] |= ok
    return pos, hit


# ---------------- 臉 ----------------
def face_skin(skin, blush, cheeks=0.5):
    """臉的皮膚：底模的五官陰影、鼻子、嘴巴線條，換成這個造型的膚色，再加一點腮紅"""
    a = load('000_00_Face_00')[..., :3]
    H, W = a.shape[:2]
    mid = a[int(H * 0.60):int(H * 0.72), int(W * 0.40):int(W * 0.47)].reshape(-1, 3).mean(0)  # 臉頰中間的顏色當基準
    a = a / mid
    low = blur(a, 60)
    a = a / low ** 0.55  # 大範圍的漸層留一半就好，額頭才不會整片偏橘
    a = np.clip(a, 0, 1.04)
    y, x = np.mgrid[0:H, 0:W]
    x, y = (x + 0.5) / W, (y + 0.5) / H
    k = blur(((y < 0.155) & ((x < 0.235) | (x > 0.765))) * 1.0, 3)[..., None]  # 耳朵裡面：只留明暗，換成乾淨的膚色陰影
    a = lerp(a, 1 - (1 - a.min(2, keepdims=True)) * vec(0.16, 0.44, 0.48), k)
    if vrm().tag[0] == 'M':  # 男生底模的眼眶畫得很紅
        k = np.maximum(*(np.exp(-(((x - c) / 0.115) ** 2 + ((y - 0.535) / 0.062) ** 2) ** 2) for c in (0.335, 0.665)))[..., None]
        a = lerp(a, 1 - (1 - a) * vec(0.9, 0.62, 0.62), k)
        a = lerp(a, 1.0, 0.38 * blur((np.abs(x - 0.5) < 0.02) & (np.abs(y - 0.645) < 0.045), 4)[..., None])  # 鼻子的線也淡一點
    for cx in (0.315, 0.685):
        d = ((x - cx) / 0.075) ** 2 + ((y - 0.655) / 0.045) ** 2
        over(a, rgb(blush), cheeks * np.exp(-d * 1.1))
    return a * (rgb(skin) ** 0)  # 膚色由調色盤乘上去


def iris(size, light, main, dark, ink, pupil, slim=0.86):
    """眼珠：上深下亮，外圈一條深色的線，上面蓋著睫毛的影子，兩點反光。四倍大畫好再縮小。slim：瞳孔多寬（貓眼睛細細的）"""
    n = size * 4
    y, x = np.mgrid[0:n, 0:n]
    x, y = (x + 0.5) / n * 2 - 1, (y + 0.5) / n * 2 - 1
    r = np.hypot(x / 0.92, y / 0.97)
    aa = lambda e, w=0.012: np.clip((e / w + 1) / 2, 0, 1)
    a = np.zeros((n, n, 4))
    t = np.clip((y + 1) / 2, 0, 1)
    top, mid, bot = rgb(dark), rgb(main), rgb(light)
    k = smoothstep(0.10, 0.55, t)[..., None]
    a[..., :3] = top * (1 - k) + mid * k
    over(a, bot, smoothstep(0.55, 0.98, t) * 0.9)
    ang = np.arctan2(y, x)  # 虹膜往外的細紋
    ray = 0.5 + 0.5 * np.sin(ang * 26 + 2.2 * np.sin(ang * 5))
    over(a, bot, ray * smoothstep(0.30, 0.55, r) * (1 - smoothstep(0.66, 0.86, r)) * smoothstep(-0.25, 0.6, y) * 0.38)
    over(a, rgb(pupil), aa((0.36 - np.hypot(x / slim, (y + 0.02) / (1.02 if slim > 0.6 else 1.45))) * min(1, slim / 0.86)))
    over(a, bot, aa(0.20 - np.hypot(x / 2.0, (y - 0.56) / 0.72), 0.05) * 0.55)  # 下緣的亮光
    over(a, rgb(ink), smoothstep(0.80, 0.90, r + 0.05 * smoothstep(0.1, -0.9, y)))
    over(a, rgb(ink), smoothstep(-0.28, -0.95, y) * 0.72)  # 上眼皮的影子
    over(a, (1, 1, 1), aa(0.235 - np.hypot((x + 0.34) / 1.0, (y + 0.40) / 1.18), 0.02))
    over(a, (1, 1, 1), aa(0.105 - np.hypot((x - 0.36) / 1.0, (y - 0.40) / 1.0), 0.02) * 0.95)
    a[..., 3] = aa(1 - r)
    return picture(a).resize((size, size), Image.LANCZOS)


def tinted(name, color, thick=0):
    """睫毛、眉毛：形狀用底模的透明度，顏色換成一種。thick：上下加粗幾個像素（濃眉）"""
    a = load(name)
    out = np.empty_like(a)
    out[..., :3] = rgb(color)
    k = a[..., 3]
    if thick:
        from scipy.ndimage import grey_dilation
        y, x = np.mgrid[-thick:thick + 1, -thick:thick + 1]
        k = blur(grey_dilation(k, footprint=np.hypot(x / 0.6, y) <= thick), 1)
    out[..., 3] = np.clip(k, 0, 1)
    return out


def mouth():
    """嘴巴裡面：牙齒不變，舌頭和口腔換成乾淨的紅色。底模的深處接近黑色，遠看會像一條黑線、像鬍子"""
    a = load('000_00_FaceMouth_00')
    c = a[..., :3]
    light, k = c.mean(2), smoothstep(0.06, 0.14, c.max(2) - c.min(2))[..., None]
    ramp = np.stack([np.interp(light, (0.22, 0.34, 0.50, 0.66), rgb_row) for rgb_row in np.stack([rgb(h) for h in ('#8f2f3a', '#b53c46', '#d9595c', '#f58d88')], 1)], 2)
    a[..., :3] = lerp(c, ramp, k)
    return a


# 表情：底模的表情怎麼混（名稱是 VRoid 的）
MOODS = {
    'happy': {'ALL_Joy': 1.0},
    'sad': {'ALL_Sorrow': 1.0},
    'focus': {'BRW_Angry': 0.55},
    'shut': {'EYE_Close': 1.0},
}


def bigger(v, k=1.14, tilt=0.0, tall=1.0):
    """眼睛的形狀：以兩隻眼睛的中心往外撐 k 倍，越遠越少（鼻子、臉的輪廓不動）。tilt：眼尾往上翹幾度　tall：上下再乘多少（小於 1 比較細長）"""
    out = v.copy()
    h = vrm().head
    for s in (-1, 1):
        c = vec(s * 0.0435, h[1] + 0.0564)
        d = v[:, :2] - c
        r = np.hypot(d[:, 0] / 1.15, d[:, 1])
        w = (1 - smoothstep(0.022, 0.060, r)) * (v[:, 2] < h[2] - 0.043) * smoothstep(0.003, 0.017, v[:, 0] * s)  # 鼻樑不動，左右兩半才不會疊在一起
        if tilt or tall != 1:
            a = np.radians(tilt) * s
            e = np.stack([d[:, 0], d[:, 1] * tall], 1) * k
            e = np.stack([e[:, 0] * np.cos(a) - e[:, 1] * np.sin(a), e[:, 0] * np.sin(a) + e[:, 1] * np.cos(a)], 1)
            out[:, :2] += (e - d) * w[:, None]
        else:
            out[:, :2] += d * ((k - 1) * w)[:, None]
    return out


def cat_mouth(m):
    """貓的嘴巴：兩個小小的弧線，中間和嘴角往上（底模的嘴巴半寬 1.27 公分）"""
    v = m['v']
    d = v - vrm().head
    X, y = np.abs(d[:, 0]) / 0.0127, d[:, 1]
    upper = (m['morph']['MTH_A'][:, 1] > 0.0002) & (np.abs(y) < 0.0012) if 'MTH_A' in m['morph'] else 0  # 上唇往下蓋一點，中間才不會有縫
    k = np.exp(-(y / 0.0075) ** 2) * (1 - smoothstep(1.0, 1.9, X)) * (d[:, 2] < -0.05)
    return np.stack([d[:, 0] * 0.06 * k, (0.0030 * X ** 2 - 0.0034 * np.sin(np.pi * np.clip(X, 0, 1)) + 0.0006) * k - 0.0006 * upper, np.zeros(len(v))], 1)


class Face:
    """臉：一塊一塊的網格，每一塊帶著四種表情的位移。parts 照畫的順序，透明的（眼珠、睫毛、眉毛）在後面"""

    def __init__(self, P, stand, sheet, eyes=1.14, rest=None):
        self.P, self.sheet, self.parts, self.moves, self.rest = P, sheet, [], [], rest or {}
        self.move = lambda v: stand.head_map(bigger(v, *np.atleast_1d(eyes)))

    def add(self, material, k, pal, uv, line=0.0, blend=False):
        m = vrm().mesh(material, k)
        mix = lambda d: sum((m['morph'].get(n, 0) * a for n, a in d.items()), np.zeros_like(m['v']))
        m['morph']['cat'] = cat_mouth(m)
        m['morph']['fang'] = m['morph'].get('HA_Fung1_Up', np.zeros_like(m['v'])) * (m['v'][:, :1] > 0)  # 一顆小虎牙
        base = m['v'] + mix(self.rest)
        v = self.move(base)
        p = Part(v, m['t'], seam_normals(v, m['t'], m['v'], m['n']), pal).rigid(HEAD)
        p.uv, p.line, p.blend, p.v0 = uv(m['uv']), line, blend, m['v']
        self.parts.append(p)
        lids = self.rest.get('EYE_Close', 0)  # 平常就半閉的眼睛：閉眼、笑的時候不要閉過頭
        self.moves.append({k: self.move(base + mix(dict(d, EYE_Close=d.get('EYE_Close', 0) - lids) if k in ('happy', 'shut') else d)) - v for k, d in MOODS.items()})
        return p

    def paint(self, skin_, blush, eye, lash, brow, cheeks=0.5, extra=None):
        """整張臉。eye：眼珠的五個顏色（亮、中、深、邊線、瞳孔）　brow：眉毛的顏色，要加粗就給 (顏色, 幾個像素)　extra(貼圖, x, y)：另外畫在皮膚上的（OK 繃），x、y 是底模臉上的位置"""
        P, put = self.P, self.sheet.put
        face, white = P.color('face', *skin_, FACE2), P.color('white of eye', '#ffffff', '#ffffff', EYES)
        ball = P.color('iris', '#ffffff', '#ffffff', EYES)
        pic = face_skin(skin_[0], blush, cheeks)
        if extra:
            at = baked(vrm().mesh('Face_00_SKIN', 0), pic.shape[1::-1])[0]
            extra(pic, at[..., 0], at[..., 1] - vrm().head[1])
        a = put(pic, 448, 448)
        f = self.add('Face_00_SKIN', 0, face, a)
        d = np.hypot(f.v0[:, 0] / 0.066, (f.v0[:, 1] - vrm().head[1] - 0.0524) / 0.066)
        f.line = np.where(d > 1, 0.5, 0.0)  # 五官附近不畫外框，不然眼眶、鼻子會有黑線
        self.skin = f
        self.add('Face_00_SKIN', 1, face, a, line=0.5)
        self.add('EyeWhite', 0, white, put(load('000_00_EyeWhite_00'), 160, 80, (0, 0.13, 1, 0.93)))
        self.add('FaceMouth', 0, white, put(mouth(), 128, 128))
        pic = put(iris(128, *eye), 128, 128)
        e = self.add('EyeIris', 0, ball, lambda uv: uv, blend=True)
        raw, self.eyes, self.iris = vrm().mesh('EyeIris')['uv'], [], ball
        for s in (1, -1):
            q = e.v[:, 0] * s > 0
            lo, hi = raw[q].min(0), raw[q].max(0)
            e.uv[q] = pic((raw[q] - lo) / (hi - lo))
            self.eyes.append([round(float(x), 5) for x in (e.v[q].min(0) + e.v[q].max(0)) / 2])
        self.add('FaceEyeline', 0, white, put(tinted('000_00_FaceEyeline_00', lash), 288, 144, (0, 0.01, 1, 0.875)), blend=True)
        self.add('FaceEyelash', 0, white, put(tinted('000_00_FaceEyelash_00', lash), 224, 96, (0, 0, 1, 0.77)), blend=True)
        self.add('FaceBrow', 0, white, put(tinted('000_00_FaceBrow_00', *([brow] if isinstance(brow, str) else brow)), 192, 64), blend=True)
        return self
