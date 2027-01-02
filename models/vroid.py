"""人物的底模：臉、脖子、手、腳用 VRoid 專案公開的兩個底模（女生 Base_Female.vrm、男生 Base_Male.vrm，檔案裡寫的授權是 CC0），轉成遊戲的骨架。

底模跟遊戲用同一套座標（y 朝上、臉朝 -z、右手是 +x），但比例是動漫的：腿長、身體短、肩膀窄，站著兩手平舉。
這裡把它擺成遊戲的站姿（手臂往下 55 度、手心朝前），每個關節對到 people.py 的位置，骨頭也換成遊戲的那 15 根，
所以 index.html 的每個動作、view3d.js 的骨架都能直接用。衣服底下的身體不會輸出，只留看得到的脖子、手臂、腿。
底模檔案不放進 repo：放在 models/.cache/，或用 R11_VROID 指定放在哪個資料夾。
"""
import io
import json
import os
import struct
import zipfile

from people import *

# 兩個底模。S：放大多少　sho：肩關節離中線多遠（people.py 是 0.19，成年男生的寬度，高中生要窄一點）
# ys：底模這幾個關節的高度（腳底、腳踝、膝蓋、大腿根、骨盆、肩膀、脖子、頭）　dx：身體兩側往外移多少（高度、公尺），肩膀要剛好到 sho，腰和屁股少一點
# dz：脖子往前後移多少，才接得上頭　head：頭的關節
KINDS = {
    'F': dict(file='Base_Female.vrm', S=1.131, sho=0.152, ys=[0, 0.1029, 0.5176, 0.8698, 0.9097, 1.2731, 1.3154, 1.3876], x0=0.1089,
              dx=([0.80, 0.91, 1.05, 1.18, 1.2731, 1.32, 1.36], [0.012, 0.012, 0.010, 0.016, None, 0.010, 0.0]), dz=-0.008, head=(0, 1.3876, 0.008)),
    'M': dict(file='Base_Male.vrm', S=1.025, sho=0.170, ys=[0, 0.1213, 0.5769, 0.9643, 1.0083, 1.4046, 1.4563, 1.5454], x0=0.1483,
              dx=([0.89, 1.01, 1.16, 1.31, 1.4046, 1.46, 1.52], [0.012, 0.012, 0.010, 0.014, None, 0.012, 0.0]), dz=0.0075, head=(0, 1.5454, -0.0063)),
}
UPPER, FORE, PALM = 0.265, 0.235, 0.06  # 肩膀到手肘、手肘到手腕、手腕到手掌中心：加起來跟 people.py 的手臂一樣長
SHR2, ELR2, WRR2 = np.zeros(3), np.zeros(3), np.zeros(3)  # 右肩、右手肘、右手腕，use() 會填
PALM_DIR = vec(ARM_DIR[1], -ARM_DIR[0], 0)  # 站直時右手心朝哪裡：往身體（自然垂下的樣子）
# 多出來的骨頭，view3d.js 的 poseBones 會算：
#   TW 前臂中段（手腕轉的角度的一半）、WR 手腕（轉到底，方向還是跟前臂一樣）：手腕轉很多時，前臂才不會像糖果紙一樣扭細
#   HB 左手的手背（張開的手和拳頭只顯示一隻，手腕要一直接著）　SW 袖子（跟著上臂擺，但不跟著自轉）
TWR, TWL, WRR, WRL, HBL, SWR, SWL = range(32, 39)
SK0, SKN = 39, 12  # 裙子：腰下面一圈

