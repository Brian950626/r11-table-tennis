"""球場：球桌（桌面的顏色和線由 view3d.js 畫，這裡只做側面、桌腳、網柱）、圍板、裁判桌、球拍，
還有兩張用 Blender 的 Cycles 算好的圖：遠處的看台（有景深）和照在地板上的燈光。

座標跟 engine.js 一樣：y 朝上、桌面 = 0、z 朝玩家、x 朝玩家右手，單位是公尺。
"""
import os
from shapes import *

HX, HZ, NET_H, FLOOR = 0.7625, 1.37, 0.1525, -0.76
NET_X = HX + 0.1525
FENCE_Z, FENCE_X, FENCE_H = -4.1, 4.9, 0.72
CLOTH, SHINY, PLAIN = 0, 3, 4
FONT = None


class Model:
    def __init__(self):
        self.parts, self.pal, self.names, self.chains = [], [], {}, []

    def color(self, name, base, shade, mat=CLOTH):
        if name not in self.names:
            self.names[name] = len(self.pal)
            self.pal.append((base, shade, mat))
        return self.names[name]

    def add(self, *parts):
        for p in parts:
            self.add(*p) if isinstance(p, (list, tuple)) else self.parts.append(p)
        return self


def rounded_rect(w, h, r, n=5):
    pts = []
    for cx, cy, a0 in ((w - r, h - r, 0), (r - w, h - r, 90), (r - w, r - h, 180), (w - r, r - h, 270)):
        for k in range(n):
            a = math.radians(a0 + 90 * k / (n - 1))
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return np.array(pts)


def block(c, half, pal, bevel=0.004):
    """小倒角的方塊（c 是中心、half 是三邊的一半）"""
    c, h = np.asarray(c, float), np.asarray(half, float)
    b = min(bevel, float(h.min()) * 0.9)
    o = rounded_rect(h[0], h[2], b, 2)
    ring = lambda y, k: np.column_stack([o[:, 0] * k[0], np.full(len(o), y), o[:, 1] * k[1]]) + c
    s = ((h[0] - b) / h[0], (h[2] - b) / h[2])
    return loft([ring(-h[1], s), ring(-h[1] + b, (1, 1)), ring(h[1] - b, (1, 1)), ring(h[1], s)], 'flat', 'flat', pal=pal)


def bar(a, b, w, d, pal, up=(0, 1, 0)):
    """方管：從 a 到 b"""
    return tube(np.array([a, b], float), w, d, ref=up, K=8, n=6, cap0='flat', cap1='flat', pal=pal, phase=math.pi / 8)


