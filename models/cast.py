"""每個造型的頭髮、衣服、配件。顏色和特徵照 skins.js 的立繪。"""
from people import *
from locks import *
from tops import *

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


def ribbon_bow(P, pos, out, size, pal, knot, bone=HEAD, up=(0, 1, 0), drop=1.0):
    """蝴蝶結：兩個鼓鼓的環、兩條尾端剪成 V 字的帶子、中間一個結。drop：帶子多長"""
    for e in (-1, 1):
        t = np.array([0.06, 0.28, 0.62, 0.92, 1.10, 1.17])
        mid = np.stack([e * t, 0.10 * np.sin(t * 2.2), 0.10 - 0.05 * t], 1) * size
        loop_ = tube(mid, np.array([0.12, 0.34, 0.52, 0.54, 0.36, 0.06]) * size, np.array([0.10, 0.17, 0.19, 0.17, 0.11, 0.03]) * size, ref=(0, 1, 0), K=10, pal=pal)
        q = np.array([[0, 0], [0.34, 0.10], [0.52, -0.42], [0.66, -1.02], [0.40, -0.90], [0.22, -1.10], [0.10, -0.46]]) * [1, drop]
        o = (q * [e, 1]) * size
        o = o if e > 0 else o[::-1]
        area = 0.5 * np.sum(o[:, 0] * np.roll(o[:, 1], -1) - np.roll(o[:, 0], -1) * o[:, 1])
        for p in (loop_, slab(o if area > 0 else o[::-1], 0.05 * size, pal)):
            p.line = 0.5
            P.add(place(p, pos, out, up).rigid(bone))
    k = tube(np.array([[0, -0.24, 0.10], [0, -0.17, 0.15], [0, 0.17, 0.15], [0, 0.24, 0.10]]) * size, np.array([0.10, 0.17, 0.17, 0.10]) * size, np.array([0.13, 0.19, 0.19, 0.13]) * size, K=8, pal=knot)
    k.line = 0.5
    P.add(place(k, pos, out, up).rigid(bone))


# ---------------- 0. 玩家：大部分時間看到的是背後 ----------------
def player():
    """顏色要能整組換掉（玩家 2），所以球衣的每一塊都是分開的網格，不畫在貼圖上；貼圖只有皺褶"""
    P = Person('player')
    P.boy = True
    use('M')
    stand, sheet = Stand(1.18), Sheet(1024)
    skin = P.color('skin', *FAIR, SKIN)
    main, side, trim = P.color('main', '#ffa936', '#dd7a1e'), P.color('side', '#303b6c', '#1f2850'), P.color('trim', '#ffffff', '#c6c5dc')
    num1, num2 = P.color('num1', '#ffffff', '#d5d3e4'), P.color('num2', '#ffffff', '#d5d3e4', HIDDEN)  # 背號「1」和「2」都做，各自藏起另一個
    sh, sh3 = P.color('shorts', '#ffffff', '#b0b3d4'), P.color('shorts3', '#1c2347', '#141935')
    sock, shoe, sole = P.color('sock', '#ffffff', '#c6c5dc'), P.color('shoe', '#ffffff', '#c6c5dc'), P.color('sole', '#ff9a2e', '#cf6c1c')
    hair, back = P.color('hair', '#7c5846', '#4c3229', HAIR), P.color('deep hair', '#614235', '#3c2721', HAIR)
    band = P.color('band', '#ffffff', '#c6c5dc')

    P.face = Face(P, stand, sheet, (1.17, 4, 0.98), {'MTH_Fun': 0.6, 'BRW_Fun': 0.25}).paint(FAIR, '#ff9a84', ('#ffdca6', '#c17a3c', '#6e3a1a', '#3a2016', '#2c1812'), '#3a2822', ('#5d3f31', 6), 0.18)
    bare(P, stand, skin, sleeve=0.235, hem=0.86, top=1.440)
    P.fist = hands(P, stand, skin)
    P.rig = rig()
    legs = sport_shorts(P, stand, sheet, sh, sh3, hem=0.660, color='#35406f', stripe=('#ffffff', 0.006))
    T = Top(P, stand, sheet, main, neck=1.440, round_=True, hem=0.900, size=(430, 430))
    T.over(legs)
    b = T.build()
    swap = lambda old, *new: P.parts.__setitem__(slice(None), [q for p in P.parts for q in (new if p is old else (p,)) if q is not None])
    wide = lambda v: 0.030 + 0.020 * np.clip((1.30 - v[:, 1]) / 0.40, 0, 1)
    up, low = split(b, lambda v, n: v[:, 1] - 1.352)  # 兩側的色塊：從腋下到下襬，前緣、後緣各切一刀
    fore, rest1 = split(low, lambda v, n: wide(v) + (v[:, 2] - 0.004))
    panel, rest2 = split(fore, lambda v, n: wide(v) - (v[:, 2] - 0.004))
    swap(b, up, panel.color(side), rest1, rest2)
    for a in T.arms:  # 白色的袖口
        cuff, up = split(a, lambda v, n: T.cuff(0.020)(At(v)))
        swap(a, None if cuff is None else cuff.color(trim), up)
    P.add(neckband(T.loop, b, trim))
    number(P, '2', b, 1.235, 0.165, num2, True)
    number(P, '1', b, 1.235, 0.165, num1, True)
    chest_text(P, 'R-11', b, 0, 1.290, 0.034, trim)
    crew_socks(P, stand, sock)
    court_shoes(P, shoe, sole, side)
    w = arm_ring(band, 0.487, 0.0300, 0.046, 0.0052, K=20, bones=lambda v: fore_weights((v - SHR2) @ ARM_DIR))  # 右手腕的護腕
    w.line = 0.5
    P.add(w)

    H = Locks(P, stand, sheet, hair, back, 7)
    H.cap(low=nape)
    banded_hair(H, back, band)
    P.hair_tris = H.done()
    P.sheet = sheet
    return P


# 玩家 2：同一個模型，衣服換成青綠色，背後的號碼換成 2
PLAYER2 = {'main': ('#46e2ce', '#23a79d'), 'num1': ('#ffffff', '#d5d3e4', HIDDEN), 'num2': ('#ffffff', '#d5d3e4', CLOTH), 'sole': ('#3ee6cf', '#1fa296'), 'hair': ('#56679a', '#323e6e'), 'deep hair': ('#435184', '#28325c')}


def tuft(H, az, q, d, L, w, curl, N=8):
    """翹起來的一撮：底寬寬的、尖尖的，先往 d 的方向長，再往 curl 的方向彎"""
    p, n = H.sk.fall(az, q, 0.026)
    d, c = unit(np.array(d, float)), np.array(curl, float)
    H.tress([p - n * 0.016, p + lerp(n, d, 0.6) * L * 0.34, p + d * L * 0.72 + c * L * 0.18, p + d * L * 0.90 + c * L * 0.52], w, w * 0.6, [n, n + d * 0.2, -c * 0.4 + d], N=N, root=0.95, fat=0.14, tip=1.15, back=0.75, shine='head', round_=0.45)


def nape(az, y):
    """後頸的髮際線：頭皮那一層到髮束的尖端上面就好，邊緣由髮束決定，才不會是平平的一條"""
    a = np.abs(az)
    return np.where((a > 48) & (a < 88), 1.668, np.where(a > 110, lerp(1.590, 1.566, smoothstep(125, 180, a)), 0))


def banded_hair(H, back, band, K=40):
    """綁著頭帶的短髮：頭帶上面蓬起來、頭頂翹幾撮，頭帶下面一層一層蓋到後頸，髮尾往外翹"""
    r = lambda a: float(H.rng.uniform(-a, a))
    ring = lambda az: 0.60 + 0.34 * (1 - np.cos(np.radians(az))) / 2  # 頭帶在哪裡：前面在瀏海上面，往後低一點
    g = 0.0725  # 頭帶的半寬
    for row, (q1, q2, w, lift, fl, n, st, pal) in enumerate((  # 後腦：從頭帶底下往下長
            (1.72, 2.50, 0.023, 0.007, 0.002, 8, 14.5, back),
            (1.42, 2.06, 0.029, 0.017, 0.020, 8, 20, None),
            (1.18, 1.64, 0.032, 0.026, 0.024, 8, 24, None))):
        for k in range(n):
            a, s = 180 + (k - (n - 1) / 2) * st, 1 if (k + row) % 2 else -1
            H.lock([(180 + (a - 180) * 0.95, float(ring(a)) + (0.28, 0.02, -0.02)[row], (0.006, 0.010, 0.012)[row]), (a + s, q1, lift), (a + s * (1, 5, 7)[row] + r(2), q2 + (0.0, 0.14, 0.06)[(k + row) % 3] + r(0.03), lift - 0.002)], w=w * (1 + r(0.08)), th=(0.006, 0.009, 0.010)[row], N=8, root=0.75, fat=0.35, tip=1.35, lean=s * 0.6, hug=row < 1, loose=False, pal=pal, flick=fl)
    for e in (1, -1):  # 耳朵前面和上面
        H.lock([(e * 62, 0.72, 0.012), (e * 78, 1.06, 0.023), (e * 88, 1.58, 0.019)], w=0.028, th=0.009, N=8, root=0.7, fat=0.35, tip=1.4, lean=e * 0.6, loose=False, flick=0.014)
        H.lock([(e * 50, 0.70, 0.010), (e * 62, 1.06, 0.018), (e * 68, 1.72, 0.008)], w=0.019, th=0.007, N=8, root=0.7, fat=0.35, tip=1.5, lean=-e * 0.6, loose=False, flick=0.004)
        H.lock([(e * 74, 0.92, 0.006), (e * 80, 1.26, 0.010), (e * 80, 1.84, 0.006)], w=0.014, th=0.005, N=6, root=0.8, fat=0.4, tip=1.8, hug=True, loose=False, pal=back)
    # 瀏海：從頭帶底下掉出來，往一邊撥
    for a0, a1, a2, q, w, le in ((42, 48, 54, 1.20, 0.022, 0.5), (27, 31, 36, 1.18, 0.024, 0.5), (13, 15, 20, 1.24, 0.025, 0.5), (1, -2, -5, 1.30, 0.025, -0.5), (-13, -18, -25, 1.20, 0.025, -0.5), (-28, -36, -44, 1.22, 0.023, -0.5)):
        H.lock([(a0, 0.58, 0.010), (a1, 0.84, 0.027), (lerp(a1, a2, 0.6), 1.02, 0.024), (a2, q, 0.013)], w=w, th=0.009, N=9, root=0.7, fat=0.36, tip=1.45, lean=le, loose=False, ends=1.2)
    # 頭帶上面：從髮旋往四周蓬起來，髮尾塞進頭帶
    for k in range(13):
        a = k * 360 / 13 + 6
        H.lock([(a - 26, 0.0, 0.010 + 0.005 * (k % 2)), (a - 8, float(ring(a)) * 0.52, 0.033 + r(0.003)), (a, float(ring(a)) - 0.10, 0.021), (a + 2, float(ring(a)) + 0.02, 0.006)], w=0.034, th=0.011, N=9, root=0.5, fat=0.55, tip=4.5, lean=0.4, loose=False)
    for k, (az, q) in enumerate(((180, 0.80), (152, 0.72), (-150, 0.74), (122, 0.72), (-120, 0.70), (96, 0.62), (-94, 0.64))):  # 頭帶上面短一點的一層：髮尾翹出來
        s = 1 if k % 2 else -1
        H.lock([(az - s * 14, 0.10, 0.026), (az - s * 4, q * 0.55, 0.043), (az + s * 6, q, 0.040)], w=0.026, th=0.009, N=8, root=0.6, fat=0.35, tip=1.35, lean=s * 0.6, loose=False, flick=0.014)
    for az, q, d, L, w, c in (  # 頭頂翹起來的幾撮
            (172, 0.20, (0.22, 1, 0.30), 0.062, 0.027, (0.6, 0.0, 0.3)), (-150, 0.26, (-0.42, 1, 0.30), 0.056, 0.026, (-0.6, 0.1, 0.3)), (112, 0.26, (0.62, 1, 0.15), 0.050, 0.025, (0.6, 0.1, 0.1)),
            (-98, 0.28, (-0.78, 1, 0.0), 0.046, 0.024, (-0.5, 0.2, 0.0)), (38, 0.20, (0.30, 1, -0.35), 0.046, 0.024, (0.4, 0.0, -0.4)), (-32, 0.22, (-0.25, 1, -0.35), 0.050, 0.024, (-0.4, 0.0, -0.4))):
        tuft(H, az, q, d, L, w, c)
    H.pinch(ring, g)
    # 頭帶：一圈有厚度的帶子，壓在頭髮外面
    az = np.arange(K) * 360 / K
    rows = [(-g * 0.96, 0.008), (-g, 0.0190), (-g * 0.80, 0.0235), (0, 0.0250), (g * 0.80, 0.0235), (g, 0.0190), (g * 0.96, 0.008)]
    m = loft([H.sk.fall(az, ring(az) + dq, l)[0] for dq, l in rows], None, None, pal=band)
    if (m.n[3 * K:4 * K] * (m.v[3 * K:4 * K] - H.sk.c)).sum() < 0:
        m = Part(m.v, m.t[:, ::-1].copy(), pal=band)
    m.line = np.repeat([0.25, 0.75, 0.75, 0.75, 0.75, 0.75, 0.25], K)
    H.P.add(m.rigid(HEAD))


