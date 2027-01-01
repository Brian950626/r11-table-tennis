# R-11 桌球對決：優化任務書

這份文件給 AI 程式助手（Claude Code 等）讀。專案是瀏覽器桌球遊戲，repo：`Brian950626/r11-table-tennis`。
總目標：讓人物動作自然、畫面精緻、玩起來想再打一局。

## 1. 怎麼使用這份文件

1. 先讀專案的 `CLAUDE.md`，再讀這份。兩邊衝突時以 `CLAUDE.md` 為準，並告訴使用者哪裡衝突。
2. 一次對話只做一個任務。使用者說「做任務 N」就做那一個；沒有指定時，做「進度」表裡第一個未完成的。
3. 動手前檢查該任務的「需要先有」。缺東西就先告訴使用者，不要自己跳過。
4. 標有「停下來問」的地方，要等使用者回答才能繼續。
5. 使用者確認任務完成後，把「進度」表的狀態改成「完成」。

### 進度

| 任務 | 內容 | 需要先有 | 狀態 |
| --- | --- | --- | --- |
| 1 | 看動作的工具 | 無 | 做好了，等使用者確認 |
| 2 | 待機、墊步、腳步 | 任務 1 | 做好了，等使用者確認 |
| 3 | 得分和失分的演出 | 任務 1；`refs/poses/`（選用） | 未開始 |
| 4 | 每種球各自的揮拍 | 任務 1；`refs/video/`（選用） | 未開始 |
| 5 | 打擊感、聲音、觀眾 | 任務 1 | 未開始 |
| 6 | 畫面精緻度 | 任務 1；`refs/target/`（必要） | 未開始 |
| 7 | 巡迴賽、練習場、教學 | 無；`refs/ui/`（選用） | 未開始 |
| 8 | 獨立驗收 | 任務 1；必須是全新的對話 | 未開始 |

建議順序是 1 到 8。時間有限時先做 1、2、3。

### 參考資料夾

`refs/` 不上傳（repo 是公開的，任務 1 會把它加進 `.gitignore`）。

| 資料夾 | 內容 | 來源 | 給誰用 |
| --- | --- | --- | --- |
| `refs/shots/` | 連續動作圖 | `tools/filmstrip.py` | 所有任務 |
| `refs/current/` | 遊戲現在的截圖 | 任務 1 | 圖像提示詞 A 到 D、任務 6 |
| `refs/target/` | 目標畫面 | 圖像提示詞 A | 任務 6 |
| `refs/poses/` | 得分和失分姿勢 | 圖像提示詞 B | 任務 3 |
| `refs/characters/` | 角色設定圖 | 圖像提示詞 C | 修改 `models/cast.py` 時 |
| `refs/ui/` | 選單和計分板 | 圖像提示詞 D | 任務 7 |
| `refs/video/` | 真人揮拍影片 | 使用者自己拍（第 5 節） | 任務 4 |

## 2. 共用規則

每個任務都適用，任務內不再重複。

**流程**
- 開新分支，一個分支只做一個任務。不要 `git push`，除非使用者要求。
- 完成前 `npm test` 必須全部通過。改過任何 `.js` 就跑 `node cache.test.js --fix`。
- 一次只改一項。每改完一項，用 `tools/filmstrip.py` 拍前後對照圖，真的打開來看，不自然就繼續調。
- 結束時回報：改了什麼、前後對照圖、自己還不滿意的地方。

**不能改變的東西**
- 擊球那一刻，拍面必須剛好在引擎裡球拍的位置。
- 球拍必須跟著玩家的手指或滑鼠。身體的動畫不能讓球拍偏離，否則會打不準。
- `STROKE.fh` 和 `STROKE.bh` 的角度來自論文，不要改。例外：正手的收拍，使用者在 2027-01-01 同意改成照真人比賽影片（`MOTION.md`）。
- 任務 2 到 6 只改畫面和聲音，不改 `engine.js` 的物理和規則。
- 不要加回球種名稱或擊球時機的文字，使用者之前要求拿掉。

**每次都要檢查**
- 2D 和 3D 兩種畫面都要正常。
- 390×844（手機直拿）和 1280×720（電腦）都要看過。
- 開啟「減少動態效果」（`reduced`）時，新增的晃動和多餘動畫要停掉。
- 看得到球永遠比好看重要。球變得難看清楚，就退回去。
- 造型、姿勢、圖案都要原創，不用現有動漫角色的招牌姿勢或真實品牌。

## 3. 現況

