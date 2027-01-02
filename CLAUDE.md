# R-11 桌球對決

瀏覽器桌球遊戲：玩家對打機器人 R-11，一局 11 分。純 HTML／CSS／JavaScript，沒有建置步驟、沒有 npm 套件，用瀏覽器直接打開 `index.html` 就能玩，GitHub Pages 也是直接放這些檔案。

優化任務書是 `r11-upgrade-tasks.md`（動作、演出、畫面、新模式，共 8 個任務）：使用者說「做任務 N」時照它做，一次只做一個。跟這份衝突時以這份為準，並告訴使用者哪裡衝突。

## 指令

- `npm test`：跑全部測試（需要 Node.js 18 以上，不用 `npm install`）
- 單獨跑：`node rules.test.js`、`node spin.test.js`、`node selfplay.test.js`、`node skins.test.js`、`node records.test.js`、`node online.test.js`、`node view3d.test.js`、`node cheer.test.js`、`node cache.test.js`
- 看畫面：用瀏覽器打開 `index.html`，不需要伺服器
- 看電腦對打：打開 `index.html?demo`（觀戰模式，測試機器人對 R-11，不記成績）；`index.html?demo=far` 會常常退台對拉
- 看動作：打開 `index.html?motion=fh&who=r&skin=sakura`（動作檢視：重複播放一個動作，可以切換背後、側面、正面和慢動作；動作的名字寫在 `tools/motion.js` 的 `ACTIONS`）
- 拍連續動作圖：`python tools/filmstrip.py fh`，改之前和改之後對照加 `--vs main`，重拍現況圖用 `--current`；要先裝的東西和其他用法寫在檔案最上面，圖存在 `refs/`（不上傳）
- 重做 3D 模型（只有改了 `models/*.py` 才需要）：`python models/build.py [造型]`，再跑 `node cache.test.js --fix`；要先裝的東西寫在 `models/build.py` 最上面
- 重拍選單的對手小圖（改了造型的模型就要）：`python tools/thumbs.py`，再跑 `node cache.test.js --fix`；要先裝的東西跟 `tools/filmstrip.py` 一樣
- 比較數據：`npm run compare`（或 `node compare.js --save base.json`，改完再 `node compare.js --vs base.json` 並排比較）

## 檔案分工

| 檔案 | 負責 |
| --- | --- |
| `engine.js` | 球的物理、比賽規則、機器人 AI。**不能碰 DOM**，Node 測試會直接 `require` 它 |
| `records.js` | 成績紀錄、統計、排行榜和 `localStorage` 讀寫（掛在 `window.R11Records`）。**不能碰 DOM**，`records.test.js` 會直接 `require` 它 |
| `skins.js` | 對手造型（經典、櫻、焰、喵喵、影、靜、颯、眠，動漫風原創角色），只負責畫角色；每個造型的 `style` 是打法，對應 `engine.js` 的 `STYLES` |
| `bot.js` | 測試機器人：代替玩家操控球拍（掛在 `window.R11Bot`），`selfplay.test.js`、`compare.js` 和觀戰模式共用。**不能碰 DOM** |
| `compare.js` | 自動對打數據比較：回合長度、球種、球速、過網高度、落點、擊球離端線多遠 |
| `online.js` | 連線對戰的資料（掛在 `window.R11Online`）：房主的快照、轉成加入者視角、檢查對方送來的資料。**不能碰 DOM 也不碰網路**，`online.test.js` 會直接 `require` 它 |
| `index.html` | 畫面繪製、觸控／滑鼠／鍵盤操控、音效、選單、計分板、連線（PeerJS）、新版本提醒；CSS 和主程式都在這個檔案裡 |
| `view3d.js` | 3D 畫面：用 WebGL2 把 `models/` 的模型畫出來（掛在 `window.R11View3D`）。前半（鏡頭、骨架、會飄的頭髮）是純計算、**不碰 DOM**，`view3d.test.js` 會直接 `require` 它；後半的 `create()` 才用到畫布 |
| `models/*.js` | 用 Blender 做好的模型，**自動產生、不要手改**。`base.js` 是球場、球桌、球拍，`player.js` 是玩家（玩家 2 只換顏色），每個造型一個檔案，選到才下載。`thumbs.js` 是選單的對手小圖，`tools/thumbs.py` 拍的 |
| `models/*.py` | 做模型的程式（Blender 的 `bpy`）。人物：`cast.py` 玩家和每個造型的樣子（顏色、臉、頭髮、衣服、配件）、`vroid.py` 底模轉成遊戲的站姿和骨架、`drawn.py` 貼圖和臉、`locks.py` 頭髮、`tops.py` 上衣、`outfit.py` 皮膚、褲裙、襪子、鞋子、`people.py` 共用的骨架和調色盤。其他：`arena.py` 球場、`shapes.py` 建模小工具、`build.py` 全部做好寫成 `.js` |
| `cheer.js` | 得分和失分的演出（掛在 `window.R11Cheer`）：每個造型和玩家的動作表 `SHOWS`、時間軸，還有推近、結束畫面、大字位置的計算。**不能碰 DOM**，`cheer.test.js` 會直接 `require` 它 |
| `tools/motion.js` | 動作檢視（掛在 `window.R11Motion`）。前半（`create`、`rehearse`）是純計算、**不碰 DOM**，`view3d.test.js` 會直接 `require` 它；只有網址有 `?motion` 才下載 |
| `tools/filmstrip.py` | 用 Playwright 凍結時間、一格一格拍動作檢視或觀戰模式，拼成連續動作圖 |
| `tools/thumbs.py` | 用 3D 模型拍選單的對手小圖（平常、眨眼、開心），寫成 `models/thumbs.js`。怎麼站、拍多近寫在 `POSE`，每個人都用同一組 |
| `MOTION.md` | 動作哪裡不自然：哪張圖的第幾格、量到的數字、哪個任務要處理 |
| `*.test.js` | 規則、旋轉、自動對打、造型（和選單小圖）、成績紀錄、連線、3D 畫面（和動作檢視）、得分和失分的演出、快取版本號（和新版本提醒）九組測試 |
| `.github/workflows/test.yml` | push 到 `main` 和每個 Pull Request 都會自動跑 `npm test` |