CT = {5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


class Vrm:
    """讀 VRM（glTF 二進位）：網格、骨頭、貼圖、表情。只讀資料"""

    def __init__(self, path):
        b = open(path, 'rb').read()
        if b[:2] == b'PK':  # 下載下來是 zip
            z = zipfile.ZipFile(io.BytesIO(b))
            b = z.read(next(n for n in z.namelist() if n.lower().endswith('.vrm')))
        n = struct.unpack('<I', b[12:16])[0]
        self.g, self.b = json.loads(b[20:20 + n]), b[28 + n:]
        N = self.g['nodes']
        self.parent = {c: i for i, x in enumerate(N) for c in x.get('children', [])}
        self.names = [x.get('name', '') for x in N]
        self.cache = {}
        assert self.g['extensions']['VRM']['meta']['licenseName'] == 'CC0', '這個檔案不是 CC0，不能用'
        self.tag = next(x['name'] for x in self.g['images'])[:3]  # 貼圖的名稱前面都有：F00 女生、M00 男生

    def acc(self, i):
        a = self.g['accessors'][i]
        k, dt, n = NC[a['type']], np.dtype(CT[a['componentType']]), a['count']
        out = np.zeros((n, k), dt)
        if 'bufferView' in a:
            v = self.g['bufferViews'][a['bufferView']]
            out = np.ndarray((n, k), dt, self.b, v.get('byteOffset', 0) + a.get('byteOffset', 0), (v.get('byteStride', dt.itemsize * k), dt.itemsize)).copy()
        if 'sparse' in a:
            q, c = a['sparse'], a['sparse']['count']
            at = lambda s: self.g['bufferViews'][s['bufferView']].get('byteOffset', 0) + s.get('byteOffset', 0)
            ix = np.frombuffer(self.b, CT[q['indices']['componentType']], c, at(q['indices']))
            out[ix] = np.frombuffer(self.b, dt, c * k, at(q['values'])).reshape(c, k)
        return out[:, 0] if k == 1 else out

    def world(self, i):
        if i not in self.cache:
            n, M = self.g['nodes'][i], np.eye(4)
            x, y, z, w = n.get('rotation', (0, 0, 0, 1))
            M[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]) * np.array(n.get('scale', (1, 1, 1)))
            M[:3, 3] = n.get('translation', (0, 0, 0))
            self.cache[i] = self.world(self.parent[i]) @ M if i in self.parent else M
        return self.cache[i]

    def joint(self, name):
        return self.world(self.names.index('J_Bip_' + name))[:3, 3]

    def image(self, name):
        from PIL import Image
        im = next(x for x in self.g['images'] if x.get('name') == name)
        v = self.g['bufferViews'][im['bufferView']]
        o = v.get('byteOffset', 0)
        return Image.open(io.BytesIO(self.b[o:o + v['byteLength']])).convert('RGBA')

    def mesh(self, material, k=0):
        """第 k 塊用這個材質的網格：{ v, n, uv, t, w（骨頭名稱 → 權重）, morph（表情名稱 → 位移） }"""
        for node in self.g['nodes']:
            if 'mesh' not in node:
                continue
            m, sk = self.g['meshes'][node['mesh']], self.g['skins'][node['skin']]
            for p in m['primitives']:
                if material not in self.g['materials'][p['material']]['name']:
                    continue
                if k:
                    k -= 1
                    continue
                A = p['attributes']
                t = self.acc(p['indices']).reshape(-1, 3).astype(int)
                used, inv = np.unique(t, return_inverse=True)
                get = lambda key: self.acc(A[key])[used].astype(float)
                j, w, W = self.acc(A['JOINTS_0'])[used], get('WEIGHTS_0'), {}
                for q in range(4):
                    for b in np.unique(j[:, q]):
                        x = np.where(j[:, q] == b, w[:, q], 0)
                        if x.any():
                            name = self.names[sk['joints'][b]].replace('J_Bip_', '')
                            W[name] = W.get(name, 0) + x
                names = m.get('extras', {}).get('targetNames') or p.get('extras', {}).get('targetNames') or []
                morph = {n.split('Fcl_')[-1]: self.acc(q['POSITION'])[used].astype(float) for n, q in zip(names, p.get('targets', []))}
                return {'v': get('POSITION'), 'n': get('NORMAL'), 'uv': get('TEXCOORD_0'), 't': inv.reshape(-1, 3), 'w': W, 'morph': morph}
        raise KeyError(material)