在版本 `711a379`（2026-12-27）實際執行並逐格截圖確認。改過程式後請重新確認，不要直接相信。

**已經做得好，要保留**
- 3D 模型和卡通著色。
- 正手拉的引拍、轉腰、擊球（收拍已經照真人改過）。

**要改善**

| 問題 | 證據 | 任務 |
| --- | --- | --- |
| 沒有待機動作 | `index.html` 的 `playerPose()` 只處理揮拍和踏步。得分後玩家約 0.8 秒每一格姿勢都一樣 | 2 |
| 腳停在站位外面 | `playerPose()` 裡 `gap > 0.22` 才踩一步，停下來時常是弓箭步定格 | 2 |
| 得分沒有演出 | 得分後有 1.55 秒空檔（`engine.js` 的 `point()`），R-11 只換表情，玩家的 `mood` 固定是 `idle` | 3 |
| 只有兩套揮拍 | `STROKE` 只有 `fh` 和 `bh`，扣殺和下旋是加位移做出來的 | 4 |
| 扣殺的鏡頭是隨機抖動 | `render()` 裡的 `shake` | 5 |
| 觀眾不會動 | 3D 看台是一張模糊的圖 | 5 |
| 手機構圖浪費 | 直拿時下面約三分之一是空地板，對手小到看不清表情 | 6 |
| 玩家變透明時像褪色 | 擋住球桌時，頭和肩膀變成灰藍色 | 6 |
| 2D 備用畫面落差大 | 2D 的玩家是火柴人 | 6 |
| 沒有長期目標 | 8 個對手都只能單場打，沒有闖關和練習 | 7 |
| 新手教學是文字 | `updateTip()` 在前 25 分輪流顯示提示 | 7 |

**模型額度**（上限在 `view3d.test.js` 的 `LIMIT`，不要調高）

| 項目 | 目前 | 上限 |
| --- | --- | --- |
| 一個人的三角形 | 最多 21182（影） | 22000 |
| `models/base.js` 壓縮後 | 369 KB | 420 KB |
| 單一造型壓縮後 | 最多 154 KB（影） | 175 KB |

## 4. 任務

### 任務 1：看動作的工具

**目標**：做一個開發工具，讓 AI 看得到自己做的動作。這個任務不改遊戲的動作。

**要做**
1. `tools/filmstrip.py`：用 Playwright 打開 `index.html`，凍結時間，逐格前進並截圖，用 Pillow 拼成連續動作圖，每格標上毫秒數。可以只裁玩家或只裁 R-11。
2. 動作檢視模式：`?motion=<動作>&who=<p|r>&skin=<造型>`，重複播放單一動作，可切換背後、側面、正面。動作包含 `idle`、`step`、`fh`、`bh`、`smash`、`chop`、`block`、`serve`、`win`、`lose`。還沒做的顯示「尚未製作」。
3. 拍現況圖放進 `refs/current/`：390×844 和 1280×720 的對打畫面與選單，以及每個造型正面站立的圖。
4. 拍四張連續圖：玩家正手拉、R-11 反手拉、換位移動、得分後 1.5 秒。逐張看過，把最不自然的 8 個地方寫進 `MOTION.md`，註明是哪張圖的第幾格。只記錄，不要修。

**已驗證可行的做法**
- 順序：`page.clock.install(time=0)` → 打開頁面 → 等 3D 載入 → `page.clock.pause_at(<比現在晚的時間>)` → 每格 `page.clock.run_for(33)` 再截圖。
- 一定要 `pause_at`。只用 `install` 的話，截圖時時間還在走，每格間隔會不準。
- 不凍結時間時，無頭瀏覽器跑得慢，`watch3d()` 會判斷裝置太慢而換回 2D。每次拍完確認 `#game` 有 `is3d`。
- Chrome 參數：`--use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist`。
- 對打畫面：`index.html?demo`；常常退台：`?demo=far`。得分時刻：`#banner` 出現。

**限制**
- 這是開發工具：不進 `package.json`，一般玩家打開遊戲時不載入。安裝方式寫在檔案最上面，照 `models/build.py` 的寫法。
- 把 `refs/` 加進 `.gitignore`。

**驗收**
- [ ] 同一個指令跑兩次，每格的時間間隔都是 33 毫秒。
- [ ] 四張連續圖都是 3D 畫面。
- [ ] `refs/current/` 和 `MOTION.md` 都有內容。

### 任務 2：待機、墊步、腳步

**目標**：沒有在揮拍時，玩家和 R-11 也像活人。

