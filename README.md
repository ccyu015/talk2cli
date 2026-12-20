# talk2cli — System-wide dictation for Windows

[English](README.md) | [繁體中文](README.zh-TW.md)

Dictate Taiwanese Mandarin and mixed Chinese–English text into terminals, editors, browsers and chat apps. Press **Right Alt** to start and again to finish. Check the text before sending or running commands.

[Download v0.2.0-alpha.4](https://github.com/ccyu015/talk2cli/releases/tag/v0.2.0-alpha.4) · [Changelog](https://github.com/ccyu015/talk2cli/blob/v0.2.0-alpha.4/CHANGELOG.md)

Formerly Breeze Voice Input. For a fresh install, run `talk2cli-Setup-v0.2.0-alpha.4.exe` with Python 3.11 x64 including Tcl/Tk installed. Setup downloads dependencies and about 5.42 GB of models. Choose a writable parent folder, then run `talk2cli/start_background.vbs`. For a source upgrade, exit the app, update the checkout and install the updated requirements. Back up local settings and vocabulary first.

> The app interface is in Traditional Chinese. This guide gives each control’s English name first, followed by the label you’ll see in the app.

## Privacy and setup

The privacy tab offers opt-in plaintext dictation logs in diagnostics/ (off by default). Raw ASR, rule output, AI output and final text are retained for seven local calendar days. Text logging alone does not retain audio. Disable to stop logging or clear the files from the same tab.

For local audio debugging, add `/.local-audio-debug` to your checkout’s .git/info/exclude before creating an empty `.local-audio-debug` file in the project root. Restart, enable text logging, then explicitly enable WAV capture for this session. Restarting or disabling text logging stops capture. The same seven-day retention and clear button cover both text and WAV files. Keep these files private.

## Windows preview

Build from a checkout on Windows with Python 3.11 x64, Tcl/Tk and .NET Framework 4.x using `python scripts/build_installer.py dist/talk2cli-Setup.exe`. The bootstrapper requires Python and internet access, creates a fresh talk2cli subdirectory and runs setup.ps1. Launch start_background.vbs after installation.

Left-click the tray microphone to review the latest dictation. Correct and add a hotword to persist the preferred spelling for future prompts. One-time edits only change the review box until copied. Use the tray settings center to compare recent text, review local Qwen suggestions and approve terms. Fixed replacements are global. Manual review can start the local model. Cloud ASR can receive prompt terms. Clearing diagnostics leaves legacy application logs untouched. Foreground checks do not detect tab changes within a window.

### Review and corrections

The settings window follows your Windows theme. Left-click the tray microphone to open **Recognition & Learning (辨識與學習)**. The history list updates automatically without overwriting your draft.

- **AI Proofreading (AI 校對)** previews corrections for up to 360 characters. Select a passage to send only that text to local Qwen. With nothing selected, the app previews the whole draft or suggests individual terms if the draft exceeds 360 characters. Review the changes before applying them. You can undo with Ctrl+Z.
- **Manual Correction (手動修正)** lets you enter the original term and its replacement. Collapsing the controls preserves both fields for that record until you close the settings window.
- **Personal Dictionary (個人字典)** lets you manage fixed replacements and clear learned feedback.

Copy any edits you want to keep before switching records. Applying a preview changes only the editor.

With AI proofreading enabled, local pause cleanup runs even when no candidate needs model review. Selection previews use a context-based draft before local inference. Include relevant context when selecting ambiguous terms. Check numeric changes in the preview before accepting.

For 5–20 second local Breeze recordings with hotwords and the stock prompt, the recognizer uses a dictation-oriented prompt. In conservative mode a ready local Qwen model may suggest additional homophones for medium-length Chinese text without existing corrections. These appear in **Recognition & Learning (辨識與學習)** for review only. The optional local transcript log can include model suggestions.

## Features

- **Pluggable Local or Cloud ASR**: Defaults to local `faster-whisper` + MediaTek Research's **`Breeze-ASR-25`** (CTranslate2 `int8_float16` CUDA), or switch independently to **OpenAI / Groq Whisper API** or **Google Gemini Audio API** (0 MB VRAM).
- **Pluggable Local or Cloud Proofreading**: Defaults to local **`Qwen3.5-4B (Q4_K_M)`** via `llama.cpp` (CUDA 12.4) to select bounded corrections, with optional full rewriting—or switch independently to any OpenAI-compatible API (Gemini, OpenAI, Groq, Ollama).
- **Full VRAM Reclamation**: Starts at **0 MB VRAM**; loads models on first use, unloads after 5 minutes idle, or unloads immediately from the system tray.
- **Live Mic Sync, Waveform HUD & 3 Modes**: Auto-follows your Windows default mic, shows a live symmetric audio waveform pill while recording, and supports **Toggle**, **Hold (Push-to-Talk)**, **Auto-Stop**, **`Esc` to cancel**, and a 180s runaway-recording safety limit.
- **Clipboard Restore, Smart Terminal Paste & History**: Restores your original clipboard (without polluting `Win+V`), auto-detects terminals (`Ctrl+Shift+V` / `Shift+Insert`), detects elevated UAC windows safely, keeps a **Recent 10 History** tray menu, and supports hot-reloaded `hotwords.txt`.

---

## 1. Installation & Launch

### Requirements
- Windows 10 / 11 (64-bit)
- Python 3.11
- NVIDIA GPU with CUDA 12 driver (8 GB VRAM recommended; automatic CPU fallback included)

### One-Click Setup (Recommended)

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
# Optional: skip downloading the 2.55 GB local LLM if you only want ASR or a cloud API backend
# powershell -ExecutionPolicy Bypass -File .\setup.ps1 -SkipLLM
```

### Manual Setup

```powershell
# 1. Create an isolated virtual environment
python -m venv .venv

# 2. Install dependencies
.\.venv\Scripts\python.exe -m pip install --upgrade pip -r requirements.txt

# 3. Download Breeze-ASR-25 CTranslate2 model (~2.87 GB)
.\.venv\Scripts\python.exe scripts\download_model.py

# 4. Download llama.cpp CUDA 12.4 binary & Qwen3.5-4B-Q4_K_M.gguf (~2.55 GB)
.\.venv\Scripts\python.exe scripts\download_llm.py

# 5. (Optional) Copy example config & hotwords (auto-created if omitted)
Copy-Item config.example.json config.json
Copy-Item hotwords.example.txt hotwords.txt
```

### Launch
- **Background mode (no console window, recommended)**: Double-click `start_background.vbs`
- **Debug mode (with console)**: Double-click `start_console.bat`

---

### Optional local Qwen3-ASR (experimental)

After setup, run `.\.venv\Scripts\python.exe scripts\install_qwen_asr.py` in the project directory and restart. This downloads the CPU runtime and a [Qwen3-ASR 0.6B INT8 model](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models) (~0.9 GB). Right-click the tray microphone and select **Models & Proofreading (模型與校對)** → **Speech Recognition Backend (語音辨識後端)** → Qwen3-ASR. Breeze remains the default. Qwen3-ASR skips automatic gain and uses CPU even when text polishing uses GPU. Its optional vocabulary hints are off initially. Fixed replacements still apply. Recordings over 25 seconds are split near quiet points, which can cut words. Verify numbers and names before sending.

## 2. Usage

The app scopes corrections by clause. In conservative AI mode, explicitly approved term pairs can apply automatically in matching contexts, subject to safety checks. Older approvals without boundary information require confirmation again. Rejection takes effect immediately in the same context. Review suggestions from similar spellings and pronunciations in the tray. **Correct & Copy (修正並複製)** applies the correction in the editor and copies the entire revised text to the clipboard. It leaves the dictionary and the original window unchanged. Identical repeated short clauses can share a single correction decision.

The app blocks backend changes during active capture, mic tests and transcription. Restarting cleans leftover app-named scratch WAVs in the dedicated temporary directory. Opt-in diagnostics have a separate retention policy. Remote API endpoints require HTTPS and a key. Use direct URLs without redirects, embedded credentials, query strings or fragments. Plain HTTP is limited to loopback. When optional verification fails, suspicious results with protected numbers, negations or trading terms are held for review. Replay gate counts measure decisions before paste, and exclude unscored recordings.


Update requirements.txt dependencies in the project virtual environment before restarting. By default the model selects validated edits only. Enable full rewriting separately for filler removal. Local Breeze users with Qwen3-ASR installed can enable optional verification. Check tray history when conflicting results prevent paste. If verification fails the primary result may still be used.

Explicit feedback saves term pairs, topic and boundary categories, counts and the latest decision in .private/feedback.json until cleared in the review window. Clearing diagnostics leaves this data and private replay manifests intact. Cloud ASR receives audio when selected. Cloud proofreading can receive text and proposed corrections. Manual copies may enter Windows clipboard history.

- **Default Hotkey**: **`Right Alt`** (switchable in tray to `F9`, `F8`, `CapsLock`, `Ctrl + Win`, `Right Ctrl`). Press **`Esc`** while recording to cancel immediately without transcribing or pasting.
- **Recording Modes** (switchable in tray):
  - **Toggle (Default)**: Press once to start recording, press again to stop and paste (180s max-duration safety cap).
  - **Hold (Push-to-Talk)**: Hold to speak, release to paste.
  - **Auto-Stop**: Press once to start; automatically stops and pastes after ~1.8s of silence.
- **Hotwords & Replacements (`hotwords.txt`)**: Open via tray menu; put one term per line (e.g. `Breeze-ASR-25`) or `typo=correct` rules—changes apply immediately without restarting.
- **Tray Icon Status**: ⚪ Standby (0 MB VRAM) / 🟡 Loading or Processing / 🟢 Ready / 🔴 Recording / 🟠 Error.
- **Usage Notes**:
  - **Bluetooth Headsets**: Using the same Bluetooth headset for both playback and mic briefly switches it from A2DP stereo to HFP mono while recording, returning to A2DP immediately afterward. Beep cues are disabled by default (`play_beep: false`).
  - **USB Audio Interfaces / Quiet Mics**: Built-in auto-gain helps quiet mics, but keeping Windows mic input volume at 90–100% avoids amplifying background noise.
  - **Elevated (UAC) Windows & Missed Pastes**: Windows UIPI prevents non-elevated apps from sending keystrokes to Administrator windows; when detected, the text is kept on the clipboard with a HUD reminder to press `Ctrl+V`. You can also recover any of your last 10 dictations from the tray's **Recent History** menu.

---

## 3. Architecture & Developer Notes

```text
Global Hotkey (breeze_voice/hotkey_listener.py)
  └─► Main Tray App (app.py)
        ├─► Audio Capture (breeze_voice/audio_recorder.py: on-demand mic, auto-gain, 16 kHz WAV)
        ├─► ASR Subprocess (breeze_voice/asr_worker.py: faster-whisper + Breeze-ASR-25, ~2.0 GB VRAM)
        ├─► Polisher Subprocess (breeze_voice/text_polisher.py -> llama-server.exe + Qwen3.5-4B, ~2.9 GB VRAM)
        └─► Clipboard & Paste (breeze_voice/clipboard_paste.py: backup -> Ctrl+V -> restore)
```

### Project Structure

| Path | Description |
|---|---|
| `app.py` | Main entry point: system tray controller, single-instance mutex, subprocess lifecycle, idle VRAM release, restart |
| `transcribe_breeze.py` | Standalone one-shot batch transcription CLI (`TXT` / `SRT` / `JSON`, shares the same model) |
| `setup.ps1` / `start_*.bat` / `*.vbs` | One-click Windows installer and console/background launchers |
| `config.example.json` / `hotwords.example.txt` | Default config and hotwords templates |
| `breeze_voice/config.py` | Config schema, relative path resolution, JSON persistence |
| `breeze_voice/hotkey_listener.py` | Win32 `WH_KEYBOARD_LL` global hotkey & active-recording `Esc` cancel hook |
| `breeze_voice/hotwords.py` | Hot-reloaded plain-text hotwords and `typo=correct` replacements |
| `breeze_voice/audio_recorder.py` | Live Windows default mic sync, multi-HostAPI fallback, resampling, live meter & auto-gain |
| `breeze_voice/clipboard_paste.py` | Win32 clipboard backup/restore, smart terminal paste (`Ctrl+Shift+V`/`Shift+Insert`), UAC detection |
| `breeze_voice/hud_overlay.py` | Non-focus-stealing bottom status pill with live Canvas waveform |
| `breeze_voice/cuda_env.py` | Registers `.venv` CUDA/cuDNN DLL paths before importing CTranslate2 |
| `breeze_voice/asr_worker.py` / `asr_api.py` | Isolated `faster-whisper` GPU subprocess and cloud ASR clients (OpenAI/Groq & Gemini) |
| `breeze_voice/text_polisher.py` | Rule cleanup, local `llama-server.exe` & OpenAI-compatible API client, Traditional Chinese guard |
| `scripts/download_*.py` | Model and `llama.cpp` CUDA binary download scripts |
| `scripts/verify_*.py` | Setup, inference, and VRAM release verification scripts |

### Developer Notes
1. **Keep Pinned Versions in `requirements.txt`**: `ctranslate2==4.6.0` and `onnxruntime==1.20.1` are intentionally pinned; newer Windows wheels (e.g., `4.9.3` / `1.32.0`) can cause native access violations on Python 3.11.
2. **Keep Dual-Subprocess Architecture**: Do not merge `asr_worker.py` or `llama-server.exe` into the main process; terminating child processes is required on Windows to reclaim 100% of CUDA VRAM without leftover context memory.
3. **Keep Qwen3.5 Thinking Mode Off**: Launch `llama-server.exe` with `--reasoning off --reasoning-budget 0` to keep latency low.

---

## 4. Common `config.json` Options

| Key | Default | Description |
|---|---|---|
| `asr_backend` | `"local"` | ASR backend (`"local"` Breeze-ASR-25, `"openai_compatible"` Groq/OpenAI Whisper API, or `"gemini"` Gemini Audio API) |
| `asr_api_base_url` / `asr_api_model` / `asr_gemini_model` / `asr_api_key` | Groq / `whisper-large-v3-turbo` / `gemini-2.5-flash-lite` / `""` | ASR API settings (empty key reads `BREEZE_ASR_API_KEY`, or host-matched `GROQ_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` / `GOOGLE_API_KEY`; Gemini ASR also reuses a Gemini `llm_api_key`) |
| `preload_on_startup` | `false` | `false` = 0 MB VRAM on startup; loads on first hotkey press |
| `idle_unload_minutes` | `5` | `>0` auto-unload after N idle minutes; `-1` after every paste; `0` manual only |
| `hotkey` / `recording_mode` | `"right_alt"` / `"toggle"` | Hotkey and mode (`"toggle"`, `"hold"`, `"auto_stop"`) |
| `max_record_seconds` | `180` | Max recording safety cap in seconds (`0` = unlimited) |
| `beam_size` | `5` | Whisper `beam_size` parameter |
| `initial_prompt` / `custom_replacements` | TW prompt / `{}` | Bias ASR toward domain terms / exact replacements (also editable in `hotwords.txt`) |
| `llm_polish_enabled` / `llm_backend` | `true` / `"local"` | Toggle proofreading and select `"local"` (Qwen3.5-4B) or `"openai_compatible"` API |
| `llm_api_base_url` / `llm_api_model` / `llm_api_key` | Gemini endpoint / `gemini-2.5-flash-lite` / `""` | API backend settings (empty key reads `BREEZE_LLM_API_KEY`, or host-matched `GEMINI_API_KEY` / `GOOGLE_API_KEY` / `OPENAI_API_KEY` / `GROQ_API_KEY`) |
| `enforce_traditional_chinese` | `true` | Filter stray Simplified characters without altering Traditional words |
| `restore_clipboard` / `smart_terminal_paste` | `true` / `true` | Restore original clipboard / auto-use `Ctrl+Shift+V` or `Shift+Insert` in terminals |
| `show_hud` / `play_beep` | `true` / `false` | Floating status pill and audio cues |

---

## 5. Batch Transcription CLI & Tests

Run regression tests from the repository root on Windows with a desktop session. Some tests open temporary Tk windows. The suite uses simulated model responses and does not measure speech recognition accuracy.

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

---

## 6. License & Upstream Projects

Released under the **MIT License** ([LICENSE](LICENSE)). Built on the following open-source models and projects:

- **ASR Model**: [MediaTek-Research/Breeze-ASR-25](https://huggingface.co/MediaTek-Research/Breeze-ASR-25) (Apache 2.0), CTranslate2 conversion by [SoybeanMilk/faster-whisper-Breeze-ASR-25](https://huggingface.co/SoybeanMilk/faster-whisper-Breeze-ASR-25)
- **Proofreading LLM**: [Qwen/Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) (Apache 2.0), GGUF by [unsloth/Qwen3.5-4B-GGUF](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF)
- **Inference Engines**: [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT), [CTranslate2](https://github.com/OpenNMT/CTranslate2) (MIT), [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT)
