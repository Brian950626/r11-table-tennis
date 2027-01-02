"""新人物的身體和衣服：看得到的皮膚、polo 衫、百褶裙和裡面的短褲、襪子、球鞋。

皮膚和上衣用底模的網格（vroid.py 搬成遊戲的站姿），其他是這裡做的。衣服底下的身體一律不做。
"""
from drawn import *


def under(y0):
    """底模的高度 → 遊戲站姿的高度"""
    return float(YS(y0))


def bare(P, stand, pal, sleeve=0.226, hem=0.66, neck=1.290):
    """看得到的皮膚：袖口以外的手臂、短褲以下的腿、領口裡的脖子（數字是底模的座標，都多留一點點在衣服裡面）"""
    m = vrm().mesh('Body_00_SKIN', 0)
    x, y = np.abs(m['v'][:, 0]), m['v'][:, 1]
    for mask in ((x > sleeve) & (y > 1.1), (y < hem) & (y > 0.19), (y > neck) & (x < 0.075)):
        P.add(part(stand(keep(m, mask)), pal, uv=False))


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


# ---------------- 上衣 ----------------
WAIST = 1.045  # 裙頭的高度：上衣紮進去
WAIST_R = (0.1235, 0.0985)  # 裙頭的半寬、前後半厚


def tuck(v):
    """上衣的下襬往裙頭收：裙頭上面鼓一點點"""
    k = smoothstep(WAIST + 0.130, WAIST + 0.026, v[:, 1])
    a = np.arctan2(v[:, 0] / WAIST_R[0], (v[:, 2] - 0.0) / WAIST_R[1])
    to = np.stack([np.sin(a) * (WAIST_R[0] - 0.004), v[:, 1], np.cos(a) * (WAIST_R[1] - 0.004)], 1)
    return v + (to - v) * k[:, None]


def loose(v):
    """寬鬆的運動服。前面改平：反手引拍時球拍和手會收到身體前面，衣服太鼓就會沉進去。
    背後從肩胛骨直直垂到裙頭，不跟著後腰凹進去，側面看才不會有一個凹角"""
    x, y, z = v.T
    most = np.interp(y, [1.04, 1.10, 1.18, 1.26, 1.32, 1.38, 1.44], [0.098, 0.100, 0.106, 0.110, 0.111, 0.107, 0.105]) * np.sqrt(np.clip(1 - (x / 0.20) ** 2, 0.3, 1))
    f, k = np.maximum(-z, 0), most * 0.75  # 超過 k 的部分慢慢收，最多到 most
    g = np.where(f > k, k + (most - k) * (1 - np.exp(-(f - k) / (most - k))), f)
    z = np.where(z < 0, -lerp(f, g, smoothstep(1.43, 1.37, y)), z)
    a, r = np.degrees(np.arctan2(np.abs(x), -z)), np.hypot(x, z)  # 0 = 正前面，180 = 正後面
    hip = 1 / np.hypot(np.sin(np.radians(a)) / (WAIST_R[0] - 0.004), np.cos(np.radians(a)) / (WAIST_R[1] - 0.004))
    line = lerp(np.interp(a, [90, 105, 120, 135, 150, 180], [0.146, 0.143, 0.134, 0.112, 0.091, 0.078]), hip, np.clip((1.39 - y) / (1.39 - 1.06), 0, 1))
    out = np.where(r < line, line / np.maximum(r, 1e-3), 1.0)
    out = lerp(1.0, out, smoothstep(70, 110, a) * smoothstep(1.40, 1.36, y))
    return np.stack([x * out, y, z * out], 1)


def inside(m):
    """上衣的裡層（袖口、領口往裡面折的那一面）：法線朝著手臂或身體中心的三角形"""
    v, t = m['v'], m['t']
    c, n = v[t].mean(1), unit(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]))
    sleeve = sum(w for k, w in m['w'].items() if k.endswith('UpperArm'))[t].mean(1) > 0.5
    s = np.stack([np.sign(c[:, 0]), np.ones(len(c)), np.ones(len(c))], 1)
    a, d = SHR2 * s, unit(ELR2 * s - SHR2 * s)
    axis = np.where(sleeve[:, None], a + d * ((c - a) * d).sum(1)[:, None], c * vec(0.35, 1, 0))
    return ((c - axis) * n).sum(1) < 0