## 座標

- `engine.js` 用公尺：y 朝上（桌面 = 0），z 朝玩家為正，x 朝玩家右手為正。桌面半寬 `HX = 0.7625`、半長 `HZ = 1.37`，網高 `NET_H = 0.1525`。
- 球的旋轉存在 `ball.spinTop`（+1 最強上旋、-1 最強下旋）和 `ball.spinSide`（+1 往 +x 彎）；`ball.spin` 只是給人看的名稱（`none`／`top`／`back`／`side`）。設定旋轉要用 `launch(g, v, { top, side })`，瞄準要把同一組旋轉傳給 `aimVelocity`，彎度才會算進去。
- 玩家擊球的旋轉看兩件事：擊球瞬間拍子的速度，和擊球前 `PAD_HIST` 秒的揮拍路徑（`pad.hist`，`swingPath()` 算出引拍長度 `back` 和橫移 `lat`）。擊球範圍是 `pReach`，再外面 `SPINFX.edgeW` 那一圈算擦邊（`type: 'edge'`）。球偏離拍子中心（`off`）代表打在球的側面，會照 `SPINFX.contactSide` 帶出側旋：球偏右往右彎、偏左往左彎。玩家沒有放短（使用者要求拿掉：往後退時太容易不小心打出來），擊球瞬間往後拉一律是下旋長球（`chop`），拉得越用力下旋越強；放短只有 R-11 會打。
- 玩家是一個拿著球拍的人：`pad.body`（`x`、`z`、`hand: 'fh' | 'bh'`）由 `engine.js` 的 `updateBody` 每幀跟著球拍更新（參數在 `BODY`），hit 事件帶 `hand`。姿勢（轉腰、手臂、腳步）只在 `index.html` 的 `playerPose()` 算，不影響物理。連線對戰的加入者不跑 `update`，要自己呼叫 `E.updateBody`。R-11（和連線對手）也用同一套骨架（`drawOpponent`：腿、手臂、球拍用骨架，衣服和臉用 `skins.js` 的 `drawPart`，立繪只整體縮放平移、上身正對鏡頭 `square`，不然會被拉歪、看起來在抖）。姿勢的狀態存在 `poseOf`，正反手、蹲低、手肘彎的方向都經過平滑。玩家畫成火柴人（`drawPlayer`：一條深色外框加一條亮色線，不用漸層，每幀畫得快、動作清楚；持拍的手臂最後畫）。R-11 的手伸到胸前時手臂畫兩次（衣服底下一次、袖口以外的部分在衣服前面再一次），袖子和肩膀才接得起來。兩人共用一台的俯視畫面用 `drawPlayer(p, now, PL2, true)` 畫兩個人，高度會往拍子高度壓扁，不然透視會把頭甩到腳外面。
- 擊球動作（`index.html` 的 `STROKE`、`SWING`、`strokeFK`、`playerPose`）照桌球動作分析論文：四個關鍵姿勢（準備、引拍、擊球、收拍）的關節角度是論文裡選手的平均值，時間也照論文（引拍 0.5、往前揮 0.1、收拍 0.2、還原 0.4 秒，真實時間），往前揮時腿、骨盆、軀幹、肩、肘、腕依序啟動、同時在擊球那一刻到位。出處寫在 `STROKE` 上面的註解；論文沒有量的（反手收拍、收拍時軀幹的旋轉、下旋、擋球、發球）是估的，要調先調這些。
  - 正手拉和扣殺的收拍（`STROKE.fh.end`）照真人比賽影片：手肘彎著、手收到右肩前面，拍面往前下方蓋（`strokeFK` 的 `q.c`）。使用者要求的，不要改回往前推直；真人打得越用力收得越高，數字在 `MOTION.md`。其他打法還用論文的 `push`（`WRAP` 列出誰用哪一個）。`view3d.test.js` 第 7 段會檢查。
  - 只影響畫面，不影響物理。擊球那一刻拍面一定剛好在引擎裡球拍的位置，沒有球來時也完全跟著手指；引拍時左右偏得少（玩家是用左右對球的）。
  - 倒數用引擎的擊球條件（`E.HIT_DZ`）和兩邊接近的速度算；不會落在自己這邊的球不揮。玩家自己往後拉時，自動引拍的位移會變少。
  - `reduced` 和兩人俯視時幅度縮小；俯視的球拍（`drawPaddleTop`）畫在手上，要在 `drawPlayer` 之後畫。