# ---------------- 1. 經典：薄荷綠直髮、星星髮夾、白色 polo 衫 ----------------
# 身體和臉用專業的底模（vroid.py），頭髮、衣服、鞋子照角色提示詞重新做
def classic():
    P = Person('classic')
    P.boy = False
    stand, sheet = Stand(1.18), Sheet(1024)
    skin = P.color('skin', *FAIR, SKIN)
    white = P.color('white', '#fdfeff', '#bcc6e4')
    navy, navy3 = P.color('navy', '#4c5aa6', '#2b3364'), P.color('navy3', '#3a4586', '#27305f')
    sock, shoe = P.color('sock', '#ffffff', '#b9c3de'), P.color('shoe', '#8fe0d2', '#4fae9f')
    sole, mint2 = P.color('sole', '#ffffff', '#b9c0d6'), P.color('mint2', '#5cc2b2', '#2f8a7e')
    hair, deep = P.color('hair', '#b2f1e4', '#70c6b6', HAIR), P.color('deep', '#6fc4b4', '#478f83', HAIR)
    gold = P.color('gold', '#ffd45a', '#d6952a', SHINY)

    P.face = Face(P, stand, sheet, 1.19, {'MTH_Fun': 0.45, 'BRW_Fun': 0.3}).paint(FAIR, '#ff9a8c', ('#ffdf8a', '#f2a03a', '#a8501c', '#4a2413', '#3a1a10'), '#3d2b35', '#4f9488', 0.26)
    bare(P, stand, skin)
    P.fist = hands(P, stand, skin)
    P.rig = rig()
    b = polo(P, stand, sheet, white, '#6fd2c2')
    chest_text(P, 'R-11', b, -0.066, 1.300, 0.022, mint2)
    pleated(P, sheet, navy, navy3)
    inner_shorts(P, stand, navy3)
    crew_socks(P, stand, sock)
    court_shoes(P, shoe, sole, mint2)

    H = Locks(P, stand, sheet, hair, deep, 3)
    H.cap()
    bob(H, deep)
    P.hair_tris = H.done()
    p, n = H.on(47, 0.66, 0.003)
    star = place(slab(star_shape(0.022, 0.0098), 0.006, gold, 0.18), p, n).rigid(HEAD)
    star.line = 0.25  # 外框線的粗細在畫面上是固定的，遠看時會把這麼小的星星蓋掉
    P.add(star)
    P.sheet = sheet
    return P


def bob(H, deep):
    """到肩膀的直髮：左邊分線、瀏海往右撥，耳朵前面各一撮長的，髮尾往外翹一點"""
    # 裡面一層：脖子後面不會空空的
    for az in (108, 144, 180, 216, 252):
        H.lock([(az, 0.55, 0.003), (az, 1.1, 0.006), (az, 2.62, 0.006)], w=0.046, th=0.005, N=6, tip=6, pal=deep, pull=0.012, flick=0.012)
    # 外面一層：從髮旋往下蓋到肩膀
    for az, q, w, le in ((78, 2.58, 0.036, -0.9), (101, 2.70, 0.038, 0.8), (124, 2.60, 0.037, 0.9), (146, 2.74, 0.040, -0.7), (169, 2.64, 0.038, 0.8), (191, 2.76, 0.040, -0.8), (214, 2.62, 0.038, 0.7), (237, 2.73, 0.038, -0.9), (259, 2.62, 0.037, -0.8), (282, 2.58, 0.036, 0.9)):
        a = 180 + (az - 180) * 0.55
        H.lock([(a, 0.0, 0.012), (lerp(a, az, 0.75), 0.50, 0.019), (az, 1.05, 0.023), (az, 1.75, 0.020), (az + le * 3, q, 0.014)], w=w, th=0.008, N=13, root=0.4, fat=0.5, tip=3.6, lean=le, pull=0.011, flick=0.034)
    # 夾在中間的細髮束：長短不一，輪廓才不會太整齊
    for az, q, le in ((90, 2.48, 0.8), (113, 2.80, -0.8), (135, 2.52, 0.8), (157, 2.84, 0.7), (181, 2.52, -0.8), (203, 2.83, 0.8), (226, 2.50, -0.8), (248, 2.80, 0.8), (270, 2.48, -0.8)):
        a = 180 + (az - 180) * 0.75
        H.lock([(a, 0.55, 0.020), (az, 1.05, 0.027), (az, 1.75, 0.024), (az + le * 4, q, 0.016)], w=0.014, th=0.005, N=8, root=0.35, fat=0.55, tip=2.2, lean=le, pull=0.011, flick=0.038)
    for e in (1, -1):  # 頭頂兩側補一片，從側面看分線才不會裂開
        H.lock([(e * 20, 0.0, 0.013), (e * 68, 0.50, 0.0185), (e * 86, 1.05, 0.0215), (e * 90, 1.9, 0.019)], w=0.034, th=0.007, N=10, root=0.45, tip=3.4, pull=0.006)
    # 分線兩邊往旁邊撥的頭髮，蓋住耳朵上面
    for az0, az1, az2, q, w, le in ((-14, 48, 70, 2.05, 0.036, -0.5), (-34, -50, -70, 2.05, 0.037, 0.5)):
        H.lock([(az0, 0.02, 0.014), (az1, 0.55, 0.020), (az2, 1.1, 0.022), (az2 + (6 if az2 > 0 else -6), q, 0.018)], w=w, th=0.008, N=11, root=0.45, tip=3.4, lean=le, pull=0.006)
    # 耳朵前面各一撮長的
    for e in (1, -1):
        H.lock([(e * 40, 0.35, 0.017), (e * 59, 0.85, 0.021), (e * 64, 1.4, 0.017), (e * 60, 2.30, 0.012)], w=0.020, th=0.006, N=10, tip=3.0, lean=-e * 0.8, pull=0.010)
    # 瀏海：從左邊的分線往右撥，一片壓一片
    for a0, a1, a2, q, w, le, li in ((-34, -51, -61, 1.40, 0.022, -0.9, 0.017), (-30, -35, -46, 1.17, 0.026, -0.9, 0.020), (-27, -14, -14, 1.10, 0.029, 0.5, 0.018), (-25, 8, 15, 1.14, 0.031, 0.9, 0.020), (-23, 28, 40, 1.13, 0.029, 0.9, 0.018), (-20, 44, 58, 1.38, 0.023, 0.9, 0.020)):
        H.lock([(a0, 0.03, 0.014), (lerp(a0, a1, 0.35), 0.30, 0.018), (a1, 0.68, li), (a2, q, 0.012)], w=w, th=0.007, N=12, root=0.3, fat=0.5, tip=2.9, lean=le, loose=False)
    for a0, a1, a2, q, w, le in ((-26, 0, 3, 1.03, 0.011, 0.6), (-30, -20, -27, 1.05, 0.010, -0.6), (-23, 20, 29, 1.05, 0.010, 0.8)):
        H.lock([(a0, 0.25, 0.014), (a1, 0.68, 0.024), (a2, q, 0.018)], w=w, th=0.005, N=8, root=0.5, fat=0.45, tip=1.8, lean=le, loose=False)
    H.sway()


# ---------------- 2. 櫻：粉紅雙馬尾、蝴蝶結、粉紅裙 ----------------
def sakura():
    P = Person('sakura')
    P.boy = False
    use('F')
    stand, sheet = Stand(1.18), Sheet(1024)
    skin = P.color('skin', *FAIR, SKIN)
    white, deep = P.color('white', '#fffdff', '#cfc0e2'), P.color('deep', '#f0709f', '#b8437a')
    sk, sk3 = P.color('skirt', '#ffb5d1', '#d67ca8'), P.color('skirt3', '#b35c89', '#7a3558')
    sock, shoe, sole = P.color('sock', '#ffffff', '#c6bfe0'), P.color('shoe', '#ffffff', '#c9b6d6'), P.color('sole', '#f8a8c8', '#cf6f9a')
    hair, back = P.color('hair', '#ffc6dd', '#ee8fb5', HAIR), P.color('deep hair', '#f7abcb', '#d5779f', HAIR)

    P.face = Face(P, stand, sheet, (1.20, 4), {'MTH_Fun': 0.55, 'BRW_Fun': 0.2}).paint(FAIR, '#ff8fa0', ('#c9d0ff', '#8f9cf5', '#4a50b4', '#33336e', '#26265a'), '#4a2f45', '#d9779f', 0.32)
    bare(P, stand, skin, top=1.412)
    P.fist = hands(P, stand, skin)
    P.rig = rig()
    T = Top(P, stand, sheet, white, neck=1.412)
    T.paint('#ffb6d3', None, 'sleeve')
    T.paint('#ffffff', lambda q: q.arm - 0.160, 'sleeve')
    T.line('#d98bb0', lambda q: q.arm - 0.158, 'sleeve')
    b = T.build()
    P.add(neckband(T.loop, b, deep))
    number(P, '11', b, 1.282, 0.080, deep)
    number(P, '11', b, 1.290, 0.120, deep, True)
    pleated(P, sheet, sk, sk3)
    inner_shorts(P, stand, sk3)
    crew_socks(P, stand, sock)
    court_shoes(P, shoe, sole, sole)

    H = Locks(P, stand, sheet, hair, back, 5, ('#ffc6dd', '#ee8fb5'))
    H.cap(low=lambda az, y: np.where(np.abs(az) > 145, 1.553, nape(az, y)))
    twin_tails(P, H, back, white, deep)
    P.hair_tris = H.done()
    P.sheet = sheet
    return P


