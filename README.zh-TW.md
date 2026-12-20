# talk2cli — Windows 全系統繁中語音輸入

[English](README.md) | [繁體中文](README.zh-TW.md)

在終端機、編輯器、瀏覽器或聊天視窗輸入台灣華語和中英混合內容。按 **右 Alt** 開始，再按一次結束。貼上後請先核對文字，尤其是準備執行的指令。

[下載 v0.2.0-alpha.4 預覽版](https://github.com/ccyu015/talk2cli/releases/tag/v0.2.0-alpha.4) · [版本紀錄](https://github.com/ccyu015/talk2cli/blob/v0.2.0-alpha.4/CHANGELOG.md)

專案原名 Breeze Voice Input。首次安裝請先準備 Python 3.11 x64（含 Tcl/Tk），執行 `talk2cli-Setup-v0.2.0-alpha.4.exe`。安裝期間需連網下載相依套件與約 5.42 GB 模型。選擇可寫入的上層目錄，完成後雙擊 `talk2cli/start_background.vbs`。舊版使用者請先備份設定與字典。原始碼升級請先退出程式、更新原始碼及相依套件，再重新啟動。

## 隱私與安裝

「設定中心（辨識與學習、個人字典） → 隱私與除錯 → 保存辨識文字日誌」預設關閉。開啟後，正常聽寫的原文、規則處理結果、AI 輸出與最終文字會以明文寫入 diagnostics/dictation-YYYY-MM-DD.jsonl，單獨開啟文字日誌不會保存音訊。程式啟動或跨日清除七個日曆日以前的紀錄。關閉後停止新增，舊紀錄可從同頁清除。

開發者需要回聽時，先在本機 Git 的 .git/info/exclude 加入 `/.local-audio-debug`，再於專案根目錄建立空檔 `.local-audio-debug` 並重啟。開啟文字日誌後，另勾「同步保存除錯錄音」才會在 diagnostics/ 保存 WAV。重啟或關閉文字日誌會停止保存錄音。錄音與文字共用七天保留期及清除按鈕，請勿分享含私人內容的檔案。

## 設定中心與 Windows 安裝包（預覽）

左鍵點系統匣麥克風開啟最新紀錄，或從右鍵選「設定中心（辨識與學習、個人字典）」。配色跟隨 Windows 應用程式模式。

在「辨識與學習」按「AI 校對」。全文在 360 字以內時，沒反白與全選都用相同的本機千問預覽，確認後才會套用。只反白一段時，模型只收到選取範圍。全文超過 360 字時，沒反白會改找候選詞，若要預覽句子請分段反白。可按 Ctrl+Z 復原。「複製修正版」只複製編輯框目前的內容，請自行貼上。

不用手動更新或比對。編輯後會自動比對原文（各限 2,000 字內的通用差異），有建議或按「手動修正」才展開詞對與操作。請核對詞界，再決定只改本段、修正並複製、加入熱詞或記住語境。編輯中、已反白或檢視舊紀錄時，新聽寫仍會排在下拉清單最上方，編輯框保留原內容。按「有新紀錄」可切到最新一筆，請先複製要保留的內容。

直接在大編輯框改錯字，稍候可查看原文和改後的差異。若使用「手動修正」，在「原詞」輸入編輯框裡的原字串，在「改成」輸入正詞。「修正並複製」會替換並複製整段。「收合手動修正」會暫存該筆的兩個欄位，限本次設定中心開啟期間，不會寫入字典。

「個人字典」可清除語境紀錄。跨情境固定替換請在字典另起一行輸入「錯字=正字」，原詞至少兩字，儲存後生效。請避免把多義詞設成固定替換。

個人字典按「移除重複」可預覽整理結果，多筆時先列出重複行號與保留行號（最多顯示十筆），空白與註解不計，儲存時也會自動去重。保留最前面的詞和規則，忽略行首尾與等號兩側的空白，區分英文大小寫。相同原詞有不同替換結果時須手動選擇。

手動全文分析可啟動本機模型，會參考前 35 個提示詞，可能猜錯。一般辨識和校對仍依既有後端設定，使用雲端辨識時提示詞可能隨請求送出。未開啟文字日誌時，最近 10 筆原文和結果只留在記憶體，字典寫入 hotwords.txt。舊版的一般程式日誌不受此清除功能影響。切換前景視窗時取消貼上，同一視窗內切換分頁不在保護範圍。

Windows 安裝 EXE 需 Python 3.11 x64 含 Tcl/Tk 及網路。選上層目錄後建立 talk2cli 子目錄，下載套件和模型，完成後雙擊 start_background.vbs。建置指令見英文 README。

### 校對行為

啟用 AI 校對後，保守模式會先清理明顯的「呃」停頓，再判斷是否需要模型複核。日誌中的 skipped 表示沒有呼叫校對模型，仍可能已套用本機規則。反白預覽會先依所選文字建立語境草稿，再交由本機千問複核。涉及數字的近音詞（例如開發情境下的「G 二」）請連同相關上下文反白，確認建議再套用。保守模式不會自行刪除這類數字。

設定中心開啟時會在游標所在螢幕置中。編輯區出現「已選取」字數後即可預覽反白修正。若仍在中文輸入法組字，請先完成組字再選取文字。

### 本機聽寫與語意建議

Breeze 使用原廠提示且有個人熱詞時，5 至 20 秒錄音採用另一種口述提示。自訂提示、其他長度、千問 ASR 和雲端辨識維持原流程。

開啟本機 AI 校對並關閉全文潤飾時，若沒有既有詞對可處理，本機千問已就緒，且內容為 24 至 360 字、含至少 16 個漢字，程式會嘗試找出額外的近音錯字。過短、純數字或偵測到的重複短句會跳過。每次最多列出 4 筆，僅供確認，不會自動貼出建議或寫進字典。左鍵點系統匣麥克風，在「辨識與學習」查看待確認詞。有未完成的編輯時，請先複製再按「有新紀錄」。選擇「只改本段」後可複製修正版。

額外分析在貼上前進行，本機請求逾時設為 2 秒。若已開啟辨識文字日誌，建議也可能出現在該本機日誌，狀態 suggested 表示有待確認項目。

## 主要功能

- **語音辨識可自由切換本機或雲端**：預設使用本機 `faster-whisper` + 聯發創新基地 **`Breeze-ASR-25`**（CTranslate2 `int8_float16` CUDA 加速）；也可獨立切換為 **OpenAI / Groq Whisper API** 或 **Google Gemini 語音 API**（0 MB 顯卡佔用）。
- **後處理校對獨立切換本機或雲端**：預設以 `llama.cpp`（CUDA 12.4）執行本機 **`Qwen3.5-4B (Q4_K_M)`** 選擇局部修正，全文潤飾需另行啟用；也可獨立切換為任何 OpenAI 相容 API（Gemini / OpenAI / Groq / Ollama）。
- **完整釋放 VRAM**：開機常駐預設 **0 MB VRAM**；第一次按熱鍵才背景載入模型，閒置 5 分鐘自動卸載歸零，也可從系統匣隨時手動釋放。
- **麥克風同步、波形回饋與三種錄音模式**：預設自動跟隨當下的 Windows 預設麥克風，錄音時顯示即時動態波形 HUD，支援 **點擊開關（Toggle）**、**按住說話（Hold）**、**停頓自動結束（Auto-Stop）**、**按 `Esc` 立即取消** 與 180 秒防忘關上限。
- **剪貼簿還原、終端機貼上與歷史紀錄**：貼上後自動還原原剪貼簿（不洗版 `Win+V`）、自動偵測終端機改用 `Ctrl+Shift+V` / `Shift+Insert`、遇到系統管理員視窗主動保留文字於剪貼簿並提示；系統匣另提供 **最近 10 筆辨識紀錄** 與免重啟熱詞檔 `hotwords.txt`。

---

## 1. 安裝與啟動

### 環境需求
- Windows 10 / 11（64-bit）
- Python 3.11
- NVIDIA GPU（支援 CUDA 12，建議 8 GB VRAM；VRAM 不足時會自動 fallback 至 CPU）

### 一鍵安裝（推薦）

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
# 若只打算用純 ASR 或改用雲端 API 校對，可跳過下載 2.55 GB 本機 LLM：
# powershell -ExecutionPolicy Bypass -File .\setup.ps1 -SkipLLM
```

### 手動安裝步驟

```powershell
# 1. 建立獨立虛擬環境
python -m venv .venv

# 2. 安裝相依套件
.\.venv\Scripts\python.exe -m pip install --upgrade pip -r requirements.txt

# 3. 下載 Breeze-ASR-25 CTranslate2 模型（約 2.87 GB）
.\.venv\Scripts\python.exe scripts\download_model.py

# 4. 下載 llama.cpp CUDA 12.4 執行檔與 Qwen3.5-4B-Q4_K_M.gguf（約 2.55 GB）
.\.venv\Scripts\python.exe scripts\download_llm.py

# 5. （選填）複製範例設定與熱詞檔，未複製時首次啟動會自動建立
Copy-Item config.example.json config.json
Copy-Item hotwords.example.txt hotwords.txt
```

### 啟動方式
- **背景啟動（無黑窗，日常建議）**：點兩下 `start_background.vbs`
- **除錯啟動（保留終端機視窗）**：點兩下 `start_console.bat`

---

### 選用本機 Qwen3-ASR（實驗版）

完成安裝後，在專案目錄執行 `.\.venv\Scripts\python.exe scripts\install_qwen_asr.py`，下載 CPU 套件和約 0.9 GB 的 [Qwen3-ASR 0.6B INT8 模型](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models)。重新啟動後，到「模型與校對 → 語音辨識後端」切換，預設仍為 Breeze。

千問語音辨識使用 CPU，略過自動增益。文字校對仍可使用 GPU。「Qwen3-ASR 使用個人熱詞」預設關閉，固定替換規則仍會套用。超過 25 秒的錄音會在音量較低處分段，接縫可能漏字。短句可能誤辨，送出前請核對數字與專有名詞。

## 2. 使用說明

### 語境學習

- 在「模型與校對」開啟 AI 校對，關閉「允許全文潤飾與去贅詞」。保守模式先比對已確認的詞對和局部語境，再把需要判斷的片段與候選交給模型。啟用雲端校對時，這些片段與候選會送往選用的後端。
- 左鍵點系統匣查看辨識結果。「修正並複製」只更新編輯框和剪貼簿，不寫入字典，也不會回到原視窗自動替你修改。「只改本段」只更新編輯框。完全重複且每段只有一個相同原詞時，這兩項可一次修正多處並保留次數。
- 「修正並記住語境」需要能辨識詞界與主題。保守模式下，下次同一原詞、相符的主題和詞界會優先套用已確認修正，歧義、保護詞和排除條件仍會阻止自動修改。這是本機規則，未重新訓練模型。「拒絕建議」在同一語境立即生效。舊版缺少詞界資訊的採納紀錄仍會保留，重新確認後才會自動套用。
- 個人字典的中文同音和英文近似拼寫提供手動候選。固定替換仍跨情境套用。單獨念短詞時缺乏線索，可能只會顯示建議。

### 隱私與複核

- 錄音、辨識和麥克風測試進行中，請等本次工作結束後再切換模型或潤飾選項。正常結束會移除本次暫存 WAV，重啟會再清理專用暫存目錄裡符合程式命名的遺留檔案。這不會刪除主動保存的診斷錄音。
- 本機回送位址可用 HTTP。其他 API 位址需要 HTTPS 和金鑰。請使用直接端點，禁止重新導向及在網址附加帳密、查詢參數或片段。舊版區網 HTTP 設定需要調整。
- 開啟複核後，若第二次辨識失敗或無效，含重要數值、否定或交易詞的可疑結果會留在最近紀錄供核對。保護依文字規則判斷，重要內容仍應自行確認。
- 回放報表的 correct_pass、wrong_pass、false_hold、correct_hold 分別為正確放行、錯誤放行、誤攔及正確攔截。這是辨識流程的判定，不代表已送到目標視窗。無標準答案的錄音分開計時。


升級原始碼後請在專案虛擬環境安裝更新的 requirements.txt 並重啟。系統匣「模型與校對」可切換全文潤飾。保守模式只讓模型在程式列出的候選中選擇，沒有可靠候選時保留文字。個人固定替換仍然套用。

使用本機 Breeze 並安裝 Qwen3-ASR 後，可勾選「Breeze 可疑結果用千問複核」。純數字、可疑分段或空白可能啟動第二次本機辨識。重要內容有歧異時暫停貼上，右鍵最近紀錄可複製主結果與候選。複核失敗時一般文字仍可能放行。複核會增加延遲及記憶體用量。

「修正並記住語境」和「拒絕建議」僅在本機 .private/feedback.json 記住詞對、主題、詞界類別、次數和最近選擇，持續保存到手動清除。可用「清除語境紀錄」移除。清除診斷不會刪除個人字典、學習紀錄或回放清單。選用雲端辨識會傳出錄音，雲端校對可能傳出文字及候選。手動複製的內容可能由 Windows 剪貼簿記錄。

開發者可在 .private/replay.json 建立以診斷 WAV 檔名對應參考文字的 JSON 物件，null 表示只計時。執行 `python scripts/replay.py local --polish --verify` 或 `python scripts/replay.py qwen_asr --polish`。工具只使用本機後端，錄音過期後需更新清單。

- **預設熱鍵**：**`Right Alt`（右 Alt）**（可在系統匣改為 `F9`、`F8`、`CapsLock`、`Ctrl + Win`、`Right Ctrl`）；錄音中途按 **`Esc`** 可直接取消，不送辨識也不貼上。
- **錄音模式**（可在系統匣隨時切換）：
  - **點擊開關（Toggle，預設）**：按一下開始錄音、再按一下結束並貼上（含最長 180 秒安全上限）。
  - **按住說話（Hold / Push-to-Talk）**：按住說話、放開貼上。
  - **停頓自動結束（Auto-Stop）**：按一下開始說話，講完停頓約 1.8 秒自動結束並貼上。
- **自訂熱詞與替換（`hotwords.txt`）**：從系統匣點 **「📝 編輯熱詞與替換表」**，每行寫一個專有名詞（如 `Breeze-ASR-25`）或 `錯字=正字`（如 `剪貼布=剪貼簿`），儲存後立即生效免重啟。
- **系統匣圖示狀態**：⚪ 待命（0 MB VRAM）／🟡 載入或辨識中／🟢 就緒／🔴 錄音中／🟠 錯誤。
- **使用注意事項**：
  - **藍牙耳機**：同一副藍牙耳機同時用於播放與收音時，錄音期間 Windows 會短暫切到 HFP 通話模式，錄完會立刻切回高音質 A2DP；預設關閉提示音（`play_beep: false`）以減少切換干擾。
  - **USB 音效卡或偏小聲的麥克風**：內建自動增益可拉升過小的音量，但仍建議先將 Windows 麥克風輸入音量調至 90–100%，避免軟體放大時連帶拉高環境底噪而影響辨識率。
  - **系統管理員視窗（UAC）與遺失貼上**：Windows 安全性（UIPI）會阻擋一般權限程式對「以系統管理員身分執行」的視窗模擬按鍵；遇到這類視窗時程式會自動將辨識文字留在剪貼簿並於 HUD 提醒手動貼上。若只是游標移開沒貼到，也可從系統匣 **「🕘 最近辨識紀錄」** 隨時找回最近 10 句。

---

## 3. 系統架構與開發說明

```text
全域熱鍵 (breeze_voice/hotkey_listener.py)
  └─► 系統匣主程式 (app.py)
        ├─► 音訊錄製 (breeze_voice/audio_recorder.py：錄音時才開啟麥克風、自動增益、16 kHz WAV)
        ├─► ASR 子行程 (breeze_voice/asr_worker.py：faster-whisper + Breeze-ASR-25，約 2.0 GB VRAM)
        ├─► 校對子行程 (breeze_voice/text_polisher.py → llama-server.exe + Qwen3.5-4B，約 2.9 GB VRAM)
        └─► 剪貼簿貼上 (breeze_voice/clipboard_paste.py：備份 → Ctrl+V → 還原)
```

### 專案目錄結構

| 路徑 | 說明 |
|---|---|
| `app.py` | 主程式入口：系統匣控制、單一實例鎖定（Mutex）、子行程生命週期、閒置釋放 VRAM 與原地重啟 |
| `transcribe_breeze.py` | 單次執行的批次音檔轉錄 CLI（輸出 `TXT` / `SRT` / `JSON`，共用同一份模型） |
| `setup.ps1` / `start_*.bat` / `*.vbs` | 一鍵安裝腳本與除錯／背景啟動器 |
| `config.example.json` / `hotwords.example.txt` | 設定檔與熱詞替換表範本 |
| `breeze_voice/config.py` | 設定格式定義、相對路徑解析與 JSON 讀寫 |
| `breeze_voice/hotkey_listener.py` | Win32 `WH_KEYBOARD_LL` 全域熱鍵與錄音中 `Esc` 取消監聽 |
| `breeze_voice/hotwords.py` | 免重啟熱詞提示與 `錯字=正字` 替換表載入器 |
| `breeze_voice/audio_recorder.py` | 同步 Windows 預設麥克風、多音訊介面 fallback、重新取樣、即時音量與自動增益 |
| `breeze_voice/clipboard_paste.py` | Win32 剪貼簿備份還原、終端機智慧貼上（`Ctrl+Shift+V`/`Shift+Insert`）與 UAC 偵測 |
| `breeze_voice/hud_overlay.py` | 不搶焦點的底部浮動提示列與即時動態音訊波形 |
| `breeze_voice/cuda_env.py` | 註冊 `.venv` 內的 CUDA / cuDNN DLL 路徑（須在載入 CTranslate2 前呼叫） |
| `breeze_voice/asr_worker.py` / `asr_api.py` | 獨立 GPU 語音辨識子行程（Breeze-ASR-25）與雲端 ASR 客戶端（OpenAI·Groq / Gemini） |
| `breeze_voice/text_polisher.py` | 規則清理、本機 `llama-server.exe` 與 OpenAI 相容 API 校對、台灣繁體字形保護 |
| `scripts/download_*.py` | 模型與 `llama.cpp` CUDA 執行檔下載腳本 |
| `scripts/verify_*.py` | 環境、推論與 VRAM 釋放驗證腳本 |

### 開發注意事項
1. **不要隨意升級 `requirements.txt` 中鎖定的版本**：`ctranslate2==4.6.0` 與 `onnxruntime==1.20.1` 是實測穩定的版本，部分較新版本（如 `4.9.3` / `1.32.0`）在 Windows Python 3.11 下會觸發 native access violation。
2. **維持雙子行程架構**：不要將 `asr_worker.py` 或 `llama-server.exe` 合併回主程式；Windows 上必須終止子行程才能完整歸還 CUDA VRAM（避免殘留 CUDA Context 記憶體）。
3. **保持關閉 Qwen3.5 思考模式**：啟動 `llama-server.exe` 時需保留 `--reasoning off --reasoning-budget 0`，避免推論延遲暴增。

---

## 4. 常用 `config.json` 設定

| 欄位 | 預設值 | 說明 |
|---|---|---|
| `asr_backend` | `"local"` | 語音辨識後端（`"local"` 本機 Breeze-ASR-25、`"openai_compatible"` Groq/OpenAI Whisper API、`"gemini"` Gemini 語音 API） |
| `asr_api_base_url` / `asr_api_model` / `asr_gemini_model` / `asr_api_key` | Groq / `whisper-large-v3-turbo` / `gemini-2.5-flash-lite` / `""` | 語音辨識 API 設定（`asr_api_key` 留空時會讀取 `BREEZE_ASR_API_KEY`，並依網域對應 `GROQ_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` / `GOOGLE_API_KEY`；Gemini ASR 亦支援共用 Gemini 的 `llm_api_key`） |
| `preload_on_startup` | `false` | `false` 表示啟動時不預載（0 MB VRAM），首次按熱鍵才載入 |
| `idle_unload_minutes` | `5` | `>0` 閒置 N 分鐘自動釋放 VRAM；`-1` 每次貼完立刻釋放；`0` 僅手動釋放 |
| `hotkey` / `recording_mode` | `"right_alt"` / `"toggle"` | 熱鍵與錄音模式（`"toggle"`、`"hold"`、`"auto_stop"`） |
| `max_record_seconds` | `180` | 單次錄音最長秒數安全上限（`0` 為不限制） |
| `beam_size` | `5` | Whisper `beam_size` 參數 |
| `initial_prompt` / `custom_replacements` | 繁中提示詞 / `{}` | 引導常見專有名詞辨識／固定詞彙替換表（亦可寫在 `hotwords.txt`） |
| `llm_polish_enabled` / `llm_backend` | `true` / `"local"` | 校對開關與後端（`"local"` 本機 Qwen3.5-4B 或 `"openai_compatible"` 雲端 API） |
| `llm_api_base_url` / `llm_api_model` / `llm_api_key` | Gemini endpoint / `gemini-2.5-flash-lite` / `""` | API 模式設定（`llm_api_key` 留空時會讀取 `BREEZE_LLM_API_KEY`，並依網域對應 `GEMINI_API_KEY` / `GOOGLE_API_KEY` / `OPENAI_API_KEY` / `GROQ_API_KEY`） |
| `enforce_traditional_chinese` | `true` | 過濾偶發簡體字，同時保留台灣常用繁體字不誤改 |
| `restore_clipboard` / `smart_terminal_paste` | `true` / `true` | 貼上後還原原剪貼簿／終端機自動改用 `Ctrl+Shift+V` 或 `Shift+Insert` |
| `show_hud` / `play_beep` | `true` / `false` | 底部浮動提示列與錄音提示音 |

---

## 5. 批次轉錄 CLI 與測試指令

請在 Windows 桌面環境從原始碼根目錄執行回歸測試，部分測試會短暫開啟 Tk 視窗。測試使用模擬模型回應，無法衡量實際語音辨識準確率。

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -v
```

```powershell
# 單檔批次轉錄（輸出 .txt / .srt / .json，執行結束即釋放 VRAM）
.\.venv\Scripts\python.exe transcribe_breeze.py -f input.wav -of output_prefix

# 驗證音訊裝置、剪貼簿、ASR GPU 推論與 VRAM 釋放（可選帶 --wav sample.wav）
.\.venv\Scripts\python.exe scripts\verify_setup.py

# 驗證 LLM 校對速度與 VRAM 釋放（使用獨立測試 port 18439）
.\.venv\Scripts\python.exe scripts\verify_llm.py
```

---

## 6. 授權條款與使用的開源專案

本專案程式碼採 **MIT License** 釋出（詳見 [LICENSE](LICENSE)），使用以下開源模型與專案：

- **語音辨識模型**：[MediaTek-Research/Breeze-ASR-25](https://huggingface.co/MediaTek-Research/Breeze-ASR-25)（Apache 2.0）、CTranslate2 轉換版 [SoybeanMilk/faster-whisper-Breeze-ASR-25](https://huggingface.co/SoybeanMilk/faster-whisper-Breeze-ASR-25)
- **文字校對模型**：[Qwen/Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B)（Apache 2.0）、GGUF 量化版 [unsloth/Qwen3.5-4B-GGUF](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF)
- **推論引擎**：[faster-whisper](https://github.com/SYSTRAN/faster-whisper)（MIT）、[CTranslate2](https://github.com/OpenNMT/CTranslate2)（MIT）、[llama.cpp](https://github.com/ggml-org/llama.cpp)（MIT）