def table():
    M = Model()
    top = M.color('top', '#2a66b8', '#143a78')
    frame = M.color('frame', '#2c3a52', '#141c2c')
    leg = M.color('leg', '#c3ccda', '#515d72', SHINY)
    dark = M.color('dark', '#2b313c', '#12151c', SHINY)
    foot = M.color('foot', '#171a21', '#0a0c10')
    accent = M.color('accent', '#ffb627', '#b06d10')
    # 桌板的側面和底框
    M.add(block((0, -0.0135, 0), (HX, 0.0125, HZ), top, 0.003))
    for sx in (-1, 1):
        M.add(block((sx * (HX - 0.022), -0.043, 0), (0.012, 0.018, HZ - 0.02), frame))
    for z in (-HZ + 0.022, -0.012, 0.012, HZ - 0.022):
        M.add(block((0, -0.043, z), (HX - 0.03, 0.018, 0.011), frame))
    # 兩組桌腳：上面往內收、下面往外張的梯形架，加一根橫桿和斜撐
    for sz in (-1, 1):
        z = sz * (HZ - 0.34)
        for sx in (-1, 1):
            M.add(bar((sx * 0.56, -0.055, z), (sx * 0.62, FLOOR + 0.035, z), 0.021, 0.030, leg, (0, 0, 1)))
            M.add(tube(np.array([[sx * 0.62, FLOOR + 0.040, z], [sx * 0.62, FLOOR + 0.030, z], [sx * 0.62, FLOOR + 0.002, z]]), [0.020, 0.034, 0.038], K=12, pal=foot, cap0='flat', cap1='flat'))
            M.add(bar((sx * 0.55, -0.06, z - sz * 0.02), (sx * 0.30, -0.055, sz * 0.40), 0.010, 0.010, dark))
            M.add(bar((sx * 0.592, -0.42, z), (sx * 0.30, -0.06, sz * 0.40), 0.009, 0.009, dark))
        M.add(bar((-0.612, FLOOR + 0.13, z), (0.612, FLOOR + 0.13, z), 0.017, 0.014, leg))
        M.add(block((0, FLOOR + 0.13, z + 0.0155), (0.17, 0.0165, 0.002), accent, 0.001))
        M.add(bar((-0.56, -0.066, z), (0.56, -0.066, z), 0.013, 0.013, dark))
    # 中間的輪架
    for sx in (-1, 1):
        M.add(bar((sx * 0.30, -0.06, -0.16), (sx * 0.30, FLOOR + 0.10, -0.05), 0.013, 0.013, dark, (1, 0, 0)))
        M.add(bar((sx * 0.30, -0.06, 0.16), (sx * 0.30, FLOOR + 0.10, 0.05), 0.013, 0.013, dark, (1, 0, 0)))
        for z in (-0.05, 0.05):
            M.add(tube(np.array([[sx * 0.30 - 0.016, FLOOR + 0.062, z], [sx * 0.30 - 0.013, FLOOR + 0.062, z], [sx * 0.30 + 0.013, FLOOR + 0.062, z], [sx * 0.30 + 0.016, FLOOR + 0.062, z]]), [0.052, 0.060, 0.060, 0.052], ref=(0, 1, 0), K=14, pal=foot, cap0='flat', cap1='flat'))
    # 網柱和夾座
    for sx in (-1, 1):
        x = sx * NET_X
        M.add(tube(np.array([[x, -0.050, 0], [x, -0.047, 0], [x, NET_H + 0.004, 0], [x, NET_H + 0.010, 0]]), [0.008, 0.0105, 0.0105, 0.006], K=10, pal=leg, cap0='flat', cap1='flat'))
        M.add(block((sx * (HX + 0.077), -0.040, 0), (0.080, 0.007, 0.016), dark), block((sx * (HX + 0.012), -0.018, 0), (0.010, 0.026, 0.024), dark), block((sx * (HX - 0.030), 0.0045, 0), (0.045, 0.0040, 0.020), dark))
        M.add(tube(np.array([[x, -0.058, 0], [x, -0.080, 0]]), [0.017, 0.015], K=10, pal=foot, cap0='flat', cap1='flat'))
    occlusion(M.parts, 0.35, 32, extra=[block((0, FLOOR - 0.05, 0), (3, 0.05, 3), 0), block((0, -0.002, 0), (HX, 0.0015, HZ), 0)])
    return M


def fence_panel(M, cx, cz, yaw, word, cols, seed):
    """一片圍板：布面、上緣的亮邊、兩隻腳、字"""
    face, trim, foot, ink = cols
    w, h = 0.69, FENCE_H / 2
    P = []
    o = rounded_rect(w, h, 0.03, 4)
    ring = lambda k, z: np.column_stack([o * k, np.full(len(o), z)])
    P.append(loft([ring(0.985, -0.014), ring(1, -0.010), ring(1, 0.010), ring(0.985, 0.014)], 'flat', 'flat', pal=face))
    P.append(block((0, h - 0.012, 0), (w - 0.02, 0.013, 0.019), trim, 0.003))
    for sx in (-1, 1):
        P.append(block((sx * (w - 0.14), -h - 0.006, 0), (0.016, 0.012, 0.11), foot, 0.004))
    t = text(word, 0.26 if len(word) < 6 else 0.155, FONT, 2)
    t.pal = ink
    P.append(t.move(0, -0.02, 0.0160))
    m = rot((0, 1, 0), yaw)
    for p in P:
        p.turn(m).move(cx, FLOOR + h + 0.018, cz)
    M.add(P)