def twin_tails(P, H, back, bow, knot):
    """兩邊綁高的長馬尾：後腦勺的頭髮從中線往兩邊梳上去，齊瀏海，耳朵前面各一撮短的"""
    A, Q = 106, 0.52  # 綁的地方
    for e in (1, -1):
        # 後面：從正中間的分線、後頸的髮際線往上梳到綁的地方，一片壓一片
        for a0, q0, w in ((181, 0.02, 0.032), (181, 0.25, 0.037), (180.5, 0.53, 0.039), (180.3, 0.84, 0.037), (180, 1.24, 0.038), (180, 1.74, 0.038), (172, 2.28, 0.034), (150, 2.50, 0.028), (128, 2.28, 0.024)):
            H.lock([(e * a0, q0, 0.005), (e * lerp(a0, A, 0.20), lerp(q0, Q, 0.16), 0.011), (e * lerp(a0, A, 0.60), lerp(q0, Q, 0.62), 0.015), (e * A, Q, 0.019)], w=w, th=0.006, N=8, root=0.98, fat=0.20, tip=1.5, sharp=0.22, loose=False, hug=True)
        # 前面：頭頂、太陽穴、耳朵前面往後梳
        for a0, q0, w in ((100, 0.03, 0.030), (16, 0.02, 0.030), (48, 0.36, 0.033), (70, 0.84, 0.031), (80, 1.42, 0.022)):
            H.lock([(e * a0, q0, 0.008), (e * lerp(a0, A, 0.55), lerp(q0, Q, 0.50), 0.015), (e * A, Q, 0.019)], w=w, th=0.006, N=7, root=0.80, fat=0.25, tip=1.5, sharp=0.22, loose=False, hug=True)
    H.lock([(180, 0.10, 0.0135), (180, 0.60, 0.0150), (180, 1.20, 0.0150), (180, 1.80, 0.0135), (180, 2.45, 0.0110)], w=0.0035, th=0.0015, N=8, root=0.6, fat=0.5, tip=2.5, pal=back, line=0.25, sharp=0.1, loose=False, hug=True, jitter=0)  # 正中間的分線
    # 瀏海：厚厚的一排，蓋到眉毛
    for a0, a1, q, w, le in ((-34, -53, 1.20, 0.024, -0.8), (-24, -38, 1.13, 0.026, -0.6), (-14, -23, 1.10, 0.026, 0.5), (-4, -7, 1.08, 0.026, -0.5), (6, 9, 1.09, 0.026, 0.5), (15, 25, 1.10, 0.026, -0.5), (25, 40, 1.13, 0.026, 0.6), (35, 55, 1.20, 0.024, 0.8)):
        H.lock([(a0, 0.05, 0.013), (lerp(a0, a1, 0.6), 0.45, 0.021), (a1, 0.80, 0.020), (a1 + le * 2, q, 0.012)], w=w, th=0.008, N=11, root=0.5, fat=0.55, tip=3.0, lean=le, loose=False, ends=2.5)
    for a0, a1, q, le in ((-28, -45, 1.14, 0.7), (-19, -30, 1.07, -0.6), (-9, -14, 1.13, 0.7), (1, 1, 1.05, -0.6), (11, 17, 1.13, -0.7), (20, 32, 1.07, 0.7), (30, 47, 1.14, -0.7)):
        H.lock([(a0, 0.30, 0.018), (a1, 0.78, 0.025), (a1 + le * 3, q, 0.016)], w=0.011, th=0.004, N=7, root=0.5, fat=0.5, tip=2.0, lean=le, loose=False)
    for e in (1, -1):  # 耳朵前面
        H.lock([(e * 42, 0.40, 0.016), (e * 62, 0.90, 0.020), (e * 66, 1.35, 0.017), (e * 62, 2.05, 0.011)], w=0.021, th=0.006, N=10, tip=2.8, lean=-e * 0.8, pull=0.010, loose=False)
        H.lock([(e * 50, 0.50, 0.016), (e * 70, 0.95, 0.022), (e * 71, 1.80, 0.014)], w=0.011, th=0.005, N=8, tip=2.2, lean=e * 0.7, pull=0.008, loose=False)
    # 馬尾：從綁的地方先往外往上鼓起來，再順順地垂到腰，一條一條疊起來
    for e in (1, -1):
        c, n = H.sk.fall(e * A, Q, 0.016)
        J = np.array([c, c + vec(e * 0.082, 0.014, 0.014), c + vec(e * 0.138, -0.135, 0.030), c + vec(e * 0.148, -0.370, 0.040), c + vec(e * 0.105, -0.640, 0.030)])
        first = P.chain(HEAD, J, 1.2, bend=38)
        W = lambda v, J=J, first=first: chain_weights(v, J, first, HEAD, 0.4)
        mid = bezier([c, c + vec(e * 0.050, 0.045, 0.008), c + vec(e * 0.120, 0.020, 0.018), c + vec(e * 0.155, -0.130, 0.030), c + vec(e * 0.165, -0.330, 0.042), c + vec(e * 0.150, -0.500, 0.040), c + vec(e * 0.090, -0.680, 0.026)], 48)
        for dx, dz, w, th, end, pal, line in ((-0.008, 0.002, 0.046, 0.034, 0.94, back, 0.5), (0.014, -0.020, 0.036, 0.018, 0.88, None, 0.5), (0.012, 0.024, 0.035, 0.018, 1.0, None, 0.5), (0.026, 0.002, 0.030, 0.014, 0.80, None, 0.5),
                                              (-0.004, -0.038, 0.020, 0.013, 0.72, None, 0.4), (-0.004, 0.042, 0.020, 0.013, 0.82, None, 0.4), (-0.024, -0.004, 0.030, 0.014, 0.86, None, 0.4)):
            m = mid[:int(48 * end)]
            k = np.linspace(0, 1, len(m))[:, None]
            m = m + np.sin(np.minimum(k * 1.5, 1) * np.pi / 2) * (1 - 0.55 * k) * vec(e * dx, 0, dz)
            s = 1 if dx >= -0.01 else -1
            H.tress(m, w, th, ((e * 0.25 * s, 1.0 * s, 0), (e * 0.9 * s, 0.5 * s, 0), (e * s, 0.1, 0), (e * s, 0, 0), (e * s, 0, 0), (e * s, -0.1, 0)), N=12, root=0.42, fat=0.36, tip=2.4, pal=pal, line=line, bones=W, K=8 if pal else 6)
        t = unit(mid[3] - mid[0])
        ring = tube(np.array([c - t * 0.004, c + t * 0.002, c + t * 0.010, c + t * 0.015]), np.array([0.019, 0.0235, 0.0235, 0.019]), ref=(0, 0, 1), K=12, pal=knot)
        ring.line = 0.25
        P.add(ring.rigid(HEAD))
        ribbon_bow(P, c + t * 0.006 + vec(e * 0.006, 0.006, -0.030), (e * 0.50, 0.20, -0.84), 0.040, bow, knot)


# ---------------- 3. 焰：珊瑚紅刺蝟頭、火焰下襬 ----------------
def blaze():
    P = Person('blaze')
    P.boy = True
    use('M')
    stand, sheet = Stand(1.18), Sheet(1024)
    skin = P.color('skin', *FAIR, SKIN)
    cloth, orange = P.color('cloth', '#ffffff', '#b6b4d2'), P.color('orange', '#ff8a5c', '#cf5a34')
    sh, sh3 = P.color('shorts', '#ffffff', '#b0b0d0'), P.color('shorts3', '#262838', '#1a1b28')
    sock, shoe, sole = P.color('sock', '#ffffff', '#c6c5dc'), P.color('shoe', '#ff9a72', '#d4643e'), P.color('sole', '#ffffff', '#c6c5dc')
    hair, back = P.color('hair', '#ffab84', '#ec7248', HAIR), P.color('deep hair', '#f2855c', '#c8542f', HAIR)

    P.face = Face(P, stand, sheet, (1.16, 9, 0.94), {'MTH_Fun': 0.95, 'BRW_Angry': 0.55, 'BRW_Fun': 0.3, 'fang': 1.0}).paint(FAIR, '#ff9a80', ('#fff09a', '#ffc23f', '#c9661c', '#5a2a18', '#3a1a12'), '#43262a', ('#c04f2c', 11), 0.16)
    bare(P, stand, skin, sleeve=0.235, hem=0.86, top=1.440)
    P.fist = hands(P, stand, skin)
    P.rig = rig()
    legs = sport_shorts(P, stand, sheet, sh, sh3, hem=0.660, color='#4f526b', stripe=('#ff8a5c', 0.012))
    T = Top(P, stand, sheet, cloth, neck=1.428, round_=False, hem=0.900, size=(520, 520))
    T.over(legs)
    T.paint('#5c607c')

    def flames(q, hi, n, ph, lean):  # 火舌：一根高一根低，尖端往同一邊飄
        a = np.arctan2(q.x, -q.z) / TAU * n + ph + lean * (q.y - 0.95)
        i, f = np.floor(a), a - np.floor(a)
        h = hi * (0.72 + 0.28 * np.sin(i * 2.4 + 1.0))
        return 0.945 + h * np.clip(1 - np.abs(f * 2 - 1), 0, 1) ** 1.45 - q.y
    T.paint('#ff7a45', lambda q: flames(q, 0.135, 11, 0.0, 3.0), 'body')
    T.paint('#ffb04d', lambda q: flames(q, 0.100, 11, 0.06, 3.0) - 0.014, 'body')
    T.paint('#ffe08a', lambda q: flames(q, 0.058, 11, 0.12, 3.0) - 0.020, 'body')
    T.paint('#ff8a5c', T.cuff(0.020), 'sleeve')
    b = T.build()
    P.add(neckband(T.loop, b, orange))
    number(P, '11', b, 1.262, 0.086, orange)
    number(P, '11', b, 1.235, 0.130, orange, True)
    crew_socks(P, stand, sock)
    court_shoes(P, shoe, sole, orange)

    H = Locks(P, stand, sheet, hair, back, 13, ('#ffab84', '#ec7248'))
    H.cap(low=nape)
    flame_hair(H, back)
    P.hair_tris = H.done()
    P.sheet = sheet
    return P


def flame_hair(H, back):
    """往上衝的頭髮，像火焰：一大撮一大撮從髮際線往上梳，中間最高、兩邊往外斜，尖端再往上彎；額頭上幾撮短短的瀏海，後腦下半往下、髮尾外翹"""
    r = lambda a: float(H.rng.uniform(-a, a))
    edge = lambda a: float(np.interp(abs(a), [0, 34, 50, 62, 74, 92], [0.87, 0.88, 0.99, 1.12, 1.18, 1.06]))  # 髮際線在哪裡

    def rise(az0, q0, az1, q1, L, w, tilt=0.0, bk=0.35, lift=(0.004, 0.020, 0.036), pal=None, N=11, th=0.44, gloss=0.5, up=0.24):
        """tilt：往旁邊斜幾度（正的是往自己的右手邊）　bk：往後倒多少　up：尖端往上彎多少　gloss：光澤在這一撮的哪裡"""
        (p0, n0), (p1, n1), (p2, n2) = (H.sk.fall(lerp(az0, az1, t), lerp(q0, q1, t), l) for t, l in zip((0, 0.5, 1), lift))
        a = np.radians(az1)
        h = vec(np.sin(a), 0, -np.cos(a))
        d = unit(vec(math.sin(math.radians(tilt)), math.cos(math.radians(tilt)), bk))
        o = unit(n2 - d * (n2 @ d) + h * 0.05)
        H.tress([p0, p1, p2, p2 + d * L * 0.52 + o * L * 0.10, p2 + unit(d + vec(-d[0] * up * 1.4, up, 0.04)) * L], w, w * th, [n0, n1, n2, o, o], N=N, root=0.42, fat=0.40, tip=1.25, pal=pal, back=0.45, shine=0.705 - 0.30 * (0.5 - gloss) + r(0.02), spread=0.34, arc=0.075, round_=0.45, sharp=0.03)
    # 後腦：上半往上衝，下半蓋在它們的髮根上往下垂
    for az, q, L, w, t in ((106, 1.14, 0.060, 0.034, 62), (-108, 1.14, 0.064, 0.034, -60), (134, 1.20, 0.072, 0.037, 44), (-132, 1.16, 0.066, 0.036, -46), (162, 1.14, 0.076, 0.037, 16), (-160, 1.20, 0.080, 0.037, -18), (180, 1.10, 0.066, 0.034, 3)):
        rise(az, q, az + r(3), q - 0.50, L, w, t, 0.75, pal=back)
    for az, q, L, w, t in ((118, 0.80, 0.078, 0.038, 48), (-120, 0.76, 0.084, 0.038, -46), (150, 0.74, 0.084, 0.040, 22), (-150, 0.80, 0.088, 0.039, -24), (180, 0.70, 0.080, 0.040, -3)):
        rise(az, q, az + r(4), q - 0.46, L, w, t, 0.42)
    for e in (1, -1):
        rise(e * 86, edge(86), e * 92, 0.62, 0.050, 0.032, e * 58, 0.62)
        rise(e * 66, edge(66), e * 70, 0.54, 0.058 + 0.006 * e, 0.034, e * 50, 0.50, gloss=0.35)
        rise(e * 88, 0.66, e * 84, 0.30, 0.076 - 0.008 * e, 0.037, e * 40, 0.36)
        rise(e * 46, 0.54, e * 40, 0.18, 0.080 + 0.003 * e, 0.038, e * 24, 0.40, gloss=0.6)
    rise(-12, 0.46, -8, 0.10, 0.083, 0.038, -7, 0.42)
    rise(18, 0.46, 14, 0.12, 0.076, 0.037, 9, 0.46)
    for az, q1, L, w, t, g in ((-52, 0.52, 0.066, 0.036, -42, 0.30), (53, 0.50, 0.060, 0.036, 44, 0.55), (-32, 0.44, 0.080, 0.039, -24, 0.60), (34, 0.46, 0.074, 0.039, 28, 0.30), (-11, 0.40, 0.104, 0.041, -6, 0.35), (12, 0.43, 0.088, 0.040, 11, 0.62)):
        rise(az, edge(az) + r(0.03), az * 0.96, q1, L, w, t, 0.30, gloss=g)
    for k in range(8):
        a = 180 + (k - 3.5) * 21
        H.lock([(a, 0.86, 0.007), (a, 1.26, 0.021), (a + (3 if k % 2 else -3), 1.84 + 0.12 * (k % 2), 0.013)], w=0.031, th=0.009, N=8, root=0.55, fat=0.30, tip=1.25, lean=0.5 if k % 2 else -0.5, flick=0.018, hug=True, loose=False)
    for k in range(7):  # 後頸：短短的，貼著
        a = 180 + (k - 3) * 17
        H.lock([(a, 1.34, 0.006), (a, 1.85, 0.009), (a + r(2), 2.36 + 0.08 * (k % 2), 0.006)], w=0.021, th=0.005, N=6, root=0.7, fat=0.5, tip=1.6, hug=True, loose=False, pal=back)
    for e in (1, -1):  # 鬢角
        H.lock([(e * 60, 1.00, 0.005), (e * 70, 1.26, 0.010), (e * 76, 1.76, 0.005)], w=0.021, th=0.006, N=8, root=0.7, fat=0.3, tip=1.5, lean=e * 0.4, hug=True, loose=False)
        H.lock([(e * 82, 0.96, 0.005), (e * 86, 1.16, 0.008), (e * 84, 1.50, 0.005)], w=0.016, th=0.005, N=6, root=0.7, fat=0.3, tip=1.6, hug=True, loose=False, pal=back)
    # 瀏海：幾撮大小不一的尖尖短髮從髮際線掉到額頭上
    for a0, a1, q, w, le in ((5, 12, 1.10, 0.015, 0.4), (-28, -43, 1.20, 0.020, -0.7), (39, 56, 1.18, 0.015, 0.7)):
        H.lock([(a0, 0.74, 0.004), (a0, 0.86, 0.022), (lerp(a0, a1, 0.55), 1.01, 0.025), (a1, q, 0.011)], w=w, th=0.009, N=8, root=0.75, fat=0.24, tip=1.15, lean=le, loose=False)
    for a0, a1, q, w, le in ((16, 38, 1.27, 0.022, 0.7), (-3, -15, 1.41, 0.025, -0.7)):  # 兩撮從上面蓋下來，髮際線才不會是一條橫線
        H.lock([(a0, 0.50, 0.020), (lerp(a0, a1, 0.2), 0.72, 0.046), (lerp(a0, a1, 0.6), 0.99, 0.034), (a1, q, 0.011)], w=w, th=0.010, N=10, root=0.35, fat=0.42, tip=1.25, lean=le, loose=False)
    for a0, a1, q, w in ((11, 15, 1.02, 0.013), (25, 31, 1.07, 0.013), (-19, -24, 1.01, 0.012), (-37, -43, 1.09, 0.013), (-50, -56, 1.20, 0.013), (51, 56, 1.19, 0.013), (-7, -6, 1.02, 0.011)):  # 髮際線上短短的碎髮
        H.lock([(a0, 0.72, 0.006), (a0, 0.86, 0.017), (lerp(a0, a1, 0.5), 0.96, 0.014), (a1, q, 0.006)], w=w, th=0.006, N=6, root=0.95, fat=0.18, tip=1.05, lean=0.3 if a1 > a0 else -0.3, loose=False)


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
        line_strip(P, [(e * (x - 0.004), y0), (e * (x + 0.002), (y0 + y1) / 2), (e * x, y1)], 0.0085, s, pal, 0.0030)
        sticker(P, disc(0.0075, 0.012, 10), s, e * x, y1 - 0.008, tip, 0.0042)


