"""上衣：polo 衫、T 恤、球衣、半拉鍊、外套、連帽衫。

身體和袖子用底模的網格（背心和襯衫的袖子，肩膀、腋下的權重做得好），皺褶沿用底模手繪的明暗，
領子、袖口、長袖、帽子是這裡做的。
"""
from outfit import *


def tuck(v):
    """上衣的下襬往裙頭收：裙頭上面鼓一點點"""
    k = smoothstep(WAIST + 0.130, WAIST + 0.026, v[:, 1])
    a = np.arctan2(v[:, 0] / WAIST_R[0], (v[:, 2] - 0.0) / WAIST_R[1])
    to = np.stack([np.sin(a) * (WAIST_R[0] - 0.004), v[:, 1], np.cos(a) * (WAIST_R[1] - 0.004)], 1)
    return v + (to - v) * k[:, None]


def flat_front(v, most):
    """前面不要太鼓：most 是每個高度最多凸出多少，超過四分之三的部分慢慢收"""
    x, y, z = v.T
    most = np.interp(y, [1.04, 1.10, 1.18, 1.26, 1.32, 1.38, 1.44], most) * np.sqrt(np.clip(1 - (x / 0.20) ** 2, 0.3, 1))
    f, k = np.maximum(-z, 0), most * 0.75
    g = np.where(f > k, k + (most - k) * (1 - np.exp(-(f - k) / (most - k))), f)
    return np.stack([x, y, np.where(z < 0, -lerp(f, g, smoothstep(1.43, 1.37, y)), z)], 1)


def loose(v):
    """寬鬆的運動服。前面改平：反手引拍時球拍和手會收到身體前面，衣服太鼓就會沉進去。
    背後從肩胛骨直直垂到裙頭，不跟著後腰凹進去，側面看才不會有一個凹角"""
    v = flat_front(v, [0.098, 0.100, 0.106, 0.110, 0.111, 0.107, 0.105])
    x, y, z = v.T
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
    a = np.asarray(vrm().image(vrm().tag + '_001_01_Tops_01').resize((mask_size, mask_size), Image.LANCZOS), float)[..., :3] / 255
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
    m = stand(m0, torso=lambda q: tuck(loose(stand.torso(q))))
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


