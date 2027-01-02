"""用 Blender 做出遊戲的 3D 模型，寫成 models/base.js（球場、球桌、球拍、共用的身體、玩家）和每個造型一個 models/<造型>.js。

  python -m venv venv && venv/bin/pip install bpy scikit-image scipy pillow   # bpy 就是 Blender，5.3 版要用 Python 3.13
  venv/bin/python models/build.py            # 全部重做，約 2 分鐘
  venv/bin/python models/build.py classic    # 只重做這個造型；base.js 的東西（table、player…）也能一個一個重做，其他的沿用快取

遊戲本身不需要 Blender：做好的 .js 直接放在網站上。做完要跑 node cache.test.js --fix 更新版本號。
字型要另外下載 Saira Condensed ExtraBold（Google Fonts，SIL Open Font License），放在 models/.cache/，或用 R11_FONT 指定檔案。
新的人物（cast.py 裡有 vroid.py 底模的，現在是 classic）還要下載 VRoid 的 CC0 底模 Base_Female.vrm
（https://opengameart.org/content/vroid-studio-cc0-models），放在 models/.cache/，或用 R11_VROID 指定檔案。底模不放進 repo。
R11_MODEL_CACHE：快取放哪裡（預設 models/.cache/）。R11_FAST=1：遠景的圖先算小張的，試的時候比較快。
"""
import base64
import json
import os
import pickle
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CACHE = os.environ.get('R11_MODEL_CACHE', os.path.join(HERE, '.cache'))
FONT = os.environ.get('R11_FONT', os.path.join(CACHE, 'SairaCondensed-ExtraBold.ttf'))
LINES = [0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 2]
PROPS, PICTURES = ['table', 'arena', 'paddle'], ['back', 'floor']


def pack(parts, moves=None):
    """很多塊網格 → 一份頂點資料（位置 u16×3、法線 i8×2、顏色和外框 u8、遮蔽 u8、光澤 u8、骨頭 u8×4、權重 u8×4）。
    有貼圖的多一份座標（uv u16×2）；moves：每一塊的表情位移 { 表情: (頂點數, 3) }，存成 i8×3 和一個倍率；blend 的部分（睫毛）排在最後面，solid 是前面不透明的有幾個三角形"""
    import numpy as np
    if any(getattr(p, 'blend', False) for p in parts):
        order = sorted(range(len(parts)), key=lambda i: getattr(parts[i], 'blend', False))
        parts, moves = [parts[i] for i in order], moves and [moves[i] for i in order]
    v = np.concatenate([p.v for p in parts])
    n = np.concatenate([p.n for p in parts])
    line = np.concatenate([np.broadcast_to(np.asarray(p.line, float), len(p.v)) for p in parts])
    pal = np.concatenate([np.full(len(p.v), p.pal) for p in parts]) | (np.argmin(np.abs(line[:, None] - np.array(LINES)), 1) << 5)
    ao = np.concatenate([p.ao for p in parts])
    u = np.concatenate([p.u for p in parts])
    bone = np.concatenate([p.bone for p in parts])
    wt = np.concatenate([p.wt for p in parts])
    off, t = 0, []
    for p in parts:
        t.append(p.t + off)
        off += len(p.v)
    t = np.concatenate(t)
    lo, hi = v.min(0), v.max(0)
    if moves:  # 表情會把頂點移到外面一點
        lo, hi = lo - 0.012, hi + 0.012
    size = np.maximum(hi - lo, 1e-6)
    q = np.round((v - lo) / size * 65535).astype(np.uint16)
    w = np.floor(wt * 255).astype(int)
    w[np.arange(len(w)), np.argmax(wt, 1)] += 255 - w.sum(1)  # 加起來剛好 255
    # 法線壓成兩個數字（八面體攤平）
    n = n / np.abs(n).sum(1, keepdims=True)
    low = n[:, 2] < 0
    o = n[:, :2].copy()
    o[low] = (1 - np.abs(n[low][:, 1::-1])) * np.where(n[low][:, :2] >= 0, 1, -1)
    more, extra = [], {}
    if any(p.uv is not None for p in parts):
        extra['uv'] = (16, 2, '<u2')
        more.append(np.round(np.clip(np.concatenate([np.zeros((len(p.v), 2)) if p.uv is None else p.uv for p in parts]), 0, 1) * 65535).astype(int))
    scale = {}
    for name in (moves[0] if moves else ()):
        d = np.concatenate([x[name] for x in moves])
        scale[name] = float(max(np.abs(d).max(), 1e-6)) / 127
        extra['move.' + name] = (sum(x.shape[1] for x in more) + 16, 3, 'i1')
        more.append(np.round(d / scale[name]).astype(int))
    # 一模一樣的頂點合併
    key = np.concatenate([q.astype(int), np.round(o * 127).astype(int), pal[:, None], np.round(ao * 255).astype(int)[:, None], np.round(np.clip(u, 0, 1) * 255).astype(int)[:, None], np.where(w > 0, bone, 0), w] + more, 1)
    uniq, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    order = np.argsort(first)
    rank = np.empty_like(order)
    rank[order] = np.arange(len(order))
    t = rank[inv.ravel()[t.ravel()]].reshape(-1, 3)
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    k = uniq[order]
    assert len(k) < 65536, len(k)
    out = {
        'n': len(k), 't': len(t), 'min': [round(float(x), 5) for x in lo], 'size': [round(float(x), 5) for x in size],
        'pos': k[:, 0:3].astype('<u2').tobytes(), 'nrm': k[:, 3:5].astype(np.int8).tobytes(), 'pal': k[:, 5].astype(np.uint8).tobytes(),
        'ao': k[:, 6].astype(np.uint8).tobytes(), 'u': k[:, 7].astype(np.uint8).tobytes(), 'bone': k[:, 8:12].astype(np.uint8).tobytes(),
        'wt': k[:, 12:16].astype(np.uint8).tobytes(), 'idx': t.astype('<u2').tobytes(),
    }
    for name, (at, size, kind) in extra.items():
        out[name] = k[:, at:at + size].astype(kind).tobytes()
    if scale:
        out['moves'] = {name: round(x, 8) for name, x in scale.items()}
    if any(getattr(p, 'blend', False) for p in parts):  # 透明的部分從第幾個三角形開始（上面合併頂點時會丟掉壓扁的三角形，所以用頂點來認）
        clear = np.zeros(len(v), bool)
        off = 0
        for p in parts:
            clear[off:off + len(p.v)] = getattr(p, 'blend', False)
            off += len(p.v)
        out['solid'] = int((~clear[first[order]][t[:, 0]]).sum())
    return out


