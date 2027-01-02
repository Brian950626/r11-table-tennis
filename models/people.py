"""人物模型：共用的身體，加上每個造型自己的頭髮、衣服和配件。

骨架跟 index.html 的 playerPose() 一樣長，站直、手臂往下張開（rest pose）。骨頭的順序要跟 view3d.js 的 BONES 一致。
造型的顏色照 skins.js。都是原創角色，不要做成現有作品的角色。
"""
from shapes import *

BONES = ['pelvis', 'chest', 'head', 'armL', 'foreL', 'handL', 'armR', 'foreR', 'handR',
         'thighL', 'shinL', 'footL', 'thighR', 'shinR', 'footR']
PELVIS, CHEST, HEAD, ARML, FOREL, HANDL, ARMR, FORER, HANDR, THIGHL, SHINL, FOOTL, THIGHR, SHINR, FOOTR = range(15)
SWAP = {ARML: ARMR, ARMR: ARML, FOREL: FORER, FORER: FOREL, HANDL: HANDR, HANDR: HANDL,
        THIGHL: THIGHR, THIGHR: THIGHL, SHINL: SHINR, SHINR: SHINL, FOOTL: FOOTR, FOOTR: FOOTL}
CHAIN0 = 15  # 之後的骨頭是會飄的東西（馬尾、圍巾、尾巴），每個造型自己定

# 站直時的關節位置（公尺）。右手邊是 +x
HIP, SC, NECK = vec(0, 0.94, 0), vec(0, 1.44, 0), vec(0, 1.51, 0)
HIPX, SHX = 0.10, 0.19
KNEE_Y, ANKLE_Y = 0.50, 0.07
ARM_DIR = vec(math.cos(math.radians(55)), -math.sin(math.radians(55)), 0)  # 右手臂往外往下 55 度
SHR = vec(SHX, 1.44, 0)
ELR, HAR = SHR + ARM_DIR * 0.29, SHR + ARM_DIR * 0.56
HC = vec(0, 1.695, -0.02)  # 頭的中心

# 材質：0 布、1 皮膚、2 頭髮（有光澤帶）、3 亮面（鞋子、球拍、金屬）、4 不打光、5 臉（貼表情）、6 不畫；新的人物（vroid.py）：7 臉、8 眼睛和睫毛
CLOTH, SKIN, HAIR, SHINY, PLAIN, FACE, HIDDEN, FACE2, EYES = range(9)


class Person:
    def __init__(self, pid):
        self.id, self.parts, self.pal, self.names = pid, [], [], {}
        self.chains = []  # 會飄的東西，見 chain()

    def color(self, name, base, shade, mat=CLOTH):
        if name not in self.names:
            self.names[name] = len(self.pal)
            self.pal.append((base, shade, mat))
        return self.names[name]

    def add(self, *parts):
        for p in parts:
            if isinstance(p, (list, tuple)):
                self.add(*p)
            elif p is not None and len(p.t):
                self.parts.append(p)
        return self

    def chain(self, parent, joints, stiff=1.0, wave=0.0, bend=45):
        """加一條會飄的骨頭鏈，回傳第一根的編號；joints 有 n+1 個點就有 n 根骨頭。
        wave：自己一直飄多大（公尺）　bend：甩動時最多偏離原本的方向幾度"""
        first = CHAIN0 + sum(len(c['joints']) - 1 for c in self.chains)
        self.chains.append({'parent': parent, 'joints': [[round(float(q), 4) for q in j] for j in joints], 'stiff': stiff, 'wave': wave, 'bend': bend})
        return first


def chain_weights(v, joints, first, parent, blend=0.5):
    """照離哪一節最近分權重，節和節之間平滑過渡"""
    joints = np.asarray(joints, float)
    n = len(joints) - 1
    best, pos = np.full(len(v), 1e9), np.zeros(len(v))
    for k in range(n):
        a, b = joints[k], joints[k + 1]
        ab = b - a
        t = ((v - a) @ ab) / (ab @ ab)
        tc = np.clip(t, 0, 1)
        d = np.linalg.norm(v - a - tc[:, None] * ab, axis=1)
        m = d < best
        best[m], pos[m] = d[m], k + tc[m]
    w = {parent: np.clip(1 - pos / blend, 0, 1) * 0.999}
    for k in range(n):
        c = k + 0.5
        w[first + k] = np.clip(1 - np.abs(pos - c), 0, 1) if 0 < k < n - 1 else np.clip(1 - np.maximum(0, (pos - c) if k == 0 else (c - pos)), 0, 1)
    w[first] = w[first] * np.clip(pos / blend, 0, 1) if n else w[first]
    return w


# ---------------- 共用的身體 ----------------
# 頭：一層一層的橫切面。(離頭中心的高度, 半寬, 前面多遠, 後面多遠)
HEAD_ROWS = [(-0.150, 0.004, -0.086, -0.078), (-0.1475, 0.016, -0.097, -0.062), (-0.139, 0.033, -0.1035, -0.044), (-0.126, 0.052, -0.1070, -0.021),
             (-0.109, 0.071, -0.1085, 0.006), (-0.088, 0.088, -0.1090, 0.034), (-0.066, 0.1005, -0.1085, 0.060), (-0.042, 0.108, -0.1080, 0.081),
             (-0.015, 0.1115, -0.1080, 0.098), (0.015, 0.1125, -0.1090, 0.108), (0.045, 0.110, -0.1065, 0.112), (0.070, 0.102, -0.0985, 0.109),
             (0.092, 0.087, -0.083, 0.097), (0.108, 0.065, -0.060, 0.076), (0.117, 0.038, -0.030, 0.047), (0.1205, 0.006, 0.002, 0.014)]


