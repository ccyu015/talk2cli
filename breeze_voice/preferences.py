"""Settings and correction review on the existing Tk event loop."""
import os
import logging
import time
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from .context_terms import classified_terms, correction_span
from .learning import duplicate_preview, differences, local_candidates, save_words, valid, word_key
from .settings_theme import apply as apply_theme, confirm_selection, follow, prefers_dark, reveal, scrolled_text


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
    window.title("Breeze Voice Input  ·  設定中心")
    window.minsize(640, 480)
    tabs = ttk.Notebook(window)
    tabs.pack(fill="both", expand=True, padx=16, pady=16)
    review, words, prefs = [ttk.Frame(tabs, padding=14) for _ in range(3)]
    for frame, title in zip((review, words, prefs), ("辨識與學習", "個人字典", "一般設定")):
        tabs.add(frame, text="  " + title + "  ")

    def alert(msg):
        messagebox.showwarning("Breeze", msg, parent=window)

    def ask(msg):
        return messagebox.askyesno("Breeze", msg, parent=window)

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
    ttk.Label(heading, text="最近辨識紀錄　·　反白下方文字，可用本機千問預覽修正。").pack(side="left")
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
    choices = ttk.Combobox(review, state="readonly")
    choices.pack(fill="x", pady=5)
    fields = row(review)
    src, dst = ttk.Entry(fields, width=24), ttk.Entry(fields, width=24)
    for widget in (ttk.Label(fields, text="原詞"), src, ttk.Label(fields, text="改成"), dst):
        widget.pack(side="left", padx=4)
    pairs, entries = [], []
    raw = ""

    def select(event=None):
        index = choices.current()
        for i, field in enumerate((src, dst)):
            field.delete(0, "end")
            if index >= 0:
                field.insert(0, pairs[index][i])

    def display(items):
        _, blocked = corrections.learned_pairs(corrections.repeated_unit(raw) or raw, feedback)
        pairs[:] = [p for p in dict.fromkeys(items) if p not in blocked]
        choices.set("")
        known = confirmed_terms(edit.get("1.0", "end-1c")) if items else []
        choices["values"] = [("已校對  " if (a,b) in known else "待確認  ") +
                             f"{a}   →   {b}" for a, b in pairs]
        if pairs:
            choices.current(0)
        select()
        tips.set("請檢查詞界，必要時補成完整詞。" if pairs else "沒有候選詞，可手動填寫或請本機千問分析。")

    def confirmed_terms(value):
        return classified_terms(raw, value)[0]

    def compare():
        value = edit.get("1.0", "end-1c")
        known = confirmed_terms(value)
        remaining = [(a, b) for a, b in differences(raw, value)
                     if not any(a in src and b in dst for src, dst in known)]
        display(known + remaining)
        if pairs:
            tips.set("以下是校對前後的文字差異，可選取完整詞加入字典。")

    def load(event=None):
        nonlocal raw
        ix = history.current()
        raw, output, suggested = entries[ix] if ix >= 0 else ("", "", ())
        original.set("辨識原文  " + raw[:150] if raw else "可直接輸入或貼上文字。完成聽寫後按「更新紀錄」。")
        edit.delete("1.0", "end")
        edit.insert("1.0", output)
        edit.edit_reset()
        known, pending = classified_terms(raw, output)
        options = corrections.candidates(raw, app.hotwords.terms(), feedback)
        display(list(suggested) + options + known)
        count = sum(p not in known for p in pairs)
        if count:
            tips.set(f"待確認 {count} 筆，已校對 {len(known)} 筆。可直接修正並複製，不改字典。")
        elif known:
            tips.set(f"已校對 {len(known)} 個專有名詞，可直接加入熱詞。")
        elif raw:
            tips.set("按「比對修正」看文字差異，或請本機千問找漏掉的錯字。")

    def refresh():
        entries[:] = app._reviews
        history.set("")
        history["values"] = [f"{i+1}. {out[:60]}" for i, (_, out, _) in enumerate(entries)]
        if entries:
            history.current(0)
        load()

    def review_latest():
        tabs.select(review)
        if entries != app._reviews:
            if edit.get("1.0", "end-1c") != (entries[history.current()][1] if entries else ""):
                tips.set("有新紀錄。請先複製修正版，再按更新紀錄。")
            else:
                refresh()

    window.review_latest = review_latest

    def release_review(event):
        if event.widget == window:
            window.review_latest = None

    window.bind("<Destroy>", release_review, add="+")

    def analyze():
        if not raw:
            tips.set("請先完成一次語音輸入，再按「更新紀錄」。")
            return
        if app.polisher.is_api_mode or not app.polisher.is_loaded:
            tips.set("請切換至本機校對並從系統匣預熱模型，再按分析。")
            return
        source = raw
        results = queue.Queue()
        tips.set("本機分析中…")
        analyze_button.state(["disabled"])

        def worker():
            started = time.monotonic()
            outcome = "failed"
            try:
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
            if results.empty():
                window.after(120, poll)
                return
            analyze_button.state(["!disabled"])
            items = results.get()
            if source == raw:
                if items is None:
                    tips.set("分析未完成，請確認本機千問已載入，或改用比對修正。")
                else:
                    known, pending = classified_terms(raw, edit.get("1.0", "end-1c"))
                    items = [pair for pair in items if pair not in known]
                    saved = list(entries[history.current()][2]) if history.current() >= 0 else []
                    display(items + saved + corrections.candidates(raw, app.hotwords.terms(), feedback) + known)
                    if not items and pending:
                        tips.set("千問沒有新建議，保留依上下文找到的待確認詞。")
                    elif not items and known:
                        tips.set("沒有額外建議，以下列出已校對的專有名詞。")
                    elif not items:
                        tips.set("千問沒有新建議。按「比對修正」可查看文字差異。")
                    else:
                        tips.set(f"千問提出 {len(items)} 筆建議，請在下方選擇並確認。")

        threading.Thread(target=worker, daemon=True).start()
        poll()

    def learn(fixed):
        a, b = src.get().strip(), dst.get().strip()
        if not valid(b) or (fixed and (not valid(a) or len(a) < 2 or a == b)):
            return alert("請確認正詞。固定替換的原詞至少兩字，且須與正詞不同。")
        if baseline != content():
            return alert("請先儲存個人字典的編輯。")
        line = f"{a}={b}" if fixed else b
        exists = word_key(line) in {word_key(s) for s in baseline.splitlines()}
        if fixed and not ask(f"所有情境都會替換「{a}」為「{b}」，確定嗎？"):
            return
        if exists or store(line + "\n" + baseline):
            value = edit.get("1.0", "end-1c")
            span = correction_span(value, a, b)
            if span:
                edit.replace(f"1.0+{span[0]}c", f"1.0+{span[1]}c", b)
            display([item for item in pairs if item != (a, b)])
            note = "已修正本段" if span else ("本段已含正詞" if b in value else "請手動確認本段位置")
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
        display([p for p in pairs if p != (a,b)])
        if not accept:
            tips.set("已在本機記錄拒絕")
        elif (a,b) in corrections.allowed(scope, [(a,b)], feedback):
            tips.set("已記住語境，" + ("已修正本段" if where else "請確認本段文字"))
        else:
            tips.set("已記錄選擇，詞界或保護規則限制自動修改，請確認本段文字。")

    def clear_feedback():
        if ask("清除所有本機語境確認及拒絕紀錄？個人熱詞會保留。"):
            try:
                feedback.unlink(missing_ok=True)
                tips.set("已清除語境紀錄")
            except OSError:
                alert("無法清除語境紀錄。")

    history.bind("<<ComboboxSelected>>", load)
    choices.bind("<<ComboboxSelected>>", select)
    button(actions, "更新紀錄", refresh)
    button(actions, "比對修正", compare)
    analyze_button = ttk.Button(actions, text="請本機千問分析", command=analyze)
    analyze_button.pack(side="left", padx=(0, 8))

    def preview_selection():
        from .selection import suggest, LIMIT
        try:
            start, end = edit.index("sel.first"), edit.index("sel.last")
        except tk.TclError:
            tips.set("請先在編輯框中反白要修正的文字。")
            return
        chosen = edit.get(start, end)
        if not chosen.strip() or len(chosen) > LIMIT:
            tips.set(f"請選取 1 至 {LIMIT} 個字。")
            return
        if app.polisher.is_api_mode or not app.cfg.llm_polish_enabled:
            tips.set("反白修正只用本機千問，請先切換至本機並啟用 AI 校對。")
            return
        if app.recorder.is_recording or app._busy_transcribing:
            tips.set("請等錄音和辨識完成。")
            return
        snapshot = edit.get("1.0", "end-1c")
        record = history.current(), raw
        results = queue.Queue()
        tips.set("本機千問正在校對反白文字…")
        preview_button.state(["disabled"])

        def work():
            try:
                results.put((True, suggest(app.polisher, chosen)))
            except Exception:
                results.put((False, None))

        def unchanged():
            return (window.winfo_exists() and record == (history.current(), raw)
                    and tuple(map(str, edit.tag_ranges("sel"))) == (start, end)
                    and snapshot == edit.get("1.0", "end-1c"))

        def poll():
            if window.master.children.get('preferences') is not window:
                return
            if results.empty():
                window.master.after(100, poll)
                return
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
                accepted = confirm_selection(window, chosen, proposal)
                if accepted and unchanged():
                    edit.edit_separator()
                    edit.replace(start, end, left + proposal + right)
                    edit.edit_separator()
                    tips.set("已更新選取範圍，可按 Ctrl+Z 復原。請按「複製修正版」取用。")
                elif window.winfo_exists():
                    tips.set("未套用這次建議。")

        threading.Thread(target=work, daemon=True, name="breeze-selected-text").start()
        window.master.after(100, poll)

    preview_button = ttk.Button(actions, text="預覽反白修正", command=preview_selection)
    preview_button.pack(side="left", padx=(0,8))
    button(actions, "複製修正版", lambda: app._copy_text(edit.get("1.0", "end-1c")))
    bar = row(review)
    def apply_once(copy=False):
        a, b = src.get().strip(), dst.get().strip()
        value = edit.get("1.0", "end-1c")
        spans = corrections.manual_spans(value, a, b)
        if not spans or not b:
            return alert("無法確認位置，請直接編輯文字。")
        for start, end in reversed(spans):
            edit.replace(f"1.0+{start}c", f"1.0+{end}c", b)
        display([pair for pair in pairs if pair != (a,b)])
        if copy:
            app._copy_text(edit.get("1.0", "end-1c"))
            tips.set("僅修改本段，未變更字典。請看複製通知。")
        else:
            tips.set("僅修改本段，未變更字典。完成後按「複製修正版」。")

    button(bar, "修正並加入熱詞", lambda: learn(False))
    button(bar, "只改本段", apply_once)
    button(bar, "修正並複製", lambda: apply_once(True))
    button(bar, "所有情境固定替換…", lambda: learn(True))
    feedback_bar = row(review)
    button(feedback_bar, "修正並記住語境", lambda: feedback_action(True))
    button(feedback_bar, "拒絕建議", lambda: feedback_action(False))
    button(feedback_bar, "清除語境紀錄", clear_feedback)
    label(review, "熱詞提供辨識提示。固定替換不判斷上下文，可能誤改其他句子。")
    refresh()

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

    modes = {"hold": "按住說話", "toggle": "點擊切換", "auto_stop": "停頓結束"}
    setting("錄音模式", "recording_mode", modes, lambda v: app._select_recording_mode(v, modes[v]))
    setting("快捷鍵", "hotkey", dict(keys), app._select_hotkey)
    setting("閒置釋放", "idle_unload_minutes", {-1:"每次結束", 0:"不自動釋放", 5:"5 分鐘", 15:"15 分鐘"}, app._set_idle_unload)
    def toggle(title, attr):
        state = tk.BooleanVar(window, getattr(app.cfg, attr))
        def change():
            if state.get() != getattr(app.cfg, attr):
                apply(app._toggle_bool_setting(attr))
            state.set(getattr(app.cfg, attr))
        ttk.Checkbutton(row(prefs), text=title, variable=state, command=change).pack(side="left")
    toggle("顯示錄音浮窗", "show_hud")
    toggle("AI 校對（使用目前設定的後端）", "llm_polish_enabled")
    toggle("貼上後還原剪貼簿", "restore_clipboard")
    label(prefs, f"語音辨識  {app.cfg.asr_backend}     校對  {app.cfg.llm_backend}     後端與麥克風可從系統匣切換")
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

    ttk.Checkbutton(row(privacy), text="保存辨識文字日誌",
                    variable=enabled, command=change_logging).pack(side="left")
    label(privacy, "開啟後從下一次錄音開始，將原文、規則處理、AI 校對與最終文字存為本機明文。")
    if developer:
        audio_switch = ttk.Checkbutton(row(privacy), text="同步保存除錯錄音（僅本次執行）",
                                       variable=audio, command=change_audio,
                                       state="normal" if enabled.get() else "disabled")
        audio_switch.pack(side="left")
        label(privacy, "錄音為本機 WAV，可能包含旁人聲音。關閉文字日誌或重啟後停止保存。")
    label(privacy, "保留今天及前六天，啟動和跨日時自動清理。")
    label(privacy, "關閉只停止新增。清除僅影響此功能的資料，不影響個人字典或最近紀錄。")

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
                messagebox.showinfo("Breeze", f"已刪除 {count} 個日誌檔。", parent=window)
            except OSError:
                alert("部分日誌無法刪除，請確認檔案未遭鎖定。")

    bar = row(privacy)
    button(bar, "開啟日誌資料夾", open_folder)
    button(bar, "清除除錯資料…", lambda: apply(clear_logs))

    follow(window, editor, edit)
    reveal(window, (820, 640))