**要做**（一次一項）
1. 待機：呼吸、重心左右小幅移動、膝蓋微彈。兩個人的節奏要錯開。
2. 分腿墊步：對方快擊球時輕跳，在對方擊球前後落地，落地時膝蓋彎下，再往球的方向蹬。
3. 腳步：停下來後 0.3 秒內收回站位。近距離用小碎步，遠距離用交叉步。起步時身體先往移動方向傾，停下時往反方向煞住。
4. 還原：收拍後先多過頭一點再穩住，不要等速滑回。
5. 視線：球在對面時看對手，球過來時跟著球。

**限制**
- 待機和墊步只動身體，不動球拍。
- 「減少動態效果」開啟時，待機和墊步停掉。

**驗收**
- [ ] 得分後 1.5 秒拍 10 格，相鄰兩格看得出身體在動，但不像發抖。
- [ ] 腳著地的期間世界座標不變。把這個檢查加進 `view3d.test.js`。
- [ ] `node compare.js` 的數據跟改之前完全一樣。

### 任務 3：得分和失分的演出

**目標**：每一分打完，玩家和 R-11 都有自己的反應。

**要做**
1. 有 `refs/poses/` 時先逐張看過，只參考姿勢和剪影，不抄服裝和細節。
2. 三種強度：普通得分、精彩得分（扣殺得分或回合超過 8 拍）、拿下整局。失分也分三種。
3. 8 個造型各有動作，要符合個性：

   | 造型 | 個性和打法 | 得分動作的方向 |
   | --- | --- | --- |
   | `classic` 經典 | 桌球社王牌，均衡 | 自行設計 |
   | `sakura` 櫻 | 傲嬌，愛放短 | 自行設計 |
   | `blaze` 焰 | 熱血，愛扣殺 | 大力握拳往後仰 |
   | `neko` 喵喵 | 變化多端 | 自行設計 |
   | `kage` 影 | 沉默，愛打大角度 | 自行設計 |
   | `shizuka` 靜 | 冷靜，穩定不失誤 | 推一下眼鏡點個頭 |
   | `kaze` 颯 | 運動少女，快攻 | 自行設計 |
   | `nemu` 眠 | 愛睏，高吊守備 | 懶懶地舉一下球拍 |

4. **停下來問**：先列出「造型、得分動作、失分動作、整局獲勝動作」的表，使用者同意後再寫程式。
5. 玩家的反應靠手臂、肩膀和頭表現，從背面看得懂才算數。
6. 鏡頭：精彩得分時輕輕推近得分的人，下一球發球前回到原位。拿下整局時，結束畫面後面看得到 3D 人物的勝利姿勢。

**限制**
- 得分後的空檔維持 1.55 秒。玩家按發球時，演出立刻收掉，不能擋到操作。
- 從揮拍接到反應、從反應接回準備姿勢都不能跳動。
- 連線對戰時，加入者畫面上的 `'p'` 和 `'r'` 是對調的，兩邊都要對。兩人共用一台的俯視畫面用簡化版。
- 失分是懊惱或不服氣，不要有嘲諷對手的動作。

**驗收**
- [ ] 8 個造型的得分動作拼成一張圖，遮住名字也分得出是誰。
- [ ] 得分後立刻按發球，能馬上發球。
- [ ] 連線的房主和加入者看到的得分者一致。

### 任務 4：每種球各自的揮拍

**目標**：不看球、只看人，就分得出是哪一種球。

**先讀**：`CLAUDE.md` 的擊球動作段落；`index.html` 的 `STROKE`、`SWING`、`FOLLOW`、`strokeFK()`、`playerPose()`。

**要做**：每種打法有自己的關鍵姿勢（準備、引拍、擊球、收拍）和時間，一次做一種。

| 打法 | 動作重點 |
| --- | --- |
| 扣殺 | 引拍時拍頭高過肩膀，右腳蹬地、髖先轉，往前下方打，收拍到左腰，重心完全換到左腳 |
| 下旋 | 拍頭朝上，從肩膀高度往前下方切，收拍低而長，身體往前壓 |
| 擋球 | 幾乎不引拍，擊球後手臂往後讓一點點 |
| 發球 | 側身，拋球的手抬高、眼睛跟著球，前臂和手腕最後一刻突然加速 |
| 退台拉球 | 蹲更低、引拍更大，整個身體往上帶，收拍後往後退一步站穩 |
| 沒接到 | 伸長手去撈、差一點點，踉蹌一步站穩 |
| 放短（只有 R-11） | 假裝要拉，最後輕輕碰一下 |

