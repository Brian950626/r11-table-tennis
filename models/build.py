"""用 Blender 做出遊戲的 3D 模型，寫成 models/base.js（球場、球桌、球拍、共用的身體、玩家）和每個造型一個 models/<造型>.js。

  python -m venv venv && venv/bin/pip install bpy scikit-image scipy pillow   # bpy 就是 Blender，5.3 版要用 Python 3.13
  venv/bin/python models/build.py            # 全部重做，約 2 分鐘
  venv/bin/python models/build.py classic    # 只重做這個造型；base.js 的東西（table、player…）也能一個一個重做，其他的沿用快取

遊戲本身不需要 Blender：做好的 .js 直接放在網站上。做完要跑 node cache.test.js --fix 更新版本號。
字型要另外下載 Saira Condensed ExtraBold（Google Fonts，SIL Open Font License），放在 models/.cache/，或用 R11_FONT 指定檔案。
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


def pack(parts):
    """很多塊網格 → 一份頂點資料（位置 u16×3、法線 i8×2、顏色和外框 u8、遮蔽 u8、光澤 u8、骨頭 u8×4、權重 u8×4）"""
    import numpy as np
    v = np.concatenate([p.v for p in parts])
    n = np.concatenate([p.n for p in parts])
    pal = np.concatenate([np.full(len(p.v), p.pal | (int(np.argmin([abs(p.line - x) for x in LINES])) << 5)) for p in parts])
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
    size = np.maximum(hi - lo, 1e-6)
    q = np.round((v - lo) / size * 65535).astype(np.uint16)
    w = np.floor(wt * 255).astype(int)
    w[np.arange(len(w)), np.argmax(wt, 1)] += 255 - w.sum(1)  # 加起來剛好 255
    # 法線壓成兩個數字（八面體攤平）
    n = n / np.abs(n).sum(1, keepdims=True)
    low = n[:, 2] < 0
    o = n[:, :2].copy()
    o[low] = (1 - np.abs(n[low][:, 1::-1])) * np.where(n[low][:, :2] >= 0, 1, -1)
    # 一模一樣的頂點合併
    key = np.concatenate([q.astype(int), np.round(o * 127).astype(int), pal[:, None], np.round(ao * 255).astype(int)[:, None], np.round(np.clip(u, 0, 1) * 255).astype(int)[:, None], np.where(w > 0, bone, 0), w], 1)
    uniq, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    order = np.argsort(first)
    rank = np.empty_like(order)
    rank[order] = np.arange(len(order))
    t = rank[inv.ravel()[t.ravel()]].reshape(-1, 3)
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    k = uniq[order]
    assert len(k) < 65536, len(k)
    return {
        'n': len(k), 't': len(t), 'min': [round(float(x), 5) for x in lo], 'size': [round(float(x), 5) for x in size],
        'pos': k[:, 0:3].astype('<u2').tobytes(), 'nrm': k[:, 3:5].astype(np.int8).tobytes(), 'pal': k[:, 5].astype(np.uint8).tobytes(),
        'ao': k[:, 6].astype(np.uint8).tobytes(), 'u': k[:, 7].astype(np.uint8).tobytes(), 'bone': k[:, 8:12].astype(np.uint8).tobytes(),
        'wt': k[:, 12:16].astype(np.uint8).tobytes(), 'idx': t.astype('<u2').tobytes(),
    }


def picture(png, quality):
    """PNG → WebP，回傳 data: 網址"""
    import io
    from PIL import Image
    im = Image.open(png).convert('RGB')
    f = io.BytesIO()
    im.save(f, 'WEBP', quality=quality, method=6)
    return 'data:image/webp;base64,' + base64.b64encode(f.getvalue()).decode()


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
    blob, meta = bytearray(), {}
    if file == 'base':
        meta['rig'] = {'hip': ls(people.HIP), 'sc': ls(people.SC), 'neck': ls(people.NECK), 'head': ls(people.HC), 'hipX': people.HIPX, 'knee': people.KNEE_Y, 'ankle': people.ANKLE_Y,
                       'shoulder': ls(people.SHR), 'elbow': ls(people.ELR), 'hand': ls(people.HAR), 'blade': 0.13}
    for name in names:
        with open(os.path.join(CACHE, name + '.pkl'), 'rb') as f:
            m = pickle.load(f)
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
    b64 = base64.b64encode(bytes(blob)).decode()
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
            write(n, [n])
