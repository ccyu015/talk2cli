# talk2cli

**Windows 語音輸入工具**

[English](README.md) · 繁體中文 · [下載 Windows 預覽版](https://github.com/ccyu015/talk2cli/releases/tag/v0.2.0-alpha.4) · [版本紀錄](https://github.com/ccyu015/talk2cli/blob/main/CHANGELOG.md)

把游標放在想輸入文字的地方，按一下 **右 Alt** 開始說話，再按一下，talk2cli 就會把辨識結果貼到游標所在的位置。

你可以在終端機裡口述給程式設計助理的需求，也可以在瀏覽器、編輯器或聊天視窗裡使用。說台灣華語時可以穿插英文，例如「幫我用 Python 讀取這份 CSV 檔」。

預設由這台電腦上的 Breeze-ASR-25 辨識語音，再由本機規則和千問（Qwen3.5-4B）協助校對。不需要 API 金鑰。

> 目前是預覽版。短句、專有名詞、數字和否定詞仍可能辨識錯誤。在終端機執行指令或送出訊息前，請先看過貼上的內容。

## 安裝與第一次使用

需要 Windows 10 或 11（64 位元）和 Python 3.11（64 位元，含 Tcl/Tk）。建議使用支援 CUDA 12 的 NVIDIA 顯示卡，搭配 8 GB 以上的顯示記憶體。使用 CPU 辨識時可能需要等比較久。

1. 從[下載頁面](https://github.com/ccyu015/talk2cli/releases/tag/v0.2.0-alpha.4)下載並執行 `talk2cli-Setup-v0.2.0-alpha.4.exe`。
2. 選擇要安裝的位置。安裝程式會建立 `talk2cli` 資料夾，並連網下載所需套件和約 5.42 GB 的模型。
3. 開啟 `talk2cli` 資料夾，點兩下 `start_background.vbs`。系統匣會出現麥克風圖示。
4. 開啟記事本，按一下 **右 Alt**，說一句話，再按一下 **右 Alt**。第一次使用時需要等模型載入。

從舊版 Breeze Voice Input 升級時，請先結束程式，備份個人設定和字典。全新安裝不會自動移轉舊資料。詳見[安裝與升級指南](https://github.com/ccyu015/talk2cli/blob/main/docs/guide.zh-TW.md)。

## 日常操作

| 想做什麼 | 操作方式 |
|---|---|
| 取消這次錄音 | 錄音時按 **Esc**，不會貼上文字。 |
| 改成按住說話 | 在系統匣的麥克風圖示上按右鍵，選「麥克風與錄音」→「錄音模式」→「按住說話」。 |
| 找回剛才說的話 | 按一下麥克風圖示，在「辨識與學習」查看最近 10 筆紀錄。 |
| 只校對一段文字 | 在設定中心反白那一段，按「AI 校對」，看過建議後再決定是否套用。 |
| 把修改結果貼回原處 | 按「複製修正版」，回到原本的視窗自行貼上。 |

## 常被聽錯的字，怎麼處理？

- **只改這一次**：直接在「辨識與學習」修改文字。使用「手動修正」時，填好「原詞」和「改成」，再按「修正並複製」就會複製整段，不會改動字典。
- **提醒模型注意專有名詞**：在「個人字典」每行輸入一個詞，例如 `PostgreSQL`。這些詞能幫助辨識，但不保證每次都正確。
- **看上下文決定怎麼改**：選「修正並記住語境」。下次遇到類似句子時，程式會參考之前的選擇。
- **每次都要替換**：在字典輸入 `剪貼布=剪貼簿`。固定替換會套用到所有句子，建議只用在意思明確的錯字。

## 隱私與限制

- 預設在本機處理。若選用雲端語音辨識，服務提供者會收到錄音，也可能收到提示詞。雲端校對則可能傳送文字和修正建議。
- 最近 10 筆紀錄只放在記憶體。辨識文字日誌預設關閉，開啟後會以明文保留今天和前六天的紀錄。開啟文字日誌不會一併保留錄音。
- 在「隱私與除錯」清除日誌和除錯錄音，不會刪除字典或已記住的修正。這些資料可在「個人字典」另外管理。
- 辨識期間若切換到其他視窗，程式會在貼上前檢查目前的視窗。若視窗已變更，就不會自動貼上。同一視窗內切換分頁則無法偵測。若沒有貼上，請先檢查輸入框，再從最近紀錄取回文字。

## 進階使用

[進階指南](https://github.com/ccyu015/talk2cli/blob/main/docs/guide.zh-TW.md)涵蓋從原始碼安裝、千問語音辨識、校對與個人字典、隱私設定、疑難排解和開發測試。

## 授權與致謝

本專案程式碼採 **MIT License** 釋出（詳見 [LICENSE](LICENSE)），使用以下開源模型與專案：

- **語音辨識模型**：[MediaTek-Research/Breeze-ASR-25](https://huggingface.co/MediaTek-Research/Breeze-ASR-25)（Apache 2.0）、CTranslate2 轉換版 [SoybeanMilk/faster-whisper-Breeze-ASR-25](https://huggingface.co/SoybeanMilk/faster-whisper-Breeze-ASR-25)
- **文字校對模型**：[Qwen/Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B)（Apache 2.0）、GGUF 量化版 [unsloth/Qwen3.5-4B-GGUF](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF)
- **推論引擎**：[faster-whisper](https://github.com/SYSTRAN/faster-whisper)（MIT）、[CTranslate2](https://github.com/OpenNMT/CTranslate2)（MIT）、[llama.cpp](https://github.com/ggml-org/llama.cpp)（MIT）