再為 8 個造型做一張揮拍風格參數表：幅度、快慢、蹲多低、收拍多誇張。焰大開大合，颯引拍短又快，眠拖到最後一刻才動，靜幅度小又穩，其他照任務 3 的個性設計。只影響畫面。

**有 `refs/video/` 時**
- 用 OpenCV 抽格，用 MediaPipe 或 Ultralytics 的姿勢模型量關節。
- 單支手機的影片可以相信：時間、手肘和膝蓋的角度、手的高度。
- 不能相信：上臂內旋和外旋。用了就註明是估的。
- 每個數字的來源寫在 `STROKE` 上面的註解。

**限制**：引拍時左右不要偏太多，玩家是用左右對球的。

**驗收**
- [ ] 把 7 種動作的連續圖去掉標籤、打亂順序，交給沒看過程式碼的 subagent 猜。至少對 6 種，猜錯的重做。
- [ ] 手動確認擊球那一刻拍面仍在球的位置。

### 任務 5：打擊感、聲音、觀眾

**目標**：只聽聲音，或靜音只看畫面，都感覺得出這一拍是輕是重。

**動手前**：執行 `node compare.js --save refs/before.json`。

**要做**（每做完一項，**停下來問**使用者試玩的感覺）
1. 擊球停頓：玩家扣殺或完美擊球時，畫面停 30 到 50 毫秒。只用在玩家打出去的球，不能影響接球。連線對戰不用。
2. 鏡頭：扣殺的隨機抖動改成照擊球方向推一下再彈回，力道看球速。
3. 特效：接觸點閃光、膠皮摩擦感、扣殺速度線，配合現在的畫風。一般來回時要很淡，不能擋到球。
4. 聲音：擊球聲分膠皮、木板、手感三層，照球種和力道混合，每一拍略有不同。加上鞋子摩擦地板的聲音。全部用 Web Audio 合成，不加音檔。
5. 觀眾：用著色器讓觀眾輕輕晃動。回合越長現場越大聲，精彩得分時歡呼、有人站起來。
6. 關鍵分：局末點和賽末點時燈光稍暗、環境音變小。最後一分用慢動作重播最後一拍，按一下可以跳過。

**限制**
- 現有的聲音和震動開關，要管得到新加的東西。
- 「減少動態效果」開啟時，停頓、鏡頭推動、觀眾晃動、慢動作都關掉。

**驗收**
- [ ] `node compare.js --vs refs/before.json` 的數字完全一樣。
- [ ] 手機上沒有掉格，並說明怎麼量的。

### 任務 6：畫面精緻度

**目標**：接近 `refs/target/` 的質感，而且手機跑得動。

**要做**
1. 打開 `refs/target/` 和 `refs/current/` 的所有圖，並排比較。列表：差在哪裡、要改哪裡（燈光、著色器、鏡頭構圖、貼圖、模型）、效果多大、會不會變慢。照「效果大、成本低」排序。**停下來問**，使用者看過再做。
2. 先做 3 種整體色調和燈光的版本。**停下來問**，讓使用者選一種。
3. 照順序逐項改善，一定要包含：
   - 手機構圖：讓對手大一點，例如近台時鏡頭靠近、退台時拉遠。
   - 玩家擋住球桌時的透明效果：看得到球，但人不要像褪色。
   - 2D 備用畫面的玩家：至少有衣服和頭髮的顏色。
   - 布料感：用著色器做皺褶、衣襬晃動、邊緣光。

**限制**
- 優先改著色器和燈光，不要靠加三角形。額度見第 3 節。
- `proj()` 和 3D 鏡頭必須完全一致。
- 目標圖是 AI 畫的，只參考光線、顏色、質感、構圖。球桌比例、手指、球拍畫錯時，以真實桌球為準。
- 不要把 AI 圖直接當貼圖放進遊戲。

**驗收**
- [ ] 每一項都有 390×844 和 1280×720 的前後並排圖。
- [ ] 球至少跟改之前一樣好找。
- [ ] `LIMIT` 沒有調高。

### 任務 7：巡迴賽、練習場、教學

**目標**：打完一局會想再開一局。這個任務先討論，再寫程式。

**先回答**（用觀戰模式和 `compare.js` 找證據）
- 一局大約多久？
- 哪一種打法最容易一直得分？
- 哪個難度會無聊？

