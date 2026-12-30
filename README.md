# 成績查詢手機 APP(PWA)

這個資料夾就是 APP。放上任何 https 網址後,手機打開就能「加到主畫面」,有自己的圖示、全螢幕開啟,沒網路也能看。

## 放上網路(擇一)
**A. GitHub Pages(免費、網址固定,推薦)**
1. 到 github.com 建一個新的 public repository,例如 `swim-app`。
2. 告訴 Claude repo 名稱,Claude 會把這個資料夾推上去並開好 Pages。
   (自己做:repo → Add file → Upload files,把資料夾內所有檔案拖進去 → Commit;Settings → Pages → Branch 選 main → Save。)
3. 網址會是 `https://你的帳號.github.io/swim-app/`。

**B. Netlify Drop**:到 app.netlify.com/drop 登入後,把整個「手機APP」資料夾拖進去,會得到一個網址。

## 手機安裝
- iPhone:用 **Safari** 打開網址 → 下方分享鈕 ⬆️ → 「加入主畫面」。
- Android:用 Chrome 打開 → 畫面下方會跳出「安裝」;沒跳的話點右上 ⋮ →「安裝應用程式 / 加到主畫面」。

## 成績更新時
1. 換掉 index.html(Claude 會依最新的 v2 網頁產生)。
2. 把 sw.js 第 2 行 VERSION 改成新日期。
3. 重新上傳。手機下次連網打開 APP 就會自動換成新版。

## 比賽即時成績與 Telegram 推播
- `.github/workflows/live.yml`:南區(1) 2027/1/9–1/10、中區(1) 2/19–2/21 台灣時間約 08:10–19:45,每 2 分鐘抓一次中華泳協成績(10 歲以下男子),存到 `live-data` 分支的 `live.json`,由 `live/` 頁面顯示。
- 推播:南區(1) 每個項目比完推前 8 名;中區(1) 推關注的隊伍。在 Settings → Secrets and variables → Actions 新增 Secret `TELEGRAM_BOT_TOKEN`,並在 Telegram 對機器人按 Start;執行一次 test 就會自動配對(加密存在 `live-data` 分支)。預設只推播隊名含「大里假期」的選手與接力;要改關注對象,在 Variables 新增 `TELEGRAM_WATCH`(隊名或姓名,逗號分隔)。
- 測試:Actions → 比賽即時成績 → Run workflow → 選 test。

## 預估賽程表
- `schedule/`:列出每個項目的預估開始時間、每組時間和組數。執行 `python3 schedule/build.py`(約 1–3 分鐘)會重抓官網並更新 `data.json`,更新後 commit 即可,不用改 sw.js。
- 中區、北區 A/B 的項目順序是官方賽程表,分組公布前用去年同一場的組數推估;公布後重跑一次就會換成正式分組,並可搜尋 10 歲以下男子選手的下水時間。
