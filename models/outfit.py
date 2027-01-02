"""人物看得到的皮膚、手，還有下半身的衣服：百褶裙和裡面的短褲、運動短褲、襪子、球鞋。上衣在 tops.py。

皮膚用底模的網格（vroid.py 搬成遊戲的站姿），衣服底下的身體一律不做。
"""
from drawn import *


def bare(P, stand, pal, sleeve=0.226, hem=0.66, neck=1.290, top=None):
    """看得到的皮膚：袖口以外的手臂、短褲以下的腿、領口裡的脖子（數字是底模的座標，都多留一點點在衣服裡面）。
    top：沒有領子的上衣，領口中間的高度（遊戲的座標），鎖骨那裡抹平、往下多留 4 公分"""
    m = vrm().mesh('Body_00_SKIN', 0)
    x, y = np.abs(m['v'][:, 0]), m['v'][:, 1]
    for mask in ((x > sleeve) & (y > 1.1), (y < hem) & (y > 0.19)):
        p = part(stand(keep(m, mask)), pal, uv=False)
        p.line = np.where((np.abs(p.v[:, 1] - 0.50) < 0.05) & (p.v[:, 2] > -0.03), 0.25, 1.0)  # 膝蓋後面：彎腿時摺起來的地方，外框線會冒出幾個黑點
        P.add(p)
    if top is None:
        P.add(part(stand(keep(m, (y > neck) & (x < 0.075))), pal, uv=False))
        return
    q = stand(m)
    g = keep(q, (q['v'][:, 1] > top - 0.05) & (np.abs(q['v'][:, 0]) < np.where(q['v'][:, 1] > 1.462, 0.116, 0.080)))
    v, t = g['v'], g['t']
    _, first, inv = np.unique(np.round(v * 20000).astype(int), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    T, w = inv[t], v[first].copy()
    e = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    rim = np.unique(np.concatenate(rims(w, T)))
    k = smoothstep(1.505, 1.475, w[:, 1]) * 0.6
    k[rim] = 0
    for _ in range(14):  # 底模的鎖骨是一條很深的折線，卡通的畫法會變成一條黑線
        s, c = np.zeros_like(w), np.zeros(len(w))
        for a, b in ((0, 1), (1, 0)):
            np.add.at(s, e[:, a], w[e[:, b]])
            np.add.at(c, e[:, a], 1)
        w += (s / np.maximum(c, 1)[:, None] - w) * k[:, None]
    w = w - vertex_normals(w, T) * (smoothstep(1.478, 1.445, w[:, 1]) * 0.005)[:, None]  # 藏進衣服裡一點
    v = w[inv]
    p = part(dict(g, v=v, n=seam_normals(v, t, v, g['n'] * 0)), pal, uv=False)
    p.line = np.where(v[:, 1] < 1.475, 0.25, 1.0)
    P.add(p)


def hands(P, stand, pal):
    """右手握拍、左手張開；左手的拳頭另外回傳（跟張開的手疊在一起，明暗要分開算）"""

    def one(kind, side, bone, tris):
        back = ARM_DIR * vec(-side, -1, 1)  # 往前臂的方向
        m = overlap(slim(hand(kind, side, stand), tris), back)
        d = (WRR2 * vec(side, 1, 1) - m['v']) @ back  # 離手腕多遠
        return part(m, pal, bone, np.where(d < 0.016, 0.25, np.where(d < 0.030, 0.5, 1.0)), uv=False)  # 手腕彎的時候，開口那一圈的外框線會變成一圈黑線
    P.add(one('grip', 1, HANDR, 760), one('open', -1, HANDL, 760))
    return one('fist', -1, FISTL, 640)


def rig():
    """給 view3d.js 的 ownRig：肩膀、手肘、手腕、手心的方向，兩隻手的中心、拍柄（手指）的方向"""
    ls = lambda v: [round(float(q), 5) for q in v]
    o, y, palm = grip_frame()
    m = vec(-1, 1, 1)
    return {'shoulder': ls(SHR2), 'elbow': ls(ELR2), 'wrist': ls(WRR2), 'palm': ls(PALM_DIR), 'handR': {'o': ls(o), 'y': ls(y), 'palm': ls(palm)},
            'handL': {'o': ls((WRR2 + ARM_DIR * PALM) * m), 'y': ls(ARM_DIR * m), 'palm': ls(PALM_DIR * m)}}


# ---------------- 裙子 ----------------
WAIST = 1.045  # 裙頭的高度：上衣紮進去
WAIST_R = (0.1235, 0.0985)  # 裙頭的半寬、前後半厚


def pleat_picture(w=48, h=192):
    """一片褶子：左邊被隔壁壓住，有影子；右邊是摺線，亮一點"""
    y, x = np.mgrid[0:h, 0:w]
    x, y = (x + 0.5) / w, (y + 0.5) / h
    k = 0.80 + 0.20 * smoothstep(0.0, 0.42, x) + 0.10 * smoothstep(0.80, 0.97, x)
    k *= lerp(0.90, 1.0, smoothstep(0.0, 0.25, y))  # 裙頭下面暗一點
    k = np.where((y > 0.925) & (y < 0.938), k * 0.90, k)  # 下襬的縫線
    return np.repeat(np.clip(k, 0, 1.06)[..., None], 3, 2) / 1.06


def pleated(P, sheet, pal, inner, hem=0.640, hip=(0.893, 0.194, 0.152), r1=(0.262, 0.232), n=20, depth=0.017, rows=7):
    """百褶裙：每一褶一片寬的外面，摺到隔壁褶子的下面。下襬跟著兩條大腿張開。
    A 字的輪廓：裙頭斜到屁股（hip：高度、半寬、前後半厚），再斜到裙襬（r1）。下半段也要往外斜，變成垂直的看起來會像燈籠"""
    top = WAIST - 0.006

    def wide_at(s, k):
        h = (top - hip[0]) / (top - hem)
        return float(smin(lerp(WAIST_R[k] + 0.002, hip[k + 1], s / h), lerp(hip[k + 1], r1[k], (s - h) / (1 - h)), 0.012))
    put = sheet.put(pleat_picture(), 48, 192)
    D = TAU / n
    HEM = (0.0, 0.0, 0.0), (0.38, 0.40, 0.36), (0.74, 0.78, 0.72), (1.13, 1.0, 1.0)  # 一褶的正面：轉了幾褶、凸出多少、貼圖的位置

    def at(a, s, lift):
        rx, rz = wide_at(s, 0), wide_at(s, 1)
        d = lift * depth * (0.10 + 0.90 * smoothstep(0, 0.5, s))
        return vec(math.sin(a) * (rx + d), lerp(top, hem, s), -math.cos(a) * (rz + d) + 0.004 * s)
    wide, back = [], []
    for q in range(n):
        a0 = D * q
        for dst, cols in ((wide, HEM), (back, ((1.13, 1.0, 0.95), (1.0, 0.0, 0.0)))):
            v, uv = [], []
            for i in range(rows):
                s = i / (rows - 1)
                for a, l, u in cols:
                    v.append(at(a0 + D * (a if s > 0 or a < 1.05 else 1.02), s, l))
                    uv.append((u, s))
            C, t = len(cols), []
            for i in range(rows - 1):
                for j in range(C - 1):
                    b = i * C + j
                    t += [(b, b + C + 1, b + C), (b, b + 1, b + C + 1)]
            m = Part(np.array(v), np.array(t))
            if (m.n * (m.v - vec(0, 1, 0)) * vec(1, 0, 1)).sum() < 0 if dst is wide else False:
                m = Part(m.v, m.t[:, ::-1].copy())
            m.uv = put(np.array(uv))
            dst.append(m)
    flip = (wide[0].t[0] != [0, 5, 4]).any()  # 背面那片跟正面同一個繞法，才會一起朝外
    if flip:
        back = [Part(b.v, b.t[:, ::-1].copy()) for b in back]
        for b in back:
            b.uv = np.tile(put(np.array([[0.04, 0.6]])), (len(b.v), 1))
    outer, fold = join(wide, pal), join(back, pal)
    outer.line, fold.line = 0.5, 0  # 外框線的粗細在畫面上是固定的，遠看時褶子的線會變成粗黑條
    K, L = 28, 6  # 裡面：平滑的一層，從下面看才不會是空的
    v = np.array([at(TAU * j / K, i / (L - 1), -0.12) for i in range(L) for j in range(K)])
    t = np.array([q for i in range(L - 1) for j in range(K) for q in (lambda a, b, c, d: ((a, b, c), (b, d, c)))(i * K + j, i * K + (j + 1) % K, (i + 1) * K + j, (i + 1) * K + (j + 1) % K)])
    lining = Part(v, t, pal=inner)
    if (lining.n * (v - vec(0, 1, 0)) * vec(1, 0, 1)).sum() > 0:
        lining = Part(v, t[:, ::-1].copy(), pal=inner)
    lip = []  # 裙襬底下的縫封起來：不然從下面看進去，會看到外層外框線的黑色
    for q in range(n):
        a = np.array([D * (q + c[0]) for c in HEM])
        v = np.array([at(x, 1, c[1]) for x, c in zip(a, HEM)] + [at(x, 0.985, -0.20) for x in a])
        t = np.array([w for j in range(3) for w in ((j, j + 1, j + 4), (j + 1, j + 5, j + 4))])
        b = Part(v, t, pal=inner)
        lip.append(b if b.n[:, 1].sum() < 0 else Part(v, t[:, ::-1].copy(), pal=inner))
    lining = join([lining, *lip])
    lining.line = 0
    y = np.array([top - 0.004, top + 0.002, WAIST + 0.014, WAIST + 0.019, WAIST + 0.016])
    g = np.array([0.001, 0.0045, 0.0045, 0.002, -0.006])
    band = tube(np.stack([np.zeros(5), y, np.full(5, 0.0)], 1), WAIST_R[1] + g, WAIST_R[0] + g, K=32, cap0=None, cap1=None, pal=pal)
    band.line = 0.25  # 上緣的細邊遠看不到兩個像素，外框線一粗，正對鏡頭的三角形會翻面變成一撇黑的
    for p in (outer, fold, lining, band):
        s = np.clip((top - p.v[:, 1]) / (top - hem), 0, 1)
        k = smoothstep(0.10, 0.42, s)  # 裙頭跟著骨盆，往下換成那一片自己的骨頭
        q = (np.arctan2(p.v[:, 0], -p.v[:, 2]) / TAU % 1) * SKN
        W = {PELVIS: 1 - k}
        for b in range(SKN):
            d = np.abs((q - b + SKN / 2) % SKN - SKN / 2)
            W[SK0 + b] = k * np.clip(1 - d, 0, 1)
        p.skin(W)
    P.add(outer, fold, lining, band)
    # 每一片的骨頭：從屁股最寬的地方往下到裙襬
    bones = []
    for b in range(SKN):
        o, e = at(TAU * b / SKN, 0.24, 0.5), at(TAU * b / SKN, 1, 0.5)
        bones.append([round(float(x), 4) for x in (*o, *unit(e - o))])
    P.rig['skirt'] = bones
    return outer


def inner_shorts(P, stand, pal, hem=0.655, out=0.0045):
    """裙子裡面的運動短褲：貼著腿，比裙子短一點"""
    m = vrm().mesh('Body_00_SKIN', 0)
    x, y = np.abs(m['v'][:, 0]), m['v'][:, 1]
    m = stand(keep(m, (y > hem) & (y < 0.885) & (x < 0.2)))  # 上面被裙子蓋住，不用做
    m = dict(m, v=m['v'] + m['n'] * out)
    p = part(m, pal, uv=False)
    p.line = 0  # 多半藏在裙子裡，有外框線的話從下面看進去是一塊黑
    P.add(p)


# ---------------- 襪子、球鞋 ----------------
ANKLE_C, COLLAR = vec(0, 0, -0.002), (0.0365, 0.0445)  # 鞋口的中心（離腳踝）、半寬和前後半長


def crew_socks(P, stand, pal, top=0.250, out=0.0032):
    """短襪：腳和小腿往外推一點點，上緣有一圈羅紋；鞋子裡面的縮進鞋口，才不會從鞋子的側面穿出來"""
    leg, foot = vrm().mesh('Body_00_SKIN', 0), vrm().mesh('Body_00_SKIN', 1)
    for m in (cut(leg, leg['v'][:, 1] - top), keep(foot, foot['v'][:, 1] > 0.068)):
        q = stand(m)
        k = smoothstep(top - 0.045, top - 0.030, m['v'][:, 1]) * 0.0016
        v = q['v'] + q['n'] * (out + k)[:, None]
        d = (v - ANKLE_C * vec(1, 0, 1)) * vec(0, 0, 1) + (np.abs(v[:, :1]) - HIPX) * np.sign(v[:, :1]) * vec(1, 0, 0)
        r = np.hypot(d[:, 0] / (COLLAR[0] - 0.0022), d[:, 2] / (COLLAR[1] - 0.0022))
        v = v - d * ((1 - 1 / np.maximum(r, 1)) * smoothstep(0.128, 0.108, v[:, 1]))[:, None]
        q = dict(q, v=v)
        P.add(part(q, pal, uv=False, line=0.75))


def court_shoes(P, main, sole, accent, tris=620):
    """室內球鞋：低筒，白色的底，鞋頭和後跟一塊深一點的色塊，鞋舌和鞋帶"""
    def upper(q):
        d = sd_ball(q, (0.001, 0.040, 0.020), (0.0425, 0.062, 0.0470))
        d = smin(d, sd_ball(q, (0, 0.040, -0.040), (0.040, 0.050, 0.080)), 0.028)
        d = smin(d, sd_ball(q, (-0.002, 0.030, -0.118), (0.0455, 0.0335, 0.0665)), 0.026)
        return smin(d, ring(q, 0.062, 0.110, 0.0070, 0.0055), 0.016)

    def ring(q, y0, y1, r0, r1):  # 跟鞋口一樣的橢圓柱，往外加厚 r0（下）到 r1（上）
        k = COLLAR[0] / COLLAR[1]
        return sd_cone((q - ANKLE_C) * vec(1, 1, k), (0, y0, 0), (0, y1, 0), COLLAR[0] + r0, COLLAR[0] + r1)

    def f(p):
        q = p - vec(HIPX, 0, 0)
        d = upper(q)
        rim = 0.090 + 0.018 * smoothstep(-0.020, -0.040, q[..., 2]) + 0.006 * smoothstep(0.015, 0.045, q[..., 2])  # 鞋口：前面鞋舌高、兩側低
        d = smax(d, q[..., 1] - rim, 0.004)
        hole = ring(q, 0.050, 0.140, 0, 0.0010)
        d = smax(d, -hole, 0.004)
        spring = 0.010 * smoothstep(-0.125, -0.185, q[..., 2])
        base = smax(sd_ball(q * vec(1, 0.0, 1), (-0.001, 0.0, -0.057), (0.0490, 0.050, 0.1300)), np.abs(q[..., 1] - 0.0135 - spring) - 0.0135, 0.007)
        waist = 0.0055 * np.exp(-((q[..., 2] + 0.022) / 0.030) ** 2)  # 足弓收進去一點
        return smin(smax(d, 0.006 - q[..., 1], 0.004), base + waist, 0.0035)
    s = solid(f, (HIPX - 0.075, -0.006, -0.212), (HIPX + 0.075, 0.125, 0.098), 0.0042, tris, pal=main)
    s.rigid(FOOTR)
    lift = lambda v: 0.0285 + 0.010 * smoothstep(-0.120, -0.180, v[:, 2])
    up, low = split(s, lambda v, n: v[:, 1] - lift(v))
    low.color(sole)
    toe, rest = split(up, lambda v, n: -0.118 - v[:, 2] - 0.35 * (v[:, 1] - 0.03))
    heel, rest = split(rest, lambda v, n: v[:, 2] - 0.030 - 0.25 * (v[:, 1] - 0.05))
    parts = [low, toe.color(accent), heel.color(accent), rest]
    for z in (-0.056, -0.070, -0.084, -0.098):
        parts.append(stick(flat([(-0.0185, -0.0030), (0.0185, -0.0030), (0.0185, 0.0030), (-0.0185, 0.0030)], sole), s, (HIPX, 0.30, z), (1, 0, 0), (0, 0, -1), 0.0020, 0.008))
    for p in parts:
        p.line = 0.75 if p.pal != sole or p is low else 0
        P.add(p, p.mirror(SWAP))


# ---------------- 運動短褲 ----------------
def rims(v, t):
    """開口的邊：一圈一圈的頂點編號（貼圖接縫兩邊算同一個點），照順序排好，長的在前面"""
    _, rep, w = np.unique(np.round(v * 20000).astype(int), axis=0, return_index=True, return_inverse=True)
    T, e = w.ravel()[t], set()
    for k in range(3):
        e |= set(zip(T[:, k].tolist(), T[:, (k + 1) % 3].tolist()))
    after, out = {a: b for a, b in e if (b, a) not in e and a != b}, []
    while after:
        a, loop = min(after), []
        while a in after:
            loop.append(a)
            a = after.pop(a)
        out.append(rep[loop])
    return sorted(out, key=len, reverse=True)


def leg_folds(n=1024):
    """男生底模長褲手繪的皺褶：只留明暗，皮帶、口袋、燙線盡量抹掉。短褲和長袖都用它"""
    a = np.asarray(vrm('M').image('M00_001_01_Bottoms_01').resize((n, n), Image.LANCZOS), float)[..., :3] / 255
    L = a @ vec(0.30, 0.59, 0.11)
    k = blur(L, 2.0) / np.maximum(blur(L, 30), 0.02)
    for u in (0.257, 0.137, 0.375, 0.745, 0.863, 0.625):  # 側邊的縫線、中間的燙線：用左右兩邊的顏色蓋過去
        x = (np.arange(n) + 0.5) / n
        w = np.exp(-((x - u) / 0.012) ** 4)[None]
        lo, hi = k[:, int((u - 0.026) * n)][:, None], k[:, int((u + 0.026) * n)][:, None]
        k = lerp(k, lerp(lo, hi, np.clip((x - u + 0.026) / 0.052, 0, 1)[None]), w)
    return np.clip(k, 0.55, 1.25)


def sport_shorts(P, stand, sheet, pal, inner, hem=0.680, wide=None, size=(330, 132), color=None, stripe=None, edge=None, tone=0.55):
    """寬鬆的運動短褲：底模的長褲剪短、放寬。color：布的顏色（pal 用白的，直條才可以比布亮）　stripe：(顏色, 半寬) 兩側的直條；edge：下襬的滾邊顏色。回傳那塊網格（上衣的下襬要照它的權重）"""
    m0 = vrm('M').mesh('Bottoms_01_CLOTH')
    st = Stand(kind='M')
    u = m0['uv'][m0['t']].mean(1)
    m0 = faces(m0, u[:, 1] > 0.0535)
    q = st(m0)
    wide = wide or {'F': (-0.006, 0.022, 0.016), 'M': (0.000, 0.016, 0.014)}[vrm().tag[0]]  # 腰、大腿、褲口各放寬多少

    def loosen(v):
        x, y, z = v.T
        s = np.where(x > 0, 1, -1)
        add = np.interp(y, [hem, 0.80, 0.90, 1.02], [wide[2] + 0.004, wide[1], wide[0] + 0.004, wide[0] - 0.010])
        cx = HIPX * s * smoothstep(1.00, 0.84, y)  # 大腿的中心；上面是身體的中心
        dx, dz = x - cx, z - 0.002
        r = np.hypot(dx, dz)
        out = np.stack([cx + dx * (1 + add / np.maximum(r, 0.03)), y, z + dz * add / np.maximum(r, 0.03)], 1)
        low = smoothstep(0.88, 0.80, y)
        out[:, 0] = np.where(np.abs(x) < 1e-3, 0, np.where(np.abs(out[:, 0]) < 0.007 * low, 0.007 * s * low, out[:, 0]))  # 兩條褲管中間留一條縫
        return out
    v = loosen(q['v'])
    m = dict(q, v=v, n=seam_normals(v, m0['t'], m0['v'], m0['n']))
    n = 1024
    pos, hit = baked(dict(m0), (n, n), v)
    k = np.clip(1 - tone + tone * leg_folds(n), 0, 1)
    a = dyed(color or '#ffffff', k)
    x, y, z = np.abs(pos[..., 0]), pos[..., 1], pos[..., 2]
    d = lambda c, w=0.0014: np.clip(c / w * 0.5 + 0.5, 0, 1)
    if stripe:
        color, half = stripe
        over(a, dyed(color, k), d(half - np.abs(z - 0.000)) * (x > HIPX))
    if edge:
        over(a, dyed(edge, k), d(hem + 0.013 - y))
    over(a, rgb(color or '#c8cfea') * 0.62, d(0.0011 - np.abs(y - hem - 0.0165)) * 0.45)
    a = np.where(hit[..., None], a, a[hit].mean(0))
    vmax = float(m0['uv'][(v[:, 1] > hem - 0.05), 1].max())
    put = sheet.put(a, *size, (0.018, 0.05, 0.982, vmax))
    W = {THIGHR: 0, THIGHL: 0, PELVIS: 0}
    for name, w in m['w'].items():
        r = side_of(name)
        b = (THIGHR if r > 0 else THIGHL) if name.endswith(('UpperLeg', 'LowerLeg', 'Foot', 'ToeBase')) else PELVIS
        W[b] = W[b] + w
    p = part(m, pal, W)
    p.uv = put(m['uv'])
    keep_, _ = split(p, lambda v, n: v[:, 1] - hem)
    keep_, _ = split(keep_, lambda v, n: 1.035 - v[:, 1])
    P.add(keep_)
    # 褲口的厚度和裡面：不然從下面看進去是空的
    for s in (1, -1):
        loop = [l for l in rims(keep_.v, keep_.t) if keep_.v[l, 1].max() < hem + 0.01 and keep_.v[l, 0].mean() * s > 0][0]
        o = keep_.v[loop]
        c = o.mean(0)
        into = lambda by, up: np.stack([o[:, 0] + (c[0] - o[:, 0]) * by, o[:, 1] + up, o[:, 2] + (c[2] - o[:, 2]) * by], 1)
        g = loft([o, into(0.05, 0.0005), into(0.07, 0.030), into(0.10, 0.100)], None, None, pal=inner)
        if (g.n * (g.v - c) * vec(1, 0, 1)).sum() > 0:
            g = Part(g.v, g.t[:, ::-1].copy(), pal=inner)
        g.bone, g.wt = np.tile(keep_.bone[loop], (4, 1)), np.tile(keep_.wt[loop], (4, 1))
        g.line = 0
        P.add(g)
    return keep_