_vrm, KIND = {}, 'F'


def vrm(kind=None):
    """底模：沒有指定就是這個角色用的那一個"""
    k = kind or KIND
    if k not in _vrm:
        here = os.path.dirname(os.path.abspath(__file__))
        V = _vrm[k] = Vrm(os.path.join(os.environ.get('R11_VROID') or os.environ.get('R11_MODEL_CACHE') or os.path.join(here, '.cache'), KINDS[k]['file']))
        d = KINDS[k]
        V.S, V.dz, V.head, V.ankle = d['S'], d['dz'], vec(*d['head']), d['ys'][1]
        # 高度：底模的關節 → people.py 的關節，中間平滑過渡
        V.ys = curve(d['ys'], [0, 0.100, 0.50, 0.895, 0.94, 1.44, 1.497, 1.584])
        V.dx = curve(d['dx'][0], [d['sho'] - d['x0'] * d['S'] if x is None else x for x in d['dx'][1]])
    return _vrm[k]


def use(kind):
    """這個角色用哪一個底模（'F' 女生、'M' 男生）。build.py 每個角色各開一個程序，所以在角色的第一行選好就可以"""
    global KIND
    KIND = kind
    SHR2[:] = vec(KINDS[kind]['sho'], 1.44, 0)  # 直接改陣列的內容，其他檔案 import 的才會一起變
    ELR2[:], WRR2[:] = SHR2 + ARM_DIR * UPPER, SHR2 + ARM_DIR * (UPPER + FORE)


use('F')


# ---------------- 底模的站姿 → 遊戲的站姿 ----------------
def torso_map(v, kind=None):
    V = vrm(kind)
    x, y, z = v.T
    top = V.head[1]
    up = np.where(y > top, 1.584 + (y - top) * V.S, V.ys(y))
    side, back = V.dx(y) * smoothstep(0.02, 0.10, np.abs(x)), V.dz * smoothstep(top - 0.1876, top - 0.0276, y)
    return np.stack([x * V.S + np.sign(x) * side, up, z * V.S + back], 1)


def seg_map(a0, b0, a1, b1, girth):
    """一段手腳：a0→b0 對到 a1→b1，長度照兩端、粗細放大 girth"""
    a0, b0, a1, b1 = (np.asarray(q, float) for q in (a0, b0, a1, b1))
    L0, L1 = np.linalg.norm(b0 - a0), np.linalg.norm(b1 - a1)
    d0, d1 = (b0 - a0) / L0, (b1 - a1) / L1
    R = rot_to(d0, d1)

    def f(v):
        t = (v - a0) @ d0
        return a1 + (v - a0 - t[:, None] * d0) @ R.T * girth + (t * L1 / L0)[:, None] * d1
    return f


def side_of(name):
    return 1 if name.startswith('R_') else -1 if name.startswith('L_') else 0