def folds(mask_size=1024):
    """底模上衣手繪的皺褶：只留明暗（1 = 不變），針織的紋路和顏色去掉。回傳 (明暗, 深藍色背心的範圍)"""
    a = np.asarray(vrm().image('F00_001_01_Tops_01').resize((mask_size, mask_size), Image.LANCZOS), float)[..., :3] / 255
    L = a @ vec(0.30, 0.59, 0.11)
    knit = smoothstep(0.55, 0.40, blur(L, 1.5))  # 背心是深的、袖子和襯衫是白的
    flat = lambda q, m, r: blur(q * m, r) / np.maximum(blur(m, r), 1e-3)
    soft = flat(L, knit, 2.2)
    dark = soft / np.maximum(flat(L, knit, 40), 0.02)
    light = blur(L, 1.0) / 0.97
    return np.clip(lerp(light, dark, knit), 0.55, 1.10), knit


def polo(P, stand, sheet, pal, trim, size=(430, 430), sleeve=0.259, panel=True):
    """白色 polo 衫：領子、袖口和兩側的弧形色塊是 trim 的顏色，前面有門襟和兩顆釦子"""
    m0 = vrm().mesh('Tops_01_CLOTH')
    n = 1024
    pos, hit = baked(m0, (n, n))
    shade, knit = folds(n)
    v, u = np.mgrid[0:n, 0:n] / n
    x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
    torso, collar_, inner = v > 0.366, (v < 0.1535) & (u > 0.33) & (u < 0.67), (v > 0.154) & (v < 0.205) & (u > 0.33) & (u < 0.67)
    inset = (u > 0.487) & (u < 0.575) & (v > 0.205) & (v < 0.482) & (knit < 0.5)
    k = np.where(torso & ~inset, 0.42 + 0.58 * shade, 0.45 + 0.55 * shade)
    k = np.where(torso & (y < 0.93), 0.98, k)
    a = np.ones((n, n, 3)) * lerp(rgb('#aeb9dc'), 1.0, np.clip(k, 0, 1)[..., None])
    T = rgb(trim)
    edge = lambda d, w=0.0012: np.clip(d / w * 0.5 + 0.5, 0, 1)
    paint_ = lambda color, mask: over(a, np.asarray(color) * np.clip(k, 0.55, 1)[..., None], mask)
    if panel:  # 側面的弧形色塊：腋下窄、往下變寬，往前彎
        t = np.clip((1.215 - y) / (1.215 - 0.93), 0, 1)
        sm = lambda q: blur(q * torso, 14) / np.maximum(blur(torso * 1.0, 14), 1e-3)  # 抹平，線才不會跟著三角形轉來轉去
        z = sm(z)
        front, rear = -0.020 - 0.050 * t ** 1.5, 0.014 + 0.030 * t ** 1.3  # 照前後的位置切，從側面看才是乾淨的弧線
        body_ = torso * (np.abs(x) > 0.045)
        paint_(T, edge(np.minimum(np.minimum(z - front, rear - z), 1.225 - y)) * body_)
        line_ = np.maximum(edge(0.0013 - np.abs(z - front + 0.0050)), edge(0.0013 - np.abs(rear + 0.0050 - z))) * (y < 1.215) * body_
        over(a, T * 0.86, line_ * 0.8)
    cuff = np.abs(x)
    sl = (v < 0.362) & ~collar_ & ~inner & ~inset
    paint_(T, edge(cuff - (sleeve - 0.0145)) * sl)
    over(a, rgb('#9fb0d4'), edge(0.0011 - np.abs(cuff - (sleeve - 0.0185))) * sl * 0.55)
    paint_(T, collar_ * 1.0)
    paint_(T * 0.80, inner * 1.0)
    # 門襟：中間一條直的縫線，兩顆釦子
    for cy in (1.262, 1.292):
        d = np.hypot(x + 0.0, y - cy)
        over(a, T * 0.92, edge(0.0040 - d, 0.0012) * inset)
        over(a, T * 0.62, edge(0.0011 - np.abs(d - 0.0040), 0.0010) * inset * 0.8)
    a = np.where(hit[..., None], a, a[hit].mean(0))
    put = sheet.put(a, *size)
    m = stand(m0, torso=lambda q: tuck(loose(torso_map(q))))
    m = keep(dict(m, n=seam_normals(m['v'], m['t'], m0['v'], m0['n'])), m['v'][:, 1] > WAIST - 0.060)  # 底模的三角形有 3～4 公分高，要多留一點在裙頭裡面，才不會有洞
    inner = inside(m)

    def layer(mask, line):
        q = faces(m, mask)
        s = part(q, pal, weights(q, q['v'], sleeve=True, waist=(WAIST + 0.020, 1.24)), line)  # 紮進裙頭的部分跟著骨盆，彎腰時才不會穿出來
        s.uv = put(q['uv'])
        return s
    outer = layer(~inner, 1.0)
    P.add(outer, layer(inner, 0))  # 裡層不畫外框，不然會從外面透出小黑點
    return outer


# ---------------- 裙子 ----------------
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
    for m in (keep(leg, leg['v'][:, 1] < top), keep(foot, foot['v'][:, 1] > 0.068)):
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