# ---------------- T 恤、球衣：沒有領子，下襬紮進裙頭或垂在外面 ----------------
def pieces(m):
    """每個三角形屬於第幾塊（頂點有相連的是同一塊）"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n, t = len(m['v']), m['t']
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]]])
    return connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), False)[1][t[:, 0]]


# 垂在外面的上衣：高度、半寬、前面多厚、後面多厚（公尺）。前面不能太鼓，不然反手引拍時球拍會沉進去
LOOSE = {
    'M': [(0.90, 0.176, 0.124, 0.114), (1.00, 0.168, 0.119, 0.108), (1.10, 0.161, 0.1135, 0.100), (1.20, 0.159, 0.112, 0.092), (1.30, 0.163, 0.112, 0.086), (1.40, 0.170, 0.109, 0.084)],
    'F': [(0.90, 0.178, 0.125, 0.116), (1.00, 0.163, 0.117, 0.108), (1.10, 0.150, 0.110, 0.097), (1.20, 0.146, 0.110, 0.088), (1.30, 0.152, 0.111, 0.082), (1.40, 0.158, 0.106, 0.080)],
}


REACH = (0.050, 0.130)  # 手臂會拉動身體上離接縫多遠的布（公尺）：肩膀和胸前、腋下那一側


class At:
    """貼圖上每一點在身上的哪裡（公尺，站姿的座標；左手換算成右手）：x、y、z，arm：沿著手臂離肩膀多遠，top：在手臂的外側上面多少（負的是靠身體那一面）"""

    def __init__(self, pos):
        self.x, self.y, self.z = np.moveaxis(pos, -1, 0)
        q = np.stack([np.abs(self.x), self.y, self.z], -1) - SHR2
        self.arm, self.top = q @ ARM_DIR, q @ -PALM_DIR


# 長袖的粗細：離肩膀多遠、半徑。手肘附近一圈寬一圈窄，是彎手時擠出來的皺褶；手腕那裡先鼓起來再收進袖口
SLEEVE = [(0.06, 0.0660), (0.17, 0.0610), (0.205, 0.0585), (0.235, 0.0580), (0.252, 0.0545), (0.268, 0.0575), (0.285, 0.0535), (0.310, 0.0540), (0.350, 0.0510), (0.395, 0.0480), (0.435, 0.0480), (0.465, 0.0485), (0.482, 0.0410)]


def fore_weights(s, side=1):
    """袖子在離肩膀 s 的地方跟著哪些骨頭：上臂 → 手肘 → 前臂（扭轉分成兩段，跟皮膚一樣，只是不跟著手）"""
    a, f, tw, wr, sw = (ARMR, FORER, TWR, WRR, SWR) if side > 0 else (ARML, FOREL, TWL, WRL, SWL)
    k, up, t = smoothstep(UPPER - 0.030, UPPER + 0.030, s), smoothstep(0.04, 0.20, s), np.clip((s - UPPER) / FORE, 0, 1)
    return {sw: (1 - k) * (1 - up), a: (1 - k) * up, f: k * np.clip(1 - 2 * t, 0, 1), tw: k * (1 - np.abs(2 * t - 1)), wr: k * np.clip(2 * t - 1, 0, 1)}


class Top:
    """沒有領子的上衣：背心補上 V 字的洞當身體，襯衫的袖子當袖子。
    neck：領口中間的高度　round_：圓領（不然是 V 領）　hem：下襬的高度（None：紮進裙頭）　grow：比 LOOSE 寬多少（連帽衫）　long：長袖"""

    def __init__(self, P, stand, sheet, pal, neck=1.410, round_=False, hem=None, grow=0.0, rows=None, size=(430, 430), crease=0.58, long=False, waist=None):
        self.P, self.stand, self.sheet, self.pal, self.hem, self.long = P, stand, sheet, pal, hem, long
        self.waist = waist or ((WAIST + 0.020, 1.24) if hem is None else (0.99, 1.22))  # 從哪個高度開始換成跟著胸口
        m0 = vrm().mesh('Tops_01_CLOTH')
        ids = pieces(m0)
        kind = {}
        for i in np.unique(ids):
            u = m0['uv'][m0['t'][ids == i]].reshape(-1, 2)
            (u0, v0), (u1, v1), n = u.min(0), u.max(0), (ids == i).sum()
            a = min(u0, 1 - u1)  # 左右兩邊一樣
            kind[i] = 'body' if v1 > 0.9 else None if v1 > 0.365 or a > 0.2 else 'sleeve' if n > 150 else 'rim' if u1 - u0 < 0.01 else 'lining'
        k = np.array([kind[i] for i in ids], object)
        v = m0['v']  # 下襬有一片封起來的扇形，拿掉（它在貼圖上跟下襬疊在一起）
        fan = (np.abs(v[:, 0]) < 0.02) & (np.abs(v[:, 2]) < 0.05) & (v[:, 1] < v[m0['t'][k == 'body']][..., 1].min() + 0.05)
        k[(k == 'body') & fan[m0['t']].any(1)] = None
        b0 = faces(m0, k == 'body')
        q, t = stand(b0)['v'], b0['t']  # V 領往裡面折的那一小條也拿掉，補的布才會跟表面接平
        c, n = q[t].mean(1), unit(np.cross(q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]]))
        b0 = faces(b0, ~((np.abs(c[:, 0]) < 0.085) & (c[:, 1] > 1.36) & (n[:, 0] * np.sign(c[:, 0]) < -0.5)))
        self.rows = np.array(rows or LOOSE[vrm().tag[0]], float)
        self.grow = grow
        fit = (lambda q: tuck(loose(q))) if hem is None else self.drape
        if hem is not None:
            q = stand(b0)['v']
            rim = min(rims(b0['v'], b0['t']), key=lambda l: q[l, 1].mean())
            a = np.arctan2(q[rim, 0], -q[rim, 2])
            o = np.argsort(a)
            self.rim = np.concatenate([a[o] - TAU, a[o], a[o] + TAU]), np.tile(q[rim, 1][o], 3)
        torso = lambda q: fit(stand.torso(q))
        move = lambda m: (lambda q: dict(q, n=seam_normals(q['v'], q['t'], m['v'], m['n']), v0=m['v']))(stand(m, torso=torso))
        self.body = self.fill(move(b0), neck, round_)
        self.sleeves = [move(faces(m0, (k == 'sleeve') & ((m0['v'][m0['t']].mean(1)[:, 0] > 0) == (s > 0)))) for s in (1, -1)]
        if long:
            self.sleeves = [self.slim_sleeve(m, side) for m, side in zip(self.sleeves, (1, -1))]
        end = self.sleeves[0]['v'][max(rims(self.sleeves[0]['v0'], self.sleeves[0]['t']), key=lambda l: self.sleeves[0]['v'][l, 0].mean())]
        m = np.linalg.svd(end - end.mean(0))[2][2]
        self.edge = end.mean(0), m * np.sign(m @ ARM_DIR)  # 短袖的袖口在哪裡、朝哪邊
        for m, side in zip(self.sleeves, (1, -1)):
            self.sew(m, side)
        self.inner = [move(faces(m0, (k == n))) for n in ('rim', 'lining')]
        # 貼圖：白底，只有皺褶的明暗，之後照位置上色
        n = self.n = 1024
        whole = dict(m0, v=stand(m0, torso=torso)['v'])
        self.pos, self.hit = baked(faces(whole, np.isin(k, ('body', 'sleeve', 'rim', 'lining'))), (n, n))
        shade, _ = folds(n)
        tv = np.mgrid[0:n, 0:n][0] / n
        used = baked(b0, (n, n), b0['v'])[1]
        up = tv > 0.366
        from scipy.ndimage import distance_transform_edt
        rib = distance_transform_edt(used) < 34  # 背心的滾邊（V 領、袖籠、下襬的羅紋）：抹掉，只留大塊的明暗
        rib |= tv > 0.90
        core = used & ~rib
        g = blur(np.where(core, shade, 0), 22) / np.maximum(blur(core * 1.0, 22), 1e-4)
        g = np.where(blur(core * 1.0, 22) > 0.004, g, 1.0)
        shade = np.where(up, lerp(shade, g, blur(np.where(core, 0.0, 1.0), 5)), shade)
        p, d = baked(self.patch, (n, n))
        self.pos = np.where((d & ~used)[..., None], p, self.pos)
        self.hit |= d
        k = np.clip(1 - crease + crease * shade, 0, 1)
        self.size, self.pics = size, []  # 每一張貼圖：顏色、皺褶的明暗、每一點在身上的哪裡、哪些地方是身體或袖子
        self.pics.append(dict(a=dyed('#ffffff', k), k=k, at=At(self.pos), on={'body': up, 'sleeve': ~up, None: np.ones((n, n), bool)}))
        self.leg = None  # 短褲：下襬的權重照它的
        if long:
            self.far = [self.lower(m, side) for m, side in zip(self.sleeves, (1, -1))]
            H, W = 400, 320
            pos = baked(self.far[0], (W, H))[0]
            arm = At(pos).arm
            from scipy.ndimage import map_coordinates
            gu, gv = np.meshgrid((np.arange(W) + 0.5) / W, np.zeros(H))
            gv = np.interp(arm, [0.16, UPPER, UPPER + FORE], [0.42, 0.56, 0.93])
            k = np.clip(1 - crease * 0.9 + crease * 0.9 * map_coordinates(leg_folds(1024), [gv * 1024, (0.021 + 0.459 * gu) * 1024], order=1, mode='nearest'), 0, 1)
            k = lerp(1.0, k, smoothstep(0.165, 0.215, arm))
            one = np.ones((H, W), bool)
            self.pics.append(dict(a=dyed('#ffffff', k), k=k, at=At(pos), on={'body': ~one, 'sleeve': one, None: one}))

    def slim_sleeve(self, m, side):
        """長袖：短袖那一段往袖口慢慢收窄，才接得上下面那一段"""
        s = vec(side, 1, 1)
        q = m['v'] * s - SHR2
        arm = q @ ARM_DIR
        r = q - arm[:, None] * ARM_DIR
        far = np.linalg.norm(r, axis=1)
        to = np.interp(arm, *np.array(SLEEVE).T)
        k = smoothstep(0.05, 0.16, arm) * 0.85
        v = (SHR2 + arm[:, None] * ARM_DIR + r * (lerp(far, to, k) / np.maximum(far, 1e-6))[:, None]) * s
        return dict(m, v=v, n=seam_normals(v, m['t'], m['v0'], m['n']))

    def lower(self, m, side):
        """長袖：從短袖的袖口接到手腕。第一圈的位置、法線跟短袖的袖口一樣，看不出接縫"""
        s = vec(side, 1, 1)
        end = max(rims(m['v0'], m['t']), key=lambda l: abs(m['v'][l, 0].mean()))
        q = m['v'][end] * s - SHR2
        arm = q @ ARM_DIR
        r = q - arm[:, None] * ARM_DIR
        th = np.arctan2(r[:, 2], r @ -PALM_DIR)  # 0：外側，±180 度：靠身體那一面（貼圖的接縫在這裡）
        o = np.argsort(th)
        end, arm, th, far = end[o], arm[o], th[o], np.linalg.norm(r, axis=1)[o]
        K, a0 = len(end), th.mean() - np.pi * (len(end) - 1) / len(end)
        S = np.array([x[0] for x in SLEEVE if x[0] > arm.max() + 0.010])
        R = np.interp(S, *np.array(SLEEVE).T)
        V, U = [], []
        for i in range(len(S) + 1):
            for j in range(K + 1):
                a, t = th[j % K] + TAU * (j // K), a0 + TAU * j / K
                if i == 0:
                    d, x = far[j % K], arm[j % K]
                else:
                    f = min(1.0, i / 3)
                    a, x, d = lerp(a, t, f), S[i - 1], lerp(far[j % K], R[i - 1], f)
                V.append((SHR2 + ARM_DIR * x + (-PALM_DIR * np.cos(a) + vec(0, 0, 1) * np.sin(a)) * d) * s)
                U.append((j / K, (x - arm.min()) / (S[-1] - arm.min())))
        C = K + 1
        T = np.array([t for i in range(len(S)) for j in range(K) for t in ((i * C + j, i * C + j + 1, i * C + C + j + 1), (i * C + j, i * C + C + j + 1, i * C + C + j))])
        V = np.array(V)
        mid = V[T].mean(1)
        ax = (SHR2 + ((mid * s - SHR2) @ ARM_DIR)[:, None] * ARM_DIR) * s
        if (np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]) * (mid - ax)).sum() < 0:
            T = T[:, ::-1]
        # 法線：跟短袖一起算，接縫才看不出來
        both, tri = np.concatenate([m['v'], V]), np.concatenate([m['t'], T + len(m['v'])])
        n = seam_normals(both, tri, both, np.zeros_like(both))
        for i in end:
            same = np.abs(m['v0'] - m['v0'][i]).max(1) < 1e-4
            m['n'][same] = n[i]
        return dict(v=V, n=n[len(m['v']):], uv=np.array(U), t=T, w={}, morph={})

    def drape(self, v):
        """從胸口直直垂下來；底模的起伏留一點點，當作衣服的皺褶"""
        x, y, z = flat_front(v, [0.1285, 0.1195, 0.110, 0.108, 0.107, 0.1045, 0.104]).T
        a, r = np.arctan2(x, -z), np.hypot(x, z)
        y0 = np.interp(a, *self.rim)
        y = np.where(y < 1.14, self.hem + (y - y0) * (1.14 - self.hem) / (1.14 - y0), y)
        w, f, b = (np.interp(y, self.rows[:, 0], self.rows[:, i]) + self.grow for i in (1, 2, 3))
        to = ((np.abs(np.sin(a)) / w) ** 2.25 + (np.abs(np.cos(a)) / np.where(z < 0, f, b)) ** 2.25) ** (-1 / 2.25)
        to = to + np.clip((r - to) * 0.3, -0.004, 0.004)
        k = smoothstep(1.42, 1.28, y)
        q = lerp(r + self.grow * smoothstep(1.50, 1.40, y), to, k) / np.maximum(r, 1e-6)
        return np.stack([x * q, y, z * q], 1)

    def sew(self, m, side):
        """袖子縫到身體的袖籠上：那一圈頂點直接用身體的位置和權重，動的時候才不會裂開（底模的背心是套在襯衫外面的）"""
        b = self.body
        hole = next(l for l in rims(b['v0'], b['t']) if b['v'][l, 0].mean() * side > 0.1)
        top = min(rims(m['v0'], m['t']), key=lambda l: abs(m['v'][l, 0].mean()))
        assert len(hole) == len(top)
        pair = min((np.roll(hole[::d], i) for d in (1, -1) for i in range(len(hole))), key=lambda h: ((b['v'][h] - m['v'][top]) ** 2).sum())
        for i, j in zip(top, pair):
            same = np.abs(m['v0'] - m['v0'][i]).max(1) < 1e-4
            m['v'][same] = b['v'][j]
            for n in set(m['w']) | set(b['w']):
                m['w'].setdefault(n, np.zeros(len(m['v'])))[same] = b['w'][n][j] if n in b['w'] else 0
        m['n'] = seam_normals(m['v'], m['t'], m['v0'], m['n'])
        for i, j in zip(top, pair):  # 接縫兩邊的法線一樣，明暗才會連在一起
            n = unit(m['n'][i] + b['n'][j])
            m['n'][np.abs(m['v0'] - m['v0'][i]).max(1) < 1e-4] = n
            b['n'][np.abs(b['v0'] - b['v0'][j]).max(1) < 1e-4] = n

    def fill(self, m, neck, round_):
        """背心的 V 字補到想要的領口。self.loop：領口那一圈（中間的最低點開始，往右手邊繞）"""
        loop = max(rims(m['v0'], m['t']), key=lambda l: m['v'][l, 1].max())
        v, uv = m['v'], m['uv']
        i = min(range(len(loop)), key=lambda j: v[loop[j], 1] + (9 if v[loop[j], 2] > -0.03 else 0))
        loop = np.roll(loop, -i)
        if v[loop[1], 0] < 0:
            loop = np.concatenate([loop[:1], loop[:0:-1]])
        n = next(j for j in range(len(loop)) if v[loop[j], 1] > 1.465)
        R, L = loop[:n + 1], np.concatenate([loop[:1], loop[:-n - 1:-1]])  # 兩邊的 V 字，從下往上
        ey = (v[R, 1] + v[L, 1]) / 2
        ex, ez = (v[R, 0] - v[L, 0]) / 2, (v[R, 2] + v[L, 2]) / 2
        eu, ev = np.abs(uv[R, 0] - 0.5), uv[R, 1]
        ex[0], x1, y1 = 0, ex[-1], ey[-1]
        self.neckline = lambda x: neck + (y1 - neck) * np.clip(np.abs(x) / x1, 0, 1) ** (2.3 if round_ else 1.08)

        def surf(x, y):
            e, z = np.interp(y, ey, ex), np.interp(y, ey, ez)
            s = np.clip(x / np.maximum(e, 1e-4), -1, 1)
            return np.stack([x, y, z - e * e / 0.26 * (1 - s * s)], -1), np.stack([0.5 - s * np.interp(y, ey, eu), np.interp(y, ey, ev)], -1)
        ids, V, T, U, n0 = np.concatenate([L[:0:-1], R]), [], [], [], len(v)
        X, B, C = v[ids, 0], v[ids, 1], len(ids)
        cut = np.maximum(self.neckline(X) - 0.005, B)
        for s in (0.5, 1.0):
            p, q = surf(X, lerp(B, cut, s))
            V.append(p); U.append(q)
        at = lambda r, c: ids[c] if r == 0 else n0 + (r - 1) * C + c
        for r in range(2):
            for c in range(C - 1):
                T += [(at(r, c), at(r, c + 1), at(r + 1, c + 1)), (at(r, c), at(r + 1, c + 1), at(r + 1, c))]
        T = np.array(T)
        V = np.concatenate(V)
        W = np.concatenate([v, V])
        area = np.linalg.norm(np.cross(W[T[:, 1]] - W[T[:, 0]], W[T[:, 2]] - W[T[:, 0]]), axis=1)
        T = T[area > 1e-8]
        if np.cross(W[T[:, 1]] - W[T[:, 0]], W[T[:, 2]] - W[T[:, 0]])[:, 2].sum() > 0:
            T = T[:, ::-1]
        w = {k: np.concatenate([x, np.zeros(len(V))]) for k, x in m['w'].items()}
        w['C_UpperChest'] = w.get('C_UpperChest', np.zeros(len(W))) + np.concatenate([np.zeros(len(v)), np.ones(len(V))])
        out = dict(m, v=W, uv=np.concatenate([uv, *U]), t=np.concatenate([m['t'], T]), w=w, morph={}, v0=np.concatenate([m['v0'], V * 9]))
        out['n'] = seam_normals(W, out['t'], out['v0'], np.concatenate([m['n'], np.tile([0, 0, -1.0], (len(V), 1))]))
        self.patch = dict(out, t=T)
        # 領口的線：前面照 neckline，後面照底模的開口
        xs = x1 * np.concatenate([np.linspace(0, 1, 7) ** (0.85 if round_ else 1)])
        front = surf(xs, self.neckline(xs))[0]
        back = v[loop[n:len(loop) - n + 1]]
        back = back[1:-1] if len(back) > 2 else back
        self.loop = np.concatenate([front, back, (front * vec(-1, 1, 1))[:0:-1]])
        return out

    # ---- 上色：f(At) 是「在裡面多深」（公尺，站姿的座標），邊緣會抹平 ----
    def paint(self, color, f=None, where=None, w=0.0014, fade=1.0):
        for p in self.pics:
            d = f(p['at']) if f else 1
            over(p['a'], dyed(color, p['k']), np.clip(d / w * 0.5 + 0.5, 0, 1) * p['on'][where] * fade)

    def line(self, color, f, where=None, half=0.0012, fade=0.5):
        """一條細線（縫線）：f = 0 的地方"""
        for p in self.pics:
            over(p['a'], rgb(color), np.clip((half - np.abs(f(p['at']))) / 0.0012 * 0.5 + 0.5, 0, 1) * p['on'][where] * fade)

    def cuff(self, width):
        """短袖的袖口一圈（給 paint 用）：離袖口不到 width 的地方"""
        c, m = self.edge
        return lambda q: width - ((c[0] - np.abs(q.x)) * m[0] + (c[1] - q.y) * m[1] + (c[2] - q.z) * m[2])

    def over(self, legs, drop=0.0):
        """衣服放在短褲外面：下襬照短褲動，被蓋住的短褲往裡收，才不會從衣服裡穿出來。drop：下襬的羅紋多長"""
        self.leg = legs
        x, y, z = legs.v.T
        a, r = np.arctan2(x, -z), np.hypot(x, z)
        w, f, b = (np.interp(y, self.rows[:, 0], self.rows[:, i]) + self.grow for i in (1, 2, 3))
        to = ((np.abs(np.sin(a)) / w) ** 2.25 + (np.abs(np.cos(a)) / np.where(z < 0, f, b)) ** 2.25) ** (-1 / 2.25) - (0.016 if drop else 0.010)
        q = lerp(1.0, np.minimum(1.0, to / np.maximum(r, 1e-6)), smoothstep(self.hem - drop - 0.040, self.hem - drop - 0.004, y))
        legs.v = np.stack([x * q, y, z * q], 1)

    # ---- 變成網格 ----
    def follow(self):
        """衣服的每一點有多少跟著手臂：袖子是 1、離接縫遠一點的身體是 0，中間在布面上慢慢換（解拉普拉斯方程式）。
        接縫兩邊的頂點用同一個數字，舉手時腋下才不會裂開或變成鋸齒"""
        from scipy.sparse import coo_matrix, diags
        from scipy.sparse.csgraph import dijkstra
        from scipy.sparse.linalg import spsolve
        ms = [self.body, *self.sleeves]
        v, off = np.concatenate([m['v'] for m in ms]), np.cumsum([0] + [len(m['v']) for m in ms])
        _, first, inv = np.unique(np.round(v * 1e5).astype(int), axis=0, return_index=True, return_inverse=True)
        inv, p = inv.ravel(), v[first]
        t = inv[np.concatenate([m['t'] + o for m, o in zip(ms, off)])]
        e = np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0)
        e = e[e[:, 0] != e[:, 1]]
        l, N = np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1), len(p)
        both = lambda w: coo_matrix((np.tile(w, 2), (e.T.ravel(), e[:, ::-1].T.ravel())), (N, N)).tocsr()
        seam, body = np.intersect1d(inv[:off[1]], inv[off[1]:]), np.isin(np.arange(N), inv[:off[1]])
        far = dijkstra(both(l), indices=seam, min_only=True)
        side = p * np.stack([np.sign(p[:, 0]), np.ones(N), np.ones(N)], 1) - SHR2
        # 身體：腋下那一側 REACH[1] 公尺內、肩膀和胸前 REACH[0] 公尺內會被手臂拉動
        reach = lerp(REACH[0], REACH[1], smoothstep(-0.02, -0.09, side[:, 1]) * smoothstep(-0.075, -0.035, side[:, 0]))
        a = np.where(body, 0.0, 1.0)
        free = np.where(body, far < reach, side @ ARM_DIR < 0.105)
        A = both(1 / np.maximum(l, 1e-4))
        Q = diags(np.asarray(A.sum(1)).ravel()) - A
        a[free] = spsolve(Q[free][:, free].tocsc(), -Q[free][:, ~free] @ a[~free])
        a = smoothstep(0, 1, a)  # 兩頭慢慢開始，布面才不會折一個角
        return [a[inv[i:j]] for i, j in zip(off, off[1:])]

    def skin(self, m, sleeve, a):
        """a：每一點有多少跟著手臂（follow 算的）"""
        W = weights(m, m['v'], sleeve=True, waist=self.waist)
        right = (m['v'][:, 0] > 0) * 1.0
        rest = {b: w for b, w in W.items() if b not in (SWR, SWL, ARMR, ARML)}
        rest[CHEST] = rest.get(CHEST, 0) + 1e-6
        total = sum(rest.values())
        W = {b: w / total * (1 - a) for b, w in rest.items()}
        s = (m['v'] * np.stack([right * 2 - 1, right * 0 + 1, right * 0 + 1], 1) - SHR2) @ ARM_DIR
        k = smoothstep(0.04, 0.20, s) if self.long else 0  # 長袖：往手肘慢慢換成會自轉的上臂，手肘那裡才接得起來
        W[SWR], W[SWL], W[ARMR], W[ARML] = a * right * (1 - k), a * (1 - right) * (1 - k), a * right * k, a * (1 - right) * k
        if self.leg is not None and not sleeve:  # 下襬照裡面的短褲動，抬腿時褲子才不會從衣服裡穿出來
            from scipy.spatial import cKDTree
            k, i = smoothstep(1.06, 0.95, m['v'][:, 1]), cKDTree(self.leg.v).query(m['v'])[1]
            W = {b: w * (1 - k) for b, w in W.items()}
            for b in (PELVIS, THIGHR, THIGHL):
                W[b] = W.get(b, 0) + k * (self.leg.wt[i] * (self.leg.bone[i] == b)).sum(1)
        return W

    def build(self, sleeve_pal=None):
        """身體、兩隻袖子、袖子的裡層 → Part，加到人身上。回傳身體那一塊（號碼要貼在上面）"""
        from scipy.ndimage import distance_transform_edt
        near = distance_transform_edt(~self.hit, return_distances=False, return_indices=True)  # 沒用到的地方填最近的顏色，接縫才不會有一條線
        self.put = self.sheet.put(self.pics[0]['a'][near[0], near[1]], *self.size)
        pal = self.pal if sleeve_pal is None else sleeve_pal

        def one(m, pal, line, sleeve=0):
            q = part(m, pal, self.skin(m, sleeve, m['arm']), line)
            q.uv = self.put(m['uv'])
            return q
        body = self.body
        for m, a in zip([body, *self.sleeves], self.follow()):
            m['arm'] = a
        if self.hem is None:
            low = body['v'][:, 1] > WAIST - 0.060
            body = dict(keep(body, low), arm=body['arm'][np.unique(body['t'][low[body['t']].all(1)])])
        self.front = one(body, self.pal, 1.0)
        self.arms = [one(m, pal, 1.0, side) for m, side in zip(self.sleeves, (1, -1))]
        if self.long:
            put = self.sheet.put(self.pics[1]['a'], 128, 176)
            for m, side in zip(self.far, (1, -1)):
                q = Part(m['v'], m['t'], m['n'], pal)
                q.uv, q.line = put(m['uv']), 1.0
                self.arms.append(q.skin(fore_weights((m['v'] * vec(side, 1, 1) - SHR2) @ ARM_DIR, side)))
        else:
            from scipy.spatial import cKDTree
            near, a = cKDTree(np.concatenate([m['v'] for m in self.sleeves])), np.concatenate([m['arm'] for m in self.sleeves])
            self.arms += [one(dict(m, arm=a[near.query(m['v'])[1]]), self.pal, 0, 1) for m in self.inner]  # 袖口的裡層：跟旁邊的袖子一樣
        self.P.add(self.front, *self.arms)
        return self.front

    # ---- 羅紋：袖口、下襬 ----
    def cuffs(self, pal, at=0.505, width=0.036, r=0.0330, thick=0.0042, K=16):
        """長袖的袖口：收進手腕的羅紋"""
        uv = ribbed(self.sheet)
        for side in (1, -1):
            p = arm_ring(pal, at, r, width, thick, K, 1, lambda v: fore_weights((v - SHR2) @ ARM_DIR))
            p.uv = uv(np.column_stack([np.tile(np.arange(K) % 2, len(p.v) // K), np.linspace(0, 1, len(p.v))]))
            p.line = 0.5
            self.P.add(p if side > 0 else p.mirror(SWAP2))

    def band(self, pal, height=0.034, out=0.0035, tuck_=0.005, line=0.5):
        """下襬的羅紋：接在衣服下緣的一圈，比衣服窄一點，衣服才會鼓鼓的蓋在上面"""
        f = self.front
        loop = min(rims(f.v, f.t), key=lambda l: f.v[l, 1].mean())
        o, K = f.v[loop], len(loop)
        n = unit(np.cross(np.roll(o, -1, 0) - np.roll(o, 1, 0), vec(0, 1, 0)) * vec(1, 0, 1))
        n = n if (n * (o - o.mean(0))).sum() > 0 else -n
        at = lambda by, up: o * vec(1, 0, 1) + vec(0, o[:, 1].mean(), 0) + n * by + vec(0, up, 0)
        g = loft([at(-0.004, 0.010), at(out, 0.001), at(out - tuck_ * 0.6, -height * 0.5), at(out - tuck_, -height + 0.002), at(-tuck_ - 0.003, -height), at(-tuck_ - 0.004, -height + 0.020)], None, None, pal=pal)
        if (g.n[K:3 * K] * np.tile(n, (2, 1))).sum() < 0:
            g = Part(g.v, g.t[:, ::-1].copy(), pal=pal)
        g.bone, g.wt = np.tile(f.bone[loop], (6, 1)), np.tile(f.wt[loop], (6, 1))
        g.uv = ribbed(self.sheet)(np.column_stack([np.tile(np.arange(K) % 2, 6), np.repeat([0, 0.1, 0.5, 0.9, 1, 1], K)]))
        g.line = np.repeat([0.25, line, line, line, 0.25, 0.25], K)
        self.P.add(g)
        return g


def ribbed(sheet):
    """羅紋的貼圖（一條一條直的），每張大圖只放一次"""
    if not hasattr(sheet, 'rib'):
        x = (np.arange(96) + 0.5) / 96
        k = 0.90 + 0.10 * np.cos(x * TAU * 4)
        sheet.rib = sheet.put(np.repeat(np.tile(k, (24, 1))[..., None], 3, 2), 48, 12)
    return sheet.rib


def snap_to(target):
    """(點) → (最近的表面上的點, 那裡往外的方向)"""
    tree = BVHTree.FromPolygons([tuple(q) for q in target.v], [tuple(int(k) for k in q) for q in target.t])

    def f(p):
        hit = tree.find_nearest(Vector([float(x) for x in p]))
        i = target.t[hit[2]]
        n = unit(target.n[i].mean(0))
        return np.array(hit[0]), n
    return f


def neckband(loop, target, pal, width=0.015, lift=0.0036, inner=0.030, K=32, bones=None):
    """領口的滾邊：貼在衣服表面、比衣服高一點，往裡面折進去，看得到厚度。loop：領口那一圈（封閉）"""
    P = np.concatenate([loop, loop[:1]])
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    s = np.linspace(0, d[-1], K + 1)[:-1]
    at = np.stack([np.interp(s, d, P[:, i]) for i in range(3)], 1)
    at[1:] = (at[1:] * 2 + np.roll(at, 1, 0)[1:] + np.roll(at, -1, 0)[1:]) / 4  # V 字的尖端（第一點）不抹平
    near = snap_to(target)
    c = at.mean(0)
    n = np.array([near(p + unit((p - c) * vec(1, 0.2, 1)) * 0.012)[1] for p in at])
    for _ in range(4):
        n = unit(n * 2 + np.roll(n, 1, 0) + np.roll(n, -1, 0))
    fwd, bwd = unit(np.roll(at, -1, 0) - at), unit(at - np.roll(at, 1, 0))
    o1, o2 = unit(np.cross(fwd, n)), unit(np.cross(bwd, n))
    o = unit(o1 + o2)
    if ((at - c) * o).sum() < 0:
        o, o1 = -o, -o1
    o = o / np.maximum((o * o1).sum(1), 0.55)[:, None]  # V 字的尖端要多伸一點，寬度才會一樣
    tree = BVHTree.FromPolygons([tuple(q) for q in target.v], [tuple(int(k) for k in q) for q in target.t])

    def down(p, n):  # 沿著法線壓到衣服上
        hit = tree.ray_cast(Vector(p + n * 0.05), Vector(-n), 0.12)
        return np.array(hit[0]) if hit[0] is not None else p
    rings = []
    for w, h in ((1.0, 0.0), (0.93, lift * 0.8), (0.62, lift), (0.30, lift)):
        rings.append(np.array([down(p, m) for p, m in zip(at + o * width * w, n)]) + n * h)
    edge = lerp(rings[3], at, 0.0) - o * width * 0.30
    rings.append(edge + n * lift * 0.2)
    rings.append(edge - o * 0.0018 - n * lift * 0.5)
    rings.append(edge + o * 0.002 - n * inner * 0.45)
    rings.append(edge + o * 0.010 - n * inner)
    t = []
    for i in range(len(rings) - 1):
        for j in range(K):
            a, b = i * K + j, i * K + (j + 1) % K
            t += [(a, b, b + K), (a, b + K, a + K)]
    v = np.concatenate(rings)
    t = np.array(t)
    p = Part(v, t, pal=pal)
    k = slice(K, 3 * K)  # 鋪在表面的那幾圈應該朝外
    if (p.n[k] * np.tile(n, (2, 1))).sum() < 0:
        p = Part(v, t[:, ::-1].copy(), pal=pal)
    p.line = np.repeat([0.5, 0.5, 0.5, 0.5, 0.5, 0.25, 0.25, 0.25], K)
    return p.rigid(CHEST) if bones is None else p.skin(bones(p.v))


def stand_collar(loop, target, pal, height=0.036, lean=0.45, thick=0.0042, K=30, gap=0.0, drop=0.008):
    """立領：從領口往上圍著脖子的一圈，往脖子靠一點。lean：上緣往脖子收多少　gap：前面中間敞開多寬（公尺，拉鍊拉開一點）　drop：前面比後面低多少"""
    P = np.concatenate([loop, loop[:1]])
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    s = np.linspace(0, d[-1], K + 1)[:-1]
    at = np.stack([np.interp(s, d, P[:, i]) for i in range(3)], 1)
    for _ in range(2):
        at = (at * 2 + np.roll(at, 1, 0) + np.roll(at, -1, 0)) / 4
    a = np.arctan2(at[:, 0], -(at[:, 2] - 0.004))
    top = np.stack([np.sin(a) * 0.0560, np.zeros(K), 0.004 - np.cos(a) * 0.0600], 1)  # 脖子外面一圈
    f = (1 + np.cos(a)) / 2  # 1：正前面
    out = unit((at - top) * vec(1, 0, 1)) * 0 + unit(np.stack([np.sin(a), np.zeros(K), -np.cos(a)], 1))

    def ring(h, o):  # h：往上幾成，o：往外多少
        p = lerp(at, top + vec(0, 1, 0) * at[:, 1:2], lean * h)
        return p + vec(0, 1, 0) * (h * (height - drop * f))[:, None] + out * o + vec(0, 1, 0) * (gap * 0)
    rings = [ring(-0.28, 0.002), ring(0.02, thick), ring(0.5, thick * 1.05), ring(0.95, thick), ring(1.0, thick * 0.35), ring(0.97, -0.0012), ring(0.45, -0.001), ring(-0.15, 0.001)]
    g = loft(rings, None, None, pal=pal)
    if (g.n[K:3 * K] * np.tile(out, (2, 1))).sum() < 0:
        g = Part(g.v, g.t[:, ::-1].copy(), pal=pal)
    g.line = np.repeat([0.25, 0.5, 0.75, 0.75, 0.75, 0.5, 0.25, 0.25], K)
    return g.rigid(CHEST)


def arm_ring(pal, at, r, width, thick=0.0032, K=18, side=1, bones=None, squash=(1, 1), c=None):
    """袖口、護腕：手臂上的一圈，有厚度。at：離肩膀多遠（下緣）　r：裡面的半徑"""
    s = np.array([-width, -width + 0.0006, -width * 0.5, -0.0010, 0.0, -0.002, -0.012])
    g = np.array([-0.001, thick, thick * 1.15, thick, thick * 0.3, -thick * 0.5, -thick * 0.8])
    path = SHR2 + (at + s)[:, None] * ARM_DIR
    p = tube(path, (r + g) * squash[0], (r + g) * squash[1], ref=PALM_DIR, K=K, cap0=None, cap1=None, pal=pal)
    if bones is None:
        p.rigid(SWR)
    elif np.isscalar(bones):
        p.rigid(bones)
    else:
        p.skin(bones(p.v))
    return p if side > 0 else p.mirror(SWAP2)


SWAP2 = {**SWAP, TWR: TWL, TWL: TWR, WRR: WRL, WRL: WRR, SWR: SWL, SWL: SWR, HBL: HANDR}