def arena():
    M = Model()
    face = M.color('face', '#17647a', '#0a3442')
    trim = M.color('trim', '#7fe4f2', '#2b8ea6')
    foot = M.color('foot', '#20262e', '#0c0f13', SHINY)
    ink = M.color('ink', '#e6f8fb', '#9cc4cd', PLAIN)
    orange = M.color('orange', '#ffb627', '#b06d10')
    white = M.color('white', '#eef3f8', '#9aa8b8')
    dark = M.color('dark', '#26303c', '#10151c', SHINY)
    cloth = M.color('cloth', '#123f52', '#08212c')
    top = M.color('top', '#3c5a68', '#1c303a')
    cols = (face, trim, foot, ink)
    r = np.random.default_rng(4)
    k = 0
    for i in range(-4, 4):  # 後面一排
        fence_panel(M, i * 1.42 + 0.71, FENCE_Z, float(r.uniform(-0.8, 0.8)), 'R-11' if k % 2 else 'TABLE TENNIS', cols, k)
        k += 1
    for sx in (-1, 1):  # 兩邊各一排
        for i in range(6):
            fence_panel(M, sx * 5.72, FENCE_Z + 0.75 + i * 1.42, -sx * 90 + float(r.uniform(-0.8, 0.8)), 'TABLE TENNIS' if (i + (sx > 0)) % 2 else 'R-11', cols, k)
            k += 1
    # 兩邊的裁判桌：桌布、翻牌計分板、水瓶
    for sx in (-1, 1):
        x, z, y = sx * 3.25, -0.25, FLOOR + 0.70
        M.add(block((x, y, z), (0.30, 0.012, 0.52), top, 0.004))
        M.add(block((x - sx * 0.29, y - 0.30, z), (0.008, 0.30, 0.50), cloth, 0.002))
        M.add(block((x, y - 0.30, z + 0.50), (0.28, 0.30, 0.008), cloth, 0.002), block((x, y - 0.30, z - 0.50), (0.28, 0.30, 0.008), cloth, 0.002))
        t = text('R-11', 0.22, FONT, 2)
        t.pal = ink
        M.add(t.turn(rot((0, 1, 0), -sx * 90)).move(x - sx * 0.301, y - 0.28, z))
        M.add(tube(np.array([[x, y + 0.045, z - 0.36], [x, y + 0.045, z - 0.33], [x, y + 0.045, z - 0.13], [x, y + 0.045, z - 0.10]]), [0.030, 0.036, 0.036, 0.030], [0.05, 0.058, 0.058, 0.05], ref=(0, 1, 0), K=10, pal=orange if sx > 0 else trim))
        M.add(tube(np.array([[x - sx * 0.05, y + 0.012, z + 0.38], [x - sx * 0.05, y + 0.15, z + 0.38], [x - sx * 0.05, y + 0.185, z + 0.38], [x - sx * 0.05, y + 0.21, z + 0.38]]), [0.032, 0.032, 0.014, 0.014], K=10, pal=trim, cap0='flat', cap1='flat'))
    # 毛巾籃
    for sx in (-1, 1):
        x, z = sx * 2.05, FENCE_Z + 0.34
        M.add(block((x, FLOOR + 0.17, z), (0.20, 0.17, 0.15), dark, 0.012), block((x, FLOOR + 0.345, z), (0.19, 0.012, 0.14), foot, 0.004))
        M.add(tube(np.array([[x - 0.15, FLOOR + 0.39, z], [x - 0.12, FLOOR + 0.40, z + 0.01], [x + 0.10, FLOOR + 0.40, z - 0.01], [x + 0.14, FLOOR + 0.385, z]]), [0.03, 0.045, 0.045, 0.028], [0.05, 0.075, 0.075, 0.05], ref=(0, 1, 0), K=10, pal=orange if sx < 0 else white))
    occlusion(M.parts, 0.5, 24, extra=[block((0, FLOOR - 0.05, 0), (9, 0.05, 9), 0)])
    return M


