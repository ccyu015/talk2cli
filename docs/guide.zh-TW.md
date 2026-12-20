# talk2cli 進階指南

[回首頁](../README.zh-TW.md) · [English](guide.md)

## 安裝與升級

從舊版搬移資料前，請先關閉舊版的開機自動啟動功能，再結束程式。備份 `config.json`、`hotwords.txt` 和 `.private/feedback.json`（如果有）。設定檔可能含有 API 金鑰和舊版路徑，請在本機核對後再移轉。確認新版可以使用後，再開啟開機自動啟動功能。

若使用原始碼，請在專案根目錄開啟 PowerShell。首次安裝可執行下列指令。更新原始碼後，請在虛擬環境中重新安裝 `requirements.txt` 列出的套件，再重新啟動程式。

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
# 若只需要語音辨識或打算使用雲端校對，可改用下方指令略過本機校對模型（約 2.55 GB）。
# powershell -ExecutionPolicy Bypass -File .\setup.ps1 -SkipLLM
```

### 手動安裝

```powershell
# 1. 建立獨立虛擬環境
python -m venv .venv

# 2. 安裝相依套件
.\.venv\Scripts\python.exe -m pip install --upgrade pip -r requirements.txt

# 3. 下載 Breeze-ASR-25 CTranslate2 模型（約 2.87 GB）
.\.venv\Scripts\python.exe scripts\download_model.py

# 4. 下載 llama.cpp CUDA 12.4 執行檔與 Qwen3.5-4B-Q4_K_M.gguf（約 2.55 GB）
.\.venv\Scripts\python.exe scripts\download_llm.py
```

日常使用請點兩下 `start_background.vbs`。若要查看啟動時的訊息，請改用 `start_console.bat`。

## 錄音與校對

在系統匣的麥克風圖示上按右鍵，選「麥克風與錄音」即可更換熱鍵、測試麥克風或切換錄音模式。選「停頓後自動結束」（alpha.4 稱為「點一下開／停頓自動結束（Auto-Stop）」）時，停止說話約 1.8 秒就會結束錄音。每次錄音最長 180 秒，可在設定檔調整。

在「模型與校對」開啟「啟用 AI 校對」後，程式會先套用本機規則。預設只會從候選詞中挑選合適的修正。若希望模型整理整句話，可開啟「允許潤飾全文並刪除贅詞」（alpha.4 稱為「允許全文潤飾與去贅詞」）。潤飾可能改變原意，請特別留意數字和否定詞。

### 檢查與修改辨識結果

1. 按一下系統匣的麥克風圖示，開啟「辨識與學習」。編輯期間有新紀錄時，目前的草稿會保留。切換紀錄前，請先複製要保留的修改。
2. 按「AI 校對」可用本機千問預覽最多 360 字。全文超過 360 字時，請分段反白。如果全文超過上限又沒有反白，程式只會找出可能有誤的字詞。套用後可按 **Ctrl+Z** 復原。
3. 在「手動修正」填入原詞和正確的寫法。收合後再展開，欄位內容仍會保留，直到關閉設定中心。「只改本段」只會更新編輯區。若要複製整段，請按「修正並複製」。

「修正並記住語境」會記住字詞和使用情境。下次遇到相似的句子，程式會比對主題及前後文，再決定是否套用。若原詞有多種意思，仍可能需要手動確認。「拒絕建議」會在相同語境下生效。這些選擇不會重新訓練模型。

在「個人字典」按「移除重複」可先預覽結果。儲存時會保留最先出現的項目，忽略空白行和註解，英文會區分大小寫。同一個原詞若有不同的替換規則，請自行選擇要保留哪一條。

### 用千問辨識或複核錄音

完成安裝後，在專案目錄執行 `.\.venv\Scripts\python.exe scripts\install_qwen_asr.py`，下載 CPU 套件和約 0.9 GB 的 [Qwen3-ASR 0.6B INT8 模型](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models)。重新啟動後，到「模型與校對 → 語音辨識後端」切換，預設仍為 Breeze。

千問語音辨識使用 CPU，略過自動增益。文字校對仍可使用 GPU。「Qwen3-ASR 使用個人熱詞」預設關閉，固定替換規則仍會套用。超過 25 秒的錄音會在音量較低處分段，接縫可能漏字。短句可能誤辨，送出前請核對數字與專有名詞。

若要保留 Breeze 作為主要辨識模型，安裝 Qwen3-ASR 後可在「模型與校對」勾選「用千問複核有疑慮的 Breeze 辨識結果」（alpha.4 稱為「Breeze 可疑結果用千問複核」）。這會增加等待時間和記憶體用量。兩份結果在數字或否定詞等重要內容上有出入時，程式會暫停貼上，請從最近紀錄核對。複核失敗時，一般文字仍可能照常貼上。

## 疑難排解與隱私

- **沒有貼上文字**：確認游標仍在原來的視窗。若目標程式以系統管理員身分執行，請查看提示，確認已複製後再按 **Ctrl+V**。手動複製的文字可能會出現在 Windows 剪貼簿歷程記錄中。
- **錄音時耳機音質改變**：藍牙耳機同時播放和收音時，Windows 可能會切換到通話模式。可以改用另一支麥克風。
- **雲端服務無法連線**：除了本機回送位址，API 網址須使用 HTTPS 並提供金鑰。請直接填入服務網址，避免重新導向，網址中不可包含帳密、查詢參數或片段識別碼。
- **查看辨識過程**：到「隱私與除錯」勾選「儲存辨識文字日誌」（alpha.4 稱為「保存辨識文字日誌」）。原文、規則處理結果、模型輸出和最終文字會以明文寫入 `diagnostics/`。若狀態為 `skipped`，代表沒有呼叫文字校對模型，本機規則仍可能已套用。
- **清除資料**：關閉日誌只會停止新增紀錄。「清除除錯資料…」會刪除辨識文字日誌和除錯錄音，保留一般程式日誌、字典和回放清單。語境紀錄另存於 `.private/feedback.json`，可在「個人字典」按「清除語境紀錄…」刪除。

### 在本機保留除錯錄音

只有需要比對原音時才開啟。先在專案根目錄建立空白檔案 `.local-audio-debug`，重新啟動程式，開啟文字日誌，再勾選「同步儲存除錯錄音（僅本次執行）」。在 alpha.4 中，這個選項叫做「同步保存除錯錄音（僅本次執行）」。程式會將 WAV 檔存入 `diagnostics/`，與文字日誌一樣只保留今天和前六天。關閉文字日誌或重新啟動程式後就會停止儲存錄音。請勿在公開議題附上錄音、日誌、私人字典或設定檔。

## 常用設定

| 欄位 | 預設值 | 說明 |
|---|---|---|
| `asr_backend` | `"local"` | 語音辨識後端（`"local"` 本機 Breeze-ASR-25、`"openai_compatible"` Groq/OpenAI Whisper API、`"gemini"` Gemini 語音 API） |
| `second_pass` | `false` | 安裝 Qwen3-ASR 後，可用千問複核部分 Breeze 辨識結果 |
| `asr_api_base_url` / `asr_api_model` / `asr_gemini_model` / `asr_api_key` | Groq / `whisper-large-v3-turbo` / `gemini-2.5-flash-lite` / `""` | 語音辨識 API 設定（`asr_api_key` 留空時會讀取 `BREEZE_ASR_API_KEY`，並依網域對應 `GROQ_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` / `GOOGLE_API_KEY`，Gemini ASR 亦支援共用 Gemini 的 `llm_api_key`） |
| `preload_on_startup` | `false` | `false` 表示啟動時不預載，首次按熱鍵才載入 |
| `idle_unload_minutes` | `5` | `>0` 閒置 N 分鐘自動釋放 VRAM，`-1` 每次貼完立刻釋放，`0` 僅手動釋放 |
| `hotkey` / `recording_mode` | `"right_alt"` / `"toggle"` | 熱鍵與錄音模式（`"toggle"`、`"hold"`、`"auto_stop"`） |
| `max_record_seconds` | `180` | 每次錄音的秒數上限（`0` 為不限制） |
| `beam_size` | `5` | Whisper `beam_size` 參數 |
| `initial_prompt` / `custom_replacements` | 繁中提示詞 / `{}` | 引導常見專有名詞辨識／固定詞彙替換表（亦可寫在 `hotwords.txt`） |
| `llm_polish_enabled` / `llm_backend` | `true` / `"local"` | 校對開關與後端（`"local"` 本機 Qwen3.5-4B 或 `"openai_compatible"` 雲端 API） |
| `llm_api_base_url` / `llm_api_model` / `llm_api_key` | Gemini API / `gemini-2.5-flash-lite` / `""` | API 模式設定（`llm_api_key` 留空時會讀取 `BREEZE_LLM_API_KEY`，並依網域對應 `GEMINI_API_KEY` / `GOOGLE_API_KEY` / `OPENAI_API_KEY` / `GROQ_API_KEY`） |
| `enforce_traditional_chinese` | `true` | 減少辨識結果中夾雜的簡體字 |
| `restore_clipboard` / `smart_terminal_paste` | `true` / `true` | 貼上後還原剪貼簿內容／終端機自動改用 `Ctrl+Shift+V` 或 `Shift+Insert` |
| `show_hud` / `play_beep` | `true` / `false` | 底部浮動提示列與錄音提示音 |

## 批次轉錄與開發測試

請在 Windows 桌面環境從原始碼根目錄執行。回歸測試會短暫開啟視窗，並以模擬回應驗證程式行為。若要評估辨識準確率，請另外使用有參考文字的錄音。下方各組指令可分開執行。

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -v
```

