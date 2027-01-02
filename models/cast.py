"""每個造型的頭髮、衣服、配件。顏色和特徵照 skins.js 的立繪。"""
from people import *

FAIR = ('#ffeae0', '#f2b7a4')
TAN = ('#fbdcc6', '#dd9f80')
FONT = None  # build.py 會填進來


def base_colors(P, skin, sock, shoe, sole=('#ffffff', '#b9c0d6')):
    """前五格固定給共用的身體用：皮膚、臉、襪子、鞋子、鞋底"""
    P.color('skin', *skin, SKIN)
    P.color('face', *skin, FACE)
    P.color('sock', *sock)
    P.color('shoe', *shoe, SHINY)
    P.color('sole', *sole)


def chest_text(P, s, target, x, y, size, pal, back=False):
    t = text(s, size, FONT)
    t.pal = pal
    d = 1 if back else -1
    P.add(stick(t, target, (x, y, 0), (d, 0, 0), (0, 1, 0), 0.0016, 0.022))


def stripe_side(rows, grow, wide, lo, hi):
    """腰側的直條：回傳「在條紋裡面 > 0」的函數"""
    R = np.array(rows)
    w = curve(R[:, 0], R[:, 1] + grow)

    def f(v, n):
        x = np.abs(v[:, 0])
        inside = x - (w(v[:, 1]) - wide)
        return np.minimum(np.minimum(inside, hi - v[:, 1]), v[:, 1] - lo)
    return f


def number(P, s, target, y, size, pal, back=False, lift=0.0018):
    """胸前或背後的大號碼"""
    t = text(s, size, FONT)
    t.pal = pal
    d = 1 if back else -1
    P.add(stick(t, target, (0, y, 0), (d, 0, 0), (0, 1, 0), lift, 0.022))


def under_shorts(P, pal):
    """裙子裡面的運動短褲"""
    shorts(P, pal, pal, hem=0.772, r=0.083, flare=0.002, tris=500)


# ---------------- 玩家：大部分時間看到的是背後 ----------------
def player():
    P = Person('player')
    P.boy = True
    base_colors(P, ('#ffdfca', '#e2a383'), ('#ffffff', '#b4bdd4'), ('#f4f7fc', '#9fb0cc'), ('#ff9a2e', '#c25f14'))
    main = P.color('main', '#ffa52e', '#d8701a')
    side = P.color('side', '#2b3560', '#1a2142')
    trim = P.color('trim', '#ffffff', '#c3cbe0')
    num1 = P.color('num1', '#ffffff', '#ccd3e6')
    num2 = P.color('num2', '#ffffff', '#ccd3e6', HIDDEN)  # 玩家 2 用同一個模型換顏色：背號的「1」和「2」都做，各自藏起另一個
    navy = P.color('navy', '#2f3a6b', '#1b2347')
    navy2 = P.color('navy2', '#161c3a', '#0e1228')
    hair = P.color('hair', '#6a4a38', '#3f2a22', HAIR)
    back = P.color('back', '#54392c', '#33211b', HAIR)
    band = P.color('band', '#ffffff', '#c3cbe0')

    s, _ = shirt(P, main, BOY, sleeve=0.150, r0=0.064, r1=0.073, hem=0.905, folds=0.0016)
    a, b = split(s, stripe_side(BOY, 0, 0.032, 0.86, 1.30))
    P.add(a.color(side), b)
    P.add(both(sleeve_ring(trim, 0.150, 0.0715, 0.016)))
    P.add(neckband(trim, r=(0.066, 0.061)))
    number(P, '2', b, 1.205, 0.150, num2, True)
    number(P, '1', b, 1.205, 0.150, num1, True)
    chest_text(P, 'R-11', b, 0, 1.30, 0.03, trim)
    legs = shorts(P, navy, navy2, hem=0.700)
    # 右手腕的護腕
    w = sleeve_ring(band, 0.470, 0.0295, 0.040, 0.004, FORER)
    P.add(w)

    H = Hair(P, hair, back, 7)
    H.cap([(0, 34), (45, 28), (75, 4), (95, -4), (120, -24), (180, -34)]).line = 0
    H.nape().line = 0  # 玩家都是從背後看的，低頭時看得到後頸
    # 後腦勺一層一層的短髮，髮尾往外翹
    for row, (el, drop, w, fl, lift) in enumerate(((64, 0.004, 0.030, 0.012, 0.024), (40, -0.052, 0.030, 0.014, 0.020), (16, -0.098, 0.026, 0.010, 0.015))):
        n = (9, 11, 11)[row]
        for k in range(n):
            az = 180 + (k - (n - 1) / 2) * (24, 21, 17)[row]
            H.lock(az + (180 - az) * 0.25, el + 18, az + float(H.rng.uniform(-5, 5)), drop + float(H.rng.uniform(-0.010, 0.010)), w=w, th=0.012, lift=(0.010, lift, lift + 0.006), flare=fl, N=7, K=6, root=0.45, fat=0.45, curl=float(H.rng.uniform(-8, 8)))
    # 頭頂亂翹的幾撮
    for az0, az1, el, h in ((150, 170, 70, 0.045), (200, 215, 72, 0.050), (100, 95, 66, 0.030), (258, 262, 66, 0.030), (30, 38, 70, 0.030), (330, 318, 70, 0.026)):
        H.lock(az0, 86, az1, h, w=0.028, th=0.013, lift=(0.012, 0.030, 0.034), N=7, K=6, root=0.5, fat=0.4)
    for k in range(6):  # 髮旋：從正上方看（雙人模式）才不會是一朵花
        H.lock(k * 60 + 20, 88, k * 60 + 95, 0.070 + 0.006 * (k % 2), w=0.030, th=0.012, lift=(0.016, 0.034, 0.030), N=8, K=6, root=0.75, fat=0.45).line = 0.5
    for az0, az1, drop, w in ((8, 2, 0.026, 0.026), (-14, -24, 0.022, 0.026), (30, 26, 0.022, 0.026), (-40, -48, 0.014, 0.024), (52, 52, 0.012, 0.024)):
        H.lock(az0, 78, az1, drop, w=w, th=0.011, lift=(0.012, 0.024, 0.012), N=8, K=8, root=0.5, fat=0.5)
    for e in (-1, 1):
        H.lock(e * 78, 60, e * 82, -0.052, w=0.024, th=0.010, lift=(0.012, 0.018, 0.010), N=8, K=6)
    H.done()
    # 頭帶
    az = np.linspace(0, 360, 41)[:-1]
    el = 20 - 12 * (1 - np.cos(np.radians(az))) / 2
    out = 0.028 + 0.015 * (1 - np.cos(np.radians(az))) / 2  # 壓在頭髮外面
    ring = [on_head(az, el + d, out + l) for d, l in ((-5, -0.006), (-4.5, 0.002), (4.5, 0.002), (5, -0.006))]
    P.add(loft(ring, None, None, pal=band).rigid(HEAD))
    return P


