# Breeze Voice Input
勾選框標籤不加預設開關狀態，必要時寫在 README。
Windows 台灣繁中聽寫。app.py 負責系統匣與錄音流程，breeze_voice/ 放辨識、貼上、設定和校對。preferences.py 使用 HUD 的 Tk 事件迴圈，learning.py 處理建議及確認後寫入。不可自動把建議寫入字典。僅在使用者啟用 dictation_log 後寫入 diagnostics/ 獨立文字日誌，預設關閉，保留七個日曆日。一般日誌不得記錄辨識內容。
使用 Python 3.11 x64，setup.ps1 安裝，start_console.bat 啟動。執行 .venv\Scripts\python.exe -B -m unittest test_features。建置使用 .venv\Scripts\python.exe scripts/build_installer.py dist/BreezeSetup.exe。
所有版本沿用相同的除錯程式碼，發布時保留完整提交。只在本機 .git/info/exclude 排除 /.local-audio-debug，新工作目錄需另行設定。發布前確認開關檔、個人設定、錄音與日誌均不在 Git 及安裝包內。WAV 為重採樣後、增益前的語音，僅本次執行使用者另行勾選才保存。
context_terms.py 提供依語境篩選的詞彙提示，不直接取代文字。台股、技術詞測試需包含貨幣緊縮等反例。左鍵點系統匣開啟最近紀錄，「只改本段」僅修改編輯框。「修正並加入熱詞」儲存正詞並嘗試定位單一修正位置。已用同段包含兩種緊縮語境的錄音回放測試，請保留混合語境與重複詞測試。
手動去重多筆時顯示刪除行、保留行，空白與註解不計。四位以上純逐位中文數字統一為阿拉伯數字。手動分析僅記錄執行裝置、耗時與候選數或失敗狀態。
字典儲存自動去重，保留最先出現的詞與相同規則，衝突規則拒絕儲存。
預覽版已測試暫存字典、Tk 按鈕、模擬焦點與 API 回覆、真實本機千問文字範例及安裝包解壓。仍需乾淨 Windows 安裝、真實麥克風到貼上及切換視窗實測。未做完整 LLM 誤改防護。保持個人設定、日誌、模型和建置產物在 Git 外，預設只提交本機。

選用 Qwen3-ASR 時以 .venv\Scripts\python.exe scripts\install_qwen_asr.py 安裝。qwen_speech.py 只在選用時載入 CPU 辨識器，略過增益。熱詞提示與文字校對分開控制。純逐位數字及整段重複短句跳過模型改寫。41 段短音檔實際回放含校對，Breeze 完整符合 19 段，千問無提示 25 段。此批以數字為主，不能推估日常準確度。長音檔分段只做模擬測試，仍需真實長句及麥克風切換實測。

共用 pipeline.process 處理聽寫、麥克風測試及離線回放。私人測試清單與學習紀錄限 .private/，禁止提交。
語境確認與拒絕僅儲存詞對和分類計數，.private/feedback.json 可在介面清除。保守校對只接受候選編號，全文模式需自選。執行 python -B -m unittest discover。
複核只在本機 Breeze 選用，使用增益前音檔。scripts/replay.py 可使用 --polish --verify，評分為貼上前文字，需另看 held。已測本機音檔，未驗證真實視窗操作與乾淨安裝。