# ---------------- 4. 喵喵：貓耳帽T、尾巴 ----------------
def neko():
    P = Person('neko')
    P.boy = False
    use('F')
    stand, sheet = Stand(1.18), Sheet(1024)
    skin = P.color('skin', *FAIR, SKIN)
    cloth, main, rib = P.color('cloth', '#ffffff', '#dcbfb6'), P.color('main', '#ffb56c', '#df8c50'), P.color('rib', '#ef9348', '#c06a34')
    cream, pink, inner = P.color('cream', '#fff3df', '#e0c3a4'), P.color('ear', '#ffc2cf', '#de8fa2'), P.color('inner', '#cf7438', '#934c25')
    sh, sh3 = P.color('shorts', '#ffffff', '#b9accb'), P.color('shorts3', '#3d3150', '#2a2139')
    sock, shoe, sole = P.color('sock', '#ffffff', '#d6c6c4'), P.color('shoe', '#ffb674', '#dd8a4c'), P.color('sole', '#ffffff', '#d6c6c4')
    hair, back = P.color('hair', '#ffebcd', '#e6bd84', HAIR), P.color('deep hair', '#f0cf9f', '#c99f68', HAIR)

    P.face = Face(P, stand, sheet, (1.21, 2, 1.02), {'cat': 1.0}).paint(FAIR, '#ff8f8f', ('#d8ffb4', '#62d08a', '#1f8554', '#1c4a38', '#123526', 0.36), '#4b3436', '#d9a866', 0.50)
    bare(P, stand, skin, sleeve=0.49, hem=0.78, top=1.455)
    P.fist = hands(P, stand, skin)
    P.rig = rig()
    legs = sport_shorts(P, stand, sheet, sh, sh3, hem=0.700, color='#7a6793')
    T = Top(P, stand, sheet, cloth, neck=1.455, round_=True, hem=0.930, long=True, rows=HOODIE_F)
    T.over(legs, 0.036)
    T.paint('#ffb56c')
    b = T.build()
    T.cuffs(rib)
    T.band(rib)
    pocket(P, b, main, rib)
    strings(P, b, cream, cream, x=0.030, y0=1.440, y1=1.318)
    for dx, dy, rx, ry in ((0, 0, 0.0200, 0.0168), (0.0225, 0.0225, 0.0076, 0.0096), (0.0078, 0.0325, 0.0080, 0.0100), (-0.0078, 0.0325, 0.0080, 0.0100), (-0.0225, 0.0225, 0.0076, 0.0096)):  # 肉球
        sticker(P, disc(rx, ry, 14), b, 0.066 + dx, 1.245 + dy, cream)
    crew_socks(P, stand, sock)
    court_shoes(P, shoe, sole, rib)
    hood_up(P, main, inner, rib)
    cat_ears(P, main, pink)

    # 尾巴：縫在帽T後面靠近下襬的地方，尾端是奶油色
    J = np.array([[-0.030, 0.985, 0.104], [-0.085, 0.925, 0.215], [-0.165, 0.935, 0.315], [-0.235, 1.040, 0.365], [-0.262, 1.175, 0.360], [-0.225, 1.305, 0.335]])
    first = P.chain(PELVIS, J, 1.4, wave=0.035, bend=30)
    path = spline(J, 20)
    t = tube(path, np.interp(np.linspace(0, 1, 20), [0, 0.1, 0.8, 0.95, 1], [0.025, 0.028, 0.030, 0.025, 0.010]), K=10, pal=main)
    t.skin(chain_weights(t.v, J, first, PELVIS, 0.3))
    along = lambda v: (np.linalg.norm(v[:, None] - path[None], axis=2)).argmin(1) / 19 - 0.80
    P.add(*paint(t, lambda v, n: along(v) + 1e-4, cream))

    H = Locks(P, stand, sheet, hair, back, 5, ('#fff0d6', '#ecc890'))
    H.cap(low=lambda az, y: np.where(np.abs(az) < 100, 1.60, 9))
    hood_fringe(H)
    P.hair_tris = H.done()
    P.sheet = sheet
    return P


HOODIE_F = [(0.90, 0.184, 0.120, 0.122), (1.00, 0.177, 0.116, 0.116), (1.10, 0.166, 0.110, 0.106), (1.20, 0.160, 0.110, 0.097), (1.30, 0.161, 0.111, 0.090), (1.40, 0.162, 0.107, 0.085)]


def pocket(P, b, pal, rib, y=1.045, k=1.0):
    """帽T前面的大口袋：深色的邊在下面，主色在上面"""
    o = np.array([(-0.082, -0.050), (0.082, -0.050), (0.082, -0.020), (0.056, 0.046), (-0.056, 0.046), (-0.082, -0.020)]) * k
    sticker(P, o * 1.04, b, 0, y, rib, 0.0020)
    sticker(P, o * [0.992, 0.975], b, 0, y, pal, 0.0036)


HOOD_C = vec(0, 1.716, 0.020)


def hood_rim(y):
    """帽子的開口在多前面：額頭上面往前伸一點，像帽簷"""
    return -0.060 - 0.030 * smoothstep(1.72, 1.85, y) - 0.010 * smoothstep(1.60, 1.50, y)


def hood_shape(p):
    """帽子外面那一層：罩著頭的球、後面鼓起來的一包、往下收進領口的脖子，後頸有幾道大的皺褶"""
    d = sd_ball(p, HOOD_C, (0.154, 0.163, 0.158))
    d = smin(d, sd_ball(p, (0, 1.690, 0.066), (0.124, 0.130, 0.122)), 0.05)
    d = smin(d, sd_cone(p, (0, 1.620, 0.016), (0, 1.455, -0.011), 0.118, 0.077), 0.05)
    a = np.arctan2(p[..., 0], p[..., 2])
    fold = smoothstep(1.47, 1.53, p[..., 1]) * smoothstep(1.67, 1.58, p[..., 1])
    return d + 0.0046 * np.cos(a * 5 + 9 * (p[..., 1] - 1.55)) * fold * smoothstep(-0.06, 0.02, p[..., 2])


def hood_weights(v):
    k = smoothstep(1.475, 1.600, v[:, 1])
    return {HEAD: k, CHEST: 1 - k}