# 玩家 2：同一個模型，衣服換成青綠色，背後的號碼換成 2
PLAYER2 = {'main': ('#3fe0cb', '#189a90'), 'num1': ('#ffffff', '#ccd3e6', HIDDEN), 'num2': ('#ffffff', '#ccd3e6', CLOTH), 'sole': ('#3ee6cf', '#1a9c90'), 'hair': ('#4b5a86', '#2b3560'), 'back': ('#3a4872', '#232c52')}


# ---------------- 1. 經典：薄荷綠長髮、星星髮夾、白色 polo 衫 ----------------
def classic():
    P = Person('classic')
    P.boy = False
    base_colors(P, FAIR, ('#ffffff', '#b9c3de'), ('#8fe0d2', '#45a698'))
    white = P.color('white', '#f8faff', '#b7c2e0')
    teal = P.color('teal', '#6fd2c2', '#3a9688')
    navy = P.color('navy', '#4c5aa6', '#2b3364')
    navy2 = P.color('navy2', '#323b78', '#222a56')
    navy3 = P.color('navy3', '#20264e', '#171c3a')
    hair = P.color('hair', '#a6e8da', '#62b8a9', HAIR)
    back = P.color('back', '#74c4b5', '#418e81', HAIR)
    gold = P.color('gold', '#ffd45a', '#d6952a', SHINY)

    s, _ = shirt(P, white, GIRL, sleeve=0.135, hem=0.965)
    a, b = split(s, stripe_side(GIRL, 0, 0.030, 0.86, 1.27))
    P.add(a.color(teal), b)
    P.add(both(sleeve_ring(teal, 0.135, 0.0665, 0.016)))
    P.add(collar(teal))
    chest_text(P, 'R-11', b, -0.078, 1.315, 0.022, teal)
    skirt(P, navy, navy2, navy3)
    under_shorts(P, navy3)

    H = Hair(P, hair, back, 3)
    H.cap([(0, 32), (45, 26), (70, 6), (95, -8), (140, -30), (180, -38)])
    # 後面的長髮：齊肩，髮尾往外翹
    H.curtain(68, 292, -0.205, lift=0.014, th=0.013, flare=0.030, teeth=9, zig=0.010, cols=37)
    for az in (92, 112, 133, 156, 180, 204, 227, 248, 268):
        H.lock(az * 0.5 + 90, 80, az, -0.200 + 0.008 * math.sin(az), w=0.032, th=0.010, pal=back, lift=(0.012, 0.022, 0.024), flare=0.032, N=12, fat=0.6, root=0.35)
    # 瀏海：大撮配小撮，長短不一，往左邊斜
    for az0, az1, drop, w, bend, th in ((20, 2, -0.004, 0.030, 4, 0.0110), (2, -24, 0.006, 0.031, 2, 0.0115), (-20, -46, -0.010, 0.028, -2, 0.0105), (40, 27, 0.008, 0.026, 4, 0.0105),
                                        (10, 14, 0.018, 0.015, 0, 0.0125), (-8, -11, 0.014, 0.014, 0, 0.0128), (-28, -34, 0.016, 0.015, 0, 0.0120), (56, 46, -0.012, 0.025, 3, 0.0100)):
        H.lock(az0, 80, az1, drop, w=w, th=th, lift=(0.012, 0.022, 0.009), bend=bend, N=10, K=8, root=0.45, fat=0.5)
    # 臉旁邊兩束長的
    for e in (-1, 1):
        H.lock(e * 58, 74, e * 66, -0.135, w=0.021, th=0.010, lift=(0.012, 0.018, 0.006), N=11, fat=0.5, K=8)
        H.lock(e * 74, 74, e * 82, -0.175, w=0.022, th=0.010, lift=(0.012, 0.020, 0.012), flare=0.012, N=11, fat=0.5)
    H.done()
    pos = on_head(48, 34, 0.026)
    P.add(place(slab(star_shape(0.021, 0.0095), 0.007, gold, 0.18), pos, unit(pos - HO)).rigid(HEAD))
    return P



def side_stripe(P, legs_fn, pal, dark, stripe, hem=0.735):
    """短褲兩側的直條"""
    s = legs_fn
    k = P.parts.index(s)
    a, b = split(s, lambda v, n: 0.020 - np.abs(v[:, 2] - 0.002) - 10 * np.maximum(0, 0.6 - np.abs(n[:, 0])))
    P.parts[k:k + 1] = [q for q in (b, a.color(stripe) if a is not None else None) if q is not None]


def sticker(P, outline, target, x, y, pal, lift=0.002, turn=0.0, step=0.018, back=False):
    """平面圖案貼在胸前（x 往角色自己的右手邊）"""
    f = flat(outline, pal)
    if turn:
        f.turn(rot((0, 0, 1), turn))
    d = 1 if back else -1
    P.add(stick(f, target, (x, y, 0), (d, 0, 0), (0, 1, 0), lift, step))


def disc(rx, ry, n=16, cx=0.0, cy=0.0):
    a = np.arange(n) / n * TAU
    return np.stack([cx + np.cos(a) * rx, cy + np.sin(a) * ry], 1)


def line_strip(P, pts, width, target, pal, lift=0.0025):
    """貼在胸前的細線（畫線、帽繩、拉鍊）：pts 是角色正面看過去的座標（x 往角色的右手邊）"""
    q = spline(np.column_stack([np.asarray(pts, float), np.zeros(len(pts))]), max(8, len(pts) * 5))[:, :2]
    t = unit(np.gradient(q, axis=0))
    n = np.stack([-t[:, 1], t[:, 0]], 1) * width / 2
    o = np.concatenate([q + n, (q - n)[::-1]])
    o = o * [-1, 1]  # 貼的時候右邊是 -x
    area = 0.5 * np.sum(o[:, 0] * np.roll(o[:, 1], -1) - np.roll(o[:, 0], -1) * o[:, 1])
    sticker(P, o if area > 0 else o[::-1], target, 0, 0, pal, lift, step=0.012)


def ribbon_bow(P, pos, out, size, pal, knot, bone=HEAD, up=(0, 1, 0)):
    """蝴蝶結：兩個環加一個結"""
    parts = []
    for e in (-1, 1):
        path = np.array([[0, 0, 0], [e * 0.5, 0.18, 0.10], [e * 1.0, 0.30, 0.05], [e * 1.08, 0.0, 0.0], [e * 0.9, -0.24, 0.04], [e * 0.45, -0.12, 0.10], [0, 0, 0]]) * size
        parts.append(tube(np.array([[e * 0.10, 0, 0], [e * 0.45, 0.05, 0.05], [e * 0.9, 0.06, 0.05], [e * 1.12, 0.02, 0.0]]) * size, np.array([0.16, 0.40, 0.52, 0.30]) * size, np.array([0.12, 0.17, 0.16, 0.05]) * size, ref=(0, 1, 0), K=8, pal=pal))
        parts.append(tube(np.array([[e * 0.06, -0.05, 0.0], [e * 0.26, -0.55, 0.05], [e * 0.44, -1.05, 0.02]]) * size, np.array([0.05, 0.06, 0.035]) * size, np.array([0.12, 0.20, 0.24]) * size, ref=(0, 0, 1), K=6, pal=pal, cap1='flat'))
        del path
    parts.append(tube(np.array([[0, -0.2, 0.06], [0, 0, 0.10], [0, 0.2, 0.06]]) * size, np.array([0.13, 0.17, 0.13]) * size, K=8, pal=knot))
    for p in parts:
        P.add(place(p, pos, out, up).rigid(bone))


