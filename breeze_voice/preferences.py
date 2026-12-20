"""Settings and correction review on the existing Tk event loop."""
import os
import logging
import time
import queue
import threading
import tkinter as tk
from tkinter import ttk

from .config import RECORDING_MODE_LABELS
from .context_terms import classified_terms, correction_span
from .learning import duplicate_preview, differences, local_candidates, save_words, valid, word_key
from .settings_theme import apply as apply_theme, confirm_selection, message, follow, prefers_dark, reveal, scrolled_text


def show(root, app, keys, icon=None):
    if "preferences" in root.children:
        window = root.children["preferences"]
        dark = prefers_dark()
        if window.dark_mode != dark:
            apply_theme(window, dark)
        reveal(window, (820, 640))
        window.lift()
        window.focus_force()
        window.review_latest()
        return
    window = tk.Toplevel(root, name="preferences")
    window.withdraw()
    if icon is not None:
        from PIL import ImageTk
        window.mic_icon = ImageTk.PhotoImage(icon, master=window)
        window.iconphoto(False, window.mic_icon)
    window.title("talk2cli  ·  設定中心")
    window.minsize(640, 480)
    tabs = ttk.Notebook(window)
    tabs.pack(fill="both", expand=True, padx=16, pady=16)
    review, words, prefs = [ttk.Frame(tabs, padding=14) for _ in range(3)]
    for frame, title in zip((review, words, prefs), ("辨識與學習", "個人字典", "一般設定")):
        tabs.add(frame, text="  " + title + "  ")

    def alert(msg):
        message(window, msg, title="請確認")

    def ask(msg):
        return message(window, msg, confirm=True, title="確認操作")

    def row(parent):
        bar = ttk.Frame(parent)
        bar.pack(fill="x", pady=5)
        return bar

    def button(bar, label, command):
        ttk.Button(bar, text=label, command=command).pack(side="left", padx=(0, 8))

    def label(parent, text):
        ttk.Label(parent, text=text).pack(anchor="w", pady=4)

    from . import corrections
    path = app.hotwords.path
    feedback = path.parent / ".private" / "feedback.json"
    label(words, "一行一個詞，優先詞放前面（前 35 個提示辨識）。固定替換寫成「錯字=正字」。")
    editor = scrolled_text(words, height=10, font=("Microsoft JhengHei UI", 11), undo=True)
    baseline = ""
    status = tk.StringVar(window)

    def content():
        return editor.get("1.0", "end-1c")

    def reload_words():
        nonlocal baseline
        if content() != baseline and not ask("放棄未儲存的字典變更？"):
            return
        baseline = path.read_text("utf-8-sig") if path.exists() else ""
        editor.delete("1.0", "end")
        editor.insert("1.0", baseline)
        status.set("")

    def store(value):
        nonlocal baseline
        try:
            value, removed = save_words(path, baseline, value)
        except (ValueError, OSError) as exc:
            alert(str(exc))
            return False
        baseline = value
        editor.delete("1.0", "end")
        editor.insert("1.0", value)
        status.set(f"已儲存，移除 {removed} 筆重複項目" if removed else "已儲存，下次錄音生效")
        return True

    def remove_duplicates():
        cleaned, duplicates = duplicate_preview(content())
        removed = len(duplicates)
        if not removed:
            status.set("沒有重複項目")
            return
        if removed > 1:
            lines = [f"第 {i} 行「{word[:28]}」與第 {first} 行相同" for i, first, word in duplicates[:10]]
            if removed > 10:
                lines.append(f"另有 {removed - 10} 行")
            if not ask(f"移除 {removed} 行重複項目？空白行和註解不計。\n\n" + "\n".join(lines)):
                return
        editor.edit_separator()
        editor.replace("1.0", "end-1c", cleaned)
        editor.edit_separator()
        status.set(f"移除 {removed} 筆，請儲存字典")

    reload_words()
    bar = row(words)
    button(bar, "儲存字典", lambda: store(content()))
    button(bar, "移除重複", remove_duplicates)
    button(bar, "重新載入", reload_words)
    ttk.Label(bar, textvariable=status).pack(side="left")
    window.protocol("WM_DELETE_WINDOW", lambda: window.destroy() if
                    content() == baseline or ask("放棄未儲存的字典變更？") else None)

    heading = row(review)
    ttk.Label(heading, text="最近辨識紀錄　·　AI 校對預覽全文或反白範圍。").pack(side="left")
    selection_status = ttk.Label(heading)
    selection_status.pack(side="right")
    history = ttk.Combobox(row(review), state="readonly")
    history.pack(fill="x")
    original = tk.StringVar(window)
    ttk.Label(review, textvariable=original, wraplength=600).pack(anchor="w", pady=5)
    edit = scrolled_text(review, height=5, exportselection=False, wrap="word", font=("Microsoft JhengHei UI", 11), undo=True)
    def selection_changed(event):
        span = edit.tag_ranges("sel")
        count = len(edit.get(*span)) if span else 0
        selection_status.configure(text=f"已選取 {count} 字" if count else "")

    edit.bind("<<Selection>>", selection_changed, add="+")
    actions = row(review)
    tips = tk.StringVar(window)
    ttk.Label(review, textvariable=tips).pack(anchor="w")
    controls = ttk.Frame(review)
    choices = ttk.Combobox(controls, state="readonly")
    choices.pack(fill="x", pady=5)
    fields = row(controls)
    src, dst = ttk.Entry(fields, width=24), ttk.Entry(fields, width=24)
    for widget in (ttk.Label(fields, text="原詞"), src, ttk.Label(fields, text="改成"), dst):
        widget.pack(side="left", padx=4)
    pairs, entries, offered = [], [], []
    raw = ""
    active = -1
    revision = 0
    compared = ""
    manual = False
    selected_pair = ("", "")

    drafts = {}
    seen = None

    def draft_key():
        return id(entries[active]) if active >= 0 else None

    def save_draft():
        drafts[draft_key()] = (src.get(), dst.get())

    def editing_terms():
        return manual or (src.get(), dst.get()) != selected_pair

    def manual_input():
        nonlocal manual
        if manual:
            save_draft()
            display(list(pairs))
            return
        manual = True
        draft = drafts.get(draft_key()) if (src.get(), dst.get()) == selected_pair else None
        if draft is not None:
            for field, value in zip((src, dst), draft):
                field.delete(0, "end")
                field.insert(0, value)
        controls.pack(fill="x")
        manual_button.configure(text="收合手動修正")
        src.focus_set()
        tips.set("在「原詞」輸入要替換的字詞，在「改成」輸入正確的寫法。「修正並複製」會複製整段。")

    def select(event=None):
        nonlocal selected_pair, manual
        if event and editing_terms():
            save_draft()
        index = choices.current()
        manual = False
        manual_button.configure(text="手動修正")
        selected_pair = pairs[index] if index >= 0 else ("", "")
        for i, field in enumerate((src, dst)):
            field.delete(0, "end")
            if index >= 0:
                field.insert(0, pairs[index][i])

    def display(items):
        _, blocked = corrections.learned_pairs(corrections.repeated_unit(raw) or raw, feedback)
        pairs[:] = [p for p in dict.fromkeys(items) if p not in blocked]
        if pairs:
            controls.pack(fill="x")
        else:
            controls.pack_forget()
        choices.set("")
        known = changes() if items else []
        choices["values"] = [("已校對  " if (a,b) in known else "待確認  ") +
                             f"{a}   →   {b}" for a, b in pairs]
        if pairs:
            choices.current(0)
        select()
        tips.set("請確認要替換的字詞是否完整。" if pairs else "目前沒有建議，可直接編輯或按「AI 校對」。")

    def confirmed_terms(value):
        return classified_terms(raw, value)[0]

    def changes():
        value = edit.get("1.0", "end-1c")
        known = confirmed_terms(value)
        if not raw or raw == value or max(len(raw), len(value)) > 2000:
            return known
        return known + [(a, b) for a, b in differences(raw, value)
                        if not any(a in x and b in y for x, y in known)]

    def dirty():
        return editing_terms() or edit.get("1.0", "end-1c") != (entries[active][1] if active >= 0 else "")

    def load(event=None):
        nonlocal raw, active, revision, compared
        ix = history.current()
        if event and ix == active:
            return
        if event and dirty() and not ask("放棄編輯中的內容並切換紀錄？"):
            if active >= 0:
                history.current(active)
            else:
                history.set("")
            return
        if ix == 0:
            latest.pack_forget()
        active = ix
        revision += 1
        raw, output, suggested = entries[ix] if ix >= 0 else ("", "", ())
        original.set("辨識原文  " + raw[:150] if raw else "可直接輸入或貼上文字。新聽寫紀錄會自動顯示。")
        edit.delete("1.0", "end")
        edit.insert("1.0", output)
        edit.edit_reset()
        compared = output
        known = changes()
        options = corrections.candidates(raw, app.hotwords.terms(), feedback)
        offered[:] = list(suggested) + options
        display(list(suggested) + known + options)
        count = sum(p not in known for p in pairs)
        if count:
            tips.set(f"待確認 {count} 筆，已校對 {len(known)} 筆。可直接修正並複製，不改字典。")
        elif known:
            tips.set(f"已校對 {len(known)} 個專有名詞，可直接加入熱詞。")
        elif raw:
            tips.set("可以直接編輯文字，或按「AI 校對」找錯字。")

    def sync_list(keep_editor):
        nonlocal active, seen
        current = entries[active] if active >= 0 else None
        seen = app._reviews
        entries[:] = seen
        if keep_editor and current is not None:
            # A record can scroll out of the app's ten-item history while being edited.
            active = next((i for i, row in enumerate(entries) if row is current), len(entries))
            if active == len(entries):
                entries.append(current)
        keys = {id(row) for row in entries}
        for key in list(drafts):
            if key not in keys and key is not None:
                del drafts[key]
        history.set("")
        history["values"] = [f"{i+1}. {out[:60]}" for i, (_, out, _) in enumerate(entries)]
        index = active if keep_editor else (0 if entries else -1)
        if index >= 0:
            history.current(index)

    def refresh():
        sync_list(False)
        load()

    def check_latest():
        # The app publishes a new list for each result, even identical dictations.
        if seen is app._reviews or window.tk.call("grab", "current", window):
            return
        if (latest.winfo_manager() or active > 0 or dirty() or edit.tag_ranges("sel")
                or preview_button.instate(["disabled"]) or choices.current() > 0):
            sync_list(True)
            latest.pack(side="right")
        else:
            refresh()

    def review_latest():
        tabs.select(review)
        check_latest()

    backend_status = tk.StringVar(window)

    def update():
        nonlocal compared
        backend_status.set(f"語音辨識  {app.cfg.asr_backend}     校對  {app.cfg.llm_backend}     後端與麥克風可從系統匣切換")
        check_latest()
        value = edit.get("1.0", "end-1c")
        if compared != value and not editing_terms() and not preview_button.instate(["disabled"]):
            compared = value
            changed = changes()
            remaining = [p for p in offered if p[0] in value]
            display(remaining + changed)
        window.review_timer = window.after(750, update)

    def switch_latest():
        if not dirty() or ask("放棄編輯中的內容並開啟最新紀錄？"):
            refresh()

    window.review_latest = review_latest

    def release_review(event):
        if event.widget == window:
            window.after_cancel(window.review_timer)
            drafts.clear()
            window.review_latest = None

    window.bind("<Destroy>", release_review, add="+")

    def analyze_long_text():
        source = edit.get("1.0", "end-1c")
        if not source.strip():
            tips.set("請先輸入文字或完成一次聽寫。")
            return
        if app.polisher.is_api_mode or not app.cfg.llm_polish_enabled:
            tips.set("請切換至本機並啟用 AI 校對。")
            return
        if app.recorder.is_recording or app._busy_transcribing:
            tips.set("請等錄音和辨識完成。")
            return
        ticket = revision
        results = queue.Queue()
        tips.set("全文超過 360 字，改為找出候選詞。可反白較短段落預覽。")
        preview_button.state(["disabled"])

        def worker():
            started = time.monotonic()
            outcome = "failed"
            try:
                if not app.polisher.is_loaded and not app.polisher.wait_until_ready(timeout=45):
                    raise RuntimeError("模型未就緒")
                suggestions = local_candidates(app.polisher, source, app.hotwords.build_initial_prompt(""))
                outcome = str(len(suggestions))
                results.put(suggestions)
            except Exception:
                results.put(None)
            finally:
                logging.getLogger(__name__).info(
                    "Local suggestion analysis device=%s elapsed=%.2fs candidates=%s",
                    app.polisher.device_info, time.monotonic() - started, outcome)

        def poll():
            if root.children.get("preferences") is not window:
                return
            if results.empty() or window.tk.call("grab", "current", window):
                root.after(120, poll)
                return
            check_latest()
            preview_button.state(["!disabled"])
            items = results.get()
            if ticket != revision or source != edit.get("1.0", "end-1c") or edit.tag_ranges("sel"):
                tips.set("內容已變動，已取消這次建議。")
            elif items is None:
                tips.set("分析未完成，請確認本機千問可用。")
            elif editing_terms():
                tips.set("已保留編輯中的詞對，請完成後再校對。")
            else:
                offered[:] = list(dict.fromkeys(items + offered))
                display([p for p in offered if p[0] in source] + changes())
                tips.set("全文超過 360 字，僅分析詞彙。可反白較短段落預覽。")

        threading.Thread(target=worker, daemon=True).start()
        root.after(120, poll)

    def learn():
        a, b = src.get().strip(), dst.get().strip()
        if not valid(b):
            return alert("請確認「改成」欄位的內容。")
        if baseline != content():
            return alert("請先儲存個人字典的編輯。")
        line = b
        exists = word_key(line) in {word_key(s) for s in baseline.splitlines()}
        if exists or store(line + "\n" + baseline):
            value = edit.get("1.0", "end-1c")
            span = correction_span(value, a, b)
            if span:
                edit.replace(f"1.0+{span[0]}c", f"1.0+{span[1]}c", b)
            offered[:] = [p for p in offered if p != (a,b)]
            display([item for item in pairs if item != (a, b)])
            note = "已修正本段" if span else ("這段文字已包含修正後的字詞" if b in value else "請確認要修改的位置")
            tips.set(("字典已有" if exists else "已加入字典") + f"「{line}」 · {note}")

    def feedback_action(accept):
        a, b = src.get().strip(), dst.get().strip()
        if not valid(a) or not valid(b) or a == b or a not in raw:
            return alert("請選擇原文中的詞和正確詞。")
        scope = corrections.repeated_unit(raw) or raw
        if not corrections.topic(scope, a) and accept:
            return alert("無法判斷語境，請選擇只改本段或加入熱詞。")
        try:
            if not corrections.remember(scope, a, b, accept, feedback):
                return alert('未儲存，請確認原詞位置與語境。')
        except OSError:
            return alert("無法儲存本機學習紀錄。")
        where = corrections.manual_spans(edit.get("1.0", "end-1c"), a, b)
        if accept:
            for start, end in reversed(where):
                edit.replace(f"1.0+{start}c", f"1.0+{end}c", b)
        offered[:] = [p for p in offered if p != (a,b)]
        display([p for p in pairs if p != (a,b)])
        if not accept:
            tips.set("已在本機記錄拒絕")
        elif (a,b) in corrections.allowed(scope, [(a,b)], feedback):
            tips.set("已記住語境，" + ("已修正本段" if where else "請確認本段文字"))
        else:
            tips.set("已記住你的選擇。這次無法安全地自動替換，請確認這段文字。")

    def clear_feedback():
        if ask("清除所有本機語境確認及拒絕紀錄？個人熱詞會保留。"):
            try:
                feedback.unlink(missing_ok=True)
                status.set("已清除語境紀錄")
            except OSError:
                alert("無法清除語境紀錄。")

    history.bind("<<ComboboxSelected>>", load)
    choices.bind("<<ComboboxSelected>>", select)
    latest = ttk.Button(actions, text="有新紀錄", command=switch_latest)

    def preview_selection():
        from .selection import suggest, LIMIT
        selection = tuple(map(str, edit.tag_ranges("sel")))
        start, end = selection or ("1.0", "end-1c")
        chosen = edit.get(start, end)
        if not chosen.strip():
            tips.set("請先輸入文字或完成一次聽寫。")
            return
        if len(chosen) > LIMIT:
            if not selection:
                return analyze_long_text()
            tips.set(f"請選取 1 至 {LIMIT} 個字。")
            return
        if app.polisher.is_api_mode or not app.cfg.llm_polish_enabled:
            tips.set("AI 校對只用本機千問，請先切換至本機並啟用 AI 校對。")
            return
        if app.recorder.is_recording or app._busy_transcribing:
            tips.set("請等錄音和辨識完成。")
            return
        snapshot = edit.get("1.0", "end-1c")
        record = revision
        results = queue.Queue()
        tips.set("本機千問正在校對反白文字…" if selection else "本機千問正在校對全文…")
        preview_button.state(["disabled"])

        def work():
            try:
                results.put((True, suggest(app.polisher, chosen)))
            except Exception:
                results.put((False, None))

        def unchanged():
            return (window.winfo_exists() and record == revision
                    and tuple(map(str, edit.tag_ranges("sel"))) == selection
                    and snapshot == edit.get("1.0", "end-1c"))

        def poll():
            if window.master.children.get('preferences') is not window:
                return
            if results.empty() or window.tk.call("grab", "current", window):
                window.master.after(100, poll)
                return
            check_latest()
            preview_button.state(["!disabled"])
            ok, proposal = results.get()
            if not unchanged():
                tips.set("內容已變動，已取消這次建議。")
            elif not ok:
                tips.set("本機校對未完成，請確認模型可載入。")
            elif not proposal:
                tips.set("建議可能改變數值、否定或重要內容，已保留原文。")
            elif chosen.strip() == proposal:
                tips.set("千問沒有修改建議，已保留原文。")
            else:
                left = chosen[:len(chosen)-len(chosen.lstrip())]
                right = chosen[len(chosen.rstrip()):]
                accepted = confirm_selection(window, chosen, proposal, whole=not selection)
                if accepted and unchanged():
                    edit.edit_separator()
                    edit.replace(start, end, left + proposal + right)
                    edit.edit_separator()
                    tips.set("已更新選取範圍，可按 Ctrl+Z 復原。請按「複製修正版」取用。")
                elif window.winfo_exists():
                    tips.set("未套用這次建議。")

        threading.Thread(target=work, daemon=True, name="breeze-selected-text").start()
        window.master.after(100, poll)

    preview_button = ttk.Button(actions, text="AI 校對", command=preview_selection)
    preview_button.pack(side="left", padx=(0,8))
    button(actions, "複製修正版", lambda: app._copy_text(edit.get("1.0", "end-1c")))
    manual_button = ttk.Button(actions, text="手動修正", command=manual_input)
    manual_button.pack(side="left")
    bar = row(controls)
    def apply_once(copy=False):
        a, b = src.get().strip(), dst.get().strip()
        value = edit.get("1.0", "end-1c")
        if not a or not b:
            (src if not a else dst).focus_set()
            return alert("請在「原詞」填入上方文字中要替換的字詞，並在「改成」填入正確的寫法。\n\n"
                         "「修正並複製」會替換後複製整段。只想複製現有文字，請按「複製修正版」。")
        if a == b:
            return alert("「原詞」與「改成」相同，請在「改成」輸入不同的文字。")
        spans = corrections.manual_spans(value, a, b)
        if not spans:
            if a not in value:
                return alert("上方文字找不到「原詞」。請核對空格、大小寫及標點，或直接編輯後按「複製修正版」。")
            return alert("無法唯一定位「原詞」。請補上前後文字縮小範圍，或直接編輯後按「複製修正版」。")
        save_draft()
        for start, end in reversed(spans):
            edit.replace(f"1.0+{start}c", f"1.0+{end}c", b)
        display([pair for pair in pairs if pair != (a,b)])
        if copy:
            app._copy_text(edit.get("1.0", "end-1c"))
            tips.set("僅修改本段，未變更字典。請看複製通知。")
        else:
            tips.set("僅修改本段，未變更字典。完成後按「複製修正版」。")

    button(bar, "只改本段", apply_once)
    button(bar, "修正並複製", lambda: apply_once(True))
    button(bar, "修正並加入熱詞", learn)
    button(bar, "修正並記住語境", lambda: feedback_action(True))
    button(bar, "拒絕建議", lambda: feedback_action(False))
    manage = row(words)
    button(manage, "清除語境紀錄…", clear_feedback)
    ttk.Label(manage, text="固定替換會套用到所有句子，請確認同音詞的其他用法。").pack(side="left")
    refresh()
    update()

    label(prefs, "選擇後立即套用。錄音及辨識期間請稍候。")
    def apply(action):
        if app.recorder.is_recording or app._busy_transcribing:
            alert("錄音或辨識中，請稍後再試。")
            return False
        action()
        return True

    def setting(title, attr, options, handler):
        bar = row(prefs)
        ttk.Label(bar, text=title, width=18).pack(side="left")
        box = ttk.Combobox(bar, state="readonly", width=32, values=list(options.values()))
        box.pack(side="left")
        def sync():
            val = getattr(app.cfg, attr)
            box.set(options.get(val, str(val)))
        def change(event):
            apply(handler(list(options)[box.current()]))
            sync()
        sync()
        box.bind("<<ComboboxSelected>>", change)

    modes = RECORDING_MODE_LABELS
    setting("錄音模式", "recording_mode", modes, lambda v: app._select_recording_mode(v, modes[v]))
    setting("熱鍵", "hotkey", dict(keys), app._select_hotkey)
    setting("閒置釋放", "idle_unload_minutes", {-1:"每次結束", 0:"不自動釋放", 5:"5 分鐘", 15:"15 分鐘"}, app._set_idle_unload)
    def toggle(title, attr):
        state = tk.BooleanVar(window, getattr(app.cfg, attr))
        def change():
            if state.get() != getattr(app.cfg, attr):
                apply(app._toggle_bool_setting(attr))
            state.set(getattr(app.cfg, attr))
        ttk.Checkbutton(row(prefs), text=title, variable=state, command=change).pack(side="left")
    toggle("顯示浮動狀態提示（HUD）", "show_hud")
    toggle("AI 校對（使用目前設定的後端）", "llm_polish_enabled")
    toggle("貼上後還原剪貼簿", "restore_clipboard")
    ttk.Label(prefs, textvariable=backend_status).pack(anchor="w", pady=4)
    button(row(prefs), "測試麥克風", lambda: apply(app._test_microphone))

    privacy = ttk.Frame(tabs, padding=16)
    tabs.add(privacy, text="  隱私與除錯  ")
    enabled = tk.BooleanVar(window, app.cfg.dictation_log is True)

    developer = app.diagnostics.developer is True
    audio = tk.BooleanVar(window, app.diagnostics.audio_enabled is True)

    def change_audio():
        def update():
            app.diagnostics.audio_enabled = audio.get() and app.cfg.dictation_log is True
        apply(update)
        audio.set(app.diagnostics.audio_enabled is True)

    def change_logging():
        before = app.cfg.dictation_log
        try:
            if apply(app._toggle_bool_setting("dictation_log")):
                app._log_this_clip = False
        except OSError:
            app.cfg.dictation_log = before
            alert("無法儲存設定，請確認設定檔可寫入。")
        enabled.set(app.cfg.dictation_log is True)
        if developer:
            if not enabled.get():
                app.diagnostics.audio_enabled = False
                audio.set(False)
            audio_switch.configure(state="normal" if enabled.get() else "disabled")

    ttk.Checkbutton(row(privacy), text="儲存辨識文字日誌",
                    variable=enabled, command=change_logging).pack(side="left")
    label(privacy, "從下次錄音起，原文、各階段的校對結果和最終文字會以明文儲存在這台電腦。")
    if developer:
        audio_switch = ttk.Checkbutton(row(privacy), text="同步儲存除錯錄音（僅本次執行）",
                                       variable=audio, command=change_audio,
                                       state="normal" if enabled.get() else "disabled")
        audio_switch.pack(side="left")
        label(privacy, "WAV 錄音可能包含旁人的聲音。關閉文字日誌或重新啟動程式後，就會停止儲存錄音。")
    label(privacy, "只保留今天和前六天的資料。程式會在啟動時或換日後清理舊檔。")
    label(privacy, "關閉後不再新增檔案。清除日誌和錄音不會刪除個人字典或最近紀錄。")

    def open_folder():
        try:
            app.diagnostics.directory.mkdir(exist_ok=True)
            os.startfile(str(app.diagnostics.directory))
        except OSError:
            alert("無法開啟日誌資料夾。")

    def clear_logs():
        if ask("永久刪除所有辨識文字日誌與除錯錄音？"):
            try:
                count = app.diagnostics.clear()
                message(window, f"已刪除 {count} 個日誌檔。")
            except OSError:
                alert("部分日誌無法刪除，請確認檔案未遭鎖定。")

    bar = row(privacy)
    button(bar, "開啟日誌資料夾", open_folder)
    button(bar, "清除除錯資料…", lambda: apply(clear_logs))

    follow(window, editor, edit)
    reveal(window, (820, 640))
