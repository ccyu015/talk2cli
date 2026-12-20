# talk2cli advanced guide

[Home](../README.md) · [繁體中文](guide.zh-TW.md)

## Installation and upgrades

Before moving from an older installation, disable launch at startup in the old copy and exit the app. Back up `config.json`, `hotwords.txt` and `.private/feedback.json` if present. Check settings locally for API keys and paths to the old installation before transferring them. Re-enable automatic startup once the new copy works.

For a source installation, open PowerShell in the repository root. Run the following command for initial setup. After updating the source, reinstall the dependencies from `requirements.txt` in the virtual environment before restarting.

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
# Optional: skip downloading the 2.55 GB local LLM if you only want ASR or a cloud API backend
# powershell -ExecutionPolicy Bypass -File .\setup.ps1 -SkipLLM
```

### Manual installation

```powershell
# 1. Create an isolated virtual environment
python -m venv .venv

# 2. Install dependencies
.\.venv\Scripts\python.exe -m pip install --upgrade pip -r requirements.txt

# 3. Download Breeze-ASR-25 CTranslate2 model (~2.87 GB)
.\.venv\Scripts\python.exe scripts\download_model.py

# 4. Download llama.cpp CUDA 12.4 binary & Qwen3.5-4B-Q4_K_M.gguf (~2.55 GB)
.\.venv\Scripts\python.exe scripts\download_llm.py
```

Double-click `start_background.vbs` for everyday use or `start_console.bat` to see startup messages.

## Recording and proofreading

Right-click the microphone and open Microphone & Recording (麥克風與錄音) to change the hotkey, test your microphone or choose a recording mode. Auto-Stop (停頓後自動結束, labeled 點一下開／停頓自動結束（Auto-Stop） in alpha.4) ends a recording after about 1.8 seconds of silence. The default recording limit is 180 seconds.

Under Models & Proofreading (模型與校對), Enable AI Proofreading (啟用 AI 校對) applies local rules first. By default, the model can choose from proposed edits. For broader changes, enable Rewrite and Remove Fillers (允許潤飾全文並刪除贅詞, labeled 允許全文潤飾與去贅詞 in alpha.4). Check numbers and negations carefully after rewriting.

### Reviewing a draft

1. Click the tray microphone to open Recognition & Learning (辨識與學習). New entries won’t overwrite a draft you’re editing. Copy your changes before switching records.
2. AI Proofreading (AI 校對) previews up to 360 characters with local Qwen. For longer drafts, select one passage at a time. With no selection, a longer draft gets term suggestions only. Press **Ctrl+Z** to undo an edit.
3. Manual Correction (手動修正) keeps each entry’s fields when collapsed until you close the settings window. Edit This Passage (只改本段) changes only the editor. Correct & Copy (修正並複製) copies the whole revised draft.

Correct & Remember Context (修正並記住語境) stores a term pair and information about its context. Future matches depend on the topic and surrounding text. Ambiguous matches may still need confirmation. Reject Suggestion (拒絕建議) takes effect in the same context. These actions don’t retrain the model.

In Personal Dictionary (個人字典), use Remove Duplicates (移除重複) to preview changes. Saving keeps the first occurrence, ignores blank lines and comments, and respects letter case. Resolve conflicting replacements for the same term manually.

### Qwen speech recognition and verification

After setup, run `.\.venv\Scripts\python.exe scripts\install_qwen_asr.py` in the project directory and restart. This downloads the CPU runtime and a [Qwen3-ASR 0.6B INT8 model](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models) (~0.9 GB). Right-click the tray microphone and select **Models & Proofreading (模型與校對)** → **Speech Recognition Backend (語音辨識後端)** → Qwen3-ASR. Breeze remains the default. Qwen3-ASR skips automatic gain and uses CPU even when text polishing uses GPU. Its optional vocabulary hints are off initially. Fixed replacements still apply. Recordings over 25 seconds are split near quiet points, which can cut words. Verify numbers and names before sending.

To keep Breeze as the primary recognizer, install Qwen3-ASR and enable Verify Uncertain Breeze Results with Qwen (用千問複核有疑慮的 Breeze 辨識結果, labeled Breeze 可疑結果用千問複核 in alpha.4). This uses more memory and can delay pasting. If the models disagree about important details such as numbers or negations, check both transcripts in history. If verification fails, ordinary text may still be pasted.

## Troubleshooting and privacy

- **Nothing appeared.** Check the target window. If it’s running as administrator, press **Ctrl+V** only after the app confirms it copied the text. Manual copies may appear in Windows clipboard history.
- **Headset audio changes while recording.** Windows may switch a Bluetooth headset to call mode when you use its microphone. Try a separate microphone.
- **Cloud connection failed.** Remote APIs require HTTPS and a key. Use direct endpoints without redirects, credentials in the URL, query strings or fragments. Plain HTTP is restricted to loopback.
- **Inspect recognition stages.** In Privacy & Debugging (隱私與除錯), enable Save Transcript Logs (儲存辨識文字日誌, labeled 保存辨識文字日誌 in alpha.4). The raw transcript, rule output, model output and final text are stored as plain text in `diagnostics/`. A status of `skipped` means no proofreading model was called. Local rules may still have run.
- **Clear data.** Disabling logs stops new entries. Clear Diagnostics (清除除錯資料…) removes transcript logs and debug recordings. App logs, the dictionary and replay manifests are separate. Delete learned preferences in `.private/feedback.json` with Clear Context History (清除語境紀錄…) in the dictionary.

### Local audio debugging

Only enable this if you need to compare a transcript with the recording. Create an empty `.local-audio-debug` file in the project root, restart the app, enable text logging, then select Save Debug Audio for This Session (同步儲存除錯錄音（僅本次執行）). In alpha.4 the label is 同步保存除錯錄音（僅本次執行）. WAV files in `diagnostics/` follow the same seven-day retention policy as text logs. Restarting the app or disabling text logging stops audio capture for debugging. Keep recordings, logs, personal dictionaries and config files out of public issues.

## Common settings

| Key | Default | Description |
|---|---|---|
| `asr_backend` | `"local"` | ASR backend (`"local"` Breeze-ASR-25, `"openai_compatible"` Groq/OpenAI Whisper API, or `"gemini"` Gemini Audio API) |
| `second_pass` | `false` | Verify selected Breeze results with the optional Qwen3-ASR model |
| `asr_api_base_url` / `asr_api_model` / `asr_gemini_model` / `asr_api_key` | Groq / `whisper-large-v3-turbo` / `gemini-2.5-flash-lite` / `""` | ASR API settings (empty key reads `BREEZE_ASR_API_KEY`, or host-matched `GROQ_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` / `GOOGLE_API_KEY`; Gemini ASR also reuses a Gemini `llm_api_key`) |
| `preload_on_startup` | `false` | Load models on the first hotkey press when disabled |
| `idle_unload_minutes` | `5` | Positive values set the idle timeout in minutes. Use `-1` after each paste or `0` for manual unloading. |
| `hotkey` / `recording_mode` | `"right_alt"` / `"toggle"` | Hotkey and mode (`"toggle"`, `"hold"`, `"auto_stop"`) |
| `max_record_seconds` | `180` | Max recording safety cap in seconds (`0` = unlimited) |
| `beam_size` | `5` | Whisper `beam_size` parameter |
| `initial_prompt` / `custom_replacements` | TW prompt / `{}` | Bias ASR toward domain terms / exact replacements (also editable in `hotwords.txt`) |
| `llm_polish_enabled` / `llm_backend` | `true` / `"local"` | Toggle proofreading and select `"local"` (Qwen3.5-4B) or `"openai_compatible"` API |
| `llm_api_base_url` / `llm_api_model` / `llm_api_key` | Gemini API / `gemini-2.5-flash-lite` / `""` | API backend settings (empty key reads `BREEZE_LLM_API_KEY`, or host-matched `GEMINI_API_KEY` / `GOOGLE_API_KEY` / `OPENAI_API_KEY` / `GROQ_API_KEY`) |
| `enforce_traditional_chinese` | `true` | Reduce stray Simplified Chinese characters |
| `restore_clipboard` / `smart_terminal_paste` | `true` / `true` | Restore original clipboard / auto-use `Ctrl+Shift+V` or `Shift+Insert` in terminals |
| `show_hud` / `play_beep` | `true` / `false` | Floating status pill and audio cues |

## Batch transcription and development

Run these commands separately from the repository root in a Windows desktop session. Some regression tests open temporary Tk windows. The suite uses simulated model responses. Measure recognition accuracy separately with labeled recordings.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -v
```