# ---------------- 2. 櫻：粉紅雙馬尾、蝴蝶結、粉紅裙 ----------------
def sakura():
    P = Person('sakura')
    P.boy = False
    base_colors(P, FAIR, ('#ffffff', '#c6bfe0'), ('#ffffff', '#c9b6d6'), ('#f8a8c8', '#cf6f9a'))
    white = P.color('white', '#fdfaff', '#cfc0e2')
    pink = P.color('pink', '#ffb6d3', '#dd7ba6')
    deep = P.color('deep', '#f0709f', '#b8437a')
    sk = P.color('skirt', '#f8a9c9', '#cc6f9c')
    sk2 = P.color('skirt2', '#de82ab', '#a8507e')
    sk3 = P.color('skirt3', '#a34f7a', '#7a3558')
    hair = P.color('hair', '#ffbfd9', '#e583ae', HAIR)
    back = P.color('back', '#f59fc3', '#c9628f', HAIR)
    bow = P.color('bow', '#ffffff', '#d5c2dc')

    s, _ = shirt(P, white, GIRL, sleeve=0.135, hem=0.965)
    a, b = split(s, lambda v, n: np.minimum(np.abs(v[:, 0]) - 0.148 - 0.30 * (1.44 - v[:, 1]) * (v[:, 1] < 1.44), v[:, 1] - 1.28))  # 粉紅的袖子
    P.add(a.color(pink), b)
    P.add(both(sleeve_ring(white, 0.135, 0.0665, 0.016)))
    P.add(neckband(deep, v_depth=0.040, h=0.010))
    t = text('11', 0.075, FONT)
    t.pal = deep
    P.add(stick(t, b, (0, 1.235, 0), (-1, 0, 0), (0, 1, 0), 0.0018, 0.02))
    skirt(P, sk, sk2, sk3)
    under_shorts(P, sk3)

    H = Hair(P, hair, back, 5)
    H.cap([(0, 34), (45, 28), (70, 8), (95, -6), (140, -26), (180, -32)])
    # 後腦勺往兩邊梳
    for e in (-1, 1):
        for az, el in ((178, 60), (170, 34), (162, 8), (156, -16)):
            H.lock(180 - e * (180 - az), el, 180 - e * 80, 0.085 - 0.02 * (60 - el) / 30, w=0.036, th=0.010, pal=back, lift=(0.008, 0.014, 0.014), N=8, fat=0.45, root=0.8)
    for az0, az1, drop, w, bend, th in ((12, 3, 0.000, 0.028, 2, 0.0112), (-10, -18, 0.006, 0.027, -2, 0.0108), (30, 25, 0.002, 0.027, 2, 0.0106), (-30, -40, -0.004, 0.026, -2, 0.0102), (48, 46, -0.006, 0.025, 2, 0.0100),
                                        (2, -6, 0.020, 0.014, 0, 0.0128), (22, 14, 0.018, 0.014, 0, 0.0126)):
        H.lock(az0, 80, az1, drop, w=w, th=th, lift=(0.012, 0.022, 0.009), bend=bend, N=9, K=8, root=0.45, fat=0.5)
    for e in (-1, 1):
        H.lock(e * 62, 70, e * 68, -0.115, w=0.020, th=0.010, lift=(0.012, 0.018, 0.008), N=11, fat=0.5, K=8)
    # 雙馬尾：四節會晃的骨頭
    for e in (-1, 1):
        J = np.array([[e * 0.108, 1.812, 0.005], [e * 0.205, 1.790, 0.020], [e * 0.268, 1.640, 0.035], [e * 0.275, 1.440, 0.040], [e * 0.235, 1.235, 0.030]])
        first = P.chain(HEAD, J, 1.2, bend=38)
        for q, (dx, dz, w, th, end) in enumerate(((0, 0, 0.050, 0.038, 1.0), (0.018, 0.022, 0.034, 0.026, 0.93), (-0.012, -0.024, 0.032, 0.026, 0.88), (0.004, 0.034, 0.026, 0.020, 0.80))):
            path = spline(J, 15)[:int(15 * end)] + np.linspace(0, 1, 15)[:int(15 * end), None] ** 0.8 * vec(e * dx, 0, dz)
            o = np.stack([np.full(len(path), e * 1.0), np.full(len(path), 0.25), np.zeros(len(path))], 1)
            m = strand(path, w, th, o, hair if q in (0, 2) else back, K=8, root=0.45, fat=0.38)
            m.skin(chain_weights(m.v, J, first, HEAD, 0.4))
            m.u = np.clip(0.705 + (1.70 - m.v[:, 1]) * 0.8, 0, 1)
            H.list.append(m)
        ribbon_bow(P, vec(e * 0.128, 1.812, -0.010), (e * 0.55, 0.12, -0.83), 0.036, bow, deep)
    H.done()
    return P