- 沒在揮拍時的動作（`index.html` 的 `LIFE`、`HOP`、腳步那一段、`GAZE`）：待機、分腿墊步、腳步、收拍後的還原、視線。只影響畫面：只動身體和腳，球拍的位置（`playerPose` 的 `T`）先算好、不受影響；「減少動態效果」時待機、墊步停掉，還原直接回去。
  - 數字是量真人比賽影片來的（OpenTTGames 資料集，OSAI，CC BY-NC-SA 4.0），列在 `MOTION.md` 的「真人怎麼動」，要調先看那張表；影片不放進來。YouTube 的條款不准下載、也不准用程式讀畫面，不要用。
  - 腳：踩著的腳世界座標完全不變。`ahead()` 用引擎的 `updateBody` 先算身體會到哪裡，`walk()` 讓腳直接踩到那裡，`spot()` 是站好時兩隻腳在身體的哪裡：重心要在腳踝前面 1～14 公分（真人中間一半的範圍），腳太後面看起來會往前撲。
  - 視線：頭很穩，最多轉 `GAZE` 的角度，剩下的由眼睛補。`K.look` 是看的地方（世界座標）；3D 的眼睛用 `poseBones()` 回傳的 `look`，2D 用 `K.glance`，往畫面右邊都是正的。
  - `view3d.test.js` 第 7 段檢查這些（會動但不發抖、腳不滑、重心、頭和眼睛的方向）。
- 得分和失分的演出（`cheer.js`）：每個造型和玩家（`player`）各有六種：`win` 得分、`great` 精彩得分（扣殺得分，或來回超過 8 拍）、`game` 拿下整局、`lose` 失分、`pity` 可惜的失分（對方精彩得分）、`lost` 輸掉整局。只影響畫面：`onPoint` 呼叫 `cheer.point()`，`playerPose` 每一格拿 `cheer.step()` 的姿勢，照 `C.w` 跟原本的姿勢混在一起，所以從揮拍接過去、接回準備姿勢都不會跳。
  - 動作表是使用者同意的，要換成別的動作先問。失分是懊惱或不服氣，不能嘲諷對手；玩家的動作要從背後看得懂。
  - 得分後的空檔一樣是 1.55 秒，演出在那之前就接回來；一發球就在 `CUT` 秒內收掉，不能擋到操作。玩家普通得分、失分、可惜的失分時球拍照樣跟著手指，精彩得分和整局結束才演持拍手（動作表有寫 `r` 的）。
  - 簡化版：「減少動態效果」和兩人俯視（`calm`）只擺一個姿勢，不跳、不推近；2D 的立繪（`flat`）一直正對鏡頭，不轉身。
  - 鏡頭（`index.html` 的 `direct()`）：精彩得分推近（`PUSH`）、結束畫面換到贏的人正前方（`podium`），都只換「怎麼畫」（`view`、`end`），不能動 `cam`、`f`、`cx0`、`cy0`，滑鼠和觸控的換算才不會變。推近時 R-11 的頭和舉高的球拍要在比分下面。
  - 大字不能蓋到 R-11 的臉：得分、失分用 `banner()` 的 `side`（直的畫面放在 R-11 旁邊比較空的那一邊，`beside()` 算位置；寬的畫面放在比分旁邊），兩局中間的長句用 `mid`（直的畫面放在球桌上）。
  - 結束畫面（`.game.ended`）：卡片在寬的畫面靠右、直的畫面靠下，後面只畫贏的人。`game` 的動作手舉很高或張很開時要寫 `room`，人才放得下。兩人共用一台照原本的樣子，不換鏡頭。
  - 連線時加入者的 `p`、`r` 對調，兩邊各用自己的視角算（`kindOf`），不用改快照。`cheer.test.js` 會檢查上面這些。
