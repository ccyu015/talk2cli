# talk2cli

**Voice dictation for Windows**

English · [繁體中文](README.zh-TW.md) · [Download the Windows preview](https://github.com/ccyu015/talk2cli/releases/tag/v0.2.0-alpha.4) · [Changelog](https://github.com/ccyu015/talk2cli/blob/main/CHANGELOG.md)

Place the cursor where you want to type. Press **Right Alt** to start speaking and press it again to paste the transcript.

You can dictate a prompt to a coding assistant in your terminal, write in an editor, or reply in a browser or chat app. talk2cli is designed for Taiwanese Mandarin, including sentences that mix Mandarin with English names and technical terms.

By default, Breeze-ASR-25 transcribes speech on your computer. Local rules and Qwen3.5-4B help proofread the text. You don’t need an API key.

> This is an alpha release. Short phrases, names, numbers and negations can be misheard. Check the text before running a command or sending a message.

## Install and try it

Use Windows 10 or 11 (64-bit) and Python 3.11 (64-bit) with Tcl/Tk. We recommend an NVIDIA GPU with CUDA 12 support and at least 8 GB of VRAM. CPU transcription can take longer.

1. Download and run `talk2cli-Setup-v0.2.0-alpha.4.exe` from the [release page](https://github.com/ccyu015/talk2cli/releases/tag/v0.2.0-alpha.4).
2. Choose a parent folder. Setup creates a `talk2cli` folder and downloads dependencies and about 5.42 GB of models.
3. Open that folder and double-click `start_background.vbs`. A microphone icon appears in the system tray.
4. Open Notepad, press **Right Alt**, say a sentence and press **Right Alt** again. The first recording takes longer while the models load.

Upgrading from Breeze Voice Input? Exit the app and back up your settings and dictionary first. A fresh installation won’t import your data automatically. See the [upgrade instructions](https://github.com/ccyu015/talk2cli/blob/main/docs/guide.md).

## Everyday use

The interface is in Traditional Chinese. The labels in parentheses match the app.

| Task | How |
|---|---|
| Cancel a recording | Press **Esc** while recording. Nothing will be pasted. |
| Use push-to-talk | Right-click the tray microphone and choose Microphone & Recording (麥克風與錄音) → Recording Mode (錄音模式) → Push-to-Talk (按住說話). |
| Recover a transcript | Click the tray microphone to see the last 10 entries in Recognition & Learning (辨識與學習). |
| Proofread a passage | Select the passage in the settings editor and click AI Proofreading (AI 校對). Review the suggestion before applying it. |
| Use a revised draft | Click Copy Revision (複製修正版) and paste the text back into the original window. |

## When a word keeps coming out wrong

- **Fix it once.** Edit the draft directly. In Manual Correction (手動修正), enter the original term and its replacement. Correct & Copy (修正並複製) copies the entire revised draft without changing the dictionary.
- **Help the recognizer with names.** Add one term per line in Personal Dictionary (個人字典), for example `PostgreSQL`. A hint can improve recognition but doesn’t guarantee a match.
- **Use context.** Choose Correct & Remember Context (修正並記住語境) to let the app consider that correction in similar sentences.
- **Always replace a spelling.** Enter a rule such as `Pythno=Python`. Fixed replacements apply in every context, so use them only for unambiguous errors.

## Privacy and limitations

- Processing is local by default. Cloud speech recognition sends audio and may include vocabulary hints. Cloud proofreading may send text and suggested corrections.
- The last 10 entries stay in memory. Optional transcript logs are off by default. When enabled, they store plain text for today and the previous six days. Text logging alone doesn’t save recordings.
- Clearing diagnostics in Privacy & Debugging (隱私與除錯) leaves dictionary entries and learned corrections intact. Manage those separately in Personal Dictionary (個人字典).
- Switching windows during transcription can prevent a paste. Switching tabs in the same window is not detected. If a paste appears to fail, check the target field before retrieving the text from history.

## More help

The [advanced guide](https://github.com/ccyu015/talk2cli/blob/main/docs/guide.md) covers source installation, Qwen speech recognition, proofreading, dictionary rules, privacy, troubleshooting and development.

## License and credits

Released under the **MIT License** ([LICENSE](LICENSE)). Built on the following open-source models and projects:

- **ASR Model**: [MediaTek-Research/Breeze-ASR-25](https://huggingface.co/MediaTek-Research/Breeze-ASR-25) (Apache 2.0), CTranslate2 conversion by [SoybeanMilk/faster-whisper-Breeze-ASR-25](https://huggingface.co/SoybeanMilk/faster-whisper-Breeze-ASR-25)
- **Proofreading LLM**: [Qwen/Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B) (Apache 2.0), GGUF by [unsloth/Qwen3.5-4B-GGUF](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF)
- **Inference Engines**: [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT), [CTranslate2](https://github.com/OpenNMT/CTranslate2) (MIT), [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT)