# ---------------- 3. 焰：珊瑚紅刺蝟頭、火焰下襬 ----------------
def blaze():
    P = Person('blaze')
    P.boy = True
    base_colors(P, FAIR, ('#ffffff', '#b9c0d6'), ('#ff9a72', '#cc5434'))
    dark = P.color('dark', '#565a74', '#33364c')
    orange = P.color('orange', '#ff8a5c', '#c94f2a')
    flame = P.color('flame', '#ffb04d', '#ee6a2e')
    sh = P.color('shorts', '#4a4d64', '#2b2d40')
    sh2 = P.color('shorts2', '#232536', '#181a28')
    hair = P.color('hair', '#ffa078', '#e4633e', HAIR)
    back = P.color('back', '#ec7550', '#b8452c', HAIR)

    s, _ = shirt(P, dark, BOY, sleeve=0.150, r0=0.064, r1=0.073, hem=0.900, folds=0.0016)
    ang = lambda v: np.arctan2(v[:, 0], -v[:, 2]) / TAU * 11
    a, b = split(s, lambda v, n: 0.985 + 0.055 * (np.abs((ang(v) % 1) * 2 - 1) * 2 - 1) * 0.9 - v[:, 1])  # 火焰
    P.add(a.color(flame), b)
    P.add(both(sleeve_ring(orange, 0.150, 0.0715, 0.016)))
    P.add(neckband(orange, r=(0.066, 0.061), v_depth=0.036))
    t = text('11', 0.082, FONT)
    t.pal = orange
    P.add(stick(t, b, (0, 1.235, 0), (-1, 0, 0), (0, 1, 0), 0.0018, 0.02))
    number(P, '11', b, 1.215, 0.120, orange, True)
    legs = shorts(P, sh, sh2, hem=0.715)
    side_stripe(P, P.parts[-1], sh, sh2, orange)

    H = Hair(P, hair, back, 9)
    H.cap([(0, 36), (45, 28), (70, 8), (95, -6), (140, -28), (180, -36)], pal=back)
    # 大撮的刺：頭頂往上，旁邊和後面往外往上翹
    r = H.rng
    crest = [(0, 74, 0.082, 0.050, 0.010, 0.0), (52, 62, 0.092, 0.050, 0.020, 0.012), (-52, 62, 0.092, 0.050, 0.020, -0.012), (112, 60, 0.100, 0.052, 0.022, 0.014), (-112, 60, 0.100, 0.052, 0.022, -0.014), (180, 62, 0.106, 0.054, 0.020, 0.0), (160, 88, 0.096, 0.048, 0.0, 0.0),
             (80, 34, 0.088, 0.046, 0.034, 0.0), (-80, 34, 0.088, 0.046, 0.034, 0.0), (124, 32, 0.100, 0.052, 0.040, 0.0), (-124, 32, 0.100, 0.052, 0.040, 0.0), (164, 34, 0.106, 0.052, 0.042, 0.010), (-164, 34, 0.106, 0.052, 0.042, -0.010),
             (98, 6, 0.076, 0.044, 0.026, 0.0), (-98, 6, 0.076, 0.044, 0.026, 0.0), (138, 4, 0.090, 0.050, 0.030, 0.0), (-138, 4, 0.090, 0.050, 0.030, 0.0), (180, 4, 0.094, 0.050, 0.030, 0.0)]
    for az, el, L, w, up, side in crest:
        H.spike(az + float(r.uniform(-4, 4)), el, L * float(r.uniform(0.94, 1.08)), w, w * 0.62, hair if el > 45 else back, up=up, side=side)
    for k in range(9):  # 脖子後面
        az = 116 + k * 16
        H.lock(180 + (az - 180) * 0.9, 16, az, -0.094 + float(r.uniform(-0.008, 0.008)), w=0.027, th=0.012, pal=back, lift=(0.008, 0.014, 0.020), flare=0.010, N=7, K=6, root=0.6, fat=0.4)
    for az0, az1, drop, w, bend, th in ((8, 2, -0.004, 0.028, 0, 0.0115), (-12, -20, 0.004, 0.028, 0, 0.0110), (28, 26, 0.004, 0.028, 0, 0.0110), (-32, -42, 0.000, 0.026, -3, 0.0105), (46, 46, -0.004, 0.025, 3, 0.0105), (18, 14, 0.022, 0.016, 0, 0.0130), (-4, -10, 0.024, 0.016, 0, 0.0130)):
        H.lock(az0, 74, az1, drop, w=w, th=th, lift=(0.012, 0.026, 0.014), bend=bend, N=8, K=8, root=0.55, fat=0.35)
    for e in (-1, 1):
        H.lock(e * 59, 60, e * 60, -0.018, w=0.024, th=0.010, lift=(0.011, 0.020, 0.010), N=8, K=6)
        H.lock(e * 74, 50, e * 78, -0.062, w=0.020, th=0.010, lift=(0.012, 0.018, 0.012), N=8, K=6)
    H.done()
    return P


# ---------------- 帽T：喵喵和眠共用 ----------------
def hoodie(P, pal, rib, rows, hem=0.905, r0=0.067, r1=0.053):
    s, _ = shirt(P, pal, rows, sleeve=0.505, r0=r0, r1=r1, hem=hem, grow=0.010, folds=0.0026, tris=3300)
    P.add(s)
    P.add(both(sleeve_ring(rib, 0.514, r1 - 0.0165, 0.036, 0.004, FORER)))
    P.add(hem_band(rib, rows, hem - 0.020, hem + 0.022, 0.008))
    # 口袋：深色的邊在下面，主色在上面
    o = np.array([(-0.082, -0.050), (0.082, -0.050), (0.082, -0.020), (0.056, 0.046), (-0.056, 0.046), (-0.082, -0.020)])
    sticker(P, o * 1.05, s, 0, 1.030, rib, 0.0022)
    sticker(P, o * [0.985, 0.97], s, 0, 1.030, pal, 0.0040)
    return s


def strings(P, s, pal, tip, x=0.026, y0=1.450, y1=1.330):
    for e in (-1, 1):
        line_strip(P, [(e * (x - 0.004), y0), (e * (x + 0.002), (y0 + y1) / 2), (e * x, y1)], 0.0085, s, pal, 0.004)
        sticker(P, disc(0.0075, 0.012, 10), s, e * x, y1 - 0.008, tip, 0.0055)