def head_mesh(rows=26, K=36):
    H = np.array(HEAD_ROWS)
    y = H[:, 0]
    w, zf, zb = (curve(y, H[:, k]) for k in (1, 2, 3))
    s = np.linspace(0, 1, rows)
    ys = lerp(y[0], y[-1], 0.5 - 0.5 * np.cos(np.pi * (0.04 + 0.92 * s)))
    ys[0], ys[-1] = y[0], y[-1]
    # 正面的點排得比較密，下巴和臉頰才圓
    th = np.linspace(0, TAU, K, endpoint=False)
    th = th - 0.42 * np.sin(2 * th) * 0.5
    rings = []
    for h in ys:
        a, f, b = float(w(h)), float(zf(h)), float(zb(h))
        c = f + (b - f) * 0.46
        front = np.cos(th) > 0  # th = 0 是正前方
        n = np.where(front, 2.45, 2.1)
        cx, cz = np.sin(th), np.cos(th)
        x = np.sign(cx) * np.abs(cx) ** (2 / n) * a
        z = np.where(front, c + (f - c) * np.abs(cz) ** (2 / n), c + (b - c) * np.abs(cz) ** (2 / n))
        # 鼻子：小小的一點
        z = z - 0.0075 * np.exp(-(x / 0.0085) ** 2 - ((h + 0.052) / 0.012) ** 2) * front
        rings.append(np.stack([x, np.full(K, h), z], 1))
    p = loft(rings, 'round', 'round')
    return p.move(HC).rigid(HEAD)


WRIST = 0.47  # 手臂從這裡以下（手腕）跟手一起放在共用的身體，以上放在造型自己的檔案


def arm_mesh(skin, k):
    """右手臂，肩膀到手腕一整根"""
    t = np.array([-0.01, 0.05, 0.12, 0.20, 0.26, 0.29, 0.33, 0.39, 0.46, 0.52, 0.55])
    r = np.array([0.043, 0.043, 0.039, 0.035, 0.0335, 0.0335, 0.035, 0.0335, 0.028, 0.0235, 0.022]) * k
    arm = tube(SHR + t[:, None] * ARM_DIR, r, r * 0.95, K=10, pal=skin)
    w = smoothstep(0.29 - 0.05, 0.29 + 0.05, (arm.v - SHR) @ ARM_DIR)
    return arm.skin({ARMR: 1 - w, FORER: w})


def bare_arms(P, sleeve):
    """短袖露出來的手臂：從袖子裡面一點到手腕"""
    arm = split(arm_mesh(P.names['skin'], 1.1 if P.boy else 1.0), lambda v, n: (v - SHR) @ ARM_DIR - WRIST)[1]
    arm = split(arm, lambda v, n: (v - SHR) @ ARM_DIR - sleeve + 0.05)[0]
    P.add(arm, arm.mirror(SWAP))