- 退台：玩家最遠可以到 `PAD.zMax`（端線後約 2.5 公尺），發球時最遠 `PAD.serveZ`；拍子最多在身體後面 `BODY.behind`，所以退台要等腳步。離桌越遠回球飛得越久（`FAR.tfPerM`），退台時扣殺變全力拉；退台後最佳擊球點改成球落回桌面高度附近。退台擊球時來球旋轉讓回球偏掉的量只剩 `FAR.kick`（不然反拉上旋一半會飛出端線）；從桌面以下撈球時，`edgeMargin` 會把弧線拉高到先過自己的桌邊（玩家和 R-11 都是）。R-11 收到兇的拉球（`FAR.pushTop`、`FAR.pushSpd`）會退到 `ROB.zFar` 對拉，玩家退台時它多放短（`FAR.dropAdd`）。`index.html` 的鏡頭會跟著玩家往後（`followCamera`）；手機直拿時畫面窄，球拍離中線超過 `PAN.from` 時鏡頭也往那一邊移一點，整支球拍才一直看得到，在旁邊揮拍時不移回來（不然畫面會晃），寬的畫面不左右移（`view3d.test.js` 會檢查）。兩人共用一台時俯視鏡頭不動（跟著一個人移，另一個人會不好打），改成人最遠只能走到球拍還看得到的地方：`fitTopCamera` 照畫面大小算出 `topMax`（橫拿時要扣掉左右的瀏海，CSS 的 `--sl`、`--sr`），`followCamera` 設給兩支球拍的 `xMax`、`zMax`，引擎的走動和自動對準都照這個範圍；要加大走動範圍（`PAD`）或改俯視鏡頭，兩邊要一起看。滑鼠換算（`mouseApply`）：前後用沒往後退的鏡頭（`camBase`），不然鏡頭往後、同一點對到更遠，人會一直退；左右用現在的鏡頭、在拍子現在的深度換算，拍子才會畫在滑鼠底下，鏡頭跟著退時每幀重算（`mouseLive`，用鍵盤或觸控就停）。
- 自動對準（選單的「自動對準」，`localStorage` 的 `r11-assist`，預設開）：球拍的 `auto = true` 時，對方一擊球 `aimRecv` 就用 `recvPath` 算出這球打得到的那段路存在 `pad.recv`，之後每幀 `assistStep` 照玩家自己的位置（`pad.z - pad.azs`、`pad.x - pad.axs`）挑擊球點 `pad.aim`（`pickDepth`）：站的位置離完美時機的範圍不到 `DIFFS.pull` 公尺（難度越高越短），就直接帶進去；差更多時，時機離最佳擊球點 `ASSIST.keep` 秒內就不動，超過才移到這個範圍的邊上（所以站太偏，要完美還是得自己站對）；左右往球經過擊球點的位置最多靠 `ASSIST.xPull`。移的量 `pad.az`、`pad.ax`，球拍滑過去的部分 `pad.azs`、`pad.axs` 不算進 `vx`、`vz` 和引拍路徑；球快到時（`ASSIST.lock`，`pad.hold`）擊球點就不再換，球拍守在那裡等球。退台時畫面上的準星改標 `pad.aim`。測試機器人和觀戰模式不開。連線時加入者自己算，`inputMsg` 的 `a`、`c` 欄送給房主。
- 難度有簡單、普通、困難、極難（`DIFFS` 的 `easy`／`normal`／`hard`／`expert`），每一級都要感覺得出來差很多。每一級的樣子和欄位說明寫在 `DIFFS` 上面的註解。
  - 差別主要在四件事：球速（`ts`、`rTf`）、腳步（`rSpeed`、`rReact`，決定救得到哪些球）、進攻（`attack`、`smash`／`smashY`、`corner`／`wide`）、白送的分（`rErr`、`rSpinErr`）。普通以上 R-11 幾乎不白送分、被扣殺才常失誤（`rErrK` 沒有跟著變小），所以難但打得贏。只減少失誤會變成每分打很多拍、拖時間，要跟球速、進攻一起調。
  - `rules.test.js` 的「R-11 每一級的能力」檢查失誤率、球速和救球範圍；`selfplay.test.js` 的「難度分級」用像真人的玩家（新手、一般玩家、高手：會慢半拍、手速有上限、會看錯，開著自動對準）檢查每升一級都明顯變難。測試機器人（`bot.js`）不用反應時間、手速也沒有上限，看不出 `ts` 變快有多難，所以調難度要看像真人的玩家。
  - `perfect` 是遊戲時間，改 `ts` 要跟著乘，真實時間的寬度才不會變（使用者要求完美要容易觸發）。雙人和連線模式時難度只當球速用，改 `ts` 也會改到它們。