class Stand:
    """每根底模的骨頭怎麼搬到遊戲的站姿。head：頭放大多少（以頭的關節為中心）　kind：別的底模的衣服也可以穿（長褲只有男生的有）"""

    def __init__(self, head=1.18, kind=None):
        self.kind = kind or KIND
        V = self.V = vrm(self.kind)
        J, S, self.head, self.maps = V.joint, V.S, head, {}
        for s, c in ((1, 'R_'), (-1, 'L_')):
            m, j = vec(s, 1, 1), lambda n: J(c + n)
            self.maps[c + 'UpperArm'] = seg_map(j('UpperArm'), j('LowerArm'), SHR2 * m, ELR2 * m, S)
            self.maps[c + 'LowerArm'] = seg_map(j('LowerArm'), j('Hand'), ELR2 * m, WRR2 * m, S)
            knee, ank, hip = vec(HIPX * s, 0.50, 0), vec(HIPX * s, 0.100, 0.0), vec(HIPX * s, 0.895, 0)
            self.maps[c + 'UpperLeg'] = seg_map(j('UpperLeg'), j('LowerLeg'), hip, knee, S)
            self.maps[c + 'LowerLeg'] = seg_map(j('LowerLeg'), j('Foot'), knee, ank, S)
            self.maps[c + 'Foot'] = self.maps[c + 'ToeBase'] = (lambda f0, f1: lambda v: f1 + (v - f0) * vec(S, 0.100 / V.ankle, S))(j('Foot'), ank)
        hand = lambda s: (lambda o, w, R: lambda v: w + (v - o) @ R.T * S)(J(('R_' if s > 0 else 'L_') + 'Hand'), WRR2 * vec(s, 1, 1), rot((0, 0, 1), -55 * s))
        for s, c in ((1, 'R_'), (-1, 'L_')):
            for n in V.names:
                n = n.replace('J_Bip_', '')
                if n.startswith(c) and (n == c + 'Hand' or any(f in n for f in FINGERS + ('Thumb',))):
                    self.maps[n] = hand(s)
        for n in ('C_Head', 'J_Adj_L_FaceEye', 'J_Adj_R_FaceEye'):
            self.maps[n] = self.head_map

    def head_map(self, v):
        return vec(0, 1.584, 0.001) + (v - self.V.head) * self.head

    def torso(self, v):
        return torso_map(v, self.kind)

    def move(self, v, w, torso=None):
        out, torso = np.zeros_like(v), torso or self.torso
        for name, k in w.items():
            out += self.maps.get(name, torso)(v) * k[:, None]
        return out

    def __call__(self, m, torso=None):
        """整塊網格搬過去，法線照曲面重算（接縫兩邊的頂點合在一起算，才不會看到一條線）"""
        v = self.move(m['v'], m['w'], torso)
        return dict(m, v=v, n=seam_normals(v, m['t'], m['v'], m['n']))


def seam_normals(v, t, v0, n0):
    """新的法線：同一個位置的頂點（貼圖接縫）用同一個法線；本來就分開的（法線差很多，例如衣服的正反面）不合併"""
    key = np.concatenate([np.round(v0 * 20000), np.round(n0 * 2)], 1).astype(int)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    n = np.zeros((inv.max() + 1, 3))
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    for k in range(3):
        np.add.at(n, inv[t[:, k]], fn)
    n = unit(n)[inv]
    bad = np.linalg.norm(n, axis=1) < 0.5
    n[bad] = n0[bad]
    return n


def weights(m, v, sleeve=False, fist=False, waist=(0.97, 1.20)):
    """底模的骨頭 → 遊戲的骨頭。v 是搬好的位置；sleeve：上臂的部分跟著袖子的骨頭（不自轉）；waist：從哪個高度開始換成跟著胸口"""
    W = {}

    def put(b, w):
        W[b] = W.get(b, 0) + w
    low = smoothstep(*waist, v[:, 1])
    for name, w in m['w'].items():
        r = side_of(name) > 0
        if name.endswith('UpperArm'):
            put((SWR if r else SWL) if sleeve else (ARMR if r else ARML), w)
        elif name.endswith(('LowerArm', 'Hand')) or any(f in name for f in FINGERS + ('Thumb',)):
            s = vec(1 if r else -1, 1, 1)
            t = np.clip(((v - ELR2 * s) @ (ARM_DIR * s)) / FORE, 0, 1)
            h = smoothstep(0.84, 0.985, t)
            put(FORER if r else FOREL, w * np.clip(1 - 2 * t, 0, 1))
            put(TWR if r else TWL, w * (1 - np.abs(2 * t - 1)) * (1 - h))
            put(WRR if r else WRL, w * np.clip(2 * t - 1, 0, 1) * (1 - h))
            put(HANDR if r else HBL, w * h)
        elif name.endswith('UpperLeg'):
            put(THIGHR if r else THIGHL, w)
        elif name.endswith('LowerLeg'):
            put(SHINR if r else SHINL, w)
        elif name.endswith(('Foot', 'ToeBase')):
            put(FOOTR if r else FOOTL, w)
        elif name in ('C_Head', 'J_Adj_L_FaceEye', 'J_Adj_R_FaceEye'):
            put(HEAD, w)
        elif name == 'C_Neck':
            k = smoothstep(1.455, 1.575, v[:, 1])
            put(HEAD, w * k)
            put(CHEST, w * (1 - k))
        else:
            put(CHEST, w * low)
            put(PELVIS, w * (1 - low))
    return W