def hood_up(P, main, inner, rib, K=40, R=16):
    """戴起來的帽子：從後腦往前一圈一圈長到開口，開口的邊是捲起來的厚邊，下面收進領口裡"""
    o = vec(0, 1.665, 0.020)

    def at(th, ph):  # th：從上面往右繞幾度　ph：離正後面幾度
        th, ph = np.broadcast_arrays(np.radians(th), np.radians(ph))
        d = np.stack([np.sin(ph) * np.sin(th), np.sin(ph) * np.cos(th), np.cos(ph)], -1)
        lo, hi = np.full(d.shape[:-1], 0.02), np.full(d.shape[:-1], 0.34)
        for _ in range(26):
            m = (lo + hi) / 2
            out = hood_shape(o + d * m[..., None]) > 0
            lo, hi = np.where(out, lo, m), np.where(out, m, hi)
        return o + d * lo[..., None]
    th, ph = np.arange(K) * 360 / K, np.linspace(50, 165, 231)
    g = at(th[:, None], ph[None])
    end = ph[(g[..., 2] <= hood_rim(g[..., 1])).argmax(1)]  # 每個方向到開口的角度
    f = np.linspace(0, 1, R + 1)[1:]
    grid = at(th[None], end[None] * f[:, None])
    shell = loft([at(th, np.full(K, 1e-3)), *grid], None, None, pal=main)
    n = vertex_normals(shell.v, shell.t)
    if (n * (shell.v - o)).sum() < 0:
        shell, n = Part(shell.v, shell.t[:, ::-1].copy(), pal=main), -n
    shell.n = n
    low = shell.v[:, 1]
    shell.t = shell.t[(low[shell.t] > 1.435).any(1)]
    k = K * 8  # 裡面的布：從開口往裡面做一半就好
    ins = Part(shell.v[k:] - n[k:] * 0.010, shell.t[(shell.t >= k).all(1)][:, ::-1] - k, -n[k:], inner)
    ins.line = 0.0
    fine = np.linspace(-179, 179, 180)
    c = at(fine, np.interp(fine % 360, np.append(th, 360), np.append(end, end[0])))
    c = c[c[:, 1] > 1.447] - unit(c[c[:, 1] > 1.447] * vec(1, 1, 0) - vec(0, 1.64, 0)) * 0.005
    rim = tube(spline(c, 44), 0.0115, 0.0095, ref=(0, 0, 1), K=8, pal=rib)
    rim.line = 0.5
    i = np.concatenate([np.arange(R, 0, -1) * K, np.arange(0, R + 1) * K + K // 2])  # 正中間的縫線：從開口往後到後頸
    i = i[shell.v[i, 1] > 1.47]
    line, w, m = shell.v[i] + n[i] * 0.0009, vec(0.0011, 0, 0), len(i)
    seam = Part(np.concatenate([line - w, line + w]), np.array([t for j in range(m - 1) for t in ((j, j + m, j + 1), (j + 1, j + m, j + m + 1))]), np.tile(n[i], (2, 1)), rib)
    if (np.cross(seam.v[seam.t[:, 1]] - seam.v[seam.t[:, 0]], seam.v[seam.t[:, 2]] - seam.v[seam.t[:, 0]]) * seam.n[seam.t[:, 0]]).sum() < 0:
        seam.t = seam.t[:, ::-1].copy()
    seam.line = 0.0
    for p in (shell, ins, rim, seam):
        P.add(p.skin(hood_weights(p.v)))


def cat_ears(P, main, pink):
    """直立的貓耳朵：前面凹進去，裡面是粉紅色"""
    ax = unit(vec(0.38, 1, 0.02))
    o = HOOD_C + vec(0.066, 0.118, 0.004)
    side = unit(np.cross(vec(0, 0, 1), ax)) * -1
    front = unit(np.cross(side, ax))
    front = front if front[2] < 0 else -front
    L = 0.118

    def ear(p, k=1.0, fwd=0.0, th=0.023):
        q = p - o - front * fwd
        u, v, w = q @ side, q @ ax, q @ front
        t = np.clip(v / L, 0, 1)
        h = (0.050 * (1 - t) ** 0.72 + 0.004) * k
        return (np.hypot(u / h, w / (th * (1 - 0.45 * t) * k)) - 1) * np.minimum(h, th) * 0.75 + np.maximum(v - L * k, 0)
    f = lambda p: smax(smax(ear(p), -ear(p, 0.74, 0.0175, 0.018), 0.003), -((p - o) @ ax) - 0.03, 0.004)
    e = solid(f, (0.0, 1.79, -0.06), (0.17, 1.97, 0.07), 0.0052, 460, main)
    a, b = split(e, lambda v, n: 0.0022 - np.abs(ear(v, 0.74, 0.0175, 0.018)) - 1e-5)
    a.color(pink).line = 0.0
    for q in (a, b):
        q.rigid(HEAD)
        P.add(q, q.mirror())


def hood_fringe(H):
    """帽子裡露出來的瀏海和臉旁邊兩束短髮：奶油金色，厚厚的、髮尾圓圓的"""
    for a0, a1, q1, w, lean in ((-5, -4, 1.10, 0.025, -0.3), (10, 13, 1.06, 0.025, 0.3), (-20, -22, 1.07, 0.024, 0.4), (25, 29, 1.10, 0.024, -0.3), (-36, -40, 1.16, 0.023, 0.4), (40, 44, 1.16, 0.023, -0.4)):
        H.lock([(a0 * 0.7, 0.34, 0.006), (a0, 0.66, 0.018), (a1, 0.90, 0.021), (a1, q1, 0.013)], w=w, th=0.009, N=9, root=0.6, fat=0.5, tip=3.0, lean=lean, loose=False)
    for a0, q1, w in ((2, 0.96, 0.014), (-29, 1.00, 0.014), (18, 0.98, 0.013)):
        H.lock([(a0 * 0.8, 0.40, 0.012), (a0, 0.70, 0.025), (a0 * 1.1, q1, 0.019)], w=w, th=0.008, N=7, root=0.5, fat=0.5, tip=2.0, loose=False)
    for e in (1, -1):
        H.lock([(e * 44, 0.45, 0.006), (e * 54, 0.90, 0.018), (e * 57, 1.40, 0.016), (e * 52, 2.02, 0.012)], w=0.021, th=0.009, N=11, root=0.55, fat=0.5, tip=2.3, lean=-e * 0.5, loose=False)
        H.lock([(e * 54, 0.50, 0.004), (e * 65, 1.00, 0.012), (e * 68, 1.55, 0.010), (e * 63, 1.95, 0.008)], w=0.018, th=0.008, N=9, root=0.55, fat=0.5, tip=2.2, lean=e * 0.4, loose=False)


# ---------------- 5. 影：深藍頭髮、紅色長圍巾、運動外套 ----------------
def kage():
    P = Person('kage')
    P.boy = True
    use('M')
    stand, sheet = Stand(1.18), Sheet(1024)
    skin = P.color('skin', *FAIR, SKIN)
    cloth, navy, zipc = P.color('cloth', '#ffffff', '#bcc3de'), P.color('navy', '#3c4788', '#262e5e'), P.color('zip', '#8a93b0', '#5b6484', SHINY)
    red, red2 = P.color('red', '#f4505f', '#b42c3e'), P.color('red2', '#dd4152', '#98222f')
    rib = P.color('rib', '#e4e8f4', '#a9b1d0')
    sh, sh3 = P.color('shorts', '#ffffff', '#b2b6d8'), P.color('shorts3', '#1d2348', '#151a37')
    sock, shoe, sole = P.color('sock', '#3c4788', '#262e5e'), P.color('shoe', '#ff6470', '#c23a4a'), P.color('sole', '#ffffff', '#c3c6de')
    hair, back = P.color('hair', '#6f7dbd', '#46528f', HAIR), P.color('deep hair', '#525f9e', '#343e75', HAIR)

    P.face = Face(P, stand, sheet, (1.14, 1, 0.84), {'MTH_Fun': 0.1}).paint(FAIR, '#ff9a9c', ('#e9fdff', '#a8e8f2', '#4f97b8', '#27406a', '#1c2f52'), '#262b4a', '#4a5690', 0.10)
    bare(P, stand, skin, sleeve=0.56, hem=0.86, top=1.470)
    P.fist = hands(P, stand, skin)
    P.rig = rig()
    legs = sport_shorts(P, stand, sheet, sh, sh3, hem=0.655, color='#3d4886', stripe=('#f4505f', 0.006))
    T = Top(P, stand, sheet, cloth, neck=1.468, round_=True, hem=0.935, long=True)
    T.over(legs, 0.036)
    T.paint('#f4f6fc')
    T.paint('#3c4788', lambda q: 0.0095 - np.abs(q.z + 0.004), 'sleeve')  # 袖子外側一條
    T.paint('#3c4788', lambda q: np.minimum(0.0075 - np.abs(q.y - (1.405 - 0.30 * np.maximum(np.abs(q.x) - 0.06, 0))), 0.19 - np.abs(q.x)), 'body')  # 肩膀的滾邊
    b = T.build()
    T.cuffs(navy)
    T.band(rib)
    c = stand_collar(T.loop, b, navy, height=0.038, lean=0.85)
    P.add(c)
    for t, y0, y1 in ((b, 0.905, 1.478), (c, 1.450, 1.512)):  # 拉鍊
        P.add(stick(flat([(-0.0042, y0), (0.0042, y0), (0.0042, y1), (-0.0042, y1)], navy), t, (0, 0, 0), (-1, 0, 0), (0, 1, 0), 0.0018, 0.03))
    P.add(stick(slab([(-0.0052, 1.392), (0.0052, 1.392), (0.0042, 1.420), (-0.0042, 1.420)], 0.0022, zipc), b, (0, 0, 0), (-1, 0, 0), (0, 1, 0), 0.0042, 0.03))
    crew_socks(P, stand, sock)
    court_shoes(P, shoe, sole, red2)
    scarf(P, red, red2, [b, *T.arms])

    H = Locks(P, stand, sheet, hair, back, 6, ('#6f7dbd', '#46528f'))
    H.cap(low=nape)
    calm_hair(H, back)
    P.hair_tris = H.done()
    P.sheet = sheet
    return P


def scarf(P, red, red2, clothes):
    """長圍巾：在脖子上繞一圈半，兩條尾巴從左後方垂到腰，會跟著飄。不能遮到下巴"""
    K, near = 30, [snap_to(c) for c in clothes]
    th = np.linspace(0, TAU, K, endpoint=False)
    for y, rx, rz, ra, rb, drop, side, tilt, ph, pal in (  # 三圈疊在一起：下面那一圈最寬，騎在肩膀上
            (1.482, 0.0900, 0.0840, 0.0260, 0.0195, 0.022, 0.016, 0.004, 0.5, red), (1.503, 0.0800, 0.0760, 0.0215, 0.0165, 0.016, 0.006, 0.010, 2.6, red2), (1.521, 0.0715, 0.0690, 0.0165, 0.0125, 0.012, 0.000, 0.007, 5.2, red)):
        c = np.stack([rx * np.sin(th), y + side * np.sin(th) ** 2 - drop * np.cos(th) + tilt * np.sin(th + ph), -rz * np.cos(th) + 0.006], 1)
        out = unit(c * vec(1, 0, 1) - vec(0, 0, 0.006))
        g = np.linspace(0, TAU, 8, endpoint=False)
        k = 1 + 0.10 * np.sin(th * 3 + ph * 2)  # 鬆緊不一樣，才像布
        rings = settle([c[i] + np.outer(np.sin(g) * ra * k[i], vec(0, 1, 0)) + np.outer(np.cos(g) * rb * k[i] * (1 + 0.16 * np.cos(3 * g + 2 * th[i] + ph)), out[i]) for i in range(K)], near)
        m = loft([*rings, rings[0]], None, None, pal=pal)
        w = smoothstep(1.49, 1.58, m.v[:, 1]) * 0.45
        m.line = 0.75
        P.add(m.skin({CHEST: 1 - w, HEAD: w}))
    knot = vec(-0.052, 1.486, 0.092)
    m = tube(np.array([knot + vec(0.004, 0.030, -0.014), knot + vec(0, 0.010, 0.004), knot + vec(-0.003, -0.014, 0.004), knot + vec(-0.006, -0.032, -0.006)]), [0.016, 0.021, 0.021, 0.014], [0.026, 0.031, 0.031, 0.024], ref=(0, 0, 1), K=10, pal=red)
    P.add(m.rigid(CHEST))
    for j, (L, x0, sway_, pal, w0) in enumerate(((0.52, -0.066, 0.030, red, 0.036), (0.43, -0.028, -0.026, red2, 0.033))):
        n = 5 if j == 0 else 4
        J = np.array([[x0 - 0.16 * (k / n) ** 1.2 * (1 if j == 0 else 0.35), 1.470 - L * (k / n) * 0.94, 0.092 + 0.10 * (k / n) ** 0.8 + (0.018 if j else 0.0) + 0.016 * math.sin(k * 1.9 + j * 2)] for k in range(n + 1)])
        first = P.chain(CHEST, J, 0.55, wave=0.075, bend=42)
        N = 15
        path = spline(J, N)
        t = np.linspace(0, 1, N)
        w = np.interp(t, [0, 0.15, 1], [0.022, w0 * 0.92, w0 * 1.08])
        m = tube(path, 0.0050, w, ref=(0, 0, 1), K=8, n=2.6, pal=pal, cap1='flat')
        m.line = 0.75
        P.add(m.skin(chain_weights(m.v, J, first, CHEST, 0.3)))
        e, d = path[-1], unit(path[-1] - path[-2])  # 尾端的流蘇：一排短短的
        for q in np.linspace(-0.78, 0.78, 5):
            f = tube(np.array([e + vec(q * w[-1], 0, 0) - d * 0.006, e + vec(q * w[-1] * 1.05, 0, 0) + d * 0.030]), [0.0030, 0.0026], [0.0052, 0.0036], ref=(0, 0, 1), K=5, pal=pal)
            f.line = 0
            P.add(f.rigid(first + n - 1))


def settle(rings, near, gap=0.003, deep=0.012):
    """圍在脖子上的一圈布放在衣服上：每一圈截面整個往外移，最低的地方剛好陷進衣服 deep，形狀不變。近的幾圈一起移，才不會扭起來"""
    R = np.array(rings)
    for _ in range(3):
        move = np.zeros((len(R), 3))
        for i, ring in enumerate(R):
            for p in ring:
                for f in near:
                    q, n = f(p)
                    d = float((p - q) @ n) + deep
                    if d < 0 and np.linalg.norm(p - q) < 0.06 and -d > np.linalg.norm(move[i]):
                        move[i] = n * -d
        for _ in range(2):
            move = (move * 2 + np.roll(move, 1, 0) + np.roll(move, -1, 0)) / 4
        R = R + move[:, None]
    return list(R)


def calm_hair(H, back):
    """整齊的及耳短髮：一層蓋一層往下順，髮尾尖尖的；瀏海長長的垂到兩眼中間，後頸往內收"""
    r = lambda a: float(H.rng.uniform(-a, a))
    for row, (q0, q1, q2, w, lift, n, st, pal) in enumerate((
            (1.15, 1.75, 2.42, 0.021, 0.006, 7, 16, back),
            (0.66, 1.25, 1.94, 0.027, 0.013, 7, 22, None),
            (0.32, 0.86, 1.50, 0.031, 0.021, 8, 24, None),
            (0.00, 0.50, 1.06, 0.033, 0.027, 8, 27, None))):
        for k in range(n):
            a, far = 180 + (k - (n - 1) / 2) * st, (0.0, 0.14, 0.05)[(k + row) % 3]
            H.lock([(180 + (a - 180) * (1.0, 0.95, 0.8, 0.55)[row], q0, 0.006 if row == 0 else 0.010), (a, q1, lift), (a + r(4), q2 + far + r(0.03), lift - (0.001, 0.003, 0.004, 0.003)[row])], w=w * (1 + r(0.1)), th=0.006 if row == 0 else 0.008, N=8 if row < 2 else 10, root=0.5, fat=0.45, tip=1.55, lean=(0.5, -0.4, 0.1)[(k + row) % 3], hug=row < 2, loose=False, pal=pal, flick=(0.0, 0.006, 0.010, 0.006)[row])
    for e in (1, -1):  # 耳朵前面和上面：到耳垂，尖尖的
        H.lock([(e * 52, 0.20, 0.013), (e * 90, 0.70, 0.022), (e * 104, 1.24, 0.021), (e * 108, 1.94, 0.012)], w=0.029, th=0.008, N=10, root=0.5, fat=0.45, tip=1.6, lean=e * 0.4, loose=False, flick=0.006)
        H.lock([(e * 36, 0.10, 0.014), (e * 68, 0.62, 0.026), (e * 80, 1.20, 0.025), (e * 82, 1.88, 0.015)], w=0.030, th=0.008, N=11, root=0.5, fat=0.45, tip=1.6, lean=-e * 0.5, loose=False)
        H.lock([(e * 30, 0.16, 0.016), (e * 50, 0.66, 0.027), (e * 58, 1.24, 0.025), (e * 60, 2.14, 0.012)], w=0.022, th=0.008, N=12, root=0.5, fat=0.45, tip=1.7, lean=-e * 0.6, loose=False, pull=0.004)
        H.lock([(e * 66, 0.90, 0.007), (e * 74, 1.24, 0.009), (e * 77, 1.92, 0.005)], w=0.014, th=0.005, N=7, root=0.9, fat=0.4, tip=1.6, hug=True, loose=False, pal=back)
    # 瀏海：又長又順，左右分開，中間一撮垂在兩眼中間
    for a0, a1, a2, q, w, le in ((21, 33, 41, 1.66, 0.026, -0.6), (-22, -33, -42, 1.70, 0.026, 0.6), (11, 18, 22, 1.52, 0.025, -0.6), (-12, -18, -24, 1.48, 0.025, 0.6), (3, 1, -4, 1.86, 0.020, -0.3)):
        H.lock([(a0, 0.05, 0.013), (a1, 0.52, 0.026), (lerp(a1, a2, 0.7), 1.00, 0.027), (a2, q, 0.013)], w=w, th=0.009, N=12, root=0.5, fat=0.48, tip=1.65, lean=le, loose=False, ends=1.2)
    for a0, a2, q, w in ((9, 11, 1.34, 0.013), (-8, -12, 1.40, 0.013), (25, 31, 1.38, 0.013), (-27, -35, 1.36, 0.013), (40, 49, 1.52, 0.014), (-41, -50, 1.50, 0.014)):
        H.lock([(a0 * 0.8, 0.26, 0.019), (a0, 0.74, 0.030), (a2, q, 0.020)], w=w, th=0.006, N=8, root=0.5, fat=0.45, tip=1.6, lean=-0.4 if a0 > 0 else 0.4, loose=False)


# ---------------- 6. 靜：薰衣草色長辮子、圓框眼鏡 ----------------
def shizuka():
    P = Person('shizuka')
    P.boy = False
    use('F')
    stand, sheet = Stand(1.18), Sheet(1024)
    skin = P.color('skin', *FAIR, SKIN)
    cloth, lilac, deep = P.color('cloth', '#ffffff', '#cbc4e6'), P.color('lilac', '#b9abe9', '#8f7fca'), P.color('deep', '#6d5a98', '#4c3d74')
    sk, sk3 = P.color('skirt', '#8481c6', '#5a57a2'), P.color('skirt3', '#45427f', '#2f2d60')
    sock, shoe, sole = P.color('sock', '#ffffff', '#c6c0e2'), P.color('shoe', '#cabcf3', '#9987d0'), P.color('sole', '#ffffff', '#c6c0e2')
    hair, back = P.color('hair', '#e2d6fc', '#ab97de', HAIR), P.color('deep hair', '#c3b2ee', '#8f7bc8', HAIR)
    frame = P.color('frame', '#6d5a98', '#4c3d74', SHINY)

    P.face = Face(P, stand, sheet, (1.17, -3, 0.97), {'MTH_Fun': 0.28, 'BRW_Sorrow': 0.25}).paint(FAIR, '#ff9a9c', ('#ecdcff', '#a884ee', '#5b3fae', '#3b2a6c', '#2b1f54'), '#40355a', '#a08fd2', 0.22)
    bare(P, stand, skin, sleeve=0.49, top=1.462)
    P.fist = hands(P, stand, skin)
    P.rig = rig()
    T = Top(P, stand, sheet, cloth, neck=1.462, round_=True, hem=1.036, long=True, waist=(1.05, 1.24),
            rows=[(1.00, 0.149, 0.122, 0.113), (1.05, 0.147, 0.119, 0.109), (1.10, 0.147, 0.113, 0.102), (1.20, 0.147, 0.111, 0.090), (1.30, 0.152, 0.111, 0.082), (1.40, 0.158, 0.106, 0.080)])
    yoke = lambda q: q.y - (1.418 - 0.34 * np.maximum(np.abs(q.x) - 0.045, 0))
    T.paint('#cfc3f4', None, 'sleeve')
    T.paint('#cfc3f4', yoke, 'body')
    T.line('#6d5a98', yoke, 'body', 0.0017, 0.9)
    b = T.build()
    T.cuffs(lilac)
    T.band(lilac)
    c = stand_collar(T.loop, b, lilac)
    P.add(c)
    for t, y0, y1 in ((b, 1.345, 1.470), (c, 1.440, 1.505)):  # 短拉鍊
        P.add(stick(flat([(-0.0030, y0), (0.0030, y0), (0.0030, y1), (-0.0030, y1)], deep), t, (0, 0, 0), (-1, 0, 0), (0, 1, 0), 0.0018, 0.012))
    P.add(stick(slab([(-0.0042, 1.322), (0.0042, 1.322), (0.0034, 1.346), (-0.0034, 1.346)], 0.002, deep), b, (0, 0, 0), (-1, 0, 0), (0, 1, 0), 0.0035, 0.02))
    pleated(P, sheet, sk, sk3)
    inner_shorts(P, stand, sk3)
    crew_socks(P, stand, sock)
    court_shoes(P, shoe, sole, lilac)
    glasses(P, frame)

    H = Locks(P, stand, sheet, hair, back, 9, ('#e2d6fc', '#ab97de'))
    H.cap(low=lambda az, y: 1.605 + 0.075 * smoothstep(125, 92, np.abs(az)))
    side_braid(P, H, back, sock, deep)
    P.hair_tris = H.done()
    P.sheet = sheet
    return P


def glasses(P, pal, r=(0.0265, 0.0248), wire=0.0013):
    """圓框眼鏡：照眼珠的位置放"""
    out = []
    for x, y, z in P.face.eyes:
        e = 1 if x > 0 else -1
        c, yaw = vec(x + e * 0.0005, y - 0.001, z - 0.0190), math.radians(e * 9)
        R = lambda a: c + vec(math.cos(a) * r[0] * math.cos(yaw), math.sin(a) * r[1], math.cos(a) * r[0] * math.sin(yaw) * e * e)
        ring = np.array([R(TAU * k / 22) for k in range(23)])
        out.append(tube(ring, wire, wire, ref=(0, 0, 1), K=5, cap0=None, cap1=None, pal=pal))
        a = R(0.18 if e > 0 else math.pi - 0.18)  # 鏡腳：從外側往耳朵
        out.append(tube(spline(np.array([a, a + vec(e * 0.009, 0.001, 0.014), vec(e * 0.0865, y + 0.002, z + 0.052), vec(e * 0.0885, y - 0.002, z + 0.082)]), 6), wire, wire, ref=(0, 1, 0), K=5, pal=pal))
    (x0, y0, z0), (x1, _, _) = P.face.eyes
    m = vec((x0 + x1) / 2, y0 + 0.004, z0 - 0.0235)
    half = abs(x0 - x1) / 2 - r[0]
    out.append(tube(np.array([m + vec(-half - 0.001, -0.003, 0.002), m + vec(-half * 0.5, 0.0008, -0.001), m + vec(half * 0.5, 0.0008, -0.001), m + vec(half + 0.001, -0.003, 0.002)]), wire, wire, ref=(0, 1, 0), K=5, pal=pal))
    for p in out:
        p.line = 0
        P.add(p.rigid(HEAD))


def side_braid(P, H, back, bow, knot):
    """中分的長髮：後面的頭髮往左邊的後頸收，編成一條粗辮子，從左肩膀垂到腰"""
    A, Q = 214, 2.30  # 辮子的根部
    for a0, q0, am, w in ((40, 0.02, 96, 0.032), (62, 0.34, 112, 0.032), (80, 0.10, 128, 0.034), (110, 0.05, 146, 0.035), (140, 0.05, 166, 0.036), (172, 0.05, 186, 0.036), (200, 0.05, 206, 0.036), (232, 0.05, 226, 0.035), (262, 0.10, 244, 0.034), (296, 0.34, 256, 0.030), (318, 0.02, 264, 0.030)):
        H.lock([(a0, q0, 0.010), (lerp(a0, am, 0.72), 0.62, 0.021), (am, 1.10, 0.021), (lerp(am, A, 0.55), 1.72, 0.015), (A + (am - A) * 0.10, Q, 0.012)], w=w, th=0.008, N=13, root=0.45, fat=0.42, tip=2.2, sharp=0.35, loose=False, hug=True)
    for pts in ([(74, 0.60, 0.010), (100, 1.16, 0.017), (126, 1.56, 0.014), (160, 1.92, 0.011), (A - 14, 2.16, 0.010), (A, Q, 0.009)],  # 髮際線：兩邊的耳朵後面往辮子的根部收
                [(58, 0.66, 0.010), (92, 1.22, 0.014), (116, 1.70, 0.011), (152, 2.06, 0.009), (A - 14, 2.26, 0.009), (A, Q + 0.05, 0.008)],
                [(290, 0.60, 0.010), (262, 1.20, 0.016), (244, 1.74, 0.012), (A + 8, 2.18, 0.010), (A, Q + 0.05, 0.008)]):
        H.lock(pts, w=0.033, th=0.008, N=14, root=0.5, fat=0.4, tip=2.2, sharp=0.35, loose=False, hug=True)
    for e in (1, -1):
        # 中分的瀏海：從正中間往兩邊彎，蓋住太陽穴和耳朵上面
        H.lock([(e * 3, 0.06, 0.014), (e * 30, 0.50, 0.025), (e * 58, 0.92, 0.024), (e * 78, 1.28, 0.018)], w=0.033, th=0.009, N=10, root=0.45, fat=0.5, tip=1.9, lean=e * 0.5, loose=False, hug=True)
        H.lock([(e * 2, 0.20, 0.016), (e * 17, 0.55, 0.027), (e * 40, 0.92, 0.024), (e * 57, 1.24, 0.014)], w=0.027, th=0.009, N=11, root=0.45, fat=0.5, tip=1.9, lean=e * 0.6, loose=False)
        H.lock([(e * 1, 0.34, 0.018), (e * 9, 0.64, 0.027), (e * 25, 0.92, 0.022), (e * 38, 1.08, 0.014)], w=0.018, th=0.007, N=9, root=0.45, fat=0.5, tip=1.9, lean=e * 0.6, loose=False)
        H.lock([(e * 1, 0.48, 0.013), (e * 8, 0.66, 0.020), (e * 24, 0.84, 0.019), (e * 40, 0.98, 0.014)], w=0.015, th=0.006, N=8, root=0.45, fat=0.5, tip=1.9, lean=e * 0.6, loose=False)
        # 臉旁邊柔軟的一束，微微彎
        H.lock([(e * 34, 0.34, 0.017), (e * 60, 0.95, 0.024), (e * 66, 1.55, 0.020), (e * 60, 2.15, 0.012), (e * 63, 2.72, 0.017)], w=0.019, th=0.007, N=13, root=0.5, fat=0.45, tip=2.3, lean=-e * 0.5, loose=False)
        H.lock([(e * 44, 0.50, 0.015), (e * 72, 1.00, 0.022), (e * 74, 1.70, 0.015), (e * 70, 2.30, 0.014)], w=0.015, th=0.006, N=10, root=0.5, fat=0.45, tip=2.2, lean=e * 0.5, loose=False)
    c, n = H.sk.fall(A, Q, 0.010, 0, True)
    path = spline(np.array([c + vec(0.006, 0.030, -0.004), c + vec(-0.012, 0.004, 0.004), vec(-0.078, 1.540, 0.030), vec(-0.101, 1.512, -0.028), vec(-0.098, 1.448, -0.092), vec(-0.092, 1.370, -0.124), vec(-0.085, 1.250, -0.131), vec(-0.080, 1.110, -0.130)]), 120)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]) / np.linalg.norm(np.diff(path, axis=0), axis=1).sum()
    at = lambda t: np.array([np.interp(t, L, path[:, i]) for i in range(3)])
    J = np.array([at(t) for t in (0.46, 0.64, 0.82, 1.06)])
    J[-1] = at(1.0) + vec(0.003, -0.060, 0.002)
    first = P.chain(CHEST, J, 1.6, bend=14)

    def W(v):  # 根部跟著頭，肩膀以下跟著胸口，再往下才會晃
        t = L[((v[:, None] - path[None]) ** 2).sum(2).argmin(1)]
        k = smoothstep(0.06, 0.34, t)
        w = {b: x * k for b, x in chain_weights(v, J, first, CHEST, 0.5).items()}
        w[HEAD] = 1 - k
        return w
    mid = np.array([0.0, 1.48, 0.0])
    N = 15
    for i in range(N):
        t0, dt, e = i / (N + 0.6), 1 / (N + 0.6), 1 if i % 2 else -1
        p0, p1, p2 = at(t0), at(min(1, t0 + dt * 0.9)), at(min(1, t0 + dt * 1.9))
        tan = unit(at(min(1, t0 + 0.02)) - at(max(0, t0 - 0.02)))
        o = (p1 - mid) * vec(1, 0.55, 1)
        o = unit(o - tan * (o @ tan)) if t0 < 0.42 else unit(vec(-0.10, 0, -1) - tan * (vec(-0.10, 0, -1) @ tan))
        s = np.cross(o, tan) * e
        g = 0.0255 * (0.78 + 0.22 * np.sin(np.pi * min(1, t0 * 1.4)))  # 中間粗一點
        H.tress([p0 - s * g * 0.35 - o * g * 0.10, p1 + s * g * 0.52 + o * g * 0.30, p2 - s * g * 0.02 + o * g * 0.16], g * 0.84, g * 0.60, o, N=6, root=0.45, fat=0.45, tip=1.9, back=0.9, line=0.5, bones=W, K=6, pal=None if i % 2 else None)
    e = at(1.0)
    for dx, l in ((-0.006, 0.070), (0.006, 0.058)):  # 綁住以下的髮尾
        H.tress([e + vec(0, 0.008, 0), e + vec(dx * 1.6, -0.024, -0.001), e + vec(dx, -l, 0.002)], 0.0165, 0.012, (0, 0, -1), N=7, root=0.5, fat=0.4, tip=1.7, back=0.8, bones=W, K=6)
    k0 = len(P.parts)
    ribbon_bow(P, e + vec(0, 0.002, -0.020), (-0.08, 0, -1), 0.030, bow, knot, first + 2)