- R-11 退台：收到兇的拉球、已經在後面對拉、或照 `DIFFS.rFar`（打法可以 `rFarAdd`）的機率收到上旋長球時，`planRobot` 讓它退台，左右可以跑到 `ROB.xFar`（側旋拉球離桌越遠偏越多）；退台對拉中玩家也在後面時，打完留在後面不跑回桌邊。
- 擊球時機用 `timingOf(g, ball)` 算：球彈起後快到最高點（最高點前 `SPINFX.sweetLead` 秒）是最佳擊球點，前後 `DIFFS.perfect` 秒內打到是完美（hit 事件的 `perfect`、`timing`）。玩家（雙人模式兩個人）每一拍的飛行時間都乘 `SPINFX.pTempo`（小於 1，球比 R-11 的快一點）。要改整體球速：`DIFFS.ts`（遊戲時間跑多快，兩邊一起快、球路不變）和 `pTempo`／`rTf`（飛行時間，越短球越平）；球越平，來球旋轉讓落點飄得越多，`SPINFX.recvY`／`recvYb`、`FAR.kick` 要一起調小，`rules.test.js` 的「玩家近台回球」「玩家退台回球」會檢查。`g.sweet` 是預測的最佳擊球點，只要設定 `g.hint` 的地方都要一起設。擊球後不顯示球種名稱或時機的文字（使用者要求拿掉）。
- 軌跡線（選單的「軌跡線」，`localStorage` 的 `r11-lines`，預設開）：只在 `index.html` 畫，不影響物理。`flights` 每一拍一條（`startFlight` 在 hit 事件開新的一條，`trackFlight` 每幀記球的位置），上一拍淡掉、得分後留到 `serveReady`；`drawFlights` 把網子前後兩段分開畫，前後遮擋才對。`ahead` 是接下來會飛的路（虛線），只有會標準星的難度（`diff.sweet`）、飛向真人的球才畫。線上不加任何文字。
- 落台照真實的摩擦算：上旋加速、下旋減速，增減的速度 = `SPINFX.fricTop`／`fricBack` × 旋轉強度 × (1 + e) × 落台時往下的速度，順著球前進的方向。沒有旋轉的球才用 `SPIN.none.kh`。
- 連線對戰：建立房間的「房主」跑引擎（`mode: 'pvp'`），自己是 `'p'`，加入的人是 `'r'`（`pad2`）。加入的人不跑 `update`，只套用房主每幀送來的快照（`online.js` 的 `applySnapshot`：x、z 變號，`'p'`、`'r'` 對調），所以在他的畫面上自己也是近端的 `'p'`。
  - `index.html` 裡 `isPvp()` 是「兩個人對打」（同一台或連線），`isLocalPvp()` 才是「兩人共用這台裝置」（俯視角、分割畫面操控）；視角和操控要用 `isLocalPvp()`。
  - 改了快照或訊息格式，要把 `online.js` 的 `VERSION` 加 1，兩邊版本不同時會擋下來。
  - 左上角的標籤（連線、球速、延遲）用 `setTag` 一項一個 span：寬的畫面連成一行，手機直拿（540px 以下）一行一項，不然會蓋到比分牌。要多放東西，先確認 360px 寬放得下。