```powershell
# One-shot batch audio transcription (outputs .txt, .srt, .json and frees VRAM on exit)
.\.venv\Scripts\python.exe transcribe_breeze.py -f input.wav -of output_prefix

# Verify audio devices, clipboard, ASR GPU & VRAM release (optional --wav sample.wav)
.\.venv\Scripts\python.exe scripts\verify_setup.py

# Verify LLM proofreading latency & VRAM release (isolated test port 18439)
.\.venv\Scripts\python.exe scripts\verify_llm.py
```

For local replay, map each diagnostic WAV filename to a reference transcript in `.private/replay.json`. Use `null` for timing only. Run `python scripts/replay.py local --polish --verify` or `python scripts/replay.py qwen_asr --polish`. The counts `correct_pass`, `wrong_pass`, `false_hold` and `correct_hold` describe decisions before pasting. They don’t confirm delivery to the target window.

### Architecture and packaging

`app.py` manages the tray and recording lifecycle. `breeze_voice/pipeline.py` coordinates recognition, verification and proofreading. Separate processes for `asr_worker.py` and `llama-server.exe` let the app release GPU memory when idle. Retest model loading and inference on Windows before changing the CTranslate2 or ONNX Runtime pins in `requirements.txt`. Qwen runs with `--reasoning off --reasoning-budget 0` to reduce latency.

To build the installer from a Git checkout on Windows, install .NET Framework 4.x and run `python scripts/build_installer.py dist/talk2cli-Setup.exe`. The build verifies extraction. Test a fresh installation separately.
