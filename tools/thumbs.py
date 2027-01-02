"""選單的對手小圖：用遊戲的 3D 模型和畫法，拍每個造型的半身照（平常、眨眼、開心），存成 models/thumbs.js。造型的模型改了就要重拍。

  venv/bin/python tools/thumbs.py                           # 八個全部重拍，再跑 node cache.test.js --fix
  venv/bin/python tools/thumbs.py --sheet refs/thumbs.png   # 順便把拍好的圖放大拼成一張來看

要先裝的東西跟 tools/filmstrip.py 一樣。怎麼站、拍多近寫在 POSE，所有造型都用同一組，頭才會一樣大、排得整齊。
"""
import argparse
import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from filmstrip import HERE, Stop, chrome

ROOT = Path(HERE)
OUT = ROOT / 'models' / 'thumbs.js'
W, VIEW, EXTRA = 176, 190, 4   # 一張幾像素：選單最大一格是 174×186；底下多拍 EXTRA，上下晃的時候才不會露出邊
BIG = 4                        # 先拍大幾倍再縮小，邊緣才平滑
QUALITY = {'quality': 75, 'alpha_quality': 50, 'method': 6}  # 放大兩倍看也跟沒壓縮的差不多，檔案小三成
# turn 身體往畫面右邊轉幾度、head 頭轉幾度（眼睛看著鏡頭）、arms 手臂從垂下往外張幾度；tall 畫面從上到下拍幾公尺、mid 頭的中心在上面幾成；line 外框線多粗
POSE = {'turn': 20, 'head': 7, 'arms': 12, 'tall': 0.53, 'mid': 0.52, 'line': 1.0}
FACES = [{'mood': 'idle'}, {'mood': 'idle', 'blink': True}, {'mood': 'happy'}]