# ---------------- 4. 喵喵：貓耳帽T、尾巴 ----------------
def neko():
    P = Person('neko')
    P.boy = False
    base_colors(P, FAIR, ('#ffffff', '#c8c0cc'), ('#ffb074', '#d9703a'))
    main = P.color('main', '#ffb56c', '#de7a36')
    rib = P.color('rib', '#ef9348', '#b85c26')
    cream = P.color('cream', '#fff3df', '#dcb995')
    pinkin = P.color('ear', '#ffc2cf', '#d98094')
    inner = P.color('inner', '#c96f35', '#8f4720')
    sh = P.color('shorts', '#66557c', '#40334f')
    sh2 = P.color('shorts2', '#352a43', '#241c30')
    hair = P.color('hair', '#ffe8c4', '#e9b478', HAIR)

    s = hoodie(P, main, rib, GIRL_OUT)
    strings(P, s, cream, cream, y0=1.425, y1=1.310)
    # 肉球
    sticker(P, disc(0.0195, 0.0165), s, 0.066, 1.262, cream)
    for dx, dy in ((0.0215, 0.0235), (0.0, 0.0330), (-0.0215, 0.0235)):
        sticker(P, disc(0.0080, 0.0098, 12), s, 0.066 + dx, 1.262 + dy, cream)
    shorts(P, sh, sh2, hem=0.735)

    # 帽子：罩在頭上的殼，前面開口，下面接到肩膀
    def hood(p):
        def shell(g):
            d = sd_ball(p, HC + vec(0, 0.006, 0.014), (0.152 + g, 0.170 + g, 0.158 + g))
            d = smin(d, sd_cone(p, HC + vec(0, -0.075, 0.020), (0, 1.400, 0.008), 0.130 + g, 0.092 + g), 0.03)
            return d
        d = smax(shell(0), -shell(-0.014), 0.006)
        q = p - (HC + vec(0, -0.016, -0.15))
        mouth = np.sqrt((q[..., 0] / 0.108) ** 2 + (q[..., 1] / 0.126) ** 2) - 1
        mouth = np.maximum(mouth * 0.11, p[..., 2] + 0.02)
        return smax(smax(d, -mouth, 0.006), 1.405 - p[..., 1], 0.004)
    h = solid(hood, (-0.18, 1.39, -0.17), (0.18, 1.90, 0.20), 0.0085, 2000, main, sym=True)
    ins, out = split(h, lambda v, n: -np.einsum('ij,ij->i', n, unit((v - HC - vec(0, -0.02, 0.014)) * vec(1, 0.8, 1))) - 0.15)
    for q in (ins, out):
        w = smoothstep(1.50, 1.60, q.v[:, 1])
        q.skin({HEAD: w, CHEST: 1 - w})
    P.add(ins.color(inner), out)
    a = np.linspace(0, TAU, 33)[:-1]
    x, y = 0.106 * np.sin(a), -0.016 + 0.124 * np.cos(a)
    ring = np.stack([x, y, -np.sqrt(np.maximum(0.05, 1 - (x / 0.152) ** 2 - ((y - 0.006) / 0.170) ** 2)) * 0.158 + 0.014], 1) + HC
    ring = np.concatenate([ring, ring[:1]])
    rim = tube(ring, 0.0125, 0.0105, ref=(0, 0, 1), K=8, pal=rib, cap0=None, cap1=None)
    w = smoothstep(1.50, 1.60, rim.v[:, 1])
    P.add(rim.skin({HEAD: w, CHEST: 1 - w}))
    for e in (-1, 1):  # 貓耳朵
        base, tip = HC + vec(e * 0.078, 0.128, 0.010), HC + vec(e * 0.112, 0.246, 0.004)
        t = np.array([0, 0.25, 0.55, 0.85, 1.0])
        path = base + (tip - base) * t[:, None] + vec(e, 0, 0) * (0.010 * np.sin(np.pi * t))[:, None]
        P.add(tube(path, np.array([0.052, 0.046, 0.031, 0.013, 0.004]), np.array([0.024, 0.021, 0.015, 0.008, 0.003]), ref=(1, 0, 0), K=10, pal=main).rigid(HEAD))
        t = np.array([0.18, 0.40, 0.65, 0.85])
        path = base + (tip - base) * t[:, None] + vec(e, 0, 0) * (0.010 * np.sin(np.pi * t))[:, None] + vec(0, 0, -0.0105)
        P.add(tube(path, np.array([0.030, 0.026, 0.016, 0.005]), np.array([0.013, 0.0115, 0.0085, 0.005]), ref=(1, 0, 0), K=8, pal=pinkin).rigid(HEAD).outline(0))

    H = Hair(P, hair, hair, 4)
    H.cap([(0, 36), (45, 26), (70, 0), (95, -20), (140, -30), (180, -34)])
    for az0, az1, drop, w, bend, th in ((10, 2, 0.000, 0.028, 0, 0.0105), (-12, -20, 0.002, 0.028, -2, 0.0102), (32, 26, 0.004, 0.027, 2, 0.0102), (-34, -42, -0.006, 0.026, -2, 0.0098), (50, 47, -0.008, 0.025, 2, 0.0098), (22, 16, 0.022, 0.015, 0, 0.012), (-2, -8, 0.022, 0.014, 0, 0.012)):
        H.lock(az0, 76, az1, drop, w=w, th=th, lift=(0.008, 0.014, 0.007), bend=bend, N=9, K=8, root=0.5, fat=0.5)
    for e in (-1, 1):
        H.lock(e * 50, 66, e * 50, -0.092, w=0.019, th=0.008, lift=(0.006, 0.006, -0.004), N=10, fat=0.55, K=8)
    H.done()

    # 尾巴：從帽T下襬後面伸出來，尾端是奶油色
    J = np.array([[-0.030, 0.945, 0.118], [-0.085, 0.895, 0.225], [-0.165, 0.920, 0.320], [-0.235, 1.035, 0.365], [-0.262, 1.175, 0.360], [-0.225, 1.305, 0.335]])
    first = P.chain(PELVIS, J, 1.4, wave=0.035, bend=30)
    path = spline(J, 22)
    r = np.interp(np.linspace(0, 1, 22), [0, 0.1, 0.8, 0.95, 1], [0.024, 0.027, 0.029, 0.024, 0.010])
    t = tube(path, r, K=10, pal=main)
    t.skin(chain_weights(t.v, J, first, PELVIS, 0.3))
    along = lambda v: (np.linalg.norm(v[:, None] - path[None], axis=2)).argmin(1) / 21 - 0.80
    a, b = split(t, lambda v, n: along(v) + 1e-4)
    P.add(a.color(cream), b)
    return P