def squeeze(m, at, grid=0.00015):
    """新的人物的檔案格式（view3d.js 的 unpack 解開）：頂點照第一次用到的順序排，每一欄只記「跟上一個差多少」，一個數字寫成一個字元。
    不用 base64，網站的 gzip 才壓得動，傳輸量少四成。位置記到 grid 公尺。at：前面已經有幾個字元。回傳 (目錄, 文字)"""
    import numpy as np
    get = lambda k, t, c: np.frombuffer(m[k], t).reshape(-1, c).astype(int)
    idx = get('idx', '<u2', 1).ravel()
    uniq, first = np.unique(idx, return_index=True)
    seq = uniq[np.argsort(first)]
    rank = np.full(m['n'], -1)
    rank[seq] = np.arange(len(seq))
    idx = rank[idx]
    seen = np.maximum.accumulate(np.concatenate([[-1], idx]))[:-1] + 1  # 到這裡出現過幾個頂點：新的頂點記 0
    step = [max(1, round(grid / (x / 65535))) for x in m['size']]
    zig = lambda d: np.where(d >= 0, 2 * d, -2 * d - 1)
    diff = lambda x: zig(np.diff(x, prepend=0))
    cols = [seen - idx]
    cols += [diff(np.round(get('pos', '<u2', 3)[seq, k] / step[k]).astype(int)) for k in range(3)]
    cols += [diff(np.round(get('nrm', 'i1', 2)[seq, k] / 2).astype(int)) for k in range(2)]
    cols += [diff(np.round(get(k, 'u1', 1)[seq, 0] / q).astype(int)) for k, q in (('pal', 1), ('ao', 8), ('u', 2))]
    w, b = get('wt', 'u1', 4)[seq], get('bone', 'u1', 4)[seq]
    by = np.argsort(-w, 1, kind='stable')  # 權重最大的排第一個：它不用記，是剩下的
    w, b = np.take_along_axis(w, by, 1), np.take_along_axis(b, by, 1)
    cols += [b[:, k] for k in range(4)] + [np.round(w[:, k] / 8).astype(int) for k in (1, 2, 3)]
    cols += [diff(np.round(get('uv', '<u2', 2)[seq, k] / 16).astype(int)) for k in range(2)]
    cols += [diff(np.round(get('move.' + n, 'i1', 3)[seq, k] / 2).astype(int)) for n in m.get('moves', {}) for k in range(3)]
    planes, text = [], []
    for c in cols:
        assert c.min() >= 0 and c.max() < 65536
        two = int(c.max() > 255)
        planes.append(1 + two)
        for v in (c & 255, c >> 8)[:1 + two]:
            text.append(''.join(map(chr, np.where(v < 95, v + 32, v + 66))))  # 避開控制字元和看不見的字
    d = {k: x for k, x in m.items() if not isinstance(x, bytes)}
    d.update(n=len(seq), z=[at, *step, *planes])
    return d, ''.join(text)


