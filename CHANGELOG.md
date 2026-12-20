# Changelog

## v0.2.0-alpha.4 — 2026-12-20

**talk2cli · Windows 語音輸入工具**

原名 Breeze Voice Input。可在終端機、瀏覽器、編輯器和聊天視窗聽寫。Breeze-ASR-25 仍是預設辨識模型。

### 新功能與改善

- 設定中心跟隨 Windows 深淺色模式。新紀錄會更新下拉清單，編輯中的草稿留在原處。
- 「AI 校對」統一全文和反白預覽。可預覽最多 360 字，超過時全文改做詞彙分析。關閉設定中心前，每筆紀錄都會保留手動修正欄位的內容。
- 本機 Breeze 在使用預設提示與熱詞時，為 5 至 20 秒的錄音調整提示。保守模式可提出額外同音詞建議，待使用者確認。
- 修正 Windows 批次轉錄的 cuBLAS 載入順序、開機捷徑的啟動路徑及管理員視窗的剪貼簿歷史保護。後端狀態會隨設定更新。
- 個人字典可移除重複項目，也能記住修正時的語境。貼上前會檢查目前的視窗，也可選用本機 Qwen3-ASR 複核辨識結果。複核有疑慮時，可在系統匣的麥克風圖示上按右鍵，從最近紀錄取回兩份辨識結果。

### 安裝與升級

1. 準備 Windows 10/11 x64、Python 3.11 x64（含 Tcl/Tk）及網路。下載 `talk2cli-Setup-v0.2.0-alpha.4.exe`。可用 PowerShell 的 `Get-FileHash` 比對同頁的 `.sha256`。
2. 選擇可寫入的上層目錄。安裝程式會建立新的 `talk2cli` 子目錄，另行下載套件及約 5.42 GB 模型，不會覆蓋既有資料夾。
3. 點兩下 `start_background.vbs`。按右 Alt 開始聽寫，再按一次完成。按一下系統匣的麥克風圖示即可查看辨識結果。

升級前請結束舊版程式，另外備份個人設定、字典及語境紀錄。全新安裝不會自動搬移資料。若原本有設定開機啟動，請先在舊版關閉，再於新版重新啟用。

### 已知限制與隱私

- 預覽版尚未在全新安裝的 Windows 上完成測試。短句、專有名詞和重念仍可能辨識錯誤。執行指令前請核對內容。
- 視窗保護無法分辨同一視窗內的分頁。管理員視窗可能只複製文字，需手動貼上。
- 預設使用本機模型。選用雲端服務會傳送相應音訊、文字或提示詞。明文辨識日誌預設關閉，若開啟會保留七天。請勿將私人日誌或錄音附在公開議題中。

### English

Breeze Voice Input is now **talk2cli**, voice dictation for Windows with support for Taiwanese Mandarin and mixed Chinese–English speech. This preview includes draft-safe history, themed correction previews, contextual learning and optional local verification. Install Python 3.11 x64 with Tcl/Tk before running the Windows bootstrapper. Setup downloads dependencies and about 5.42 GB of models. Back up personal data before upgrading. Start with `start_background.vbs` and toggle dictation with Right Alt. Review text before running commands. Clean-machine installation remains unverified.
