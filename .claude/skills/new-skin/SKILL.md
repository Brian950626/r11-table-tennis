---
name: new-skin
description: 新增一個 R-11 對手造型（動漫風原創角色）：在 skins.js 畫 2D 的樣子和所有表情、在 models/cast.py 做 3D 模型、在 cheer.js 寫得分和失分的動作、指定打法並跑測試。使用者想要新造型、新角色外觀或新皮膚時使用。
argument-hint: [造型的主題或描述]
---

幫 R-11 新增一個造型：$ARGUMENTS

1. 先讀 `skins.js` 最上面的說明，再看 `classic`（最簡單）和 `sakura`（有雙馬尾和髮飾）兩個造型，照同樣的 `person({...})` 結構寫。
2. 依照主題設計一個原創角色，畫風跟其他造型一致：接近高中生的頭身、下巴偏尖的臉；細長的眼睛（虹膜有漸層、好幾個高光、細睫毛）；一束一束的髮絲加光澤帶；柔和漸層、淡淡的臉紅、明亮的粉彩色。不要畫現有的動漫角色、髮型組合、制服、吉祥物或品牌圖案；如果主題本身就是某個現有角色，先跟使用者說明，並提議一個原創的替代設計。
3. `person({...})` 需要：
   - `id`：英文小寫，不能和 `LIST` 裡已有的重複
   - `name`：選單上的短名字（1～3 個字）
   - `title`、`desc`：繁體中文；`desc` 先一句外觀，再寫「打法「名稱」：……」
   - `style`：打法，選 `engine.js` 裡 `STYLES` 的一個；要新的打法就加進 `STYLES`
   - `skin`（`FAIR` 或 `TAN`）、`hair`、`eye`、`brow`、`mouth`：顏色和眼型、嘴型
   - `arm`：`color`、`joint`、`hand`、`handR`、`width`、`shoulderX`（短袖用膚色，長袖用袖子的顏色）
   - `legs`：短褲（`shorts`）或裙子（`skirt`）、襪子、鞋子的顏色
   - `bangs` 瀏海、`locks` 側髮：一束一束的髮絲，每束寫成 `[髮根x, 髮根y, 髮尖x, 髮尖y, 寬, 彎曲]`
   - `outfit(c, st, P)` 衣服；需要的話加 `back` 身體後面的東西（後髮、馬尾、尾巴、圍巾）、`face` 臉上的東西、`front` 眼鏡或髮飾
4. 眼睛、眉毛、嘴巴、腮紅、得分和失分的特效都由共用的畫法處理，確認每種狀態都看得出差別：平常、`st.blink` 眨眼、`st.focus` 專注（眼睛跟著 `st.look` 左右看）、`st.mood === 'happy'` 剛得分、`st.mood === 'sad'` 剛失分、`st.serving` 發球中。
5. 會晃動的部分用檔案裡的 `wiggle()`，它在 `st.reduced` 時會自動停止。
6. 把新造型加進檔案最下面的 `LIST`。
7. 做 3D 模型（遊戲預設用 3D 畫面，每個造型都要有）：
   - 在 `models/cast.py` 複製一個最像的造型，函式名稱就是 `id`，顏色和特徵照 2D 的立繪；加進最下面的 `CAST`。衣服用 `shirt`、`shorts`、`skirt`，頭髮用 `Hair` 的 `cap`（頭皮）、`lock`（一撮）、`curtain`（後髮），馬尾、圍巾、尾巴用 `P.chain()`。臉不用做，會直接用 `drawFace` 畫的五官。
   - 衣服維持一般運動服，裙子裡面一定要有短褲（`under_shorts`）。
   - 照 `models/build.py` 最上面的說明裝 Blender 的 Python 套件和字型，跑 `python models/build.py <id>`，再跑 `node cache.test.js --fix`。
   - 用瀏覽器實際看：平常、開心、難過、蹲低、正反手擊球，頭髮有沒有穿過臉、腿有沒有從衣服裡穿出來。
8. 在 `cheer.js` 的 `SHOWS` 加上得分和失分的動作，鍵是造型的 `id`：
   - `win` 得分、`great` 精彩得分、`pity` 可惜的失分、`game` 拿下整局一定要寫；`lose` 普通失分是比 `pity` 小一點的版本；`lost` 輸掉整局不寫就用 `pity`。欄位的說明在「動作表」上面，複製一個最像的造型來改最快。
   - 動作要符合個性，而且跟其他造型都不一樣，遮住名字也分得出是誰。失分是懊惱或不服氣，不能嘲諷對手。姿勢要原創，不用現有動漫角色的招牌姿勢。
   - 手舉得比頭高、或往旁邊張很開的 `game` 要寫 `room`（離桌面多高、往旁邊多寬，公尺），結束畫面才放得下。
   - 用 `index.html?motion=win&who=r&skin=<id>` 一種一種看，或用 `python tools/filmstrip.py win --who r --skin <id> --view side,front` 拍成圖：手有沒有穿過身體或頭、袖子有沒有跟著手臂、中間會不會跳。
9. 跑 `npm test`：`skins.test.js` 檢查高度、說明和臉的範圍，`view3d.test.js` 檢查模型的大小和三角形數量，`cheer.test.js` 檢查得分和失分的動作，`selfplay.test.js` 檢查這個打法也是「難度越高 R-11 得分越多」，全部通過才算完成。超出高度限制時，把頭頂的東西往下移或縮小。
10. 告訴使用者怎麼預覽：用瀏覽器打開 `index.html`，在「對手造型」選新造型；比賽中按暫停也能切換，「3D 畫面」可以開關，兩種都看一下。