**要設計**：每塊提兩種做法和建議。**停下來問**，使用者選好再做，一塊一個分支。
1. 巡迴賽：依序挑戰 8 個對手，越來越難對付。賽前用一句話介紹對手的習慣；輸了說明原因和破解方法。獎勵只影響外觀，不影響強弱，例如膠皮和球衣的顏色。
2. 練習場：發球落點、接旋轉球、扣殺、退台對拉，各有目標和星等。練習的球要能重複出現。
3. 新手教學：60 秒內用玩的學會移動、推、拉、左右，取代大段文字提示。

**限制**
- 11 分制規則不變。改到難度或打法時，`selfplay.test.js` 的難度檢查仍要成立。
- 進度存 `localStorage`，讀寫包 `try/catch`。舊玩家的成績不能不見。
- 主選單不能變擠：打開後按一下就能開始打，新模式收在裡面。有 `refs/ui/` 時當版面參考。
- 文字用台灣用語的繁體中文。

**驗收**
- [ ] 第一次玩的人 30 秒內打得到球。
- [ ] 帶著舊的成績紀錄打開新版，紀錄還在。

### 任務 8：獨立驗收

**角色**：第一次看到這個遊戲的嚴格評審。沒有參與過任務 1 到 7 的對話才能做。只評分和找問題，不改程式。

**步驟**
1. 用 `tools/filmstrip.py` 拍玩家和 R-11 的每種擊球、移動、得分、失分，以及兩種尺寸的對打畫面和選單，每張都打開看。
2. 用觀戰模式看完一整局。
3. 依下表評 1 到 5 分。每個分數註明是哪張圖的第幾格，沒有證據就不給分。

| 項目 | 要回答的問題 |
| --- | --- |
| 人物動作 | 有沒有重量感？重心、腳步、手連在一起動嗎？有沒有滑步、抖動、穿模、瞬間跳動？ |
| 動作辨識度 | 不看球，分得出是哪一種球嗎？ |
| 角色個性 | 塗成黑色剪影，還認得出 8 個造型嗎？ |
| 畫面 | 隨時找得到球嗎？對手表情看得清楚嗎？哪裡像沒做完？ |
| 打擊感 | 輕球和重球差別明顯嗎？ |
| 可玩性 | 30 秒內能打到球嗎？打完想再打嗎？ |
| 效能和相容 | `npm test`、檔案大小、「減少動態效果」、2D 備用畫面 |

**產出**：`REVIEW.md`，包含評分表，以及最該修的 5 件事。照對玩家的影響排序，每件寫清楚：現在怎樣、應該怎樣、在哪個檔案。

## 5. 真人動作影片

給使用者的拍攝說明，任務 4 使用。

- 找會打桌球的人，用手機慢動作拍，每秒 120 格以上，240 格更好。
- 手機固定，全身入鏡。側面拍一次、背後拍一次（背後就是遊戲的鏡頭角度）。
- 扣殺、下旋、擋球、發球、反手拉各 3 次，加上得分和失分的自然反應。
- 放進 `refs/video/`，檔名格式 `<動作>_<角度>_<次數>.mp4`，例如 `smash_side_1.mp4`。

## 6. 圖像 AI 提示詞

這一節給圖像 AI 用，不是程式任務。

- 程式助手：有生圖工具時，先問使用者要不要用（可能會扣點數）；沒有時，請使用者把提示詞貼到圖像 AI。提示詞原文照貼，不要改寫。
- 每一則都要附上 `refs/current/` 裡對應的截圖。
- AI 圖適合參考光線、質感、構圖和姿勢剪影。揮拍的關節角度常常畫錯，不能當動作依據。

### 提示詞 A：目標畫面

附圖：對打截圖，直的、橫的各做一次。存到 `refs/target/`。

```text
Use the attached screenshot of my browser table tennis game as the base. Repaint this exact moment as the final, polished version of the same game.

Keep unchanged: camera angle and height, table position and size, where both players stand, their poses, hair colour, outfits, the ball position, and the score display.

Improve: lighting, materials, depth and atmosphere.
- Style: clean anime-style 3D with soft cel shading, crisp thin outlines, subtle rim light on hair and shoulders
- Lighting: bright overhead arena lights focused on the table, darker stands, gentle bounce light from the red floor
- Clothing: visible fabric folds at the waist, shoulders and sleeves, light sportswear material
- Table: deep blue matte surface with a faint soft reflection, sharp white lines, a believable net
- Floor: red sports flooring with subtle texture and soft contact shadows under the feet
- Crowd: blurred, warm and lively, never brighter than the players

The ball must stay the easiest thing to see in the whole image.

It must look achievable in real-time WebGL on a phone: no heavy particles, no photorealism, no motion blur over the players.

Avoid: real brands or logos, sponsor names, real people, existing anime or game characters, extra limbs, extra paddles, distorted table proportions, added text.
```