```powershell
# 單檔批次轉錄（輸出 .txt / .srt / .json，執行結束即釋放 VRAM）
.\.venv\Scripts\python.exe transcribe_breeze.py -f input.wav -of output_prefix

# 驗證音訊裝置、剪貼簿、ASR GPU 推論與顯示記憶體釋放（可加上 --wav sample.wav）
.\.venv\Scripts\python.exe scripts\verify_setup.py

# 驗證 LLM 校對速度與顯示記憶體釋放（使用通訊埠 18439）
.\.venv\Scripts\python.exe scripts\verify_llm.py
```

本機回放清單 `.private/replay.json` 以診斷錄音檔名為鍵、參考文字為值。填入 `null` 代表只計時。使用 `python scripts/replay.py local --polish --verify` 或 `python scripts/replay.py qwen_asr --polish`。報表中的 `correct_pass`、`wrong_pass`、`false_hold`、`correct_hold` 分別表示正確放行、錯誤放行、誤攔和正確攔截，無法確認文字是否已貼到目標視窗。

### 程式架構與安裝程式

`app.py` 管理系統匣和錄音流程。`breeze_voice/pipeline.py` 串接語音辨識、複核和文字校對。`asr_worker.py` 和 `llama-server.exe` 各自使用獨立的子行程，方便在閒置時釋放顯示記憶體。更新 `requirements.txt` 中的 CTranslate2 或 ONNX Runtime 版本後，請重新測試 Windows 上的模型載入和推論。千問校對使用 `--reasoning off --reasoning-budget 0`，縮短等待時間。

若要在 Windows 建置安裝程式，請先安裝 .NET Framework 4.x，再從 Git 工作目錄執行 `python scripts/build_installer.py dist/talk2cli-Setup.exe`。建置時會驗證解壓縮結果，仍需另外測試全新安裝。
