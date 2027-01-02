"""新人物的頭髮：一片一片寬扁、互相疊著的髮束，順著真的頭形往下長，髮尾收尖。

位置用 (az, q) 表示：az 是方位角（0 正前面、90 右邊、180 後面），q 是從髮旋往下多遠（0 髮旋、1 頭最寬的地方、再往下每 0.1 是 1 公分，垂下來的頭髮）。
"""
from drawn import *


class Skull:
    """頭皮的表面：從頭的中心往每個方向量到最外面（臉、後腦、髮際線那層），再抹平"""

    def __init__(self, stand):
        V = vrm()
        vs, ts, off = [], [], 0
        for mat, k in (('Face_00_SKIN', 0), ('Body_00_SKIN', 3), ('HairBack', 0)):
            m = V.mesh(mat, k)
            vs.append(stand.head_map(m['v'])); ts.append(m['t'] + off)
            off += len(m['v'])
        v, t = np.concatenate(vs), np.concatenate(ts)
        self.tree = BVHTree.FromPolygons([tuple(q) for q in v], [tuple(int(k) for k in q) for q in t])
        self.c = stand.head_map(np.array([V.head + vec(0, 0.1094, 0.005)]))[0]
        self.top = float(v[:, 1].max())
        self.az, self.el = np.arange(0, 360, 6.0), np.arange(-60, 91, 5.0)
        R = np.empty((len(self.az), len(self.el)))
        for i, a in enumerate(self.az):
            for j, e in enumerate(self.el):
                d = self.ray(a, e)
                hit = self.tree.ray_cast(Vector(self.c + d * 0.5), Vector(-d))
                R[i, j] = np.nan if hit[0] is None else np.linalg.norm(np.array(hit[0]) - self.c)
        for j in range(len(self.el)):  # 下巴底下沒有頭：用上面一圈的
            bad = np.isnan(R[:, j])
            R[bad, j] = np.nanmean(R[:, j]) if (~bad).any() else 0.1
        from scipy.ndimage import gaussian_filter
        self.R = gaussian_filter(np.concatenate([R, R, R]), (1.3, 1.1), mode='nearest')[len(R):2 * len(R)]

    @staticmethod
    def ray(az, el):
        a, e = np.radians(az), np.radians(el)
        return np.stack(np.broadcast_arrays(np.cos(e) * np.sin(a), np.sin(e), -np.cos(e) * np.cos(a)), -1)

    def r(self, az, el):
        i = (np.asarray(az, float) % 360) / 6.0
        j = np.clip((np.asarray(el, float) + 60) / 5.0, 0, len(self.el) - 1.0001)
        i0, j0 = np.floor(i).astype(int), np.floor(j).astype(int)
        fi, fj = i - i0, j - j0
        g = lambda a, b: self.R[a % len(self.az), np.minimum(b, len(self.el) - 1)]
        return (g(i0, j0) * (1 - fi) + g(i0 + 1, j0) * fi) * (1 - fj) + (g(i0, j0 + 1) * (1 - fi) + g(i0 + 1, j0 + 1) * fi) * fj

    def at(self, az, el, lift=0.0):
        """頭皮上的點，往外多 lift 公尺"""
        return self.c + self.ray(az, el) * (self.r(az, el) + np.asarray(lift, float))[..., None]

    EL0 = -4.0

    def neck(self, az, y):
        """耳朵以下貼著後頸的半徑（離頭的中心線）：水平往中間量"""
        if not hasattr(self, 'N'):
            self.ny = np.arange(self.c[1] + 0.02, self.c[1] - 0.24, -0.01)
            N = np.full((len(self.az), len(self.ny)), np.nan)
            for i, a in enumerate(self.az):
                d = self.ray(a, 0)
                for j, h in enumerate(self.ny):
                    o = vec(0, h, self.c[2])
                    hit = self.tree.ray_cast(Vector(o + d * 0.5), Vector(-d))
                    if hit[0] is not None:
                        N[i, j] = max(0.02, float((np.array(hit[0]) - o) @ d))
            for i in range(len(N)):  # 量不到的（下巴底下）用上面一格的
                for j in range(1, N.shape[1]):
                    if np.isnan(N[i, j]):
                        N[i, j] = N[i, j - 1]
            from scipy.ndimage import gaussian_filter
            self.N = gaussian_filter(np.concatenate([N, N, N]), (1.2, 1.0), mode='nearest')[len(N):2 * len(N)]
        i, j = (np.asarray(az, float) % 360) / 6.0, np.clip((self.ny[0] - np.asarray(y, float)) / 0.01, 0, len(self.ny) - 1.0001)
        i0, j0 = np.floor(i).astype(int), np.floor(j).astype(int)
        fi, fj, g = i - i0, j - j0, lambda a, b: self.N[a % len(self.az), np.minimum(b, len(self.ny) - 1)]
        return (g(i0, j0) * (1 - fi) + g(i0 + 1, j0) * fi) * (1 - fj) + (g(i0, j0 + 1) * (1 - fi) + g(i0 + 1, j0 + 1) * fi) * fj

    def fall(self, az, q, lift=0.0, pull=0.0, hug=False):
        """(az, q) → (位置, 往外的方向)。q > 1 是離開頭皮、垂下來的部分；pull：每往下 10 公分往裡面收多少（公尺）；hug：不垂下來，貼著後頸"""
        az, q, lift, pull = (np.asarray(x, float) for x in np.broadcast_arrays(az, q, lift, pull))
        el = 90 - (90 - self.EL0) * np.clip(q, 0, 1)
        p = self.at(az, el, 0.0)
        e = 2.0
        tu = self.at(az, np.minimum(el + e, 90)) - self.at(az, el - e)
        a = np.radians(az)
        side = np.stack([np.cos(a), np.zeros_like(a), np.sin(a)], -1)
        n = unit(np.cross(side, tu))
        n = np.where((n * (p - self.c)).sum(-1, keepdims=True) < 0, -n, n)
        flat_ = unit(np.stack([np.sin(a), np.zeros_like(a), -np.cos(a)], -1))
        down = np.maximum(q - 1, 0)
        k = smoothstep(0.0, 0.5, down)[..., None]
        n = unit(n * (1 - k) + flat_ * k)
        if hug:
            y = p[..., 1] - 0.1 * down
            r = self.neck(az, y)
            slope = (self.neck(az, y + 0.01) - self.neck(az, y - 0.01)) / 0.02
            m = unit(flat_ - vec(0, 1, 0) * slope[..., None])
            k = smoothstep(0.0, 0.25, down)[..., None]
            n = unit(n * (1 - k) + m * k)
            low = np.stack([np.zeros_like(y), y, np.full_like(y, self.c[2])], -1) + flat_ * r[..., None]
            return p * (1 - k) + low * k - vec(0, 0.1, 0) * (down[..., None] * (1 - k)) + n * lift[..., None], n
        p = p + n * lift[..., None] - vec(0, 0.1, 0) * down[..., None] - flat_ * (pull * down)[..., None]
        return p, n