# ---------------- 7. 颯：天藍色短髮、黃色球衣 ----------------
def kaze():
    P = Person('kaze')
    P.boy = False
    use('F')
    stand, sheet = Stand(1.18), Sheet(1024)
    skin = P.color('skin', *TAN, SKIN)
    cloth, blue = P.color('cloth', '#ffffff', '#dcc6c0'), P.color('blue', '#4aa3e8', '#2a6cb4')
    sh, sh3 = P.color('shorts', '#ffffff', '#b3b6d9'), P.color('shorts3', '#25457f', '#1a3160')
    sock, shoe, sole = P.color('sock', '#ffffff', '#c3c6de'), P.color('shoe', '#ffe17a', '#dba640'), P.color('sole', '#ffffff', '#c3c6de')
    hair, back = P.color('hair', '#b8e2fc', '#74b5e6', HAIR), P.color('deep hair', '#93cbf2', '#5597d2', HAIR)
    pin = P.color('pin', '#ffd23f', '#d6952a', SHINY)

    def plaster(a, x, y):  # 左臉頰的 OK 繃
        u, v = x + 0.0505, y - 0.0235
        t = np.radians(24)
        u, v = u * np.cos(t) + v * np.sin(t), v * np.cos(t) - u * np.sin(t)
        box = lambda w, h, r: r - np.hypot(np.maximum(np.abs(u) - w + r, 0), np.maximum(np.abs(v) - h + r, 0))
        aa = lambda d: np.clip(d / 0.0005 + 0.5, 0, 1)
        over(a, rgb('#b9744a'), aa(box(0.0112, 0.0050, 0.0046)))
        over(a, rgb('#f6c08f'), aa(box(0.0106, 0.0044, 0.0041)))
        over(a, rgb('#ffead2'), aa(box(0.0042, 0.0035, 0.0010)))

    P.face = Face(P, stand, sheet, (1.19, 3), {'MTH_Joy': 0.0, 'MTH_Fun': 0.75, 'BRW_Fun': 0.5}).paint(TAN, '#ff9478', ('#f2ffa8', '#bce24e', '#5c8f22', '#2c4716', '#263a10'), '#33394f', '#5b9dd0', 0.30, plaster)
    bare(P, stand, skin, hem=0.78, top=1.440)
    P.fist = hands(P, stand, skin)
    P.rig = rig()
    legs = sport_shorts(P, stand, sheet, sh, sh3, hem=0.690, color='#4379ca', stripe=('#ffdd70', 0.013))
    T = Top(P, stand, sheet, cloth, neck=1.440, round_=True, hem=0.905)
    T.over(legs)
    T.paint('#ffdd70')
    T.paint('#4aa3e8', T.cuff(0.022), 'sleeve')
    T.paint('#4aa3e8', lambda q: np.minimum(0.026 + 0.020 * np.clip((1.30 - q.y) / 0.38, 0, 1) - np.abs(q.z - 0.004), 1.35 - q.y), 'body')
    b = T.build()
    P.add(neckband(T.loop, b, blue))
    number(P, '11', b, 1.272, 0.084, blue)
    number(P, '11', b, 1.235, 0.125, blue, True)
    crew_socks(P, stand, sock)
    court_shoes(P, shoe, sole, blue)

    H = Locks(P, stand, sheet, hair, back, 11, ('#b8e2fc', '#74b5e6'))
    H.cap(low=nape)
    windy(H, back)
    P.hair_tris = H.done()
    p, n = H.on(-44, 0.62, 0.004)
    for a, lift in ((34, 0.0), (-36, 0.0028)):  # 交叉的髮夾
        m = slab([(-0.022, -0.0032), (0.022, -0.0032), (0.022, 0.0032), (-0.022, 0.0032)], 0.0045, pin, 0.1).turn(rot((0, 0, 1), a))
        m.line = 0.5
        P.add(place(m, p + n * lift, n).rigid(HEAD))
    P.sheet = sheet
    return P