### 提示詞 B：得分姿勢表

附圖：單一造型的正面圖。每個造型各做一張，存到 `refs/poses/<造型>.png`。把 `{ }` 裡的個性換成下表的文字。

| 造型 | 個性 |
| --- | --- |
| `classic` | confident club ace, balanced and cheerful |
| `sakura` | proud and easily flustered, hides her happiness, loves soft drop shots |
| `blaze` | fiery and competitive, plays all-out smashes |
| `neko` | playful and unpredictable, tricky shots |
| `kage` | silent and cool, minimal gestures, aims for the corners |
| `shizuka` | calm and precise, almost never makes mistakes |
| `kaze` | energetic and quick, fast attacking style |
| `nemu` | sleepy and laid-back, patient defender |

```text
Create one pose reference sheet for the original character in the attached image. Same face, hair, outfit, colours and body proportions in every pose.

Personality: {fiery and competitive, plays all-out smashes}

Canvas: 3:2, 4 columns x 2 rows, equal tiles, plain light grey background, full body in every tile, feet visible, same scale, camera at chest height.

Top row, after winning a point:
1. small quick fist pump, body still low
2. big celebration after a long rally
3. winning the whole match, full-body victory pose
4. the same victory pose seen from behind

Bottom row, after losing a point:
5. small frustrated reaction, looking at the paddle
6. disappointed after a long rally, hands on knees
7. losing the match but still determined
8. calm ready stance, knees bent, paddle in front

Rules: right hand holds one table tennis paddle with one red side and one black side. Clear silhouettes that read even as solid black shapes. Weight clearly on one leg or both, feet flat or on the toes, nothing floating. Sportsmanlike gestures only. Modest sportswear exactly as in the reference.

Avoid: signature poses from existing anime or games, logos, text, labels, extra fingers, extra paddles, changing outfits between tiles.
```

### 提示詞 C：角色設定圖

附圖：單一造型現在的樣子。存到 `refs/characters/`，再對照著改 `models/cast.py`。

```text
Create one character reference sheet for the original character in the attached image, a table tennis club player. Refine the design, do not replace it: keep the hair colour, hairstyle silhouette, main outfit colours and overall personality.

Canvas: 4:3, 3 columns x 2 rows, equal tiles, thin gutters, plain neutral grey background, no text.
Row 1: full body front, full body three-quarter view, full body back. Arms slightly away from the body, feet flat.
Row 2: head close-up front with a neutral expression, head side profile, close-up of the shirt and sleeve showing fabric folds and seams.

Style: clean anime-style 3D with soft cel shading and thin outlines. Hair built from large clear clumps, not thin strands. Large simple shapes that still read when the character is only 100 pixels tall on a phone.

Outfit: practical, modest table tennis sportswear with shorts worn under any skirt, sports socks and indoor court shoes. Add at most two small original design details.

Consistency: identical face, hairline, body proportions, outfit and colours in all six tiles.

Avoid: resemblance to any existing anime or game character, school uniforms, brand logos, different person between tiles, extra fingers, photorealism, text, watermark.

After the image, write one line describing the hair, eyes, outfit and colours so I can reuse it in later prompts.
```

### 提示詞 D：選單和計分板

附圖：現在的選單截圖。存到 `refs/ui/`。

```text
Redesign the start screen of my browser table tennis game, using the attached screenshot as the content reference. Show two versions side by side: a phone in portrait (390x844) and a desktop window (1280x720).

What the player sees first: the chosen opponent as a large 3D anime-style character standing behind a blue table in the arena, and one big start button. Everything else is secondary.

Must include: opponent selection for 8 characters as a horizontal row of portraits, 4 difficulty levels, an entry for other modes, a small button for records, and a settings icon.

Look: indoor arena mood that matches the game. Blue table, red floor, teal barriers, warm amber accent. Bold condensed numerals inspired by sports scoreboards. Flat, confident shapes, strong hierarchy, generous spacing, touch targets at least 44 px.

Also show a compact in-game scoreboard that stays readable at 360 px wide and never covers the opponent's head.

Use short placeholder labels in Traditional Chinese. I will replace the text, so layout matters more than wording.

Avoid: glassmorphism, neon gradients, crowded cards, decorative icons without a function, real brands, existing game interfaces.
```
