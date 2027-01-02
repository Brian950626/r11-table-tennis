"""人物共用的東西：骨架、調色盤、會飄的骨頭鏈，還有幾個做配件的小工具。

骨架跟 index.html 的 playerPose() 一樣長，站直、手臂往下張開（rest pose）。骨頭的順序要跟 view3d.js 的 BONES 一致。
身體和臉從底模來（vroid.py、drawn.py），頭髮、衣服、每個人的樣子在 locks.py、tops.py、outfit.py、cast.py。
"""
from shapes import *

BONES = ['pelvis', 'chest', 'head', 'armL', 'foreL', 'handL', 'armR', 'foreR', 'handR',
         'thighL', 'shinL', 'footL', 'thighR', 'shinR', 'footR']
PELVIS, CHEST, HEAD, ARML, FOREL, HANDL, ARMR, FORER, HANDR, THIGHL, SHINL, FOOTL, THIGHR, SHINR, FOOTR = range(15)
SWAP = {ARML: ARMR, ARMR: ARML, FOREL: FORER, FORER: FOREL, HANDL: HANDR, HANDR: HANDL,
        THIGHL: THIGHR, THIGHR: THIGHL, SHINL: SHINR, SHINR: SHINL, FOOTL: FOOTR, FOOTR: FOOTL}
CHAIN0 = 15  # 之後的骨頭是會飄的東西（馬尾、圍巾、尾巴），每個造型自己定，最多 16 根
FISTL = 31  # 左手握拳：另外一根骨頭，view3d.js 照姿勢決定張開的手和拳頭要顯示哪一個

# 站直時的關節位置（公尺）。右手邊是 +x
HIP, SC, NECK = vec(0, 0.94, 0), vec(0, 1.44, 0), vec(0, 1.51, 0)
HIPX, SHX = 0.10, 0.19
KNEE_Y, ANKLE_Y = 0.50, 0.07
ARM_DIR = vec(math.cos(math.radians(55)), -math.sin(math.radians(55)), 0)  # 右手臂往外往下 55 度
SHR = vec(SHX, 1.44, 0)
ELR, HAR = SHR + ARM_DIR * 0.29, SHR + ARM_DIR * 0.56
HC = vec(0, 1.695, -0.02)  # 頭的中心

# 材質：0 布、1 皮膚、2 頭髮（有光澤帶）、3 亮面（鞋子、球拍、金屬）、4 不打光、6 不畫（調色盤用來藏起另一個號碼）、7 臉、8 眼睛和睫毛。5 沒有用
CLOTH, SKIN, HAIR, SHINY, PLAIN, _, HIDDEN, FACE2, EYES = range(9)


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


# ---------------- 配件 ----------------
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