def windy(H, back):
    """被風吹過的短髮：一層一層往同一邊飛，髮尾往外翹，頭頂翹起一撮"""
    r = lambda a: float(H.rng.uniform(-a, a))
    for row, (q0, q1, q2, w, lift, fl, n, st, pal) in enumerate((
            (1.20, 1.75, 2.42, 0.021, 0.007, 0.007, 6, 17, back),
            (0.80, 1.25, 1.88, 0.026, 0.013, 0.018, 7, 22, None),
            (0.42, 0.90, 1.42, 0.031, 0.021, 0.024, 8, 23, None),
            (0.04, 0.52, 1.02, 0.033, 0.027, 0.024, 8, 27, None))):
        for k in range(n):
            a = 180 + (k - (n - 1) / 2) * st
            H.lock([(180 + (a - 180) * (1.0, 0.9, 0.7, 0.55)[row], q0, 0.006 if row == 0 else 0.010), (a + (1, 3, 5, 4)[row], q1, lift), (a + (3, 9, 15, 15)[row] + r(3), q2 + r(0.07), lift - 0.002)], w=w, th=0.006 if row == 0 else 0.008, N=8 if row < 2 else 9, root=0.5, fat=0.5, tip=1.7, lean=0.6, flick=fl, hug=row < 2, loose=False, pal=pal)
    for e in (1, -1):  # 耳朵前面和上面
        H.lock([(e * 46, 0.16, 0.013), (e * 74, 0.72, 0.023), (e * 84 + 6, 1.34, 0.018)], w=0.028, th=0.008, N=9, tip=1.8, lean=0.5, flick=0.014, loose=False)
        H.lock([(e * 44, 0.42, 0.014), (e * 62, 0.92, 0.020), (e * 66 + 3, 1.62, 0.011)], w=0.019, th=0.006, N=9, tip=2.2, lean=-e * 0.7, pull=0.008, flick=0.008, loose=False)
        H.lock([(e * 70, 0.80, 0.008), (e * 79, 1.20, 0.010), (e * 80, 1.84, 0.007)], w=0.015, th=0.004, N=7, root=0.8, tip=2.0, lean=-e * 0.6, hug=True, loose=False, pal=back)
    # 瀏海：從右邊往左邊吹
    for a0, a1, a2, q, w, le in ((34, 42, 47, 1.14, 0.024, 0.4), (26, 26, 26, 1.10, 0.027, -0.5), (18, 10, 5, 1.12, 0.028, -0.6), (10, -6, -16, 1.10, 0.028, -0.6), (0, -22, -36, 1.13, 0.027, -0.5), (-12, -40, -55, 1.20, 0.024, -0.5)):
        H.lock([(a0, 0.05, 0.013), (a1, 0.50, 0.024), (lerp(a1, a2, 0.7), 0.82, 0.022), (a2, q, 0.013)], w=w, th=0.009, N=11, root=0.5, fat=0.5, tip=1.9, lean=le, loose=False, ends=1.5)
    for a0, a2, q in ((22, 15, 1.02), (4, -6, 1.00), (-8, -27, 1.03)):
        H.lock([(a0, 0.25, 0.018), (lerp(a0, a2, 0.6), 0.70, 0.027), (a2, q, 0.018)], w=0.012, th=0.005, N=7, root=0.5, fat=0.5, tip=1.8, lean=-0.6, loose=False)
    p, n = H.sk.fall(165, 0.10, 0.010)  # 頭頂翹起來的一撮
    for d, w, l in ((vec(-0.032, 0.050, -0.006), 0.015, 1.0), (vec(-0.040, 0.026, 0.012), 0.012, 0.9)):
        H.tress([p - vec(0, 0.014, 0), p + d * 0.45 + vec(0, 0.016, 0), p + d * l + vec(0, 0.006, 0), p + d * l * 1.35 - vec(0, 0.004, 0)], w, 0.007, (0, 0.3, 1), N=8, root=0.8, fat=0.3, tip=1.6)


# ---------------- 8. 眠：焦糖色亂翹頭、耳機、米色帽T ----------------
HOODIE_M = [(0.90, 0.184, 0.128, 0.122), (1.00, 0.180, 0.122, 0.118), (1.10, 0.173, 0.1165, 0.110), (1.20, 0.168, 0.1145, 0.101), (1.30, 0.169, 0.115, 0.093), (1.40, 0.172, 0.110, 0.087)]


