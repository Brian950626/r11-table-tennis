"""建模的小工具：放樣、髮束、融合曲面、照曲線切開換顏色、環境遮蔽。

座標跟遊戲一樣：公尺、y 朝上。人物用「自己的視角」建模：+x 右手邊、-z 臉朝的方向、地板 y = 0。
Blender（bpy）負責減面、文字外框轉網格、光線追蹤；其餘是 numpy。
"""
import math
import numpy as np
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from scipy.interpolate import PchipInterpolator
from skimage.measure import marching_cubes

TAU = math.pi * 2


def vec(*a):
    return np.array(a, dtype=float)


def unit(a):
    a = np.asarray(a, dtype=float)
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def smoothstep(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def curve(xs, ys):
    """通過這些點的平滑曲線（不會過衝），xs 要由小到大"""
    f = PchipInterpolator(np.asarray(xs, float), np.asarray(ys, float), extrapolate=False)
    lo, hi, a, b = xs[0], xs[-1], ys[0], ys[-1]

    def g(x):
        x = np.asarray(x, dtype=float)
        return np.where(x <= lo, a, np.where(x >= hi, b, f(np.clip(x, lo, hi))))
    return g


def rot_to(axis_from, axis_to):
    """把一個方向轉到另一個方向的旋轉矩陣"""
    a, b = unit(axis_from), unit(axis_to)
    v, c = np.cross(a, b), float(np.dot(a, b))
    if c < -0.9999:
        p = unit(np.cross(a, [1, 0, 0] if abs(a[0]) < 0.9 else [0, 1, 0]))
        return 2 * np.outer(p, p) - np.eye(3)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k / (1 + c)


def rot(axis, deg):
    a, t = unit(axis), math.radians(deg)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(t) * k + (1 - math.cos(t)) * k @ k


# ---------------- 網格 ----------------
class Part:
    """一塊網格。pal：調色盤第幾格　u：頭髮的光澤位置等用途　bone、wt：最多 4 根骨頭和權重"""

    def __init__(self, v, t, n=None, pal=0, u=0.0):
        self.v = np.asarray(v, dtype=float).reshape(-1, 3)
        self.t = np.asarray(t, dtype=int).reshape(-1, 3)
        self.n = vertex_normals(self.v, self.t) if n is None else unit(np.asarray(n, dtype=float).reshape(-1, 3))
        self.pal = pal
        self.u = np.full(len(self.v), float(u)) if np.isscalar(u) else np.asarray(u, dtype=float)
        self.ao = np.ones(len(self.v))
        self.bone = np.zeros((len(self.v), 4), dtype=int)
        self.wt = np.zeros((len(self.v), 4))
        self.wt[:, 0] = 1
        self.line = 1.0  # 外框線的粗細（0 = 不畫外框），也可以每個頂點不一樣
        self.uv = None   # 貼圖座標（0～1，左上角是 0），沒有貼圖的不用

    def copy(self):
        p = Part(self.v.copy(), self.t.copy(), self.n.copy(), self.pal, self.u.copy())
        p.ao, p.bone, p.wt, p.line = self.ao.copy(), self.bone.copy(), self.wt.copy(), np.copy(self.line) if np.ndim(self.line) else self.line
        p.uv = None if self.uv is None else self.uv.copy()
        return p

    def move(self, x, y=None, z=None):
        self.v = self.v + (np.asarray(x, float) if y is None else vec(x, y, z))
        return self

    def turn(self, m):
        m = np.asarray(m, float)
        self.v, self.n = self.v @ m.T, unit(self.n @ m.T)
        return self

    def scale(self, x, y=None, z=None):
        s = vec(x, x, x) if y is None else vec(x, y, z)
        self.v, self.n = self.v * s, unit(self.n / s)
        return self

    def mirror(self, swap=None):
        """左右翻面（x 變號）；swap 是左右骨頭的對照表"""
        p = self.copy()
        p.v[:, 0] *= -1
        p.n[:, 0] *= -1
        p.t = p.t[:, ::-1].copy()
        if swap:
            p.bone = np.vectorize(lambda b: swap.get(int(b), int(b)))(p.bone)
        return p

    def rigid(self, bone):
        self.bone[:] = 0
        self.wt[:] = 0
        self.bone[:, 0], self.wt[:, 0] = bone, 1
        return self

    def skin(self, weights):
        """weights：{骨頭: 每個頂點的權重}，取最大的 4 根再正規化"""
        ids = list(weights)
        w = np.stack([np.broadcast_to(np.asarray(weights[k], float), len(self.v)) for k in ids], 1)
        w = np.maximum(w, 0)
        order = np.argsort(-w, axis=1)[:, :4]
        self.bone[:], self.wt[:] = 0, 0
        k = order.shape[1]
        self.bone[:, :k] = np.array(ids)[order]
        self.wt[:, :k] = np.take_along_axis(w, order, 1)
        self.wt /= np.maximum(self.wt.sum(1, keepdims=True), 1e-9)
        self.bone[self.wt <= 0] = 0
        return self

    def color(self, pal):
        self.pal = pal
        return self

    def outline(self, k):
        self.line = k
        return self


def vertex_normals(v, t):
    n = np.zeros_like(v)
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    for k in range(3):
        np.add.at(n, t[:, k], fn)
    return unit(n)


def join(parts, pal=None):
    """併成一塊（要同一個顏色、同樣的外框）"""
    off, vs, ts, ns, us, aos, bs, ws = 0, [], [], [], [], [], [], []
    for p in parts:
        vs.append(p.v); ts.append(p.t + off); ns.append(p.n); us.append(p.u); aos.append(p.ao); bs.append(p.bone); ws.append(p.wt)
        off += len(p.v)
    q = Part(np.concatenate(vs), np.concatenate(ts), np.concatenate(ns), parts[0].pal if pal is None else pal, np.concatenate(us))
    q.ao, q.bone, q.wt, q.line = np.concatenate(aos), np.concatenate(bs), np.concatenate(ws), parts[0].line
    if any(p.uv is not None for p in parts):
        q.uv = np.concatenate([np.zeros((len(p.v), 2)) if p.uv is None else p.uv for p in parts])
    return q


def outward(v, t):
    """三角形一律朝外（用有號體積判斷）"""
    vol = np.einsum('ij,ij->i', v[t[:, 0]], np.cross(v[t[:, 1]], v[t[:, 2]])).sum()
    return t if vol >= 0 else t[:, ::-1].copy()


def loft(rings, cap0='round', cap1='round', pal=0, u=None, flip=None):
    """一圈一圈接起來。cap：'round' 平滑封口、'flat' 平面封口、None 不封"""
    rings = [np.asarray(r, float) for r in rings]
    R, K = len(rings), len(rings[0])
    v = np.concatenate(rings)
    i, j = np.meshgrid(np.arange(R - 1), np.arange(K), indexing='ij')
    a, b = (i * K + j).ravel(), (i * K + (j + 1) % K).ravel()
    c, d = a + K, b + K
    t = np.concatenate([np.stack([a, b, d], 1), np.stack([a, d, c], 1)])
    uu = np.zeros(len(v)) if u is None else np.repeat(np.asarray(u, float), K)
    side = Part(v, t, pal=pal, u=uu)
    extra = []
    for end, cap in ((0, cap0), (R - 1, cap1)):
        if not cap:
            continue
        ring = rings[end]
        fan = np.array([[K, (q + 1) % K, q] if end == 0 else [K, q, (q + 1) % K] for q in range(K)])
        if cap == 'flat':
            extra.append(Part(np.vstack([ring, ring.mean(0)]), fan, pal=pal, u=uu[end * K]))
        else:
            base = end * K
            idx = np.where(fan == K, len(side.v), base + fan)
            side = Part(np.vstack([side.v, ring.mean(0)]), np.vstack([side.t, idx]), pal=pal, u=np.append(side.u, uu[end * K]))
    allv = np.concatenate([side.v] + [e.v for e in extra])
    off, ts = len(side.v), [side.t]
    for e in extra:
        ts.append(e.t + off)
        off += len(e.v)
    vol_t = np.concatenate(ts)
    s = np.einsum('ij,ij->i', allv[vol_t[:, 0]] - allv.mean(0), np.cross(allv[vol_t[:, 1]] - allv.mean(0), allv[vol_t[:, 2]] - allv.mean(0))).sum()
    if (s < 0) if flip is None else flip:
        side = Part(side.v, side.t[:, ::-1].copy(), pal=pal, u=side.u)
        extra = [Part(e.v, e.t[:, ::-1].copy(), pal=pal, u=e.u) for e in extra]
    return join([side] + extra) if extra else side


def frames(path, ref):
    """沿著路徑的座標：切線、外側（ref 垂直於切線的部分）、側邊"""
    path = np.asarray(path, float)
    tan = unit(np.gradient(path, axis=0))
    ref = np.broadcast_to(np.asarray(ref, float), path.shape)
    out = unit(ref - tan * np.einsum('ij,ij->i', ref, tan)[:, None])
    return tan, out, np.cross(tan, out)


def tube(path, ra, rb=None, ref=(0, 0, 1), K=10, n=2.0, cap0='round', cap1='round', pal=0, u=None, phase=0.0):
    """沿路徑的管子。ra：往 ref 方向的半徑，rb：側邊的半徑，n：截面的方圓程度（2 是橢圓，越大越方）"""
    path = np.asarray(path, float)
    rb = ra if rb is None else rb
    ra, rb = np.broadcast_to(ra, len(path)), np.broadcast_to(rb, len(path))
    _, out, side = frames(path, ref)
    th = np.arange(K) / K * TAU + phase
    c, s = np.cos(th), np.sin(th)
    c, s = np.sign(c) * np.abs(c) ** (2 / n), np.sign(s) * np.abs(s) ** (2 / n)
    rings = [path[k] + np.outer(c * ra[k], out[k]) + np.outer(s * rb[k], side[k]) for k in range(len(path))]
    return loft(rings, cap0, cap1, pal, u)


def bezier(pts, n):
    """貝茲曲線（點數不限）取 n 個點"""
    pts = np.asarray(pts, float)
    t = np.linspace(0, 1, n)[:, None]
    m = len(pts) - 1
    return sum(math.comb(m, k) * (1 - t) ** (m - k) * t ** k * pts[k] for k in range(m + 1))


def spline(pts, n):
    """通過每個點的平滑曲線，照弧長取 n 個點"""
    pts = np.asarray(pts, float)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    f = PchipInterpolator(d, pts)
    return f(np.linspace(0, d[-1], n))


def strand(path, w, th, out, pal=0, u=None, K=6, tip=0.0, root=0.55, fat=0.4):
    """一束頭髮：截面像鏡片（外側鼓、裡面平），尾端收成尖的。
    w、th：最寬、最厚的地方的一半（公尺）　root：髮根有多寬（比例）　fat：最寬的地方在哪裡（0 髮根～1 髮尾）"""
    path = np.asarray(path, float)
    N = len(path)
    s = np.linspace(0, 1, N)
    prof = np.where(s < fat, lerp(root, 1.0, smoothstep(0, fat, s)), 1 - (1 - tip) * (np.maximum(s - fat, 0) / (1 - fat)) ** 1.7)
    prof = np.maximum(prof, 0.02)
    _, o, side = frames(path, out)
    shape = {4: [(1, 0), (0, 1), (-1, 0), (0, -0.55)],
             6: [(1, 0), (0.5, 0.86), (-0.5, 0.86), (-1, 0), (-0.5, -0.45), (0.5, -0.45)],
             8: [(1, 0), (0.68, 0.7), (0, 1), (-0.68, 0.7), (-1, 0), (-0.6, -0.42), (0, -0.55), (0.6, -0.42)]}[K]
    w, th = np.broadcast_to(w, N), np.broadcast_to(th, N)
    rings = [path[k] + sum_cols(shape, side[k] * w[k] * prof[k], o[k] * th[k] * prof[k]) for k in range(N)]
    return loft(rings, 'round', 'round', pal, u)


def sum_cols(shape, a, b):
    q = np.asarray(shape, float)
    return q[:, :1] * a + q[:, 1:] * b


# ---------------- 融合曲面（距離函數）：衣服、手、鞋子這種要連成一塊的東西 ----------------
def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def sd_ball(p, c, r):
    """橢球（r 可以是三個半徑）"""
    r = np.broadcast_to(np.asarray(r, float), 3)
    q = p - np.asarray(c, float)
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.maximum(np.linalg.norm(q / (r * r), axis=-1), 1e-9)
    return k0 * (k0 - 1) / k1


def sd_cone(p, a, b, ra, rb):
    """兩頭半徑不同的膠囊"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    t = np.clip(((p - a) @ ab) / max(float(ab @ ab), 1e-12), 0, 1)
    return np.linalg.norm(p - a - t[..., None] * ab, axis=-1) - (ra + (rb - ra) * t)


def sd_box(p, c, half, r=0.0, m=None):
    q = p - np.asarray(c, float)
    if m is not None:
        q = q @ np.asarray(m, float)
    d = np.abs(q) - (np.asarray(half, float) - r)
    return np.linalg.norm(np.maximum(d, 0), axis=-1) + np.minimum(d.max(-1), 0) - r


def grad(f, v, e=5e-4):
    g = np.stack([f(v + d) - f(v - d) for d in np.eye(3) * e], -1)
    return g / (2 * e)


def snap(f, v, steps=3):
    """把頂點推到曲面上"""
    for _ in range(steps):
        g = grad(f, v)
        v = v - g * (f(v) / np.maximum((g * g).sum(-1), 0.05))[:, None]
    return v


def reduce(v, t, tris, sym=False):
    """Blender 的減面"""
    if len(t) <= tris:
        return v, t
    me = bpy.data.meshes.new('r')
    me.from_pydata([tuple(q) for q in v], [], [tuple(int(k) for k in q) for q in t])
    ob = bpy.data.objects.new('r', me)
    bpy.context.collection.objects.link(ob)
    m = ob.modifiers.new('d', 'DECIMATE')
    m.ratio = tris / len(t)
    if sym:
        m.use_symmetry, m.symmetry_axis = True, 'X'
    dg = bpy.context.evaluated_depsgraph_get()
    out = ob.evaluated_get(dg).to_mesh()
    out.calc_loop_triangles()
    nv = np.empty(len(out.vertices) * 3)
    out.vertices.foreach_get('co', nv)
    nt = np.empty(len(out.loop_triangles) * 3, dtype=np.int32)
    out.loop_triangles.foreach_get('vertices', nt)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    return nv.reshape(-1, 3), nt.reshape(-1, 3).astype(int)


def solid(f, lo, hi, step, tris, pal=0, sym=False):
    """距離函數 → 網格：先切成細格子找出曲面，再減面、推回曲面上，法線直接用曲面的梯度"""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    if sym:  # 左右對稱：格子也要對稱
        n = int(math.ceil(max(-lo[0], hi[0]) / step))
        xs = (np.arange(-n, n) + 0.5) * step
    else:
        xs = np.arange(lo[0], hi[0] + step, step)
    ys, zs = np.arange(lo[1], hi[1] + step, step), np.arange(lo[2], hi[2] + step, step)
    d = f(np.stack(np.meshgrid(xs, ys, zs, indexing='ij'), -1).reshape(-1, 3)).reshape(len(xs), len(ys), len(zs))
    v, t, _, _ = marching_cubes(d, 0.0, spacing=(step, step, step))
    v = v + vec(xs[0], ys[0], zs[0])
    v = snap(f, v, 3)
    t = t.astype(int)
    v, t = reduce(v, t, tris, sym)
    v = snap(f, v, 2)
    t = drop_thin(v, outward(v, t))
    return Part(v, t, grad(f, v), pal)


def drop_thin(v, t):
    a = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)
    return t[a > 1e-12]


# ---------------- 照曲線切開：一塊網格分成兩種顏色，邊界是乾淨的線 ----------------
def split(part, fn):
    """fn(頂點, 法線) > 0 的一半和 < 0 的一半，回傳 (正, 負)；邊界上的三角形會切開"""
    d = np.asarray(fn(part.v, part.n), float)
    d = np.where(np.abs(d) < 1e-7, 1e-7, d)
    v, n, u, ao, bone, wt = [list(x) for x in (part.v, part.n, part.u, part.ao, part.bone, part.wt)]
    lined, uv, line = np.ndim(part.line) > 0, list(np.zeros((len(part.v), 2)) if part.uv is None else part.uv), list(np.broadcast_to(part.line, len(part.v)))
    cut, sides = {}, {1: [], -1: []}

    def mid(a, b):
        key = (a, b) if a < b else (b, a)
        if key not in cut:
            a, b = key
            k = d[a] / (d[a] - d[b])
            v.append(lerp(part.v[a], part.v[b], k)); n.append(unit(lerp(part.n[a], part.n[b], k)))
            u.append(lerp(part.u[a], part.u[b], k)); ao.append(lerp(part.ao[a], part.ao[b], k))
            uv.append(lerp(uv[a], uv[b], k)); line.append(line[a] if k < 0.5 else line[b])
            w = {}
            for q, r in ((a, 1 - k), (b, k)):
                for bb, ww in zip(part.bone[q], part.wt[q]):
                    if ww > 0:
                        w[int(bb)] = w.get(int(bb), 0) + ww * r
            top = sorted(w.items(), key=lambda x: -x[1])[:4]
            tot = sum(x[1] for x in top)
            bone.append(np.array([x[0] for x in top] + [0] * (4 - len(top)))); wt.append(np.array([x[1] / tot for x in top] + [0.0] * (4 - len(top))))
            cut[key] = len(v) - 1
        return cut[key]

    for tri in part.t:
        s = [1 if d[q] > 0 else -1 for q in tri]
        if s[0] == s[1] == s[2]:
            sides[s[0]].append(tuple(tri))
            continue
        k = next(q for q in range(3) if s[q] != s[(q + 1) % 3] and s[q] != s[(q + 2) % 3])  # 單獨在一邊的那個角
        a, b, c = tri[k], tri[(k + 1) % 3], tri[(k + 2) % 3]
        ab, ac = mid(a, b), mid(a, c)
        sides[s[k]].append((a, ab, ac))
        sides[-s[k]] += [(ab, b, c), (ab, c, ac)]
    V, N, U, A, B, Wt, T, L = (np.array(x) for x in (v, n, u, ao, bone, wt, uv, line))
    out = []
    for s in (1, -1):
        t = np.array(sides[s], dtype=int).reshape(-1, 3)
        used, inv = np.unique(t, return_inverse=True)
        q = Part(V[used], inv.reshape(-1, 3), N[used], part.pal, U[used]) if len(t) else None
        if q is not None:
            q.ao, q.bone, q.wt, q.line = A[used], B[used], Wt[used], L[used] if lined else part.line
            q.uv = None if part.uv is None else T[used]
        out.append(q)
    return out


def paint(part, fn, pal):
    """fn > 0 的地方換成另一個顏色，回傳一串網格"""
    a, b = split(part, fn)
    out = []
    if a is not None:
        out.append(a.color(pal))
    if b is not None:
        out.append(b)
    return out


# ---------------- 文字和平面圖形：Blender 的文字、曲線轉成網格，再貼到曲面上 ----------------
_fonts = {}


def text(s, size, font, res=3):
    """平面文字（xy 平面、正面朝 +z、置中），size 是字高（公尺）"""
    if font not in _fonts:
        _fonts[font] = bpy.data.fonts.load(font)
    cu = bpy.data.curves.new('t', 'FONT')
    cu.body, cu.font, cu.size, cu.resolution_u = s, _fonts[font], 1.0, res
    ob = bpy.data.objects.new('t', cu)
    bpy.context.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    me.calc_loop_triangles()
    v = np.array([q.co[:] for q in me.vertices])
    t = np.array([q.vertices[:] for q in me.loop_triangles], dtype=int)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.curves.remove(cu)
    lo, hi = v.min(0), v.max(0)
    v = (v - (lo + hi) / 2) * (size / (hi[1] - lo[1]))
    a = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])[:, 2]
    t[a < 0] = t[a < 0][:, ::-1]
    return Part(v, t, np.tile([0, 0, 1.0], (len(v), 1)))


def flat(outline, pal=0):
    """平面圖形（xy 平面、正面朝 +z），outline 是逆時針的外框點"""
    from mathutils.geometry import tessellate_polygon
    pts = [Vector((float(x), float(y), 0)) for x, y in outline]
    t = np.array(tessellate_polygon([pts]), dtype=int)
    v = np.array([q[:] for q in pts])
    a = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])[:, 2]
    t[a < 0] = t[a < 0][:, ::-1]
    return Part(v, t, np.tile([0, 0, 1.0], (len(v), 1)), pal)


def dice(part, step):
    """把大三角形切小，貼到彎的曲面上才不會有稜角"""
    v, t = part.v, part.t
    for _ in range(6):
        e = np.stack([np.linalg.norm(v[t[:, k]] - v[t[:, (k + 1) % 3]], axis=1) for k in range(3)], 1)
        if e.max() <= step:
            break
        verts, cut, nt = list(v), {}, []

        def mid(a, b):
            key = (min(a, b), max(a, b))
            if key not in cut:
                cut[key] = len(verts)
                verts.append((v[a] + v[b]) / 2)
            return cut[key]
        long = {(min(a, b), max(a, b)) for tri in t for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])) if np.linalg.norm(v[a] - v[b]) > step}
        for tri in t:
            m = [mid(tri[k], tri[(k + 1) % 3]) if (min(tri[k], tri[(k + 1) % 3]), max(tri[k], tri[(k + 1) % 3])) in long else None for k in range(3)]
            a, b, c = tri
            cnt = sum(x is not None for x in m)
            if cnt == 0:
                nt.append((a, b, c))
            elif cnt == 3:
                nt += [(a, m[0], m[2]), (m[0], b, m[1]), (m[2], m[1], c), (m[0], m[1], m[2])]
            elif cnt == 1:
                k = next(q for q in range(3) if m[q] is not None)
                p0, p1, p2 = tri[k], tri[(k + 1) % 3], tri[(k + 2) % 3]
                nt += [(p0, m[k], p2), (m[k], p1, p2)]
            else:
                k = next(q for q in range(3) if m[q] is None)
                p0, p1, p2 = tri[k], tri[(k + 1) % 3], tri[(k + 2) % 3]
                q1, q2 = m[(k + 1) % 3], m[(k + 2) % 3]
                nt += [(p0, p1, q1), (p0, q1, q2), (q2, q1, p2)]
        v, t = np.array(verts), np.array(nt, dtype=int)
    return Part(v, t, np.tile(part.n[0], (len(v), 1)), part.pal)


def stick(part, target, origin, right, up, lift=0.0015, step=0.02):
    """把平面圖形投影貼到曲面上：origin 是貼的位置，right、up 是圖形的右邊和上面，從外面往裡面射線找表面"""
    part = dice(part, step)
    right, up = unit(np.asarray(right, float)), unit(np.asarray(up, float))
    out = np.cross(right, up)
    tree = BVHTree.FromPolygons([tuple(q) for q in target.v], [tuple(int(k) for k in q) for q in target.t])
    v = np.asarray(origin, float) + part.v[:, :1] * right + part.v[:, 1:2] * up
    nv, nn, keep = v.copy(), np.tile(out, (len(v), 1)), np.zeros(len(v), bool)
    bone, wt = np.zeros((len(v), 4), int), np.zeros((len(v), 4))
    for k, q in enumerate(v):
        loc, nor, idx, _ = tree.ray_cast(Vector(q + out * 0.4), Vector(-out))
        if loc is None:
            continue
        tri = target.t[idx]
        a, b, c = target.v[tri]
        loc = np.array(loc)
        w = np.array([np.linalg.norm(np.cross(b - loc, c - loc)), np.linalg.norm(np.cross(c - loc, a - loc)), np.linalg.norm(np.cross(a - loc, b - loc))])
        w /= max(w.sum(), 1e-12)
        nn[k] = unit((target.n[tri] * w[:, None]).sum(0))
        nv[k], keep[k] = loc + nn[k] * lift, True
        mix = {}  # 骨頭的權重照三個角的比例混合，身體彎的時候才會一直貼著
        for c3, r in zip(tri, w):
            for b3, ww in zip(target.bone[c3], target.wt[c3]):
                if ww > 0:
                    mix[int(b3)] = mix.get(int(b3), 0) + ww * r
        top = sorted(mix.items(), key=lambda x: -x[1])[:4]
        bone[k, :len(top)], wt[k, :len(top)] = [x[0] for x in top], [x[1] / sum(q[1] for q in top) for x in top]
    t = part.t[keep[part.t].all(1)]
    q = Part(nv, t, nn, part.pal)
    q.bone, q.wt, q.line = bone, wt, 0.0
    return q


# ---------------- 環境遮蔽：每個頂點往外射一圈光線，看被擋住多少 ----------------
def occlusion(parts, dist=0.3, rays=40, extra=(), lift=0.002, power=1.0):
    allp = list(parts) + list(extra)
    vs, ts, off = [], [], 0
    for p in allp:
        vs.append(p.v); ts.append(p.t + off)
        off += len(p.v)
    tree = BVHTree.FromPolygons([tuple(q) for q in np.concatenate(vs)], [tuple(int(k) for k in q) for q in np.concatenate(ts)])
    k = np.arange(rays) + 0.5
    ph, rr = k * 2.399963, np.sqrt(k / rays)
    local = np.stack([rr * np.cos(ph), rr * np.sin(ph), np.sqrt(np.maximum(0, 1 - rr * rr))], 1)
    for p in parts:
        ao = np.empty(len(p.v))
        a = np.where(np.abs(p.n[:, :1]) < 0.8, [[1.0, 0, 0]], [[0, 1.0, 0]])
        tx = unit(np.cross(p.n, a))
        ty = np.cross(p.n, tx)
        for q in range(len(p.v)):
            o = Vector(p.v[q] + p.n[q] * lift)
            dirs = local[:, :1] * tx[q] + local[:, 1:2] * ty[q] + local[:, 2:] * p.n[q]
            hit = 0.0
            for d in dirs:
                r = tree.ray_cast(o, Vector(d), dist)
                if r[0] is not None:
                    hit += 1 - (r[3] / dist) ** 1.0 * 0.8
            ao[q] = 1 - hit / rays
        p.ao = np.clip(ao, 0, 1) ** power
    return parts