# ---------------- 5. 影：深藍頭髮、紅色長圍巾、運動外套 ----------------
def kage():
    P = Person('kage')
    P.boy = True
    base_colors(P, FAIR, ('#36407a', '#1f2650'), ('#ff6470', '#b8283a'))
    grey = P.color('grey', '#f1f3fa', '#b3bcd6')
    navy = P.color('navy', '#333d78', '#1f2650')
    zipc = P.color('zip', '#8a93b0', '#5b6484', SHINY)
    red = P.color('red', '#f4505f', '#a82436')
    red2 = P.color('red2', '#e03f50', '#8f1c2e')
    sh = P.color('shorts', '#38427e', '#20274f')
    sh2 = P.color('shorts2', '#181d3d', '#10132a')
    hair = P.color('hair', '#6573b0', '#3f4a80', HAIR)
    back = P.color('back', '#4f5b93', '#2f3868', HAIR)

    s, _ = shirt(P, grey, BOY, sleeve=0.505, r0=0.065, r1=0.049, hem=0.905, grow=0.005, folds=0.0024, tris=3300)
    P.add(s)
    P.add(both(sleeve_ring(navy, 0.514, 0.0345, 0.028, 0.0035, FORER)))
    P.add(hem_band(navy, BOY, 0.888, 0.920, 0.004))
    line_strip(P, [(0, 1.470), (0, 1.25), (0, 0.925)], 0.0075, s, navy)
    sticker(P, [(-0.0065, -0.012), (0.0065, -0.012), (0.0065, 0.012), (-0.0065, 0.012)], s, 0, 1.372, zipc, 0.004)
    for e in (-1, 1):
        line_strip(P, [(e * 0.058, 1.462), (e * 0.100, 1.452), (e * 0.150, 1.432), (e * 0.182, 1.395)], 0.0135, s, navy)
        line_strip(P, [(e * 0.050, 1.015), (e * 0.096, 1.040)], 0.0055, s, zipc)
    # 袖子外側的深藍條
    m = stick(flat([(-0.0105, -0.215), (0.0105, -0.215), (0.0105, 0.215), (-0.0105, 0.215)], navy), s, SHR + ARM_DIR * 0.252 + vec(0.819, 0.574, 0) * 0.2, (0, 0, -1), -ARM_DIR, 0.0022, 0.02)
    P.add(m, m.mirror(SWAP))
    legs = shorts(P, sh, sh2, hem=0.715)
    side_stripe(P, P.parts[-1], sh, sh2, red)

    # 圍巾：繞脖子兩圈，兩條長尾巴往左邊飄
    th = np.linspace(0, TAU, 33)
    for y, rx, rz, ra, rb, tilt, ph in ((1.500, 0.086, 0.084, 0.031, 0.021, 0.014, 0.0), (1.530, 0.076, 0.074, 0.026, 0.018, -0.012, 0.6)):
        ring = np.stack([rx * np.sin(th), y + tilt * np.sin(th + ph) - 0.012 * np.cos(th), -rz * np.cos(th) + 0.004], 1)
        m = tube(ring, ra, rb, ref=(0, 1, 0), K=10, n=2.4, pal=red, cap0=None, cap1=None)
        w = smoothstep(1.50, 1.58, m.v[:, 1]) * 0.5
        P.add(m.skin({CHEST: 1 - w, HEAD: w}))
    P.add(tube(np.array([[-0.050, 1.535, -0.082], [-0.058, 1.508, -0.096], [-0.062, 1.478, -0.094]]), [0.022, 0.030, 0.020], [0.018, 0.022, 0.016], ref=(1, 0, 0), K=10, pal=red2).rigid(CHEST))
    P.add(tube(np.array([[-0.060, 1.500, -0.098], [-0.066, 1.450, -0.116], [-0.074, 1.390, -0.122], [-0.078, 1.345, -0.120]]), [0.006, 0.0055, 0.0055, 0.004], [0.016, 0.024, 0.027, 0.026], ref=(0, 0, 1), K=6, pal=red, cap1='flat').rigid(CHEST))
    for j, (L, dy, dz, pal) in enumerate(((0.56, 0.0, 0.0, red), (0.44, -0.030, 0.028, red2))):
        n = 5 if j == 0 else 4
        J = np.array([[-0.060 - L * k / n, 1.512 + dy - 0.30 * (k / n) ** 1.5 * L, 0.060 + dz + 0.16 * k / n + 0.022 * math.sin(k * 2.1 + j)] for k in range(n + 1)])
        first = P.chain(CHEST, J, 0.55, wave=0.075, bend=42)
        path = spline(J, 20)
        w = np.interp(np.linspace(0, 1, 20), [0, 0.2, 1], [0.020, 0.028, 0.034])
        m = tube(path, w, 0.0055, ref=(0, 1, 0), K=8, pal=pal, cap1='flat')
        P.add(m.skin(chain_weights(m.v, J, first, CHEST, 0.3)))

    H = Hair(P, hair, back, 6)
    H.cap([(0, 34), (45, 28), (70, 6), (95, -8), (140, -30), (180, -38)], pal=back)
    for row, (el, drop, w, lift, n, st) in enumerate(((66, -0.010, 0.032, 0.020, 9, 25), (38, -0.080, 0.031, 0.020, 10, 22), (10, -0.128, 0.026, 0.014, 10, 18))):
        for k in range(n):
            az = 180 + (k - (n - 1) / 2) * st
            H.lock(180 + (az - 180) * 0.75, el + 16, az, drop + float(H.rng.uniform(-0.012, 0.010)), w=w, th=0.012, pal=back, lift=(0.010, lift, lift - 0.004), N=8, K=6, root=0.45, fat=0.5, curl=float(H.rng.uniform(-6, 6)))
    # 瀏海：左邊長、蓋到眼睛旁邊
    for az0, az1, drop, w, bend, th in ((-10, -28, -0.014, 0.030, -3, 0.0118), (8, -8, -0.004, 0.028, -2, 0.0115), (24, 12, 0.004, 0.026, 0, 0.0110), (-30, -48, -0.026, 0.028, -4, 0.0108), (40, 32, 0.000, 0.026, 3, 0.0105), (55, 52, -0.014, 0.024, 3, 0.0100), (0, -16, 0.016, 0.015, 0, 0.0130), (16, 4, 0.020, 0.014, 0, 0.0128)):
        H.lock(az0, 80, az1, drop, w=w, th=th, lift=(0.012, 0.022, 0.009), bend=bend, N=9, K=8, root=0.45, fat=0.48)
    for e, d in ((-1, -0.095), (1, -0.082)):
        H.lock(e * 58, 70, e * 60, d * 0.55, w=0.022, th=0.010, lift=(0.011, 0.018, 0.008), N=9, fat=0.5, K=8)
        H.lock(e * 70, 66, e * 74, d, w=0.023, th=0.010, lift=(0.012, 0.018, 0.008), N=10, fat=0.5, K=8)
    H.done()
    return P