def nemu():
    P = Person('nemu')
    P.boy = True
    use('M')
    stand, sheet = Stand(1.18), Sheet(1024)
    skin = P.color('skin', *FAIR, SKIN)
    cloth, main, rib = P.color('cloth', '#ffffff', '#cdbfb4'), P.color('main', '#ece6da', '#bfb09d'), P.color('rib', '#ddd3c2', '#a99a84')
    inner = P.color('inner', '#c9bba6', '#97876f')
    mint, mint2 = P.color('mint', '#a8e6d8', '#62b3a3', SHINY), P.color('mint2', '#5aa797', '#3a7468')
    sh, sh3 = P.color('shorts', '#ffffff', '#b4b6cc'), P.color('shorts3', '#3b4656', '#29313f')
    sock, shoe, sole = P.color('sock', '#ffffff', '#c6c5d6'), P.color('shoe', '#bdeee3', '#78c0b1'), P.color('sole', '#ffffff', '#c6c5d6')
    hair, back = P.color('hair', '#edc79f', '#c08f5c', HAIR), P.color('deep hair', '#d8ac7c', '#a67645', HAIR)

    P.face = Face(P, stand, sheet, (1.17, -5, 1.0), {'EYE_Close': 0.34, 'BRW_Sorrow': 0.35, 'MTH_Fun': 0.25}).paint(FAIR, '#ffa08c', ('#d6fff0', '#66cab8', '#2b7f78', '#1d4a48', '#153836'), '#4a3528', '#a87646', 0.30)
    bare(P, stand, skin, sleeve=0.56, hem=0.86, top=1.455)
    P.fist = hands(P, stand, skin)
    P.rig = rig()
    legs = sport_shorts(P, stand, sheet, sh, sh3, hem=0.655, color='#71809a')
    T = Top(P, stand, sheet, cloth, neck=1.452, round_=True, hem=0.925, long=True, rows=HOODIE_M)
    T.over(legs, 0.036)
    T.paint('#ece6da')
    b = T.build()
    T.cuffs(rib)
    T.band(rib)
    pocket(P, b, main, rib)
    strings(P, b, mint, mint, x=0.030, y0=1.446, y1=1.310)
    crew_socks(P, stand, sock)
    court_shoes(P, shoe, sole, mint2)
    hood_down(P, main, inner, [b, *T.arms])
    headphones(P, mint, mint2)

    H = Locks(P, stand, sheet, hair, back, 15, ('#edc79f', '#c08f5c'))
    H.cap(low=nape)
    sleepy_hair(H, back)
    P.hair_tris = H.done()
    P.sheet = sheet
    return P


def rest_on(part, targets, gap=0.004):
    """布料放在衣服上：陷進衣服裡的點推到表面上，邊緣才是布的邊、不是兩塊網格切出來的鋸齒"""
    near = [snap_to(t) for t in targets]
    for i, p in enumerate(part.v):
        if math.hypot(p[0], p[2]) < 0.070:
            continue
        for f in near:
            q, n = f(p)
            d = float((p - q) @ n)
            if d < gap and np.linalg.norm(p - q) < 0.05:
                p = part.v[i] = q + n * gap
    return part


def hood_down(P, main, inner, clothes, K=36):
    """垂在背後的帽子：脖子旁邊捲起來的一圈，後面是往下垂的一包，上面看得到帽子裡面"""
    th = np.linspace(-180, 180, K, endpoint=False)  # 0 是正後面
    k = smoothstep(104, 24, np.abs(th))
    front = smoothstep(120, 180, np.abs(th))
    top = 1.527 - 0.020 * smoothstep(20, 90, np.abs(th)) - 0.034 * front
    wave = 0.0035 * np.cos(np.radians(th) * 7) * k
    d = np.stack([np.sin(np.radians(th)), np.zeros(K), np.cos(np.radians(th))], 1)
    prof = [(0.055, -0.028 * np.ones(K)), (0.061 + 0.004 * k, -0.007 * np.ones(K)), (0.071 + 0.012 * k, np.zeros(K)), (0.083 + 0.026 * k, -0.007 - 0.010 * k), (0.090 + 0.046 * k, -0.022 - 0.050 * k), (0.090 + 0.050 * k, -0.034 - 0.098 * k), (0.086 + 0.036 * k, -0.045 - 0.140 * k), (0.076 + 0.018 * k, -0.050 - 0.150 * k)]
    rings = [d * (np.broadcast_to(r, K) + wave * (0 if i < 2 else 1))[:, None] * vec(1, 1, 1) + np.stack([np.zeros(K), top + dy, np.full(K, 0.004)], 1) for i, (r, dy) in enumerate(prof)]
    m = loft(rings[::-1], None, None, pal=main)
    if (m.n * (m.v - m.v.mean(0)) * vec(1, 0, 1)).sum() < 0:
        m = Part(m.v, m.t[:, ::-1].copy(), pal=main)
    m.line = 0.75
    a, c = split(m, lambda v, n: -n[:, 0] * v[:, 0] - n[:, 2] * (v[:, 2] - 0.004) + 0.02 * (v[:, 1] - 1.50))  # 朝著脖子的那一面是帽子裡面
    for q, pal in ((a, inner), (c, main)):
        if q is not None:
            q.color(pal)
            rest_on(q, clothes, 0.005)
            w = smoothstep(1.50, 1.56, q.v[:, 1]) * 0.15
            P.add(q.skin({CHEST: 1 - w, HEAD: w}))
    return m


def headphones(P, mint, mint2):
    """掛在脖子上的耳機：頭帶繞過後頸，兩個耳罩垂在鎖骨前面"""
    th = np.radians(np.linspace(52, 308, 19))
    f = np.clip(-np.cos(th), 0, 1)
    path = np.stack([np.sin(th) * (0.098 + 0.004 * f), 1.512 + 0.034 * f ** 0.8, -np.cos(th) * (0.086 + 0.010 * f) + 0.004], 1)
    m = tube(path, np.interp(f, [0, 0.3, 1], [0.0070, 0.0085, 0.0095]), 0.0060, ref=(0, 1, 0), K=6, pal=mint)
    m.line = 0.6
    P.add(m.rigid(CHEST))
    pad = tube(path[5:14] - unit(path[5:14] * vec(1, 0, 1)) * 0.0062, 0.0074, 0.0030, ref=(0, 1, 0), K=6, pal=mint2)  # 頭帶裡面的軟墊
    pad.line = 0
    P.add(pad.rigid(CHEST))
    for e in (-1, 1):
        c = vec(e * 0.080, 1.487, -0.066)
        d = unit(vec(e * 0.62, 0.16, -0.77))
        for t0, t1, r, pal, line in ((-0.016, 0.002, 0.0300, mint2, 0.5), (0.000, 0.015, 0.0335, mint, 0.75), (0.014, 0.0175, 0.0225, mint2, 0.25), (0.0165, 0.0195, 0.0120, mint, 0.25)):
            w = tube(np.array([c + d * t0, c + d * (t0 + 0.0025), c + d * (t1 - 0.0025), c + d * t1]), np.array([0.84, 1, 1, 0.84]) * r, ref=(0, 1, 0), K=16 if r > 0.025 else 10, pal=pal, cap0='flat', cap1='flat')
            w.line = line
            P.add(w.rigid(CHEST))
        arm = tube(np.array([path[0 if e > 0 else -1] + vec(0, 0.004, 0.004), c + d * 0.008 + vec(0, 0.040, 0), c + d * 0.010 + vec(0, 0.026, 0)]), 0.0052, 0.0052, K=6, pal=mint)
        arm.line = 0.5
        P.add(arm.rigid(CHEST))


def sleepy_hair(H, back):
    """剛睡醒的蓬鬆頭髮：一大撮一大撮軟軟的，髮尾往不同方向翹，蓋住耳朵；頭頂和兩邊翹起來幾撮"""
    r = lambda a: float(H.rng.uniform(-a, a))
    for row, (q0, q1, q2, w, lift, n, st, pal) in enumerate((
            (1.05, 1.70, 2.46, 0.025, 0.012, 7, 17, back),
            (0.62, 1.20, 1.92, 0.032, 0.026, 7, 23, None),
            (0.30, 0.84, 1.44, 0.036, 0.036, 8, 25, None),
            (0.00, 0.48, 0.96, 0.037, 0.040, 8, 28, None))):
        for k in range(n):
            a, s = 180 + (k - (n - 1) / 2) * st, (1, -1, 1, 1, -1)[(k * 2 + row) % 5]
            H.lock([(180 + (a - 180) * (1.0, 0.95, 0.75, 0.5)[row], q0, 0.008), (a, q1, lift), (a + s * (4, 9, 11, 9)[row] + r(3), q2 + r(0.10), lift - (0.002, 0.004, 0.004, 0.003)[row])], w=w * (1 + r(0.08)), th=0.008 if row == 0 else 0.012, N=8 if row < 1 else 9, root=0.6, fat=0.42, tip=1.6, lean=s * 0.8, hug=row < 1, loose=False, pal=pal, flick=(0.012, 0.022, 0.018, 0.014)[row])
    for e in (1, -1):  # 蓋住耳朵的兩大撮，髮尾往外翹
        H.lock([(e * 48, 0.16, 0.016), (e * 88, 0.68, 0.036), (e * 100, 1.24, 0.038), (e * 106, 1.98, 0.026)], w=0.035, th=0.012, N=11, root=0.45, fat=0.5, tip=1.9, lean=e * 0.7, loose=False, flick=0.020)
        H.lock([(e * 34, 0.10, 0.016), (e * 62, 0.60, 0.037), (e * 76, 1.16, 0.038), (e * 78, 1.90, 0.022)], w=0.034, th=0.012, N=11, root=0.45, fat=0.5, tip=1.9, lean=-e * 0.6, loose=False, flick=0.008)
        H.lock([(e * 32, 0.20, 0.020), (e * 50, 0.68, 0.036), (e * 58, 1.24, 0.033), (e * 60, 1.94, 0.014)], w=0.022, th=0.010, N=11, root=0.45, fat=0.5, tip=1.9, lean=-e * 0.7, loose=False)
    # 瀏海：軟軟厚厚的，往兩邊分，髮尾圓圓的
    for a0, a1, a2, q, w, le in ((24, 34, 43, 1.44, 0.029, -0.7), (-24, -35, -45, 1.48, 0.029, 0.7), (12, 17, 23, 1.38, 0.030, -0.7), (-10, -17, -25, 1.34, 0.030, 0.7), (3, 1, 6, 1.42, 0.025, 0.7)):
        H.lock([(a0, 0.04, 0.015), (a1, 0.50, 0.036), (lerp(a1, a2, 0.7), 0.94, 0.036), (a2, q, 0.017)], w=w, th=0.012, N=12, root=0.45, fat=0.5, tip=1.9, lean=le, loose=False, ends=1.3)
    for a0, a2, q, w in ((11, 13, 1.26, 0.018), (-4, -8, 1.24, 0.016), (30, 36, 1.22, 0.013), (-30, -38, 1.24, 0.013)):
        H.lock([(a0 * 0.8, 0.26, 0.026), (a0, 0.72, 0.042), (a2, q, 0.026)], w=w, th=0.008, N=8, root=0.45, fat=0.5, tip=1.8, lean=0.6 if a0 > 0 else -0.6, loose=False)

    for az, q, d, L, w, c in ((168, 0.20, (0.45, 1, 0.25), 0.058, 0.028, (0.8, -0.1, 0.2)), (-150, 0.24, (-0.30, 1, 0.25), 0.048, 0.027, (-0.7, 0.0, 0.3)), (-60, 0.24, (-0.55, 1, -0.10), 0.040, 0.024, (-0.6, 0.0, -0.2))):
        tuft(H, az, q, d, L, w, c)
    for e, az, q, L in ((1, 102, 0.84, 0.050), (-1, 106, 0.92, 0.054), (1, 120, 1.22, 0.044), (-1, 118, 1.30, 0.042)):  # 兩邊翹起來的
        tuft(H, e * az, q, (e, 0.25, 0.30), L, 0.027, (e * 0.2, 0.7, 0.1))


CAST = {'player': player, 'classic': classic, 'sakura': sakura, 'blaze': blaze, 'neko': neko, 'kage': kage, 'shizuka': shizuka, 'kaze': kaze, 'nemu': nemu}