def picture(png, quality):
    """PNG → WebP，回傳 data: 網址"""
    import io
    from PIL import Image
    im = Image.open(png).convert('RGB')
    f = io.BytesIO()
    im.save(f, 'WEBP', quality=quality, method=6)
    return 'data:image/webp;base64,' + base64.b64encode(f.getvalue()).decode()


def anime(name, P):
    """新的人物（vroid.py）：身體、衣服、頭髮一份，臉另外一份（表情會動），共用一張貼圖"""
    import io
    import shapes
    F = P.face
    shapes.occlusion(P.parts, 0.16, 36, extra=F.parts)
    shapes.occlusion(F.parts, 0.05, 48, extra=P.parts)
    shapes.occlusion([P.fist], 0.16, 36)  # 跟張開的手疊在一起，明暗要分開算
    P.add(P.fist)
    f = io.BytesIO()
    P.sheet.im.save(f, 'WEBP', quality=88, method=6, exact=True)
    out = dict(pack(P.parts), base=None, colors=P.pal, chains=P.chains, rig=P.rig, tex='data:image/webp;base64,' + base64.b64encode(f.getvalue()).decode())
    face = dict(pack(F.parts, F.moves), iris=F.iris, eyes=F.eyes)
    for n, m in ((name, out), (name + '.face', face)):
        with open(os.path.join(CACHE, n + '.pkl'), 'wb') as f:
            pickle.dump(m, f)
    P.sheet.im.save(os.path.join(CACHE, name + '.png'))
    tris = {}
    for p in P.parts:
        k = next((n for n, i in P.names.items() if i == p.pal), '?')
        tris[k] = tris.get(k, 0) + len(p.t)
    print(f'{name}: {out["n"]} + {face["n"]} 個頂點、{out["t"]} + {face["t"]} = {out["t"] + face["t"]} 個三角形，貼圖 {len(out["tex"]) * 3 // 4096} KB', tris)


def make(name):
    import shapes
    import people
    import cast
    import arena
    cast.FONT = arena.FONT = FONT
    os.makedirs(CACHE, exist_ok=True)
    out = {}
    if name in PROPS:
        M = getattr(arena, name)()
        out = pack(M.parts)
        out['colors'] = M.pal
    elif name in PICTURES:
        png = os.path.join(CACHE, name + '.png')
        fast = os.environ.get('R11_FAST')
        if name == 'back':
            arena.backdrop(png, 24 if fast else 128, (768, 247) if fast else (1536, 494))
        else:
            arena.floor_light(png, 24 if fast else 128, 256 if fast else 512)
        out = {'src': picture(png, 78 if name == 'back' else 84)}
    elif name in ('girl', 'boy'):
        P = people.Person(name)
        cast.base_colors(P, cast.FAIR, ('#fff', '#ccc'), ('#fff', '#ccc'))
        people.body(P, P.names['skin'], boy=name == 'boy')
        people.socks(P, P.names['sock'])
        people.shoes(P, P.names['shoe'], P.names['sole'], 1.06 if name == 'boy' else 1.0)
        shapes.occlusion(P.parts, 0.16, 36)
        fist = people.hand_fist(P.names['skin'])  # 跟張開的手疊在一起，明暗要分開算
        shapes.occlusion([fist], 0.16, 36)
        P.add(fist)
        out = pack(P.parts)
    elif name in cast.CAST:
        P = cast.CAST[name]()
        if hasattr(P, 'face'):
            return anime(name, P)
        B = people.Person('b')
        cast.base_colors(B, cast.FAIR, ('#fff', '#ccc'), ('#fff', '#ccc'))
        people.body(B, 0, boy=P.boy)
        shapes.occlusion(P.parts, 0.16, 36, extra=B.parts)
        out = pack(P.parts)
        out['base'] = 'boy' if P.boy else 'girl'
        out['colors'] = P.pal
        out['chains'] = P.chains
        if name == 'player':  # 玩家 2：同一個模型，只換顏色
            two = [(*cast.PLAYER2.get(n, ()), *P.pal[k][len(cast.PLAYER2.get(n, ())):]) for n, k in P.names.items()]
            with open(os.path.join(CACHE, 'player2.pkl'), 'wb') as f:
                pickle.dump({'colors': two}, f)
    else:
        raise SystemExit('沒有這個模型：' + name)
    with open(os.path.join(CACHE, name + '.pkl'), 'wb') as f:
        pickle.dump(out, f)
    print(f'{name}: {out["n"]} 個頂點、{out["t"]} 個三角形' if 'n' in out else f'{name}: {len(out["src"]) // 1024} KB')