def paddle():
    """球拍：原點在手心，拍頭朝 +y，紅面朝 -z、黑面朝 +z"""
    M = Model()
    red = M.color('red', '#ec3347', '#a3162a', PLAIN)  # 膠皮是純色，不反光也不吃影子：一直看得清楚是紅面還是黑面，被人的影子蓋住時也一樣
    black = M.color('black', '#34343f', '#17171e', PLAIN)
    wood = M.color('wood', '#e6b97f', '#b27c46')
    grip = M.color('grip', '#c7813f', '#7e4a1e')
    edge = M.color('edge', '#f4f1ea', '#b9b3a6')
    n = 44
    th = np.arange(n) / n * TAU
    cy = 0.13
    # 拍面：接近圓的橢圓，靠拍柄那邊收窄
    x = np.sin(th) * 0.0775
    y = cy + np.cos(th) * 0.081
    neck = np.clip((cy - 0.045 - y) / 0.036, 0, 1)
    x = x * (1 - 0.10 * neck)
    ring = lambda k, z: np.column_stack([x * k, cy + (y - cy) * k, np.full(n, z)])
    M.add(loft([ring(0.985, -0.0032), ring(1.0, -0.0022), ring(1.0, 0.0022), ring(0.985, 0.0032)], 'flat', 'flat', pal=edge))
    # 膠皮：下緣切成直線
    yb = cy - 0.064
    yr = np.maximum(y, yb)
    rub = lambda k, z: np.column_stack([x * k * np.where(y < yb, 0.98, 1), cy + (yr - cy) * k, np.full(n, z)])
    M.add(loft([rub(0.988, -0.0030), rub(0.988, -0.0066), rub(0.97, -0.0074)], None, 'flat', pal=red))
    M.add(loft([rub(0.988, 0.0030), rub(0.988, 0.0066), rub(0.97, 0.0074)], None, 'flat', pal=black))
    # 拍肩和拍柄（尾端張開）
    M.add(loft([np.column_stack([np.array([-1, 1, 1, -1]) * w, np.full(4, yy), np.array([-1, -1, 1, 1]) * 0.0034]) for yy, w in ((0.034, 0.013), (0.050, 0.020), (0.062, 0.036), (0.070, 0.046))], 'flat', 'flat', pal=wood))
    yy = np.array([0.052, 0.049, 0.030, 0.0, -0.030, -0.050, -0.056])
    M.add(tube(np.stack([np.zeros(7), yy, np.zeros(7)], 1), [0.0085, 0.0108, 0.0112, 0.0110, 0.0112, 0.0122, 0.0105], [0.0125, 0.0142, 0.0138, 0.0135, 0.0145, 0.0172, 0.0150], ref=(0, 0, 1), K=12, n=2.8, cap0='flat', cap1='flat', pal=grip))
    occlusion(M.parts, 0.05, 24)
    for p in M.parts:
        p.line = 0.9
    return M