# 站直、手放下，照比賽時的方法（poseBones）擺骨頭。同一格在黑底和白底各畫一次，相減就知道每一點多透明
SHOOT = """async ([P, FACES, W, H, VIEW, BIG]) => {
  const V = R11View3D, ID = V.ID, FLOOR = -0.76, HEAD = 1.695, STAGE = 3.2, FAR = 4, rad = Math.PI / 180, out = {}; // HEAD：頭的中心離地幾公尺（每個人都一樣）；STAGE：離球桌遠一點，球桌的影子才不會落在人身上
  const size = (c) => Object.assign(c, { width: W * BIG, height: H * BIG }), gl = size(document.createElement('canvas')), flat = size(document.createElement('canvas')), x = flat.getContext('2d', { willReadFrequently: true });
  const view = V.create(gl, R11Models.base), c = Math.cos(Math.PI + P.turn * rad), s = Math.sin(Math.PI + P.turn * rad);
  if (!view) throw new Error('這個瀏覽器不支援 WebGL2');
  const dir = ([a, b, d]) => ({ x: a * c + d * s, y: b, z: d * c - a * s }), at = (q) => { const r = dir(q); return { x: r.x, y: r.y + FLOOR, z: r.z + STAGE }; }, left = ([a, b, d]) => [-a, b, d];
  const cam = { x: 0, y: FLOOR + HEAD, z: STAGE + FAR, sp: 0, cp: 1, f: (VIEW * BIG * FAR) / P.tall, cx0: (W * BIG) / 2, cy0: VIEW * BIG * P.mid, W: W * BIG, H: H * BIG };
  for (const { id } of R11Skins.list) {
    await view.add(R11Models[id]);
    const rig = view.rigOf(id), o = (n) => rig.bones[ID[n]].o, sh = o('armR'), a = P.arms * rad;
    const el = [sh[0] + Math.sin(a) * rig.upper, sh[1] - Math.cos(a) * rig.upper, sh[2] + 0.03], hand = [el[0] + 0.02, el[1] - rig.fore * 0.97, el[2] - 0.1];
    const K = {
      s: -1, fh: true, hip: at(o('pelvis')), hipL: at(o('thighL')), hipR: at(o('thighR')), shL: at(left(sh)), shR: at(sh), elL: at(left(el)), elR: at(el), handL: at(left(hand)), handR: at(hand), blade: at([hand[0], hand[1] - 0.13, hand[2] - 0.05]),
      kneeL: at(o('shinL')), kneeR: at(o('shinR')), ankL: at(o('footL')), ankR: at(o('footR')), dirs: { face: dir([1, 0, 0]), toeL: dir([0, 0, -1]), toeR: dir([0, 0, -1]) },
    };
    const { M } = V.poseBones(rig, K, { look: [FAR * Math.sin(P.head * rad), FLOOR + 1.6, STAGE + FAR], st: {} });
    V.stepChains(view.chains(id), M, 0, 0, true);
    out[id] = FACES.map((face) => {
      const on = (v) => {
        view.draw({ cam, bare: true, bg: [v, v, v], people: [{ skin: id, M, own: {}, face: Object.assign({ t: 0, reduced: true, look: -P.head / 8 }, face), line: P.line * BIG }] });
        x.drawImage(gl, 0, 0); return x.getImageData(0, 0, W * BIG, H * BIG);
      };
      const k = on(0), b = k.data, w = on(1).data;
      for (let i = 0; i < b.length; i += 4) {
        const al = 255 - Math.max(0, w[i] - b[i] + w[i + 1] - b[i + 1] + w[i + 2] - b[i + 2]) / 3;
        for (let j = 0; j < 3; j++) b[i + j] = al ? Math.min(255, (b[i + j] * 255) / al) : 0;
        b[i + 3] = al;
      }
      x.putImageData(k, 0, 0); return flat.toDataURL();
    });
  }
  return out;
}"""
HEAD = """// 這個檔案是 tools/thumbs.py 用遊戲的 3D 模型拍出來的，不要手改；造型的模型改了要重拍。
// 選單的對手小圖。pics 每個造型一張 WebP：左邊 w×h 是平常的半身照，右邊上下兩塊是眨眼和開心的臉，貼在 face 那裡 [左, 上, 寬, 高]。
// 選單只顯示上面 view 那麼高；head 是頭的中心和 skins.js 的 drawMood 一個單位幾像素；from 是拍的時候每個模型是哪一版（cache.test.js 會檢查）
"""


def version(path):
    """跟 cache.test.js 的 hashOf() 一樣（FNV-1a）"""
    h = 0x811c9dc5
    for c in path.read_bytes().decode('utf-8').replace('\r\n', '\n'):
        h = (h ^ ord(c)) * 0x01000193 & 0xffffffff
    return f'{h:08x}'


def shoot():
    """{造型: [平常, 眨眼, 開心]}，縮小好的透明圖"""
    with sync_playwright() as p:
        page = chrome(p).new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        for f in ['skins.js', 'view3d.js', 'models/base.js']:
            page.add_script_tag(path=ROOT / f)
        ids = page.evaluate('() => R11Skins.list.map((s) => s.id)')
        for i in ids:
            if not (ROOT / 'models' / f'{i}.js').exists():
                raise Stop(f'還沒有 models/{i}.js：先跑 models/build.py {i}')
            page.add_script_tag(path=ROOT / 'models' / f'{i}.js')
        shots = page.evaluate(SHOOT, [POSE, FACES, W, VIEW + EXTRA, VIEW, BIG])
        if errors:
            raise Stop('網頁出錯：' + '；'.join(errors))
    small = lambda u: Image.open(io.BytesIO(base64.b64decode(u.split(',')[1]))).convert('RGBa').resize((W, VIEW + EXTRA), Image.LANCZOS).convert('RGBA')  # RGBa：顏色先乘上透明度再縮，邊緣才不會有一圈黑的
    return {i: [small(u) for u in shots[i]] for i in ids}