def body(P, skin, boy=False):
    """脖子、手臂、腿、手，回傳頭的網格（臉）"""
    k = 1.1 if boy else 1.0
    head = head_mesh()
    P.add(head.copy().color(P.names['face']))
    for sx in (-1, 1):
        ear = tube(HC + np.array([[sx * 0.100, -0.012, 0.006], [sx * 0.112, -0.010, 0.012], [sx * 0.122, -0.006, 0.020]]),
                   [0.024, 0.027, 0.014], [0.010, 0.0105, 0.006], ref=(0, 1, 0.25), K=8, pal=skin)
        P.add(ear.rigid(HEAD))
    n = tube(np.array([[0, 1.43, 0.012], [0, 1.49, 0.006], [0, 1.54, -0.002], [0, 1.60, -0.008]]), [0.050 * k, 0.043 * k, 0.042 * k, 0.046 * k], K=12, pal=skin)
    P.add(n.skin({CHEST: 1 - smoothstep(1.49, 1.57, n.v[:, 1]), HEAD: smoothstep(1.49, 1.57, n.v[:, 1])}))
    # 腿：大腿到腳踝一整根，膝蓋附近兩根骨頭平滑過渡
    # 只做到大腿一半：再上面一定被褲子蓋住，做了蹲低時反而會穿出來
    y = [0.806, 0.798, 0.77, 0.72, 0.64, 0.56, 0.50, 0.45, 0.38, 0.31, 0.23, 0.15, 0.08, 0.04]
    r = np.array([0.045, 0.058, 0.0645, 0.0625, 0.057, 0.0515, 0.0495, 0.0465, 0.049, 0.0495, 0.043, 0.0345, 0.031, 0.031]) * k
    xoff = [-0.003, -0.003, -0.001, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    zoff = [0, 0, 0, 0, 0, -0.002, -0.004, 0.002, 0.008, 0.010, 0.007, 0.003, 0, 0]
    leg = tube(np.array([[HIPX + x, a, z] for a, x, z in zip(y, xoff, zoff)]), r * 1.04, r * 0.96, K=12, pal=skin)
    w = smoothstep(KNEE_Y + 0.06, KNEE_Y - 0.06, leg.v[:, 1])
    leg.skin({THIGHR: 1 - w, SHINR: w})
    P.add(leg, leg.mirror(SWAP))
    wrist = split(arm_mesh(skin, k), lambda v, n: (v - SHR) @ ARM_DIR - WRIST)[0]
    P.add(wrist, wrist.mirror(SWAP))
    P.add(hand_grip(skin), hand_open(skin))
    return head


def hand_frame(right):
    """手的座標：y 往手指／拍頭的方向，站直時跟前臂同方向"""
    d = ARM_DIR if right else ARM_DIR * vec(-1, 1, 1)
    z = vec(0, 0, 1.0)
    x = np.cross(d, z)
    return np.stack([x, d, z], 1)


_hand = {}


def hand_grip(pal):
    """握拍的右手：拳頭包住拍柄，食指和拇指貼在拍面底下"""
    if 'grip' not in _hand:
        def f(p):
            d = sd_ball(p, (0.004, -0.012, 0), (0.034, 0.044, 0.030))
            for k, y in enumerate((-0.034, -0.014, 0.006)):
                a, b, c, e = (0.028, y, 0.016), (0.002, y + 0.001, 0.034), (-0.030, y + 0.002, 0.018), (-0.030, y + 0.002, -0.008)
                g = np.minimum(np.minimum(sd_cone(p, a, b, 0.0115, 0.0115), sd_cone(p, b, c, 0.0115, 0.011)), sd_cone(p, c, e, 0.011, 0.009))
                d = smin(d, g, 0.005)
            d = smin(d, np.minimum(sd_cone(p, (-0.024, 0.020, 0.022), (-0.026, 0.044, 0.018), 0.011, 0.0095), sd_cone(p, (-0.026, 0.044, 0.018), (-0.016, 0.064, 0.013), 0.0095, 0.008)), 0.006)
            d = smin(d, np.minimum(sd_cone(p, (0.026, -0.010, -0.016), (0.022, 0.024, -0.021), 0.0135, 0.0105), sd_cone(p, (0.022, 0.024, -0.021), (0.008, 0.048, -0.017), 0.0105, 0.0085)), 0.007)
            return smin(d, sd_cone(p, (0.002, -0.030, 0), (0.002, -0.058, 0), 0.026, 0.0225), 0.012)
        _hand['grip'] = solid(f, (-0.06, -0.09, -0.05), (0.06, 0.08, 0.06), 0.0035, 520)
    p = _hand['grip'].copy().color(pal)
    return p.turn(hand_frame(True)).move(HAR).rigid(HANDR)


def hand_open(pal):
    """另一隻手：手指自然微彎，可以托著球"""
    if 'open' not in _hand:
        def f(p):
            d = sd_box(p, (0, -0.004, 0), (0.035, 0.040, 0.0135), 0.013)
            for k, x in enumerate((-0.027, -0.009, 0.009, 0.027)):
                ln = (0.88, 1.0, 1.04, 0.95)[k]
                a, b, c = (x * 0.96, 0.030, 0), (x * 1.06, 0.030 + 0.034 * ln, -0.007), (x * 1.08, 0.030 + 0.060 * ln, -0.022)
                d = smin(d, np.minimum(sd_cone(p, a, b, 0.0098, 0.0088), sd_cone(p, b, c, 0.0088, 0.0074)), 0.004)
            d = smin(d, np.minimum(sd_cone(p, (0.026, -0.024, -0.004), (0.050, 0.004, -0.013), 0.0125, 0.0105), sd_cone(p, (0.050, 0.004, -0.013), (0.054, 0.030, -0.021), 0.0105, 0.0085)), 0.007)
            return smin(d, sd_cone(p, (0, -0.036, 0), (0, -0.062, 0), 0.025, 0.0225), 0.014)
        _hand['open'] = solid(f, (-0.06, -0.09, -0.05), (0.075, 0.115, 0.04), 0.0035, 560)
    p = _hand['open'].copy().color(pal)
    return p.turn(hand_frame(False)).move(HAR * vec(-1, 1, 1)).rigid(HANDL)


FISTL = 31  # 左手握拳：另外一根骨頭，view3d.js 照姿勢決定張開的手和拳頭要顯示哪一個


def hand_fist(pal):
    """左手握拳：四根手指捲進手心，拇指壓在食指和中指外面"""
    if 'fist' not in _hand:
        def f(p):
            d = sd_box(p, (0.001, -0.006, -0.004), (0.034, 0.036, 0.0165), 0.014)
            for k, x in enumerate((-0.0275, -0.0092, 0.0092, 0.0275)):
                ln = (0.90, 1.0, 1.04, 0.96)[k]
                a, b, c, e = (x, 0.027, 0.000), (x * 1.02, 0.035 * ln, -0.038 * ln), (x * 1.0, 0.004, -0.050 * ln), (x * 0.96, -0.008, -0.030)
                g = np.minimum(np.minimum(sd_cone(p, a, b, 0.0122, 0.0118), sd_cone(p, b, c, 0.0118, 0.0108)), sd_cone(p, c, e, 0.0108, 0.0095))
                d = smin(d, g, 0.0035)
            th = np.minimum(sd_cone(p, (0.030, -0.028, -0.008), (0.045, -0.006, -0.033), 0.0140, 0.0122), sd_cone(p, (0.045, -0.006, -0.033), (0.014, 0.002, -0.062), 0.0118, 0.0098))
            d = smin(d, th, 0.005)
            return smin(d, sd_cone(p, (0, -0.036, 0), (0, -0.062, 0), 0.025, 0.0225), 0.014)
        _hand['fist'] = solid(f, (-0.06, -0.09, -0.085), (0.075, 0.07, 0.04), 0.0035, 560)
    p = _hand['fist'].copy().color(pal)
    return p.turn(hand_frame(False)).move(HAR * vec(-1, 1, 1)).rigid(FISTL)


def shoes(P, main, sole, k=1.0):
    def f(p):
        q = p - vec(HIPX, 0, 0)
        d = sd_ball(q, (0, 0.046, 0.026), (0.040 * k, 0.050, 0.050))
        d = smin(d, sd_ball(q, (0, 0.044, -0.040), (0.041 * k, 0.045, 0.085)), 0.03)
        d = smin(d, sd_ball(q, (0.002, 0.034, -0.118), (0.046 * k, 0.036, 0.062)), 0.03)
        d = smin(d, sd_cone(q, (0, 0.066, 0.010), (0, 0.108, 0.008), 0.043 * k, 0.040 * k), 0.018)
        # 鞋底：平的，比鞋面寬一點
        base = smax(sd_ball(q, (0, 0.010, -0.045), (0.049 * k, 0.060, 0.137)), np.abs(p[..., 1] - 0.013) - 0.013, 0.006)
        d = smin(smax(d, 0.004 - p[..., 1], 0.004), base, 0.004)
        return smax(d, p[..., 1] - 0.112, 0.003)
    s = solid(f, (HIPX - 0.08, -0.01, -0.21), (HIPX + 0.08, 0.13, 0.10), 0.005, 760, pal=main)
    s.rigid(FOOTR)
    up, low = split(s, lambda v, n: v[:, 1] - 0.0265 - 0.010 * smoothstep(-0.12, -0.175, v[:, 2]))
    low.color(sole)
    # 鞋帶
    lace = []
    for z in (-0.052, -0.068, -0.084):
        lace.append(stick(flat([(-0.021, -0.0028), (0.021, -0.0028), (0.021, 0.0028), (-0.021, 0.0028)], sole), s, (HIPX, 0.30, z), (1, 0, 0), (0, 0, -1), 0.0018, 0.008))
    for p in [up, low] + lace:
        P.add(p, p.mirror(SWAP))


def socks(P, pal, top=0.215):
    y = np.array([0.055, 0.09, 0.14, 0.18, top - 0.012, top, top - 0.004])
    r = np.array([0.0365, 0.036, 0.0385, 0.043, 0.0465, 0.0475, 0.043])
    s = tube(np.stack([np.full(7, HIPX), y, np.interp(y, [0.05, 0.15, 0.23], [0, 0.003, 0.007])], 1), r * 1.04, r * 0.98, K=12, cap0=None, cap1=None, pal=pal).rigid(SHINR)
    P.add(s, s.mirror(SWAP))


# ---------------- 衣服 ----------------
# 上衣的橫切面：(高度, 半寬, 前後半厚)。GIRL 是紮進裙子裡的樣子，GIRL_OUT 是放在短褲外面
GIRL = [(0.900, 0.156, 0.116), (0.945, 0.150, 0.112), (1.02, 0.140, 0.104), (1.10, 0.133, 0.098), (1.20, 0.142, 0.103), (1.30, 0.156, 0.112), (1.375, 0.164, 0.108),
        (1.43, 0.150, 0.090), (1.468, 0.110, 0.073), (1.495, 0.067, 0.060), (1.520, 0.058, 0.055)]
BOY = [(0.890, 0.198, 0.146), (0.945, 0.189, 0.139), (1.02, 0.162, 0.115), (1.10, 0.152, 0.107), (1.20, 0.160, 0.110), (1.30, 0.172, 0.117), (1.375, 0.180, 0.112),
       (1.43, 0.164, 0.094), (1.468, 0.119, 0.076), (1.495, 0.071, 0.062), (1.520, 0.061, 0.057)]


GIRL_OUT = [(0.885, 0.194, 0.146), (0.945, 0.184, 0.138), (1.02, 0.156, 0.115), (1.10, 0.137, 0.101)] + GIRL[4:]
GIRL = [(0.900, 0.140, 0.100), (0.945, 0.134, 0.097), (1.02, 0.129, 0.094), (1.06, 0.137, 0.101), (1.10, 0.137, 0.101)] + GIRL[4:]


def torso_fn(rows, grow=0.0, zc=0.004):
    R = np.array(rows)
    w, d = curve(R[:, 0], R[:, 1] + grow), curve(R[:, 0], R[:, 2] + grow)

    def f(p):
        a, b = w(p[..., 1]), d(p[..., 1])
        r = (np.abs(p[..., 0] / a) ** 2.35 + np.abs((p[..., 2] - zc) / b) ** 2.35) ** (1 / 2.35)
        return (r - 1) * np.minimum(a, b)
    return f


def arm_weight(v, near):
    """衣服上的點有多少跟著上臂動（右手邊；左手邊傳鏡射過的點）。near：這個點比較靠近袖子還是身體（離身體多遠減離袖子多遠）。
    袖子要整圈跟著手臂，舉手時袖口才不會扁掉、破掉；腋下和身體側面慢慢變少，舉手時衣服跟著被拉起來"""
    return smoothstep(-0.055, 0.055, (v - SHR) @ ARM_DIR) * smoothstep(-0.07, 0.035, near(v)) * (v[:, 0] > 0.09)


def hip_weight(y):
    """腰以下有多少跟著大腿動（其他跟著骨盆）"""
    return smoothstep(0.985, 0.80, y)


def shirt_skin(p, lo=0.97, hi=1.20, near=None):
    v = p.v
    r, l = (arm_weight(v, near), arm_weight(v * vec(-1, 1, 1), near)) if near else (np.zeros(len(v)), np.zeros(len(v)))  # 沒有 near：下襬，跟手臂無關
    sr, sl = (v - SHR) @ ARM_DIR, (v * vec(-1, 1, 1) - SHR) @ ARM_DIR
    er, el = smoothstep(0.24, 0.34, sr), smoothstep(0.24, 0.34, sl)
    c = smoothstep(lo, hi, v[:, 1])
    rest = np.clip(1 - r - l, 0, 1)
    leg, side = hip_weight(v[:, 1]), smoothstep(-0.09, 0.09, v[:, 0])  # 下襬跟褲子一樣有一點跟著大腿，蹲低時褲子才不會從衣服裡穿出來
    return p.skin({ARMR: r * (1 - er), FORER: r * er, ARML: l * (1 - el), FOREL: l * el, CHEST: rest * c, PELVIS: rest * (1 - c) * (1 - leg), THIGHR: rest * (1 - c) * leg * side, THIGHL: rest * (1 - c) * leg * (1 - side)})


def shirt(P, pal, rows, sleeve=0.145, r0=0.060, r1=0.068, hem=0.905, grow=0.0, tris=2600, folds=0.0022, cuffr=None):
    """上衣：身體和兩隻袖子融合成一塊。sleeve 是袖子多長（沿著手臂，公尺）"""
    tf = torso_fn(rows, grow)
    end = SHR + ARM_DIR * sleeve
    a = SHR + vec(-0.036, -0.006, 0)
    long = sleeve > 0.35
    if not long:
        bare_arms(P, sleeve)

    def tube_fn(q):
        if long:
            m = SHR + ARM_DIR * 0.27
            return np.minimum(sd_cone(q, a, m, r0 - 0.005, (r0 + r1) / 2), sd_cone(q, m, end + ARM_DIR * 0.03, (r0 + r1) / 2, r1))
        return sd_cone(q, a, end + ARM_DIR * 0.06, r0 - 0.005, r1 + (r1 - r0) * 0.4)

    def f(p):
        q = p.copy()
        q[..., 0] = np.abs(q[..., 0])
        t = smax(smax(tf(p), hem - p[..., 1], 0.006), p[..., 1] - 1.505, 0.004)
        s = tube_fn(q)
        if long:
            u = (q - SHR) @ ARM_DIR  # 袖口收窄
            s = smax(s, np.linalg.norm(q - SHR - u[..., None] * ARM_DIR, axis=-1) - (r1 - 0.42 * np.maximum(0, u - sleeve + 0.045)), 0.012)
        s = smax(s, (q - end) @ ARM_DIR, 0.004)
        d = smin(t, s, 0.030)
        if folds:  # 衣服的皺褶：腰側、腋下淡淡的斜紋
            y, x = p[..., 1], q[..., 0]
            side = smoothstep(0.05, 0.14, x)
            d = d + folds * side * np.sin((y * 1.0 + x * 0.55) * 95) * np.exp(-((y - 1.05) / 0.10) ** 2)
            d = d + folds * 0.45 * np.sin((y * 0.75 - x * 0.9) * 70) * np.exp(-(((y - 1.31) / 0.06) ** 2 + ((x - 0.15) / 0.05) ** 2))
            if long:
                u = (q - SHR) @ ARM_DIR
                d = d + folds * 1.3 * np.sin(u * 150) * np.exp(-((u - 0.28) / 0.055) ** 2) + folds * np.sin(u * 170) * np.exp(-((u - sleeve + 0.05) / 0.045) ** 2)
        return d
    lo, hi = (-0.48 if long else -0.36, hem - 0.02, -0.16), (0.48 if long else 0.36, 1.53, 0.17)
    s = solid(f, lo, hi, 0.0085, tris, pal, sym=True)
    return shirt_skin(s, near=lambda v: tf(v) - tube_fn(v)), f


def sleeve_ring(pal, at, r, width=0.014, thick=0.0035, bone=None):
    """袖口的滾邊：雙層的環，看得到袖子有厚度"""
    s = np.array([-width, -width, 0.0, 0.0015, 0.0, -0.004])
    rr = np.array([r - 0.002, r + thick, r + thick + 0.0008, r + thick * 0.4, r - thick * 0.8, r - thick * 2.2])
    p = tube(SHR + (at + s)[:, None] * ARM_DIR, rr, K=14, cap0=None, cap1=None, pal=pal)
    b = bone if bone is not None else (ARMR if at < 0.29 else FORER)
    return p.rigid(b)


def torso_ring(rows, grow, y, K=40, zc=0.004):
    """身體某個高度的一圈"""
    R = np.array(rows)
    a, b = float(curve(R[:, 0], R[:, 1] + grow)(y)), float(curve(R[:, 0], R[:, 2] + grow)(y))
    th = np.arange(K) / K * TAU
    c, s = np.sin(th), -np.cos(th)
    r = (np.abs(c / a) ** 2.35 + np.abs(s / b) ** 2.35) ** (-1 / 2.35)
    return np.stack([c * r, np.full(K, float(y)), s * r + zc], 1)


def hem_band(pal, rows, y0, y1, grow=0.0, out=0.004):
    """下襬的羅紋或滾邊"""
    rings = [torso_ring(rows, grow - 0.008, y0), torso_ring(rows, grow + out * 0.5, y0 - 0.001), torso_ring(rows, grow + out, (y0 + y1) / 2), torso_ring(rows, grow + out * 0.5, y1), torso_ring(rows, grow - 0.004, y1 + 0.002)]
    return shirt_skin(loft(rings, None, None, pal=pal))


def both(p):
    return [p, p.mirror(SWAP)]


def skirt(P, pal, dark, inner, top=1.035, hem=0.735, r0=(0.140, 0.104), r1=(0.238, 0.208), pleats=18, depth=0.030):
    """百褶裙：每一褶是一片寬的外面加一片窄的摺進去的（顏色比較深），下襬跟著兩條大腿張開"""
    R = 8

    def ring(a, s, out):  # a：角度，s：0 腰、1 下襬，out：在褶子的外側還是內側
        e = s ** 0.62
        k = 1 + depth * (1 if out else -1) * float(smoothstep(0.0, 0.35, s)) * (0.5 + 0.5 * s)
        return vec(math.sin(a) * lerp(r0[0], r1[0], e) * k, lerp(top, hem, s), -math.cos(a) * lerp(r0[1], r1[1], e) * k + 0.004)
    outer, fold = [], []
    for q in range(pleats):
        a0, a1, a2 = (TAU * (q + x) / pleats for x in (0, 0.80, 1.0))
        # 寬的那面：右邊壓在外面、左邊藏到隔壁褶子的下面
        for dst, (p0, o0), (p1, o1) in ((outer, (a0 - TAU / pleats * 0.10, 0), (a1, 1)), (fold, (a1, 1), (a2 - TAU / pleats * 0.10, 0))):
            v = np.array([[ring(lerp(p0, p1, t), k / (R - 1), 0) * (1 - t) + ring(lerp(p0, p1, t), k / (R - 1), 1) * t if o1 else
                           ring(lerp(p0, p1, t), k / (R - 1), 1) * (1 - t) + ring(lerp(p0, p1, t), k / (R - 1), 0) * t for t in (0, 0.5, 1)] for k in range(R)])
            idx = lambda i, j: i * 3 + j
            t = []
            for i in range(R - 1):
                for j in range(2):
                    t += [(idx(i, j), idx(i + 1, j), idx(i + 1, j + 1)), (idx(i, j), idx(i + 1, j + 1), idx(i, j + 1))]
            v = v.reshape(-1, 3)
            t = np.array(t)
            m = Part(v, t)
            if (m.n * (v - vec(0, 1.0, 0)) * vec(1, 0, 1)).sum() < 0:
                m = Part(v, t[:, ::-1].copy())
            dst.append(m)
    parts = [join(outer, pal), join(fold, dark)]
    lining = join(outer + fold, inner)
    lining = Part(lining.v - lining.n * 0.003, lining.t[:, ::-1].copy(), -lining.n, inner)
    lining.line = 0
    band = tube(np.array([[0, top - 0.012, 0.004], [0, top - 0.004, 0.004], [0, top + 0.012, 0.004], [0, top + 0.016, 0.004]]), np.array([r0[1], r0[1] + 0.004, r0[1] + 0.003, r0[1] - 0.006]),
                np.array([r0[0], r0[0] + 0.004, r0[0] + 0.003, r0[0] - 0.006]), K=28, cap0=None, cap1=None, pal=pal)
    for p in parts + [lining, band]:
        v = p.v
        s = np.clip((top - v[:, 1]) / (top - hem), 0, 1)
        leg = 0.80 * smoothstep(0.10, 0.95, s)
        side = smoothstep(-0.13, 0.13, v[:, 0])
        p.skin({PELVIS: 1 - leg, THIGHR: leg * side, THIGHL: leg * (1 - side)})
    P.add(parts, lining, band)
    return parts[0]


def shorts(P, pal, dark, hem=0.735, r=0.092, flare=0.014, tris=1100):
    """短褲：骨盆加兩條褲管"""
    def f(p):
        q = p.copy()
        q[..., 0] = np.abs(q[..., 0])
        d = sd_ball(p, (0, 0.965, 0.004), (0.156, 0.105, 0.116))
        leg = sd_cone(q, (HIPX * 0.84, 0.92, 0.002), (HIPX * 1.10, hem - 0.05, 0.0), r - 0.003, r + flare)
        d = smin(d, leg, 0.03)
        return smax(d, hem - p[..., 1], 0.003)
    s = solid(f, (-0.24, hem - 0.02, -0.15), (0.24, 1.09, 0.15), 0.0085, tris, pal, sym=True)

    def weights(p):
        v = p.v
        d = hip_weight(v[:, 1])
        side = smoothstep(-0.020, 0.020, v[:, 0])
        return p.skin({PELVIS: 1 - d, THIGHR: d * side, THIGHL: d * (1 - side)})
    weights(s)
    a, b = split(s, lambda v, n: -n[:, 1] - 0.80 + (v[:, 1] - hem) * 40)  # 褲管底下是暗的
    if a is not None:
        a.line = 0
        P.add(a.color(dark))
    P.add(b)
    return s


def collar(pal, r=(0.062, 0.058), gap=16, drop=0.030, tall=0.030, spread=0.030, y=1.492):
    """翻領：繞脖子一圈，前面開口、領尖往下"""
    n = 27
    th = np.radians(np.linspace(gap, 360 - gap, n))
    f = np.cos(th)  # 1 在前面、-1 在後面
    front = smoothstep(0.1, 0.95, f)
    rings = []
    for a, k in zip(th, front):
        d = vec(math.sin(a), 0, -math.cos(a))
        base = vec(d[0] * r[0], y - 0.012 * k, d[2] * r[1] + 0.004)
        top = base + d * 0.001 + vec(0, tall * (1 - 0.45 * k), 0)
        tip = base + d * (spread + 0.006 * k) + vec(0, -drop * (0.55 + 0.75 * k), 0)
        rings.append(np.array([base, top, top + d * 0.004, lerp(top, tip, 0.5) + d * 0.007 + vec(0, 0.003, 0), tip + d * 0.002, tip - d * 0.002 - vec(0, 0.001, 0), lerp(base, tip, 0.45) + d * 0.001]))
    return loft(rings, 'flat', 'flat', pal=pal).rigid(CHEST)


def neckband(pal, r=(0.0625, 0.0585), y=1.492, h=0.012, v_depth=0.0, thick=0.006, K=28):
    """圓領或 V 領的滾邊；v_depth 是 V 字往下多深"""
    th = np.arange(K) / K * TAU
    x, z = np.sin(th), -np.cos(th)
    f = np.clip(np.cos(th), 0, 1)
    dip = v_depth * np.clip(1 - np.abs(th - np.where(th > math.pi, TAU, 0)) / 0.95, 0, 1) if v_depth else 0.008 * f
    slope = 1 + 0.55 * dip / 0.05  # 越往下胸口越往前
    rings = []
    for a, b in ((-0.002, 0.0), (0.0, h * 0.6), (thick * 0.5, h), (thick, h * 0.6), (thick + 0.001, 0.0), (thick * 0.4, -0.003)):
        rings.append(np.stack([x * (r[0] + a), y + b - dip, z * (r[1] * slope + a) + 0.004], 1))
    rings.append(rings[0])
    return loft(rings, None, None, pal=pal).rigid(CHEST)


# ---------------- 頭髮 ----------------
HE = vec(0.1185, 0.1275, 0.1205)   # 頭髮貼著的橢球
HO = HC + vec(0, 0.002, 0.003)


def on_head(az, el, lift=0.0):
    a, e = np.radians(az), np.radians(el)
    d = np.stack(np.broadcast_arrays(np.cos(e) * np.sin(a), np.sin(e), -np.cos(e) * np.cos(a)), -1)
    return HO + d * (HE + np.asarray(lift)[..., None])


def drape(az0, el0, az1, drop, lift=(0.010, 0.020, 0.012), flare=0.0, N=9, bend=0.0, curl=0.0):
    """一束頭髮的路徑：從頭頂順著頭往下，過了頭最寬的地方就直直垂下去。
    az：方位角（0 前面、90 右邊、180 後面）　drop：髮尾離頭中心多高（公尺）
    lift：離頭皮多遠（髮根、中間、髮尾）　flare：垂下去的部分往外翹多少　curl：髮尾往旁邊勾（度）"""
    R = 0.122
    e0 = math.radians(el0)
    e1 = math.asin(np.clip(drop / HE[1], -1, 1)) if drop > 0 else 0.0
    A, B = R * (e0 - e1), max(0.0, -drop)
    t = np.linspace(0, 1, N)
    s = t * (A + B)
    lf = np.interp(t, [0, 0.5, 1], lift)
    az = az0 + (az1 - az0) * t ** 0.8 + bend * np.sin(np.pi * t) + curl * t ** 4
    pts, outs = [], []
    for sk, l, a in zip(s, lf, az):
        if sk <= A or B == 0:
            p = on_head(a, math.degrees(e0 - sk / R), l)
            o = unit(p - HO)
        else:
            k = (sk - A) / B
            p = on_head(a, 0.0, l + flare * k ** 1.6) + vec(0, -(sk - A), 0)
            o = unit((p - HO) * vec(1, 0, 1))
        pts.append(p); outs.append(o)
    return np.array(pts), np.array(outs)


def shine(v, jitter=0.0):
    """光澤帶的位置：頂點在頭上的仰角（0～1），view3d.js 在固定的高度畫一圈亮帶"""
    d = v - HO
    el = np.degrees(np.arctan2(d[:, 1] / HE[1], np.hypot(d[:, 0] / HE[0], d[:, 2] / HE[2])))
    return np.clip((el + 90) / 180 + jitter, 0, 1)


class Hair:
    """收集一頂頭髮：髮束、頭皮那層、後面的長髮"""

    def __init__(self, P, front, back, seed=1):
        self.P, self.front, self.back, self.rng, self.list = P, front, back, np.random.default_rng(seed), []

    def put(self, p, bone=HEAD, jitter=0.0):
        p.u = shine(p.v, jitter)
        self.list.append(p.rigid(bone) if bone is not None else p)
        return p

    def lock(self, az0, el0, az1, drop, w=0.024, th=0.010, pal=None, K=6, root=0.6, fat=0.42, bone=HEAD, **kw):
        pts, outs = drape(az0, el0, az1, drop, **kw)
        j = float(self.rng.uniform(-0.018, 0.018))
        return self.put(strand(pts, w, th, outs, self.front if pal is None else pal, K=K, root=root, fat=fat), bone, j)

    def spike(self, az, el, L, w=0.030, th=0.018, pal=None, up=0.0, side=0.0, sink=0.012, K=8, bone=HEAD):
        """從頭皮往外長的一撮刺。up：尖端往上翹多少、side：往旁邊彎多少（公尺）"""
        p0 = on_head(az, el, -sink)
        d = unit(p0 - HO)
        right = unit(np.cross([0, 1.0, 0], d))
        t = np.linspace(0, 1, 7)[:, None]
        pts = p0 + d * L * t + vec(0, 1, 0) * up * t ** 2 + right * side * t ** 2
        o = unit(np.cross(right, d))
        return self.put(strand(pts, w, th, np.tile(-o, (7, 1)), self.front if pal is None else pal, K=K, root=1.0, fat=0.02), bone, float(self.rng.uniform(-0.03, 0.03)))

    def cap(self, line, lift=0.007, pal=None, K=40, R=9):
        """貼著頭皮的那一層；line 是髮際線：[(方位角, 仰角)...]"""
        az = np.arange(K) / K * 360
        L = np.array(sorted(line + [(a + 360, e) for a, e in line] + [(a - 360, e) for a, e in line]))
        low = np.interp(az, L[:, 0], L[:, 1])
        rings = [on_head(az, 90 - (90 - low) * (k / R) ** 0.9, lift * (1 - 0.55 * (k / R) ** 4)) for k in range(1, R + 1)]
        edge = on_head(az, low, -0.004)
        return self.put(loft([on_head(az, np.full(K, 88.0), lift)] + rings + [edge], 'round', None, pal=self.front if pal is None else pal))

    def nape(self, pal=None, out=0.004):
        """頭皮那層以下、到脖子的後腦。低頭的時候頭髮跟著頭翻起來，從背後看才不會露出一大塊沒有頭髮的皮膚。
        前緣在耳朵後面，直直往下到脖子：從正面看不到，從側面看也不會像鬍子"""
        def behind(v, n):
            q = v - HC
            edge = q[:, 2] - lerp(-0.016, 0.034, smoothstep(-0.062, -0.030, q[:, 1]))  # 耳朵的高度要退到耳朵後面
            return np.minimum(edge, np.minimum(0.004 - q[:, 1], q[:, 1] + 0.126))

        p = split(head_mesh(), behind)[0]
        p.v = p.v + p.n * (out * smoothstep(0, 0.010, behind(p.v, p.n)) - 0.001)[:, None]  # 邊緣貼回皮膚
        return self.put(p.color(self.back if pal is None else pal))

    def curtain(self, az0, az1, drop, lift=0.012, th=0.014, flare=0.0, top=62, cols=19, N=10, pal=None, zig=0.0, teeth=6):
        """後面整片的長髮：有厚度的一片，下緣可以是鋸齒"""
        rings = []
        for k in range(cols):
            s = k / (cols - 1)
            az = lerp(az0, az1, s)
            edge = math.sin(math.pi * s) ** 0.35 if 0 < s < 1 else 0.0
            z = zig * abs(((s * teeth) % 1) * 2 - 1)
            pts, outs = drape(az, top, az, drop + z, lift=(0.004, lift, lift), flare=flare, N=N)
            thick = th * (0.25 + 0.75 * edge)
            rings.append(np.concatenate([pts, (pts - outs * thick)[::-1]]))
        return self.put(loft(rings, 'round', 'round', pal=self.back if pal is None else pal))

    def done(self):
        self.P.add(*self.list)


def star_shape(R, r, n=5):
    a = np.arange(n * 2) * math.pi / n + math.pi / 2
    q = np.where(np.arange(n * 2) % 2, r, R)
    return np.stack([np.cos(a) * q, np.sin(a) * q], 1)


def slab(outline, depth, pal, bevel=0.0):
    """平面外框長出厚度（正面朝 +z）"""
    o = np.asarray(outline, float)
    c = o.mean(0)
    ring = lambda k, z: np.column_stack([c + (o - c) * k, np.full(len(o), z)])
    return loft([ring(1 - bevel, 0), ring(1, depth * 0.35), ring(1 - bevel, depth)], 'flat', 'flat', pal=pal)


def place(part, pos, normal, up=(0, 1, 0)):
    """把正面朝 +z 的東西放到 pos，正面轉向 normal"""
    z = unit(np.asarray(normal, float))
    x = unit(np.cross(np.asarray(up, float), z))
    return part.turn(np.stack([x, np.cross(z, x), z], 1)).move(pos)