# ---------------- 6. 靜：薰衣草色長辮子、圓框眼鏡 ----------------
def shizuka():
    P = Person('shizuka')
    P.boy = False
    base_colors(P, FAIR, ('#ffffff', '#c3bcdf'), ('#c6b6f0', '#8a76c6'))
    white = P.color('white', '#faf8ff', '#c9c0e4')
    lav = P.color('lav', '#cfc3f4', '#9584d0')
    deep = P.color('deep', '#9a86d6', '#6350a0')
    sk = P.color('skirt', '#7774b6', '#4b4886')
    sk2 = P.color('skirt2', '#57548f', '#37346a')
    sk3 = P.color('skirt3', '#39365f', '#282547')
    hair = P.color('hair', '#d8caf8', '#a08bdc', HAIR)
    back = P.color('back', '#b9a8ec', '#7f6bc0', HAIR)
    frame = P.color('frame', '#6d5a98', '#463a6c', SHINY)

    s, _ = shirt(P, white, GIRL, sleeve=0.505, r0=0.061, r1=0.044, hem=0.965, folds=0.0018, tris=3000)
    # 肩膀和袖子是薰衣草色
    def yoke(v, n):
        y = v[:, 1] - 1.372 - 0.040 * np.cos(np.clip(v[:, 0] / 0.13, -1, 1) * math.pi / 2)
        arm = ((np.abs(v) * vec(1, 1, 0) + v * vec(0, 0, 1)) - SHR) @ ARM_DIR  # 沿著手臂多遠
        side = np.abs(v[:, 0]) - 0.150 + 0.25 * np.minimum(0, v[:, 1] - 1.30)
        return np.maximum(y, np.minimum(np.minimum(arm + 0.03, side), 0.05))

    a, b = split(s, yoke)
    P.add(a.color(lav), b)
    P.add(both(sleeve_ring(white, 0.514, 0.0300, 0.024, 0.0035, FORER)))
    # 立領和拉鍊
    n = tube(np.array([[0, 1.468, 0.006], [0, 1.490, 0.005], [0, 1.528, 0.000], [0, 1.534, 0.000], [0, 1.526, 0.000]]), [0.071, 0.0625, 0.0545, 0.0515, 0.047], [0.073, 0.0655, 0.0555, 0.0525, 0.048], K=22, cap0=None, cap1=None, pal=white)
    P.add(n.rigid(CHEST))
    line_strip(P, [(0, 1.468), (0, 1.40), (0, 1.335)], 0.0055, join([a, b]), deep, 0.0025)
    sticker(P, disc(0.0085, 0.013, 12), join([a, b]), 0, 1.328, deep, 0.004)
    chest_text(P, 'R-11', b, 0.070, 1.300, 0.021, deep)
    skirt(P, sk, sk2, sk3)
    under_shorts(P, sk3)

    H = Hair(P, hair, back, 8)
    H.cap([(0, 40), (30, 34), (55, 22), (75, 2), (95, -10), (140, -34), (180, -44)])
    for k in range(9):  # 後面的頭髮往左邊收
        az = 100 + k * 20
        H.lock(180 + (az - 180) * 0.55, 74, 188 + (az - 188) * 0.86, -0.098 - 0.030 * math.sin((az - 90) / 180 * math.pi), w=0.034, th=0.011, pal=back if k % 2 else hair, lift=(0.012, 0.020, 0.010), N=10, K=6, root=0.45, fat=0.55)
    # 中分的瀏海
    for e in (-1, 1):
        for az0, az1, drop, w, th, el in ((3, 26, 0.012, 0.028, 0.0112, 82), (8, 42, -0.014, 0.029, 0.0108, 82), (16, 58, -0.050, 0.027, 0.0104, 80)):
            H.lock(e * az0, el, e * az1, drop, w=w, th=th, lift=(0.013, 0.023, 0.010), bend=e * 7, N=10, K=8, root=0.5, fat=0.5)
    H.lock(66, 72, 72, -0.180, w=0.022, th=0.010, lift=(0.012, 0.018, 0.008), N=12, fat=0.5, K=8)
    H.lock(-66, 72, -74, -0.105, w=0.022, th=0.010, lift=(0.012, 0.018, 0.010), N=10, fat=0.5, K=8)

    # 辮子：從左耳後面繞過肩膀垂到胸前
    J = np.array([[-0.112, 1.640, 0.030], [-0.128, 1.560, -0.045], [-0.118, 1.470, -0.112], [-0.104, 1.375, -0.140], [-0.092, 1.285, -0.142]])
    first = P.chain(HEAD, J, 1.8, bend=20)
    path = spline(J, 45)
    seg = 9
    for k in range(seg):
        i = int(2 + k * 40 / seg)
        r = lerp(0.0265, 0.0190, k / (seg - 1))
        for q in (-1, 1):  # 左右交錯的兩股
            c = path[i] + vec(q * r * 0.42, 0, 0) + (path[i + 2] - path[i]) * (0.5 if q > 0 else 0)
            m = tube(c + np.array([[q * 0.62, 0.72, 0], [q * 0.18, 0.18, -0.10], [-q * 0.34, -0.72, 0]]) * r * 1.25, np.array([0.45, 0.82, 0.35]) * r, np.array([0.45, 0.72, 0.35]) * r, ref=(0, 0, 1), K=8, pal=hair if q > 0 else back)
            m.skin(chain_weights(m.v, J, first, HEAD, 0.4))
            m.u = np.full(len(m.v), 0.62)
            H.list.append(m)
    for dx, L in ((-0.012, 0.058), (0.0, 0.070), (0.012, 0.056)):
        m = strand(path[-1] + np.linspace(0, 1, 6)[:, None] * vec(dx, -L, -0.004), 0.013, 0.010, (0, 0, -1), hair, K=6, root=0.6, fat=0.4)
        m.skin(chain_weights(m.v, J, first, HEAD, 0.4))
        H.list.append(m)
    k0 = len(P.parts)
    ribbon_bow(P, path[-1] + vec(0, 0.002, -0.020), (0, 0, -1), 0.026, white, deep, first + 3)
    H.done()
    del k0

    # 眼鏡
    def lens(cx, cy):
        a = np.linspace(0, TAU, 29)
        x, y = cx + 0.0455 * np.cos(a), cy + 0.0385 * np.sin(a)
        return np.stack([x, y, -0.1405 + 0.9 * np.maximum(0, np.abs(x) - 0.045) ** 1.35], 1)
    for e in (-1, 1):
        P.add(tube(lens(e * 0.0525, 1.683), 0.0024, 0.0030, ref=(0, 0, 1), K=6, pal=frame, cap0=None, cap1=None).rigid(HEAD).outline(0.4))
        P.add(tube(np.array([[e * 0.0975, 1.690, -0.123], [e * 0.112, 1.694, -0.095], [e * 0.1175, 1.694, -0.040], [e * 0.118, 1.688, 0.005]]), 0.0026, 0.0026, ref=(0, 1, 0), K=6, pal=frame).rigid(HEAD).outline(0.4))
    P.add(tube(np.array([[-0.0085, 1.691, -0.1405], [0, 1.696, -0.1425], [0.0085, 1.691, -0.1405]]), 0.0025, 0.0025, ref=(0, 1, 0), K=6, pal=frame).rigid(HEAD).outline(0.4))
    return P


# ---------------- 7. 颯：天藍色短髮、黃色球衣 ----------------
def kaze():
    P = Person('kaze')
    P.boy = False
    base_colors(P, TAN, ('#ffffff', '#b9c6de'), ('#ffe17a', '#d99a26'))
    yellow = P.color('yellow', '#ffdd70', '#dc9c30')
    blue = P.color('blue', '#4aa3e8', '#2468b0')
    sh = P.color('shorts', '#3f74c4', '#234a8c')
    sh2 = P.color('shorts2', '#1d3c74', '#142a54')
    hair = P.color('hair', '#aedcfa', '#66abe2', HAIR)
    back = P.color('back', '#7fbdee', '#4486c4', HAIR)
    pin = P.color('pin', '#ffd23f', '#d6952a', SHINY)

    s, _ = shirt(P, yellow, GIRL_OUT, sleeve=0.135, hem=0.895)
    a, b = split(s, stripe_side(GIRL_OUT, 0, 0.030, 0.86, 1.27))
    P.add(a.color(blue), b)
    P.add(both(sleeve_ring(blue, 0.135, 0.0665, 0.016)))
    P.add(neckband(blue))
    t = text('11', 0.078, FONT)
    t.pal = blue
    P.add(stick(t, b, (0, 1.235, 0), (-1, 0, 0), (0, 1, 0), 0.0018, 0.02))
    number(P, '11', b, 1.215, 0.115, blue, True)
    shorts(P, sh, sh2, hem=0.735)
    side_stripe(P, P.parts[-1], sh, sh2, yellow)

    H = Hair(P, hair, back, 12)
    H.cap([(0, 38), (45, 30), (70, 8), (95, -6), (140, -28), (180, -36)], pal=back)
    for row, (el, drop, w, lift, n, st) in enumerate(((66, 0.000, 0.032, 0.022, 9, 25), (38, -0.062, 0.031, 0.021, 10, 22), (10, -0.104, 0.026, 0.013, 10, 18))):
        for k in range(n):
            az = 180 + (k - (n - 1) / 2) * st
            H.lock(180 + (az - 180) * 0.8, el + 16, az, drop + float(H.rng.uniform(-0.010, 0.010)), w=w, th=0.012, pal=back if row else hair, lift=(0.010, lift, lift + 0.002), flare=0.006 * row, N=8, K=6, root=0.45, fat=0.45, curl=float(H.rng.uniform(-10, 10)))
    for az0, az1, drop, w, bend, th in ((8, -4, 0.018, 0.029, 0, 0.0115), (-12, -26, 0.014, 0.028, -2, 0.0110), (26, 18, 0.016, 0.028, 2, 0.0112), (-32, -46, 0.004, 0.026, -3, 0.0105), (44, 40, 0.006, 0.026, 3, 0.0105), (16, 8, 0.034, 0.015, 0, 0.0130), (-2, -14, 0.034, 0.015, 0, 0.0128)):
        H.lock(az0, 80, az1, drop, w=w, th=th, lift=(0.012, 0.022, 0.010), bend=bend, N=9, K=8, root=0.45, fat=0.45)
    for e in (-1, 1):
        H.lock(e * 62, 66, e * 68, -0.052, w=0.022, th=0.010, lift=(0.012, 0.018, 0.010), N=9, fat=0.5, K=8)
        H.lock(e * 78, 62, e * 84, -0.078, w=0.024, th=0.010, lift=(0.012, 0.020, 0.014), flare=0.012, N=9, fat=0.5, K=8)
    # 頭頂翹起來的一撮
    H.lock(150, 84, 120, 0.075, w=0.018, th=0.010, lift=(0.014, 0.040, 0.052), N=8, K=6, root=0.6, fat=0.3)
    H.done()
    # 交叉的髮夾
    pos = on_head(-46, 36, 0.024)
    o = unit(pos - HO)
    for ang in (38, -28):
        m = slab([(-0.022, -0.0036), (0.022, -0.0036), (0.022, 0.0036), (-0.022, 0.0036)], 0.005, pin, 0.1).turn(rot((0, 0, 1), ang))
        P.add(place(m, pos + o * (0.0 if ang > 0 else 0.003), o).rigid(HEAD))
    return P