def face_box(pics):
    """三種表情不一樣的地方，八個人合在一起。寬、高湊成 16 的倍數，WebP 是 16×16 一塊一塊壓的，才不會跟旁邊的圖混在一起"""
    boxes = [ImageChops.difference(a.convert('RGB'), b.convert('RGB')).convert('L').point(lambda v: 255 if v > 6 else 0).getbbox() for a, *rest in pics.values() for b in rest]
    l, t, r, b = min(q[0] for q in boxes), min(q[1] for q in boxes), max(q[2] for q in boxes), max(q[3] for q in boxes)
    w, h = -(-(r - l + 2) // 16) * 16, -(-(b - t + 2) // 16) * 16
    return [min(W - w, (l + r - w) // 2), min(VIEW + EXTRA - h, (t + b - h) // 2), w, h]


def pack(pics, box):
    l, t, w, h = box
    out = {}
    for i, (usual, *rest) in pics.items():
        sheet = Image.new('RGBA', (W + w, max(VIEW + EXTRA, 2 * h)))
        sheet.paste(usual, (0, 0))
        for k, im in enumerate(rest):
            sheet.paste(im.crop((l, t, l + w, t + h)), (W, k * h))
        buf = io.BytesIO()
        sheet.save(buf, 'WEBP', **QUALITY)
        out[i] = buf.getvalue()
    return out


def sheet_of(packed, box, k=2):
    """把存好的圖照選單的用法拼回來：一個人一排，平常、眨眼、開心"""
    l, t, w, h = box
    out = Image.new('RGB', (3 * (W + 6) * 2, -(-len(packed) // 2) * (VIEW + 6)), (24, 30, 62))
    for n, data in enumerate(packed.values()):
        im = Image.open(io.BytesIO(data)).convert('RGBA')
        for e in range(3):
            one = im.crop((0, 0, W, VIEW))
            if e:
                one.paste(im.crop((W, (e - 1) * h, W + w, e * h)), (l, t))
            out.paste(one, ((n % 2 * 3 + e) * (W + 6) + 3, n // 2 * (VIEW + 6) + 3), one)
    return out.resize((out.width * k, out.height * k), Image.LANCZOS)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--sheet', help='把拍好的圖拼成一張，存到這裡')
    o = a.parse_args()
    pics = shoot()
    box = face_box(pics)
    packed = pack(pics, box)
    px = VIEW / POSE['tall'] / 108  # drawMood 的一個單位是 1/108 公尺（跟比賽時一樣）
    text = HEAD + "(function (root) {\n  'use strict';\n  const API = {\n" \
        + f"    w: {W}, h: {VIEW + EXTRA}, view: {VIEW}, face: {json.dumps(box)}, head: {json.dumps([W / 2, round(VIEW * POSE['mid'], 1), round(px, 3)])},\n" \
        + '    from: { ' + ', '.join(f"{i}: '{version(ROOT / 'models' / (i + '.js'))}'" for i in packed) + ' },\n    pics: {\n' \
        + ''.join(f"      {i}: 'data:image/webp;base64,{base64.b64encode(d).decode()}',\n" for i, d in packed.items()) \
        + "    },\n  };\n  if (typeof module !== 'undefined' && module.exports) module.exports = API; else (root.R11Models = root.R11Models || {}).thumbs = API;\n})(this);\n"
    OUT.write_bytes(text.encode('utf-8'))
    print(f'{OUT.relative_to(ROOT)}：{len(packed)} 個造型，{len(text) / 1024:.0f} KB（每張 {min(map(len, packed.values())) / 1024:.1f}～{max(map(len, packed.values())) / 1024:.1f} KB），臉 {box}')
    print('再跑 node cache.test.js --fix 更新版本號')
    if o.sheet:
        Path(o.sheet).parent.mkdir(parents=True, exist_ok=True)
        sheet_of(packed, box).save(o.sheet)
        print(o.sheet)


if __name__ == '__main__':
    try:
        main()
    except Stop as e:
        sys.exit(str(e))
