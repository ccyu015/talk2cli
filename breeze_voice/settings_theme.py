"""Follow Windows app appearance for the settings window without editing the registry."""
import ctypes
import tkinter as tk
from tkinter import ttk


def prefers_dark():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
    except (ImportError, OSError):
        return False


def _titlebar(window, dark):
    try:
        hwnd = ctypes.c_void_p(int(window.wm_frame(), 0))
        enabled = ctypes.c_int(dark)
        set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
        if set_attribute(hwnd, 20, ctypes.byref(enabled), 4):
            set_attribute(hwnd, 19, ctypes.byref(enabled), 4)
    except (AttributeError, OSError, ValueError, tk.TclError):
        pass


def apply(window, dark):
    style = ttk.Style(window)
    root = window._root()
    if not hasattr(root, "_breeze_native"):
        root._breeze_native = style.theme_use()
    base, field, ink, border = "#202329", "#15181d", "#f1f3f7", "#494f5b"
    button, hover, accent = "#333842", "#454d5b", "#255e9d"
    if dark and "breeze-dark" not in style.theme_names():
        style.theme_create("breeze-dark", parent="clam", settings={
            ".": {"configure": dict(background=base, foreground=ink, fieldbackground=field,
                                     bordercolor=border, lightcolor=border, darkcolor=border,
                                     selectbackground=accent, selectforeground=ink,
                                     insertcolor=ink, arrowcolor=ink, focuscolor="#94c9ff"),
                  "map": {"foreground":[("disabled","#9da5b4")]}},
            "TButton": {"configure":dict(background=button, padding=(8,5)),
                        "map":{"background":[("disabled",base),("pressed",accent),("active",hover)]}},
            "TCheckbutton": {"configure":dict(indicatorbackground=field,indicatorforeground=ink),
                             "map":{"background":[("active",button)],
                                    "indicatorbackground":[("selected",accent)]}},
            "TNotebook.Tab": {"configure":dict(background=button,padding=(9,6)),
                              "map":{"background":[("selected",accent),("active",hover)]}},
            "TCombobox": {"configure":dict(background=button, padding=4),
                          "map":{"fieldbackground":[("readonly",field)],
                                 "foreground":[("readonly",ink)],
                                 "background":[("active",hover),("readonly",button)]}},
            "TEntry": {"configure":dict(padding=4)},
            "TScrollbar": {"configure": dict(background=button, troughcolor=field,
                                              bordercolor=border, lightcolor=border,
                                              darkcolor=border, arrowcolor=ink),
                           "map": {"background": [("pressed", accent), ("active", hover)]}},
        })
    target = "breeze-dark" if dark else root._breeze_native
    if style.theme_use() != target:
        style.theme_use(target)
    window.configure(background=base if dark else "SystemButtonFace")
    for widget in window.theme_texts:
        widget.configure(background=field if dark else "SystemWindow",
                         foreground=ink if dark else "SystemWindowText",
                         insertbackground=ink if dark else "SystemWindowText",
                         selectbackground=accent if dark else "SystemHighlight",
                         selectforeground=ink if dark else "SystemHighlightText",
                         inactiveselectbackground=accent if dark else "SystemHighlight",
                         highlightbackground=border if dark else "SystemButtonFace",
                         highlightcolor=accent if dark else "SystemHighlight")
    # Native ttk popdown lists are separate classic Tk windows.
    pending = [window]
    while pending:
        for child in pending.pop().winfo_children():
            if isinstance(child, ttk.Combobox):
                try:
                    popup = window.tk.call("ttk::combobox::PopdownWindow", child)
                    window.tk.call(f"{popup}.f.l", "configure",
                                   "-background",field if dark else "SystemWindow",
                                   "-foreground",ink if dark else "SystemWindowText",
                                   "-selectbackground",accent if dark else "SystemHighlight",
                                   "-selectforeground",ink if dark else "SystemHighlightText")
                except tk.TclError:
                    pass
            elif isinstance(child, (ttk.Frame, ttk.Notebook)):
                pending.append(child)
    window.dark_mode = dark
    _titlebar(window, dark)


def _update_theme(window):
    dark = prefers_dark()
    if getattr(window, "dark_mode", None) != dark:
        apply(window, dark)
    window.theme_timer = window.after(1800, _update_theme, window)