# ---------------- 8. 眠：焦糖色亂翹頭、耳機、米色帽T ----------------
def nemu():
    P = Person('nemu')
    P.boy = True
    base_colors(P, FAIR, ('#ffffff', '#c2c6d2'), ('#bdeee3', '#6fbcab'))
    main = P.color('main', '#ece6da', '#b8ab95')
    rib = P.color('rib', '#d3c9b8', '#9c8f78')
    mint = P.color('mint', '#a8e6d8', '#5fae9e', SHINY)
    mint2 = P.color('mint2', '#4f9c8c', '#33695e')
    sh = P.color('shorts', '#6c7b90', '#465265')
    sh2 = P.color('shorts2', '#3a4557', '#29313f')
    hair = P.color('hair', '#e8c096', '#bb8551', HAIR)
    back = P.color('back', '#cf9f6c', '#96683e', HAIR)

    s = hoodie(P, main, rib, BOY, r0=0.070, r1=0.055)
    strings(P, s, mint, mint, x=0.027, y0=1.440, y1=1.300)
    shorts(P, sh, sh2, hem=0.715)
    # 垂在背後的帽子
    th = np.radians(np.linspace(42, 318, 25))
    f = np.clip(-np.cos(th), 0, 1)
    path = np.stack([np.sin(th) * (0.080 + 0.034 * f), 1.478 + 0.018 * f, -np.cos(th) * (0.078 + 0.042 * f) + 0.006], 1)
    m = tube(path, 0.026 + 0.034 * f, 0.017 + 0.026 * f, ref=(0, 1, 0), K=10, pal=main)
    P.add(m.rigid(CHEST))
    P.add(tube(np.array([[0, 1.500, 0.125], [0, 1.440, 0.158], [0, 1.370, 0.158], [0, 1.330, 0.140]]), [0.030, 0.040, 0.030, 0.008], [0.090, 0.098, 0.066, 0.018], ref=(0, 0, 1), K=12, pal=main).rigid(CHEST))
    # 掛在脖子上的耳機
    th = np.radians(np.linspace(62, 298, 21))
    path = np.stack([np.sin(th) * 0.094, 1.512 + 0.020 * np.clip(-np.cos(th), 0, 1), -np.cos(th) * 0.088 - 0.004], 1)
    P.add(tube(path, 0.0085, 0.0065, ref=(0, 1, 0), K=8, pal=mint).rigid(CHEST))
    for e in (-1, 1):
        c = vec(e * 0.076, 1.500, -0.074)
        d = unit(vec(e * 0.55, 0.10, -0.83))
        for t0, t1, r, pal in ((-0.012, 0.006, 0.030, mint2), (0.004, 0.018, 0.034, mint), (0.018, 0.022, 0.020, mint2)):
            P.add(tube(np.array([c + d * t0, c + d * (t0 + 0.003), c + d * (t1 - 0.003), c + d * t1]), np.array([0.85, 1, 1, 0.85]) * r, ref=(0, 1, 0), K=14, pal=pal, cap0='flat', cap1='flat').rigid(CHEST))

    H = Hair(P, hair, back, 15)
    H.cap([(0, 34), (45, 28), (70, 4), (95, -8), (140, -30), (180, -38)], pal=back)
    r = H.rng
    for row, (el, drop, w, lift, n, st) in enumerate(((68, 0.010, 0.036, 0.028, 9, 26), (40, -0.066, 0.035, 0.027, 10, 23), (12, -0.120, 0.030, 0.016, 10, 18))):
        for k in range(n):
            az = 180 + (k - (n - 1) / 2) * st
            H.lock(180 + (az - 180) * 0.85, el + 16, az, drop + float(r.uniform(-0.014, 0.014)), w=w, th=0.015, pal=back if (k + row) % 3 == 0 or row == 2 else hair, lift=(0.012, lift, lift + 0.010), flare=0.010 + 0.010 * row, N=9, K=6, root=0.5, fat=0.42, curl=float(r.uniform(-26, 26)))
    for az0, az1, drop, w, bend, th in ((6, 2, 0.000, 0.031, 3, 0.0125), (-16, -24, 0.004, 0.031, -3, 0.0120), (28, 30, 0.002, 0.030, 3, 0.0120), (-36, -48, -0.012, 0.029, -4, 0.0115), (50, 52, -0.014, 0.029, 4, 0.0115), (16, 16, 0.024, 0.016, 0, 0.0140), (-6, -10, 0.026, 0.016, 0, 0.0140)):
        H.lock(az0, 78, az1, drop, w=w, th=th, lift=(0.013, 0.027, 0.014), bend=bend, N=9, K=8, root=0.5, fat=0.48)
    for e in (-1, 1):
        H.lock(e * 72, 64, e * 76, -0.078, w=0.026, th=0.012, lift=(0.012, 0.024, 0.022), flare=0.016, N=9, fat=0.45, K=8)
        H.spike(e * 84, 10, 0.060, 0.020, 0.012, hair, up=0.018)
    for az, el, L, sd in ((160, 78, 0.062, 0.03), (210, 72, 0.066, -0.03), (90, 66, 0.055, 0.02), (280, 60, 0.058, -0.02)):
        H.spike(az, el, L, 0.024, 0.014, hair, up=0.0, side=sd)
    H.done()
    return P


CAST = {'player': player, 'classic': classic, 'sakura': sakura, 'blaze': blaze, 'neko': neko, 'kage': kage, 'shizuka': shizuka, 'kaze': kaze, 'nemu': nemu}