def strand_picture(w=128, h=256, seed=5, n=46, deep=0.10, tint=None):
    """一束頭髮的貼圖：細細的髮絲，兩邊和髮根暗一點。上面是髮根。tint：（亮面, 暗面）的顏色，髮絲往暗面的顏色變深，淺色的頭髮才不會灰灰的"""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w]
    x, y = (x + 0.5) / w, (y + 0.5) / h
    k = np.ones((h, w))
    for _ in range(n):  # 每一條髮絲：粗細、深淺、長度都不一樣
        c, s, d = rng.uniform(0, 1), rng.uniform(0.004, 0.020), rng.uniform(-1, 0.45)
        c = c + rng.uniform(-0.04, 0.04) * (y - 0.5) + 0.01 * np.sin(y * rng.uniform(2, 5) + rng.uniform(0, 6))
        a, b = rng.uniform(-0.3, 0.45), rng.uniform(0.6, 1.3)
        k += deep * d * np.exp(-((x - c) / s) ** 2) * smoothstep(a - 0.12, a + 0.12, y) * (1 - smoothstep(b - 0.15, b + 0.1, y))
    k *= 1 - 0.16 * smoothstep(0.36, 0.50, np.abs(x - 0.5)) ** 1.5
    if tint:
        less = 1 - rgb(tint[1]) / np.maximum(rgb(tint[0]), 0.05)
        return np.clip(1 - (1.04 - np.clip(k, 0.60, 1.04))[..., None] * less * 1.9, 0, 1)
    return np.repeat(np.clip(k, 0.60, 1.04)[..., None], 3, 2) / 1.04