def faces(m, mask):
    """只留這些三角形"""
    used, inv = np.unique(m['t'][mask], return_inverse=True)
    return dict(m, v=m['v'][used], n=m['n'][used], uv=m['uv'][used], t=inv.reshape(-1, 3), w={k: w[used] for k, w in m['w'].items()}, morph={k: d[used] for k, d in m['morph'].items()})


def keep(m, mask):
    """只留三個角都符合的三角形"""
    return faces(m, mask[m['t']].all(1))


def cut(m, d):
    """切齊：d 是每個頂點離切面多遠，小於 0 的那一邊留下，跨過切面的三角形切開（只用 keep 的話，切口會跟著網格一高一低）"""
    t, inside, new, E, T = m['t'], d < 0, {}, [], []
    n = inside[t].sum(1)

    def mid(a, b):
        key = (min(a, b), max(a, b))
        if key not in new:
            new[key] = len(d) + len(E)
            E.append((*key, d[key[0]] / (d[key[0]] - d[key[1]])))
        return new[key]
    for tri in t[(n == 1) | (n == 2)]:
        one = inside[tri].sum() == 1
        a, b, c = np.roll(tri, -int(np.where(inside[tri] == one)[0][0]))  # a 是自己在一邊的那個頂點
        ab, ac = mid(a, b), mid(a, c)
        T += [(a, ab, ac)] if one else [(ab, b, c), (ab, c, ac)]
    i, j, k = (np.array([e[q] for e in E]) for q in range(3))
    more = lambda x: np.concatenate([x, x[i] + (x[j] - x[i]) * k.reshape((-1,) + (1,) * (x.ndim - 1))]) if E else x
    m = dict(m, v=more(m['v']), n=more(m['n']), uv=more(m['uv']), t=np.concatenate([t[n == 3], np.array(T, int).reshape(-1, 3)]), w={q: more(x) for q, x in m['w'].items()}, morph={q: more(x) for q, x in m['morph'].items()})
    return faces(m, np.ones(len(m['t']), bool))


def part(m, pal, bones=None, line=1.0, uv=True):
    """搬好的網格 → Part"""
    p = Part(m['v'], m['t'], m['n'], pal)
    if np.isscalar(bones):
        p.rigid(bones)
    else:
        p.skin(weights(m, m['v']) if bones is None else bones)
    p.line = line
    if uv:
        p.uv = m['uv'].copy()
    return p


def slim(m, tris):
    """減面：法線和骨頭的權重用原本最近的頂點的（沒有貼圖的部分才能用）"""
    from scipy.spatial import cKDTree
    v, t = reduce(m['v'], m['t'], tris)
    i = cKDTree(m['v']).query(v)[1]
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    ok = (fn * m['n'][i[t]].sum(1)).sum(1)
    t = np.where((ok < 0)[:, None], t[:, ::-1], t)
    return dict(m, v=v, t=t, n=m['n'][i], uv=m['uv'][i], w={k: w[i] for k, w in m['w'].items()}, morph={})


def overlap(m, d, by=0.005, grow=1.02):
    """開口那一圈往 d 的方向伸長一點、撐大一點，蓋住前臂的末端：兩塊網格的頂點對不齊，才不會有裂縫"""
    e = np.sort(np.concatenate([m['t'][:, [0, 1]], m['t'][:, [1, 2]], m['t'][:, [2, 0]]]), 1)
    q, c = np.unique(e, axis=0, return_counts=True)
    rim = np.unique(q[c == 1])
    v = m['v'].copy()
    o = v[rim].mean(0)
    v[rim] = o + (v[rim] - o) * grow + unit(np.asarray(d, float)) * by
    return dict(m, v=v)