# ---------------- 用 Cycles 算的兩張圖 ----------------
def scene(samples):
    import addon_utils
    bpy.ops.wm.read_factory_settings(use_empty=True)
    addon_utils.enable('cycles', default_set=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    s.cycles.device = 'CPU'
    s.cycles.samples = samples
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 4
    s.world = bpy.data.worlds.new('w')
    s.world.use_nodes = True
    s.world.node_tree.nodes['Background'].inputs[0].default_value = (0.01, 0.03, 0.04, 1)
    s.world.node_tree.nodes['Background'].inputs[1].default_value = 0.35
    s.view_settings.view_transform = 'AgX'
    return s


def lin(h):
    c = [int(h[k:k + 2], 16) / 255 for k in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


_mats = {}


def mat(h, rough=0.7, emit=0.0):
    key = (h, rough, emit)
    if key not in _mats:
        m = bpy.data.materials.new(str(key))
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*lin(h), 1)
        b.inputs['Roughness'].default_value = rough
        if emit:
            b.inputs['Emission Color'].default_value = (*lin(h), 1)
            b.inputs['Emission Strength'].default_value = emit
        _mats[key] = m
    return _mats[key]


def G(x, y, z):
    """遊戲座標 → Blender 座標（z 朝上）"""
    return (x, -z, y)


def put(name, verts, faces, m, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([G(*v) for v in verts], [], faces)
    me.materials.append(m)
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def put_part(p, m, smooth=True):
    return put('p', p.v, [tuple(int(k) for k in q) for q in p.t], m, smooth)


def slab(x0, x1, y0, y1, z0, z1, m):
    v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    ob = put('s', v, f, m)
    ob.data.validate()
    return ob


def lamp(x, y, z, w, d, power, color=(1, 0.93, 0.82), to=None):
    li = bpy.data.lights.new('l', 'AREA')
    li.shape, li.size, li.size_y, li.energy, li.color = 'RECTANGLE', w, d, power, color
    ob = bpy.data.objects.new('l', li)
    ob.location = G(x, y, z)
    if to is not None:
        ob.rotation_euler = (Vector(G(*to)) - Vector(G(x, y, z))).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.collection.objects.link(ob)
    return ob


def shoot(s, path, w, h):
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.render.image_settings.file_format = 'PNG'
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)


BACKZ, BACKW, BACKH = -8.0, 14.0, 9.0


def person_mesh():
    """觀眾：頭、頭髮、上半身（肩膀和手臂），三塊共用的網格"""
    import bmesh
    out = []
    balls = [[((0, 0, 0.62), (0.105, 0.112, 0.125))], [((0, 0.022, 0.655), (0.122, 0.128, 0.118))],
             [((0, 0, 0.26), (0.165, 0.115, 0.30)), ((-0.19, -0.02, 0.34), (0.070, 0.075, 0.16)), ((0.19, -0.02, 0.34), (0.070, 0.075, 0.16)), ((-0.15, -0.16, 0.16), (0.065, 0.17, 0.065)), ((0.15, -0.16, 0.16), (0.065, 0.17, 0.065))]]
    for group in balls:
        bm = bmesh.new()
        for c, r in group:
            new = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)['verts']
            for v in new:
                v.co = Vector((v.co.x * r[0] + c[0], v.co.y * r[1] + c[1], v.co.z * r[2] + c[2]))
        me = bpy.data.meshes.new('c')
        bm.to_mesh(me)
        bm.free()
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        out.append(me)
    return out