class Locks:
    """收集一頂頭髮"""

    def __init__(self, P, stand, sheet, pal, deep, seed=3, tint=None):
        self.P, self.pal, self.deep, self.sk, self.rng, self.list = P, pal, deep, Skull(stand), np.random.default_rng(seed), []
        self.uv = [sheet.put(strand_picture(seed=seed + i, tint=tint), 72, 232) for i in range(3)]
        self.stand, self.sheet, self.count = stand, sheet, 0

    def shine(self, v):
        """光澤帶：頂點在頭上的仰角（0～1），view3d.js 在固定的高度畫亮的一圈"""
        d = v - self.sk.c
        el = np.degrees(np.arctan2(d[:, 1], np.hypot(d[:, 0], d[:, 2])))
        return (el + 90) / 180

    def lock(self, pts, w, th=0.006, N=9, root=0.62, fat=0.35, tip=2.2, lean=0.0, pal=None, pull=0.0, bone=HEAD, line=0.5, round_=0.6, twist=0.0, flick=0.0, wrap=0.12, jitter=0.010, sharp=0.02, loose=True, hug=False, ends=0.5):
        """一束：pts 是 [(az, q, 離頭皮多高)...]，w 最寬的地方的一半，th 中間鼓起來多少。
        tip：越大髮尾越晚才收尖　lean：髮尾的尖端靠哪一邊（-1 往 -az、1 往 +az，0 在中間）　twist：髮尾扭幾度　flick：髮尾往外翹多少（公尺）
        loose：垂下來的部分會跟著甩（看 sway），瀏海不會　hug：耳朵以下貼著後頸　ends：髮尾多分幾段（齊的瀏海要多一點，尖端才會圓順）"""
        P0 = np.array(pts, float)
        step = np.hypot(np.diff(P0[:, 0]) * np.pi / 180 * 0.10, np.diff(P0[:, 1]) * np.where(P0[1:, 1] > 1, 0.1, 0.17))
        d = np.concatenate([[0], np.cumsum(step)])
        f = PchipInterpolator(d / d[-1], P0)
        # 頭頂彎得多，那一段分得細一點；垂下來的直線分得粗
        s = np.linspace(0, 1, 200)
        dens = np.where(f(s)[:, 1] < 1.15, 1.7, 1.0) + ends * (s > 0.85)
        acc = np.concatenate([[0], np.cumsum((dens[1:] + dens[:-1]) / 2)])
        t = np.interp(np.linspace(0, acc[-1], N), acc, s)
        g = f(t)
        c, n = self.sk.fall(g[:, 0], g[:, 1], g[:, 2] + flick * smoothstep(0.60, 1.0, t) ** 1.7, pull, hug)
        tan = unit(np.gradient(c, t, axis=0))
        n = unit(n - tan * (n * tan).sum(1)[:, None])
        side = np.cross(n, tan)  # 往 +az 那一邊
        if twist:
            for i in range(N):
                R = rot(tan[i], twist * t[i] ** 2)
                n[i], side[i] = R @ n[i], R @ side[i]
        prof = np.where(t < fat, lerp(root, 1.0, smoothstep(0, fat, t)), 1 - np.clip((t - fat) / (1 - fat), 0, 1) ** tip)
        prof = np.maximum(prof, sharp)
        xs, hs = np.array([-1, -0.5, 0, 0.5, 1, 0]), np.array([0, 0.75, 1, 0.75, 0, -0.45])
        rings = []
        for i in range(N):
            x = xs * w * prof[i] + lean * w * (1 - prof[i]) * (t[i] > fat)
            b = hs * th * (0.35 + 0.65 * prof[i]) * min(1, prof[i] * 4)
            rings.append(c[i] + np.outer(x, side[i]) + np.outer(b - x * x / (2 * wrap), n[i]))
        p = loft(rings, 'round', 'round', self.pal if pal is None else pal)
        # 法線：一半用髮束自己的、一半用整顆頭的，明暗才會是大塊的、不會一條一條很碎
        big = unit((p.v - self.sk.c) * vec(1, 0.8, 1))
        inner = (p.n * big).sum(1) < -0.1
        p.n = np.where(inner[:, None], p.n, unit(p.n * (1 - round_) + big * round_))
        u6 = np.array([0, 0.25, 0.5, 0.75, 1, 0.5])
        uv = np.array([(a, r) for r in t for a in u6] + [(0.5, 0.0), (0.5, 1.0)])[:len(p.v)]
        a = 0.04 + uv[:, 0] * 0.92
        p.uv = self.uv[self.count % 3](np.column_stack([1 - a if self.count % 2 else a, uv[:, 1]]))
        self.count += 1
        j = float(self.rng.uniform(-jitter, jitter))
        bow = np.abs(uv[:, 0] - 0.5) * 2
        p.u = np.clip(self.shine(p.v) + j + 0.012 * bow ** 2, 0, 1)
        p.line = np.where(uv[:, 1] < t[min(2, N - 1)] - 1e-6, 0.25, line)  # 髮旋那裡很多束疊在一起，外框線細一點
        p.loose = loose
        p.rigid(bone)
        self.list.append(p)
        return p

    def tress(self, path, w, th, out, N=12, root=0.5, fat=0.4, tip=2.2, pal=None, line=0.5, sharp=0.02, back=0.55, twist=0.0, bones=None, shine=0.55, round_=0.0, K=8, spread=0.10, arc=0.0):
        """離開頭的一束（馬尾、辮子）：path 是空間裡的點，out 是外側的方向。back：背面也鼓起來多少（1 = 圓的）　bones：每個頂點的權重
        shine='head'、round_：光澤和明暗跟著整顆頭走（往上衝的刺頭），不然每一束自己算。spread：自己算的時候，光澤多窄（越大越窄）　arc：光澤彎多少，兩邊往髮尾偏"""
        path = spline(path, N)
        t = np.linspace(0, 1, N)
        out = np.atleast_2d(np.asarray(out, float))  # 可以給好幾個方向，沿路平均分
        out = np.stack([np.interp(t, np.linspace(0, 1, len(out)), out[:, i]) for i in range(3)], 1)
        tan, o, side = frames(path, out)
        if twist:
            for i in range(N):
                R = rot(tan[i], twist * t[i])
                o[i], side[i] = R @ o[i], R @ side[i]
        prof = np.where(t < fat, lerp(root, 1.0, smoothstep(0, fat, t)), 1 - np.clip((t - fat) / (1 - fat), 0, 1) ** tip)
        prof = np.maximum(prof, sharp)
        a = np.arange(K) / K * TAU
        x, h = -np.cos(a), np.sin(a)
        h = np.where(h < 0, h * back, h)
        p = loft([path[i] + np.outer(x * w * prof[i], side[i]) + np.outer(h * th * prof[i], o[i]) for i in range(N)], 'round', 'round', self.pal if pal is None else pal)
        u = np.where(np.arange(K) <= K // 2, np.arange(K) / (K / 2), 2 - np.arange(K) / (K / 2))  # 正面、背面各鋪一次
        uv = np.array([(b, r) for r in t for b in u] + [(0.5, 0.0), (0.5, 1.0)])[:len(p.v)]
        p.uv = self.uv[self.count % 3](np.column_stack([0.04 + uv[:, 0] * 0.92, uv[:, 1]]))
        self.count += 1
        if round_:
            big = unit((p.v - self.sk.c) * vec(1, 0.8, 1))
            p.n = np.where(((p.n * big).sum(1) < -0.1)[:, None], p.n, unit(p.n * (1 - round_) + big * round_))
        p.u = np.full(len(p.v), 0.2) if shine is None else np.clip(self.shine(p.v) + float(self.rng.uniform(-0.03, 0.03)), 0, 1) if shine == 'head' else np.clip(shine + spread * (0.5 - uv[:, 1]) + arc * (2 * uv[:, 0] - 1) ** 2 + float(self.rng.uniform(-0.01, 0.01)), 0, 1)
        p.line, p.loose = line, False
        p.rigid(HEAD) if bones is None else p.skin(bones(p.v))
        self.list.append(p)
        return p

    def sway(self, top=1.02, tip=2.66, at=(64, 136, 224, 296), stiff=1.5, bend=15):
        """耳朵以下會跟著動作甩：頭的四周各一條鏈子，每個頂點照方位角在旁邊兩條之間分，才不會裂開"""
        ends = [(self.sk.fall(a, top, 0.012)[0], self.sk.fall(a, tip, 0.012)[0]) for a in at]
        ids = [self.P.chain(HEAD, e, stiff, bend=bend) for e in ends]
        y0, y1 = np.mean([e[0][1] for e in ends]), np.mean([e[1][1] for e in ends])
        for p in self.list:
            if not getattr(p, 'loose', False):
                continue
            d = p.v - self.sk.c
            az = np.degrees(np.arctan2(d[:, 0], -d[:, 2])) % 360
            k = smoothstep(0, 0.8, (y0 - p.v[:, 1]) / (y0 - y1))
            W = {HEAD: 1 - k}
            for i, b in enumerate(ids):
                lo, hi = (at[i] - at[i - 1]) % 360, (at[(i + 1) % len(at)] - at[i]) % 360
                x = (az - at[i] + 180) % 360 - 180
                W[b] = k * np.clip(1 - np.where(x < 0, -x / lo, x / hi), 0, 1)
            p.skin(W)

    def on(self, az, q, lift=0.0):
        """頭髮最外面那一層上的點和往外的方向：髮夾夾在這裡"""
        p, n = self.sk.fall(az, q)
        vs, ts, off = [], [], 0
        for h in self.list:
            vs.append(h.v); ts.append(h.t + off)
            off += len(h.v)
        tree = BVHTree.FromPolygons([tuple(x) for x in np.concatenate(vs)], [tuple(int(k) for k in x) for x in np.concatenate(ts)])
        hit = tree.ray_cast(Vector(p + n * 0.3), Vector(-n))
        return (np.array(hit[0]) if hit[0] is not None else p) + n * lift, n

    def pinch(self, ring, half, to=0.016):
        """被頭帶壓住的地方：離頭皮最多 to，兩邊慢慢蓬起來。ring(方位角)：頭帶的中間在哪裡（q）　half：頭帶的半寬（q）"""
        for p in self.list:
            d = p.v - self.sk.c
            l = np.linalg.norm(d, axis=1)
            el = np.degrees(np.arcsin(d[:, 1] / l))
            az = np.degrees(np.arctan2(d[:, 0], -d[:, 2]))
            lift = l - self.sk.r(az, el)
            k = smoothstep(half * 2.2, half * 1.05, np.abs((90 - el) / (90 - self.sk.EL0) - ring(az)))
            p.v = p.v - d / l[:, None] * (np.maximum(lift - to, 0) * k)[:, None]

    def cap(self, pal=None, out=0.003, low=None):
        """貼著頭皮的那一層（底模的髮際線）。low(方位角 -180～180)：髮際線最低到哪裡，梳起來的頭髮才看得到後頸"""
        m0 = vrm().mesh('HairBack')
        if low:
            v = self.stand.head_map(m0['v'])
            m0 = keep(m0, v[:, 1] > low(np.degrees(np.arctan2(v[:, 0], -(v[:, 2] - self.sk.c[2]))), v[:, 1]))
        v = self.stand.head_map(m0['v'])
        n = seam_normals(v, m0['t'], m0['v'], m0['n'])
        m = dict(m0, v=v + n * out, n=n)
        p = part(m, self.deep if pal is None else pal, HEAD, line=0.0)
        p.uv = np.tile(self.sheet.white, (len(p.v), 1))
        p.u = np.full(len(p.v), 0.2)
        self.list.append(p)
        return p

    def done(self):
        self.P.add(*self.list)
        return sum(len(p.t) for p in self.list)