# ---------------- 手 ----------------
FINGERS = ('Index', 'Middle', 'Ring', 'Little')
GRIP = 38  # 握拍時拍柄跟手掌（前臂）差幾度：拍柄斜斜穿過手心
# 三種手勢：四根手指的三個關節各彎幾度、手指張開幾度、拇指三個關節（往手心壓, 往其他手指靠, 繞著自己轉）
HANDS = {
    'grip': (dict(Index=(38, 42, 20), Middle=(62, 78, 38), Ring=(74, 84, 42), Little=(82, 84, 42)), 2, ((34, 6, 30), (10, 22, 0), (4, 26, 0))),
    'open': (dict(Index=(10, 16, 10), Middle=(15, 22, 13), Ring=(20, 26, 15), Little=(24, 28, 16)), 4, ((12, -4, 12), (4, 6, 0), (2, 10, 0))),
    'fist': (dict(Index=(80, 96, 58), Middle=(84, 98, 60), Ring=(87, 98, 60), Little=(90, 96, 58)), 0, ((40, 4, 40), (16, 34, 0), (6, 44, 0))),
}


def hand(kind, side, stand):
    """一隻手：在底模的姿勢（手平舉、手心朝下）先把手指彎好，再整隻搬到遊戲的站姿"""
    curl, spread, thumb = HANDS[kind]
    c = 'R_' if side > 0 else 'L_'
    m = vrm().mesh('Body_00_SKIN', 2)
    m = keep(m, m['v'][:, 0] * side > 0)
    J, M, one = (lambda n: vrm().joint(c + n)), {}, np.eye(4)

    def at(p, R):
        A = np.eye(4)
        A[:3, :3], A[:3, 3] = R, p - R @ p
        return A
    for f in FINGERS:
        acc = one
        for k in range(3):
            R = rot((0, 0, 1), -side * curl[f][k])  # 手心朝下：往手心彎是繞著 z 轉
            if k == 0:
                R = rot((0, 1, 0), side * spread * {'Index': 1, 'Middle': 0.25, 'Ring': -0.45, 'Little': -1.1}[f]) @ R
            acc = acc @ at(J(f + str(k + 1)), R)
            M[c + f + str(k + 1)] = acc
    acc = one
    for k in range(3):
        a = unit(J(f'Thumb{k + 2}') - J(f'Thumb{k + 1}')) if k < 2 else unit(J('Thumb3') - J('Thumb2'))
        down, close, roll = thumb[k]
        R = rot((0, 1, 0), -side * close) @ rot(np.cross(a, [0, 1, 0]), -down) @ rot(a, side * roll)
        acc = acc @ at(J(f'Thumb{k + 1}'), R)
        M[c + f'Thumb{k + 1}'] = acc
    v = np.zeros_like(m['v'])
    for name, w in m['w'].items():
        A = M.get(name, one)
        v += (m['v'] @ A[:3, :3].T + A[:3, 3]) * w[:, None]
    m = dict(m, n=seam_normals(v, m['t'], m['v'], m['n']), v0=m['v'])
    out = stand.maps[c + 'Hand']
    return dict(m, v=out(v), n=unit(out(v + m['n']) - out(v)))


def grip_frame():
    """握拍的右手：拍柄中間（遊戲裡手的位置）、拍柄的方向、手心的方向"""
    d = math.radians(GRIP)
    out = vec(-PALM_DIR[0], -PALM_DIR[1], 0)
    thumb = np.cross(ARM_DIR, PALM_DIR)  # 拇指那一側
    y = ARM_DIR * math.cos(d) + thumb * math.sin(d)
    return WRR2 + ARM_DIR * 0.050 + PALM_DIR * 0.024 + thumb * 0.002 + y * 0.010, y, PALM_DIR  # 手握在拍柄偏下面一點，尾端才不會露出一大截