- `skins.js` 用公分：y 朝下，原點在角色中心線的桌面高度。頭中心約在 y = -66，任何東西都不能畫到 y = -104 以上（會被計分板擋到，`skins.test.js` 會檢查）。

## 3D 畫面

- 選單的「3D 畫面」（`localStorage` 的 `r11-3d`，預設開）只換「怎麼畫」：物理、操控、鏡頭（`proj`）、姿勢（`playerPose`）都跟 2D 共用，兩邊會一起變。3D 畫在下面的 `#gl`，準星、落點圈、火花、表情效果照樣畫在上面的 `#cv`，所以 3D 的鏡頭要跟 `proj()` 一模一樣（`view3d.test.js` 會檢查）。
- **原本的 2D 畫面要留著**：模型下載好之前、瀏覽器不支援 WebGL2、下載失敗、顯示環境一直中斷（`lost3d`，手機切到別的 App 再回來很常見，前三次會自己重開）、這台裝置太慢（`watch3d` 先降解析度，還是不到 24 格就換回 2D 並記住）都會用到，使用者也可以自己關。新功能兩種畫面都要做、都要看過。
- 選單的對手小圖（`drawThumbs`）跟比賽看到的要是同一個樣子：3D 開著時用 `models/thumbs.js` 拍好的 3D 人物，關掉或下載失敗時用 `skins.js` 畫。模型改了沒有重拍，`cache.test.js` 不會過。
- 改 `drawOpponent`、`drawPlayer` 或 `skins.js` 的頭髮衣服只影響 2D（和關掉 3D 時的選單小圖），3D 的在 `models/cast.py`，連臉也是模型自己的；只有閃光、冒汗、「z」兩邊共用，用 `skins.js` 的 `drawMood` 畫在旁邊。
- 玩家和每個造型都要有 3D 模型（`cache.test.js` 會檢查）。三角形數量和檔案大小的上限在 `view3d.test.js` 的 `LIMIT`（不要調高），手機才跑得動。櫻、眠、影已經很接近三角形的上限，要加東西得先從別的地方省。
- 骨頭的順序在 `models/people.py` 和 `view3d.js` 的 `BONES` 各寫一份，要一樣。馬尾、辮子、圍巾、尾巴用 `chain()` 另外加：`bend` 是最多甩幾度（太大會繞到脖子前面），「減少動態效果」時不晃。左手有張開的和握拳的兩隻（`FISTL`），照姿勢只顯示一隻。
- 看得到球最重要：玩家擋住球桌的部分會變透明（`view3d.js` 的 `GHOST`、`render3d` 的 `ghost`），球過網後一定蓋在玩家上面（`ball.over`）。
- 看得到自己的球拍一樣重要（鏡頭在背後，照姿勢直接擺，大半時間會被身體擋住或側成一條線）：
  - 身體擋住球拍時看穿：`toon()` 先畫球拍和持拍的前臂（`armLast` 把這段三角形排在最後面），身體再蓋上去，球拍周圍是透明的（著色器的 `hole()`、`uPad`）。
  - 不會跑出畫面：手機直拿時鏡頭會往球拍那一邊移（`followCamera`，2D 也一樣）。
  - 拍面不會側成一條線：`poseBones` 收到鏡頭的位置（`eye`）時，`showPaddle` 把球拍轉過來，至少看得到 `SEE` 的寬度，拍柄順著前臂；拍面中心不動，所以不影響擊球的位置。R-11 也是。兩人俯視不給 `eye`（球拍是 `drawPaddleTop` 畫的）。
  - 膠皮是不吃光影的純色（`models/arena.py` 的 `PLAIN`），一直看得出是紅面還是黑面；自己的球拍邊緣是亮的（`uTape`）。2D 也一樣（`drawBlade` 的 `own`、`PL.tape`）：從背後看多半是黑面，沒有亮邊會跟深色地板混在一起，角落又更暗。`view3d.test.js` 會檢查邊框跟地板、球桌、膠皮的對比。看到的是紅面還是黑面，明顯轉過去才換（3D 的 `showPaddle`、2D 的 `bladeSide`），揮拍時才不會閃來閃去。