def follow(window, *texts):
    window.theme_texts = texts

    def stop(event):
        if event.widget == window:
            window.after_cancel(window.theme_timer)
            window.theme_texts = ()

    _update_theme(window)
    window.bind("<Destroy>", stop, add="+")


def scrolled_text(parent, **options):
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True)
    text = tk.Text(frame, **options)
    scrollbar = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
    scrollbar.pack(side="right", fill="y")
    text.configure(yscrollcommand=scrollbar.set)
    text.pack(side="left", fill="both", expand=True)
    return text


def _work_area(window):
    """Use the cursor monitor for settings and the parent monitor for previews."""
    from ctypes import wintypes as wt

    class MonitorInfo(ctypes.Structure):
        _fields_ = [("size", wt.DWORD), ("screen", wt.RECT),
                    ("work", wt.RECT), ("flags", wt.DWORD)]

    try:
        api = ctypes.windll.user32
        parent = window.master
        if isinstance(parent, tk.Toplevel) and parent.winfo_viewable():
            x = parent.winfo_rootx() + parent.winfo_width() // 2
            y = parent.winfo_rooty() + parent.winfo_height() // 2
        else:
            x, y = window.winfo_pointerxy()
        monitor = api.MonitorFromPoint
        monitor.restype = wt.HANDLE
        info = MonitorInfo()
        info.size = ctypes.sizeof(info)
        if api.GetMonitorInfoW(wt.HANDLE(monitor(wt.POINT(x, y), 2)), ctypes.byref(info)):
            r = info.work
            return r.left, r.top, r.right, r.bottom
    except (AttributeError, OSError, tk.TclError):
        pass
    return 0, 0, window.winfo_screenwidth(), window.winfo_screenheight()


def reveal(window, size=None):
    # Tk creates the native window frame during idle layout. Apply the
    # titlebar color to that frame before making the window visible.
    window.update_idletasks()
    _titlebar(window, window.dark_mode)
    if window.state() == "withdrawn":
        left, top, right, bottom = _work_area(window)
        width, height = size or (window.winfo_reqwidth(), window.winfo_reqheight())
        width = max(1, min(width, right - left - 20))
        height = max(1, min(height, bottom - top - 48))
        min_w, min_h = window.minsize()
        window.minsize(min(width, min_w), min(height, min_h))
        x = left + (right - left - width) // 2
        y = top + (bottom - top - height - 32) // 2
        window.geometry(f"{width}x{height}+{x}+{y}")
        window.update_idletasks()
    window.deiconify()


def confirm_selection(parent, original, proposal):
    """Modal preview with explicit acceptance and a safe cancel default."""
    dialog = tk.Toplevel(parent, name="selection_preview")
    dialog.withdraw()
    dialog.title("反白修正預覽")
    dialog.transient(parent)
    content = ttk.Frame(dialog, padding=16)
    content.pack(fill="both", expand=True)
    texts = []
    for label, value in (("原文", original), ("建議", proposal)):
        ttk.Label(content, text=label).pack(anchor="w", pady=(6, 4))
        text = scrolled_text(content, width=60, height=5, wrap="word",
                             font=("Microsoft JhengHei UI", 11), exportselection=False)
        text.insert("1.0", value)
        text.configure(state="disabled")
        texts.append(text)
    ttk.Label(content, text="只更新編輯框內這一段？").pack(anchor="w", pady=(12, 8))
    actions = ttk.Frame(content)
    actions.pack(fill="x")

    accepted = False

    def finish(value=False):
        nonlocal accepted
        accepted = value
        dialog.destroy()

    no = ttk.Button(actions, text="保留原文", command=finish, default="active")
    yes = ttk.Button(actions, text="套用修正", command=lambda: finish(True))
    no.pack(side="right")
    yes.pack(side="right", padx=(0, 8))
    dialog.protocol("WM_DELETE_WINDOW", finish)
    dialog.bind("<Escape>", lambda event: finish())
    dialog.bind("<Return>", lambda event: finish(dialog.focus_get() == yes))
    follow(dialog, *texts)
    reveal(dialog)
    dialog.grab_set()
    no.focus_set()
    dialog.wait_window()
    return accepted