def backdrop(path, samples=96, size=(1536, 494)):
    """遠處的看台：一階一階的座位和觀眾、LED 廣告、燈架。鏡頭對焦在球桌，所以看台是糊的"""
    _mats.clear()
    s = scene(samples)
    r = np.random.default_rng(11)
    wall, step, seatA, seatB = mat('#0c2a36'), mat('#16323d'), mat('#1d6478', 0.45), mat('#174a5e', 0.45)
    slab(-18, 18, FLOOR, FLOOR + 0.02, -9, 4, mat('#2a1510', 0.5))
    slab(-18, 18, FLOOR, FLOOR + 1.0, -9.2, -9.0, wall)
    # 前緣的 LED 看板：一段深、一段亮，字是立體的
    for k in range(-5, 5):
        x = k * 3.4 + 1.7
        slab(x - 1.62, x + 1.62, FLOOR + 0.30, FLOOR + 0.86, -9.0, -8.96, mat('#0f6f88' if k % 2 else '#14495c', 0.4, 0.55))
        slab(x - 1.62, x + 1.62, FLOOR + 0.30, FLOOR + 0.35, -8.96, -8.95, mat('#ffb56a', 0.4, 1.2))
    body = person_mesh()
    skins = [mat(h) for h in ('#f0c6a8', '#e0ab88', '#c98f6a', '#8f5f42')]
    hairs = [mat(h, 0.5) for h in ('#1c1614', '#2d1f18', '#4a3020', '#6b4a2c', '#23232b', '#8a6a3f')]
    shirts = [mat(h) for h in ('#9fb0ba', '#5c7a8c', '#2f4f6e', '#1f2f45', '#9a4a3c', '#b8843a', '#3e8f86', '#4c4468', '#26313a', '#6f97a6', '#22404e', '#35606e')]
    seat = []
    for m in (seatA, seatB):
        ob = put('seat', [(x, y, z) for z in (0, 0.05) for y in (0.0, 0.42) for x in (-0.225, 0.225)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m)
        b = ob.modifiers.new('b', 'BEVEL')
        b.width, b.segments = 0.03, 2
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(ob, do_unlink=True)
        seat.append(me)

    def inst(me, x, y, z, m=None, rz=0.0, k=1.0):
        ob = bpy.data.objects.new('i', me)
        ob.location, ob.rotation_euler, ob.scale = G(x, y, z), (0, 0, rz), (k, k, k)
        bpy.context.collection.objects.link(ob)
        if m is not None:
            if not me.materials:
                me.materials.append(None)
            ob.material_slots[0].link = 'OBJECT'
            ob.material_slots[0].material = m
        return ob
    for row in range(13):
        up = 0.6 if row >= 7 else 0.0  # 中間有一條走道和第二排 LED
        y0, z0 = FLOOR + 1.0 + row * 0.40 + up, -9.2 - row * 0.78 - (0.9 if up else 0)
        slab(-19, 19, y0 - 0.40, y0, z0 - 0.80, z0, step)
        if row == 7:
            slab(-19, 19, y0 - 1.0, y0 - 0.1, z0 + 0.86, z0 + 0.90, wall)
            slab(-19, 19, y0 - 0.72, y0 - 0.38, z0 + 0.90, z0 + 0.93, mat('#1c8aa3', 0.4, 0.8))
        full = 0.60 if row < 9 else 0.42
        for k in range(66):
            x = (k - 32.5) * 0.52
            if abs(abs(x) - 6.2) < 0.42:
                slab(x - 0.25, x + 0.25, y0, y0 + 0.012, z0 - 0.78, z0 - 0.02, mat('#24434f'))
                continue
            inst(seat[(k // 5 + row // 3) % 2], x, y0 + 0.36, z0 - 0.62)
            if r.random() > full:
                continue
            px, k2, rz = x + r.uniform(-0.06, 0.06), r.uniform(0.92, 1.08), r.uniform(-0.35, 0.35)
            py, pz = y0 + 0.34 + r.uniform(-0.03, 0.05) + (0.28 if r.random() < 0.05 else 0), z0 - 0.44 + r.uniform(-0.05, 0.05)
            inst(body[2], px, py, pz, shirts[r.integers(len(shirts))], rz, k2)
            inst(body[0], px, py, pz, skins[r.integers(len(skins))], rz, k2)
            inst(body[1], px, py, pz - 0.012, hairs[r.integers(len(hairs))], rz, k2)
            if r.random() < 0.035:  # 手機的光
                slab(px + 0.12, px + 0.20, py + 0.42, py + 0.54, pz + 0.30, pz + 0.31, mat('#dff4ff', 0.4, 9))
    # 屋頂、燈架和聚光燈
    slab(-20, 20, 9.6, 9.7, -24, 6, mat('#070d12', 0.9))
    truss = mat('#2b3a44', 0.35)
    for z, y in ((-11.0, 6.9), (-14.5, 8.0)):
        for dy in (0, 0.42):
            slab(-19, 19, y + dy - 0.03, y + dy + 0.03, z - 0.03, z + 0.03, truss)
        for k in range(-38, 38):
            x = k * 0.5
            put('d', [(x, y, z - 0.012), (x + 0.03, y, z - 0.012), (x + 0.28, y + 0.42, z - 0.012), (x + 0.25, y + 0.42, z - 0.012)], [(0, 1, 2, 3)], truss)
        for k in range(-7, 8):
            x = k * 2.45 + (0.6 if z < -12 else 0)
            slab(x - 0.20, x + 0.20, y - 0.40, y - 0.06, z - 0.16, z + 0.10, mat('#10161b', 0.5))
            put('e', [(x - 0.16, y - 0.36, z + 0.105), (x + 0.16, y - 0.36, z + 0.105), (x + 0.16, y - 0.10, z + 0.105), (x - 0.16, y - 0.10, z + 0.105)], [(0, 1, 2, 3)], mat('#fff0d2' if k % 3 else '#bfe9ff', 0.4, 42))
    # 光：場中間的大燈漏到看台前幾排，看台自己有一點冷色的頂光
    for x in (-6, 0, 6):
        lamp(x, 7.5, -3.5, 5, 1.5, 300, (1, 0.90, 0.76), to=(x * 1.1, 1.5, -11))
        lamp(x * 1.5, 8.9, -14.0, 6, 3, 170, (0.62, 0.90, 1.0), to=(x * 1.5, 2.0, -13.5))
    cam = bpy.data.cameras.new('cam')
    co = bpy.data.objects.new('cam', cam)
    bpy.context.collection.objects.link(co)
    cy, cz = 2.5, 6.0
    D = cz - BACKZ
    co.location, co.rotation_euler = G(0, cy, cz), (math.pi / 2, 0, 0)
    cam.sensor_fit, cam.sensor_width = 'HORIZONTAL', 36
    cam.lens = 36 * D / (2 * BACKW)
    cam.shift_y = (FLOOR + BACKH / 2 - cy) / (2 * BACKW)
    cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop, cam.dof.aperture_blades = True, 6.0, 0.115, 0
    s.camera = co
    s.view_settings.exposure = 0.55
    shoot(s, path, *size)


def floor_light(path, samples=96, size=512):
    """照在地板上的光（白色地板從正上方看）：球桌、圍板的影子都是軟的。鏡頭看不到球桌，但影子還在"""
    _mats.clear()
    s = scene(samples)
    s.view_settings.view_transform = 'Standard'
    s.world.node_tree.nodes['Background'].inputs[0].default_value = (0.35, 0.42, 0.5, 1)
    s.world.node_tree.nodes['Background'].inputs[1].default_value = 0.16
    w = mat('#ffffff', 1.0)
    put('floor', [(-9, FLOOR, 10), (9, FLOOR, 10), (9, FLOOR, -9), (-9, FLOOR, -9)], [(0, 1, 2, 3)], w)
    for M, m in ((table(), mat('#20406a')), (arena(), mat('#11485a'))):
        for p in M.parts:
            put_part(p, m).visible_camera = False
    slab(-HX, HX, -0.02, 0.0, -HZ, HZ, mat('#2458a0')).visible_camera = False
    for x in (-2.7, 0, 2.7):
        for z in (-2.6, 0.2, 3.0):
            lamp(x, 5.2, z, 1.5, 0.5, 105, (1, 0.93, 0.84), to=(x * 0.55, FLOOR, z * 0.75))
    cam = bpy.data.cameras.new('cam')
    co = bpy.data.objects.new('cam', cam)
    bpy.context.collection.objects.link(co)
    cam.type, cam.ortho_scale = 'ORTHO', 14
    co.location, co.rotation_euler = G(0, 6.5, 1), (0, 0, 0)  # 往下看，圖的上面是 -z
    s.camera = co
    shoot(s, path, size, size)