- 畫面上的球拍不會沉進球桌（`playerPose` 裡 `T.y` 的下限，2D 也一樣），引擎裡球拍的高度不影響擊球判定。`view3d.test.js` 會真的打幾局，每一格檢查 `playerPose`。
- 上衣的身體和袖子是兩塊布，每一點有多少跟著手臂由 `models/tops.py` 的 `follow()` 算：袖子整個跟著，往身體慢慢減少，接縫兩邊的點用同一個數字。兩邊用不同算法的話，舉手時腋下會裂開二十幾公分。`view3d.test.js` 會演完每個人自己的得分、失分動作來檢查。改衣服要看舉手的動作（`?motion=great`），正面和背面都要看。
- 玩家都是從背後看的，低頭時頭髮跟著頭翻起來：後腦到脖子也要有頭髮（`models/locks.py` 的 `Locks.cap()` 和往下長的髮束，`view3d.test.js` 會檢查），不然看起來像一張沒有五官的臉。
- 角色像高中生，衣服維持一般運動服：裙子裡面一定要有短褲（`inner_shorts`）。
- **人物怎麼做的**：臉、手、腿用 VRoid 公開的 CC0 底模（女生、男生各一個，`models/vroid.py`），頭髮、衣服、鞋子自己做。
  - 底模的檔案不放進 repo，要重做時照 `models/build.py` 最上面的說明下載。衣服底下的身體一律不輸出，也不要拍沒穿衣服的圖。
  - 每個人有自己的骨架（`ownRig`、`rigOf(id)`）：肩膀比共用的骨架窄，手腕、裙子多了幾根骨頭，但球拍的位置每個人都一樣，所以動作、`cheer.js` 都不用管是誰。前臂分成兩段轉、手腕只彎不扭；裙子一圈 12 根骨頭，`skirt()` 先照大腿的角度掀起，還會碰到大腿就整片往外墊（`DRAPE`、`thick`）。
  - 臉是網格變形（`mood()` 算比例、`shapeFace()` 搬頂點），表情有變才重算，`reduced` 時直接換、不漸變。兩個人用同一個造型時表情要分開，所以每個人自己存一份（`person3d` 的 `own`）。
  - 貼圖的顏色會乘上調色盤的亮面、暗面顏色。皺褶畫在貼圖上；要能換顏色的地方（玩家的球衣）做成分開的網格、用調色盤上色。
  - 檔案用比較小的格式：`models/build.py` 的 `squeeze()` 寫、`view3d.js` 的 `unpack()` 讀，兩邊要一起改。貼圖寫在同一個檔案裡，`view.add()` 要等貼圖解開，所以是 Promise。
  - 外框線的粗細在畫面上固定，不會跟著遠近變細。細小、摺疊、藏在裡面的東西線要細（`.line` 0.25～0.5）或不畫（0），不然遠看是一塊黑；同一塊網格不能有的頂點是 0、有的不是（臉例外）。
  - `view3d.test.js` 第 8 段每個人都檢查（手腕、前臂、袖子的接縫、上衣多鼓、大腿有沒有穿出裙子、裙子的形狀、表情、眼睛往哪看）。
- `index.html` 裡 `sp`、`cp`、`f`、`cx0`、`cy0` 是鏡頭的變數，畫面的程式不要用同名的區域變數蓋掉。

## 看動作的工具

- 改任何動作，前後都要用 `tools/filmstrip.py` 拍圖、真的打開來看。已知的問題記在 `MOTION.md`，修好了就在那一列寫上。
- 動作檢視不另外畫動作：每一輪用真的引擎餵一顆球，讓球拍打出那一種球，姿勢用 `playerPose()`，人用 `me3d`、`opp3d`，所以遊戲的動作改了這裡就會跟著變。
- 加動作：在 `ACTIONS` 加一行。還沒做的標 `todo`（面板顯示「尚未製作」），做好了要拿掉；`view3d.test.js` 會檢查有沒有真的在動，標錯就不會過。
- 這是開發工具：一般玩家不會下載，不進 `package.json`。`refs/` 裡的圖不上傳（repo 是公開的）。
- `filmstrip.py` 同一個指令拍兩次，人和球會一模一樣；某一格不是 3D 畫面或時間間隔不對就會報錯。不凍結時間的話，沒有顯示卡的電腦跑得慢，`watch3d` 會換回 2D。

## 規定

- 不要加框架、建置工具或 npm 套件；真的需要，先開 Issue 討論。
  - 唯一的例外是連線對戰用的 PeerJS（Issue #11 討論後同意）：從 cdnjs 載入、鎖定版本並加 `integrity`，只在按「建立房間」或「加入房間」時才載入。換版本要一起更新 `index.html` 的 `PEER_SRC` 和 `PEER_SRI`。
  - 3D 也沒有用函式庫（`view3d.js` 直接用 WebGL2）。Blender 只在改模型的時候用，做好的 `models/*.js` 直接放在網站上，遊戲本身還是沒有建置步驟。