def write(file, names):
    """把快取裡的模型寫成 models/<file>.js：一大串 base64 的二進位資料，加上一份目錄"""
    import people
    ls = lambda v: [round(float(x), 5) for x in v]
    blob, text, meta = bytearray(), '', {}
    if file == 'base':
        meta['rig'] = {'hip': ls(people.HIP), 'sc': ls(people.SC), 'neck': ls(people.NECK), 'head': ls(people.HC), 'hipX': people.HIPX, 'knee': people.KNEE_Y, 'ankle': people.ANKLE_Y,
                       'shoulder': ls(people.SHR), 'elbow': ls(people.ELR), 'hand': ls(people.HAR), 'blade': 0.13}
    for name in names:
        with open(os.path.join(CACHE, name + '.pkl'), 'rb') as f:
            m = pickle.load(f)
        if 'uv' in m:
            meta[name], t = squeeze(m, len(text), 0.00006 if 'moves' in m else 0.00015)
            text += t
            continue
        d = {}
        for k, x in m.items():
            if isinstance(x, bytes):
                while len(blob) % 4:
                    blob.append(0)
                d[k] = len(blob)
                blob += x
            else:
                d[k] = x
        meta[name] = d
    assert not (text and blob), '一個檔案裡不能兩種格式混在一起'
    b64 = text.replace('\\', '\\\\').replace("'", "\\'") or base64.b64encode(bytes(blob)).decode()
    js = ("// 這個檔案是 models/build.py 用 Blender 做出來的，不要手改；要改模型請改 models/ 裡的程式再重做。\n"
          "(function (root) {\n  'use strict';\n"
          f"  const META = {json.dumps(meta, ensure_ascii=False, separators=(',', ':'))};\n"
          f"  const DATA = '{b64}';\n"
          "  const API = { META, DATA };\n"
          f"  if (typeof module !== 'undefined' && module.exports) module.exports = API; else (root.R11Models = root.R11Models || {{}})['{file}'] = API;\n"
          "})(this);\n")
    path = os.path.join(HERE, file + '.js')
    with open(path, 'w', encoding='utf-8') as f:
        f.write(js)
    import gzip
    print(f'models/{file}.js: {len(js) / 1024:.0f} KB（壓縮後 {len(gzip.compress(js.encode(), 9)) / 1024:.0f} KB）')


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == '--one':
        make(sys.argv[2])
        sys.exit(0)
    import cast
    base = PROPS + PICTURES + ['girl', 'boy'] + ['player']  # 每次都要用到的放一個檔案，造型一個一個檔案（選到才下載）
    skins = [n for n in cast.CAST if n != 'player']
    everything = base + skins
    todo = sys.argv[1:] or everything
    # 每個模型各開一個程序，同時做
    jobs, fails = [], 0
    for name in todo:
        while len([j for j in jobs if j.poll() is None]) >= (os.cpu_count() or 2):
            next(j for j in jobs if j.poll() is None).wait()
        jobs.append(subprocess.Popen([sys.executable, os.path.abspath(__file__), '--one', name]))
    for j in jobs:
        fails += j.wait() != 0
    if fails:
        raise SystemExit(f'{fails} 個模型失敗')
    have = lambda n: os.path.exists(os.path.join(CACHE, n + '.pkl'))
    if any(n in base for n in todo):
        write('base', [n for n in base + ['player2'] if have(n)])
    for n in skins:
        if n in todo:
            write(n, [q for q in (n, n + '.face') if have(q)])
