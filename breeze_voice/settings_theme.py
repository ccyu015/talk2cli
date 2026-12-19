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
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(enabled), 4)
    except (AttributeError, OSError, ValueError, tk.TclError):
        pass


def apply(window, dark):
    style = ttk.Style(window)
    if not hasattr(window.master, "_breeze_native"):
        window.master._breeze_native = style.theme_use()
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
        })
    style.theme_use("breeze-dark" if dark else window.master._breeze_native)
    window.configure(background=base if dark else "SystemButtonFace")
    for widget in window.theme_texts:
        widget.configure(background=field if dark else "SystemWindow",
                         foreground=ink if dark else "SystemWindowText",
                         insertbackground=ink if dark else "SystemWindowText",
                         selectbackground=accent if dark else "SystemHighlight",
                         selectforeground=ink if dark else "SystemHighlightText",
                         inactiveselectbackground=accent if dark else "SystemHighlight",
                         highlightbackground=border if dark else "SystemButtonFace")
        widget.frame.configure(background=base if dark else "SystemButtonFace")
    # Native ttk popdown lists are separate classic Tk windows.
    def visit(parent):
        for child in parent.winfo_children():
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
            elif isinstance(child, (ttk.Frame,ttk.Notebook)):
                visit(child)
    visit(window)
    window.dark_mode = dark
    _titlebar(window, dark)


def follow(window, *texts):
    window.theme_texts = texts
    def update():
        dark = prefers_dark()
        if getattr(window,"dark_mode",None) != dark:
            apply(window,dark)
        window.theme_timer = window.after(1800,update)
    def stop(event):
        if event.widget == window:
            window.after_cancel(window.theme_timer)
    update()
    window.bind("<Destroy>", stop, add="+")