- 從另一台裝置收到的資料都不能直接相信：數字要檢查、事件只留認得的欄位（`online.js` 的 `cleanEvent`、`readInput`），顯示文字一律用 `textContent`。
- 不要用 `<script type="module">` 或 `import`：用 `file://` 打開 `index.html` 時瀏覽器會擋 ES module。照現在的寫法，每個 .js 包成立即執行的函式，在瀏覽器掛到 `window`（`PingPong`、`R11Skins`、`R11Records`、`R11Online`、`R11View3D`、`R11Models`、`R11Cheer`、`R11Motion`），在 Node 用 `module.exports`。
- 畫面上的文字一律用繁體中文（台灣用語）。
- `localStorage` 的讀寫都要包在 `try/catch` 裡，有些瀏覽器會擋。
- 新動畫要尊重 `prefers-reduced-motion`（`index.html` 的 `reduced`、`skins.js` 的 `st.reduced`）：開啟時停止晃動或改成簡化版。
- 手機優先：改畫面後要確認 390px 寬的直向手機和桌機都正常，拖曳操控仍然順。
- 遊戲規則要符合正式桌球：11 分且領先 2 分才贏；每 2 分換發，10:10 後每分換；發球要先彈自己這邊；發球擦網後落在對面要重發；擦到桌邊算好球（`stepBall` 判落台時桌面範圍多算一個球半徑 `R`）。桌子是厚 `TABLE_T` 的板子：球從桌面以下往桌子裡跑（端線、邊線外低低地打，或從桌底往上），`stepBall` 會讓它撞到側面或底面彈開（`tableSide` 事件），不會穿過去。多局制（`createGame` 的 `bestOf`：1、3、5）時，上一局先接發球的人下一局先發球。正式比賽每局還要換邊，但兩人共用一台裝置換邊沒有意義，所以不做。
- 改難度（`engine.js` 的 `DIFFS`）或打法（`STYLES`）後，每個造型的「難度越高 R-11 得分越多」（看 R-11 拿到的分數比例，簡單 < 普通 < 困難 < 極難）都必須仍然成立，`selfplay.test.js` 會檢查。
- 造型必須是原創設計，不要畫現有的動漫角色、髮型組合、制服、吉祥物或品牌圖案，也不要用現有角色的招牌姿勢，這個遊戲會公開在網路上。
- `index.html` 載入每個 .js 都帶 `?v=內容雜湊`（GitHub Pages 每個檔案各自快取，不然會新的 index.html 配到舊的 engine.js）。`models/*.js` 的版本號寫在 `MODELS`，`tools/motion.js` 的寫在 `MOTION`。改了任何 .js 都要跑 `node cache.test.js --fix` 更新版本號，`cache.test.js` 會檢查。
- 新版本提醒（`index.html` 的「新版本提醒」那一段）：選單、暫停、結束畫面開著時，隔一陣子抓一次 `index.html` 來比，不一樣就顯示 `#bNew`「有新版本，點一下更新」，按了才重新載入。比賽中不抓，連線中不顯示，`file://` 不作用。
  - 比的是整份 `index.html`（.js 有改的話，裡面的 `?v=` 也會跟著變），所以不用另外改版本號；只改文件或測試時不會跳提醒。
  - 一打開就是瀏覽器留著的舊網頁時，靠「正在跑的 CSS、主程式、各個 .js 的版本號在不在新的那一份裡」判斷，所以 `<style>` 要留著 `id="css"`，主程式要留在 `index.html` 裡。
  - `.new-ver` 浮在畫面最上面、不佔位置（出現時按鈕才不會移動）；什麼時候看得到靠 CSS 的 `~`，在 HTML 裡要放在三個畫面後面、成績前面。
- 改完任何程式都要跑 `npm test`，全部通過才算完成。

## Git 流程

- 不直接在 `main` 上改：每件事開一個新分支（例如 `git switch -c add-backspin`），一個 Pull Request 只做一件事。
- commit 訊息用中文簡短寫做了什麼。
- 只有使用者說要推上去時才 `git push`。發 Pull Request 前可以用 `/pr-ready` 檢查並寫好說明。
- 合併前至少要有另一個人在手機或電腦上實際玩過。
