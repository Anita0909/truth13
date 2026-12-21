# 真相倒數13秒｜V1.6

虛構案件，五項開場證據，13 次自由問話。玩家除了推理，還要動搖母親的心理防線，才能讓她親口坦白。

## 1. Windows 本機啟動（Python 3.10+，不需另外安裝套件）

1. 解壓縮後進入 `truth13`，雙擊 `START_GAME.bat`。
2. 在 CMD 貼上自己的 Groq API Key，按 Enter（輸入不顯示；不要把金鑰拍進報告）。瀏覽器會開啟 `http://127.0.0.1:8000/`。
3. 保持 CMD 開啟；結束後按 Ctrl+C。若連接埠已用，可手動執行 `py app.py --port 8001`。

`TEST_OFFLINE.bat` 是離線測試替身，不需要金鑰，也不是實際 AI。`PREVIEW_PUBLIC.bat` 可在本機預覽公開版自備金鑰介面。錄正式影片請使用 `START_GAME.bat`。

## 2. V1.6 對話修訂

- 每次 50 字，最多 13 問，包含閒聊。Groq 服務失敗時該問不計次。
- 裁判依對話判斷玩家論點，母親依固定供詞和前文生成回覆。玩家必須同時推理及動搖母親繼續隱瞞的理由。只有成功才顯示故事。
- 遇指定的 JSON 產生或格式驗證錯誤，該次呼叫改用 JSON 物件模式重試一次，並在伺服器檢查欄位。遇到角色錯置、相近重複、替他人斷言、坦白過於書面或缺少必要事實時，至多要求角色改寫一次。這些呼叫可能增加使用額度和等待時間。
- 本機可用 py app.py --trace 查看累積分類，公開模式停用。
- 公開網站使用玩家各自的金鑰。金鑰經 HTTPS 傳至伺服器以呼叫 Groq。請使用信任的部署環境，避免將金鑰加入版本庫或截圖。

## 3. 架構與檔案

- `app.py`：HTTP 服務、輸入限制、場次隔離、公開模式。
- `case_data.py`：作者真相、公開證據及結局故事；成功前不回傳故事。
- `facts.py`：固定公開供詞及語意論點類別。
- `engine.py`：Groq `openai/gpt-oss-120b` Structured Outputs、隔離的裁判與角色提示、心理狀態機與勝敗判定。
- `static/`：原介面、表情 SVG、金鑰欄位；現場圖片及人物為原創示意插畫。
- `render.yaml`：公開部署設定，不含金鑰。


## 4. 公開網站部署（建議，不需要 Colab）

先在本機確認正式模式能使用真實金鑰完成一局，再部署。不要將個人金鑰上傳 GitHub。

1. 建立 GitHub **私有** repository，例如 `truth13`（避免遊戲真相直接暴露）。把解壓縮後 `truth13` 資料夾內的全部專案檔案放在 repository 根目錄，確認 `app.py`、`render.yaml`、`static/` 和其他 Python 檔都在。可依老師需求另外分享程式碼權限。
2. 登入 https://render.com/，連結自己的 GitHub，選 New → Blueprint，選該 repository，使用內附 `render.yaml` 建立 Web Service。也可以手動建立 Python Web Service，Build Command 填 `python -m compileall -q app.py engine.py case_data.py facts.py`，Start Command 填 `python app.py --public --host 0.0.0.0 --no-browser`，Health Check Path 填 `/health`。
3. **不要**在 Render 設 `GROQ_API_KEY`：公開模式使用每位玩家的金鑰。服務啟動後，Render 會產生 HTTPS 網址（`*.onrender.com`）。將該網址放進簡報；老師、同學開啟首頁後輸入自己的 Groq API Key，就能玩遊戲。
4. 務必用另一個瀏覽器或無痕視窗測試網址及自己的金鑰，確認能正常詢問、結案與重玩。Render 免費服務閒置會休眠、場次記憶也可能因重啟消失；首次載入可能較慢。公開部署和真實 Groq 請求尚未在此環境測試。

想先在自己電腦預覽公開版金鑰介面：`py app.py --public`，然後在首頁輸入自己的金鑰。此時仍是本機網址，不是已公開部署。不要自行把本機開放到網際網路；目前為課程 MVP，非經完整安全審計的正式公共服務。

## 參考
- Groq Structured Outputs：https://console.groq.com/docs/structured-outputs
- Render Blueprint：https://render.com/docs/blueprint-spec
- Render Free：https://render.com/docs/free
- Doki Doki AI Interrogation（互動形式參考，案件與角色為原創）：https://store.steampowered.com/app/2844700/
