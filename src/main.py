"""
BDOLauncher - GUI
A profile switcher and launcher for Black Desert Online with NVIDIA Profile Inspector.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json
import os
import sys
import subprocess
import threading
import webbrowser
import shutil
import time
from pathlib import Path
from updater import check_for_updates, APP_VERSION
from config import Config
import ctypes
from ctypes import wintypes

# ─── Paths ────────────────────────────────────────────────────────────────────
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).resolve().parent
    RESOURCE_DIR = Path(sys._MEIPASS)
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
    RESOURCE_DIR = BASE_DIR

NPI_PATH     = BASE_DIR / "nvidiaProfileInspector" / "nvidiaProfileInspector.exe"
PROFILES_DIR = BASE_DIR / "profiles"
LAST_MODE    = BASE_DIR / "last_mode.txt"
CONFIG_FILE  = BASE_DIR / "config.json"
ICON_FILE    = RESOURCE_DIR / "assets" / "icon.ico"

STEAM_PATH   = Path("C:/Program Files (x86)/Steam/steamapps/common/Black Desert Online/BlackDesertLauncher.exe")
PEARL_PATH   = Path("C:/Program Files (x86)/Black Desert Online/BlackDesertLauncher.exe")

FONT_SUBDIR   = Path("prestringtable") / "font"
FONT_FILENAME = "pearl.ttf"
BACKUP_SUFFIX = ".orig"

COLORS = {
    "bg":        "#0b0d12",
    "panel":     "#12151c",
    "panel_alt": "#181c26",
    "border":    "#252b38",
    "accent":    "#c9a227",
    "accent2":   "#e8c76a",
    "green":     "#3ecf8e",
    "yellow":    "#f0b429",
    "red":       "#f06565",
    "text":      "#edf1f7",
    "muted":     "#7d8799",
    "input_bg":  "#1a1f2a",
    "hover":     "#1f2532",
}

FONT_TITLE  = ("Segoe UI", 22, "bold")
FONT_HEADER = ("Segoe UI", 10, "bold")
FONT_BODY   = ("Segoe UI", 10)
FONT_SMALL  = ("Segoe UI", 9)
FONT_MONO   = ("Consolas", 9)


def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


class StyledButton(tk.Canvas):
    """Flat button with hover lift."""

    def __init__(self, parent, text, command=None, color=None, width=180, height=38, **kwargs):
        bg = kwargs.pop("bg", COLORS["panel"])
        super().__init__(parent, width=width, height=height,
                         bg=bg, highlightthickness=0, **kwargs)
        self.text    = text
        self.command = command
        self.color   = color or COLORS["accent"]
        self.w       = width
        self.h       = height
        self._bright = False
        self._draw(False)
        self.bind("<Enter>",    self._on_enter)
        self.bind("<Leave>",    self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def _draw(self, bright=False):
        self.delete("all")
        c = self.color
        r, g, b = hex_to_rgb(c)
        fill = f"#{min(r+24,255):02x}{min(g+24,255):02x}{min(b+24,255):02x}" if bright else c
        self.create_rectangle(0, 0, self.w, self.h, fill=fill, outline="", width=0)
        self.create_text(self.w // 2, self.h // 2, text=self.text,
                         fill="#0b0d12" if c in (COLORS["accent"], COLORS["accent2"], COLORS["yellow"]) else "white",
                         font=FONT_HEADER)

    def _on_enter(self, _):
        self._draw(True)
        self.config(cursor="hand2")

    def _on_leave(self, _):
        self._draw(False)
        self.config(cursor="")

    def _on_click(self, _):
        if self.command:
            self.command()


class ProfileRow(tk.Frame):
    """Single row in the profile list."""

    def __init__(
        self,
        parent,
        name,
        path,
        on_apply,
        on_delete,
        on_select=None,
        is_active=False,
        is_selected=False,
        **kwargs
    ):
        bg = COLORS["hover"] if is_selected else COLORS["panel"]
        super().__init__(parent, bg=bg, **kwargs)
        self.name      = name
        self.path      = path
        self.on_apply  = on_apply
        self.on_delete = on_delete
        self.on_select = on_select
        self._base_bg = COLORS["panel"]
        self._sel_bg = COLORS["hover"]
        self._is_selected = bool(is_selected)
        self._is_hover = False

        dot_color = COLORS["green"] if is_active else COLORS["muted"]
        self.dot = tk.Label(self, text="●", fg=dot_color, bg=bg, font=FONT_SMALL)
        self.dot.pack(side="left", padx=(8, 4))

        self.name_lbl = tk.Label(self, text=name, fg=COLORS["text"], bg=bg,
                                 font=FONT_BODY, anchor="w", width=22)
        self.name_lbl.pack(side="left", padx=4)

        short = Path(path).name if path else "—"
        self.path_lbl = tk.Label(self, text=short, fg=COLORS["muted"], bg=bg,
                                 font=FONT_SMALL, anchor="w", width=30)
        self.path_lbl.pack(side="left", padx=4)

        def _apply():
            if self.on_select:
                self.on_select(name)
            self.on_apply(name)

        tk.Button(self, text="Apply", command=_apply,
                  bg=COLORS["panel_alt"], fg=COLORS["accent2"], font=FONT_SMALL,
                  activebackground=COLORS["hover"], activeforeground=COLORS["text"],
                  relief="flat", padx=10, cursor="hand2").pack(side="right", padx=4, pady=4)

        tk.Button(self, text="Remove", command=lambda: on_delete(name),
                  bg=COLORS["panel_alt"], fg=COLORS["red"], font=FONT_SMALL,
                  activebackground=COLORS["hover"], activeforeground=COLORS["text"],
                  relief="flat", padx=8, cursor="hand2").pack(side="right", padx=2, pady=4)

        self.pack(fill="x", pady=1)
        self._bind_select()
        self._bind_hover()

    def _set_bg(self, bg: str):
        self.config(bg=bg)
        for w in (self.dot, self.name_lbl, self.path_lbl):
            w.config(bg=bg)

    def _bind_select(self):
        if not self.on_select:
            return

        def _select(_evt=None):
            self.on_select(self.name)

        for w in (self, self.dot, self.name_lbl, self.path_lbl):
            w.bind("<Button-1>", _select)
            w.config(cursor="hand2")

    def _bind_hover(self):
        def _enter(_):
            self._is_hover = True
            if not self._is_selected:
                self._set_bg(self._sel_bg)

        def _leave(_):
            self._is_hover = False
            if not self._is_selected:
                self._set_bg(self._base_bg)

        for w in (self, self.dot, self.name_lbl, self.path_lbl):
            w.bind("<Enter>", _enter)
            w.bind("<Leave>", _leave)


class FontRow(tk.Frame):
    """Single row for a game font file: shows name, Replace, and (if backed up) Restore."""

    def __init__(self, parent, path: Path, has_backup: bool, on_replace, on_restore, **kwargs):
        super().__init__(parent, bg=COLORS["panel"], **kwargs)
        self.path = path

        dot_color = COLORS["yellow"] if has_backup else COLORS["muted"]
        tk.Label(self, text="●", fg=dot_color, bg=COLORS["panel"],
                 font=FONT_SMALL).pack(side="left", padx=(8, 4))

        tk.Label(self, text=path.name, fg=COLORS["text"], bg=COLORS["panel"],
                 font=FONT_BODY, anchor="w", width=28).pack(side="left", padx=4)

        status = "custom" if has_backup else "original"
        tk.Label(self, text=status, fg=COLORS["muted"], bg=COLORS["panel"],
                 font=FONT_SMALL, anchor="w", width=10).pack(side="left", padx=4)

        if has_backup:
            tk.Button(self, text="Restore", command=lambda: on_restore(path),
                      bg=COLORS["border"], fg=COLORS["text"], font=FONT_SMALL,
                      relief="flat", padx=8, cursor="hand2").pack(side="right", padx=4, pady=4)

        tk.Button(self, text="Replace…", command=lambda: on_replace(path),
                  bg=COLORS["panel_alt"], fg=COLORS["accent2"], font=FONT_SMALL,
                  activebackground=COLORS["hover"], relief="flat",
                  padx=8, cursor="hand2").pack(side="right", padx=4, pady=4)

        self.pack(fill="x", pady=1)


class App(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("BDOLauncher")
        if ICON_FILE.is_file():
            self.iconbitmap(default=str(ICON_FILE))
        self.configure(bg=COLORS["bg"])
        self.resizable(False, False)
        self.geometry("880x780")

        self.cfg          = Config(CONFIG_FILE)
        self.active_mode  = self._read_last_mode()
        self.log_lines    = []

        self._build_ui()
        self._scan_profiles_dir()
        self._refresh_profiles()
        self._refresh_fonts()
        self._log(f"BDOLauncher v{APP_VERSION} ready.", "ok")
        self._check_updates_bg()

    # ── WINDOWS HELPERS ───────────────────────────────────────────────────────

    @staticmethod
    def _parse_affinity_hex(s: str) -> int | None:
        """
        Convert a user-provided hex string into an affinity bitmask integer.
        Returns None if affinity is disabled (empty/"0"), otherwise an int.
        Raises ValueError for invalid non-empty values.
        """
        s = (s or "").strip()
        if not s or s == "0":
            return None
        # allow optional 0x prefix
        if s.lower().startswith("0x"):
            s = s[2:]
        if not all(ch in "0123456789abcdefABCDEF" for ch in s):
            raise ValueError("Affinity must be hex (e.g. 5550, FFFF, 0).")
        mask = int(s, 16)
        if mask <= 0:
            raise ValueError("Affinity mask must be > 0 (or use 0 to disable).")
        return mask

    @staticmethod
    def _set_process_affinity(pid: int, mask: int) -> None:
        """
        Set CPU affinity for a process id using Win32 API.
        Raises OSError on failure.
        """
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        OpenProcess = kernel32.OpenProcess
        OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        OpenProcess.restype = wintypes.HANDLE

        SetProcessAffinityMask = kernel32.SetProcessAffinityMask
        SetProcessAffinityMask.argtypes = [wintypes.HANDLE, wintypes.WPARAM]
        SetProcessAffinityMask.restype = wintypes.BOOL

        CloseHandle = kernel32.CloseHandle
        CloseHandle.argtypes = [wintypes.HANDLE]
        CloseHandle.restype = wintypes.BOOL

        PROCESS_SET_INFORMATION = 0x0200
        PROCESS_QUERY_INFORMATION = 0x0400
        handle = OpenProcess(PROCESS_SET_INFORMATION | PROCESS_QUERY_INFORMATION, False, pid)
        if not handle:
            raise OSError(ctypes.get_last_error(), "OpenProcess failed")
        try:
            ok = SetProcessAffinityMask(handle, mask)
            if not ok:
                raise OSError(ctypes.get_last_error(), "SetProcessAffinityMask failed")
        finally:
            CloseHandle(handle)

    # ── UI BUILD ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Header ──
        hdr = tk.Frame(self, bg=COLORS["panel"], highlightthickness=1,
                       highlightbackground=COLORS["border"])
        hdr.pack(fill="x", padx=16, pady=(14, 0))

        hdr_inner = tk.Frame(hdr, bg=COLORS["panel"])
        hdr_inner.pack(fill="x", padx=18, pady=16)

        title_block = tk.Frame(hdr_inner, bg=COLORS["panel"])
        title_block.pack(side="left", fill="x", expand=True)

        tk.Label(title_block, text="BDOLauncher",
                 fg=COLORS["text"], bg=COLORS["panel"],
                 font=FONT_TITLE).pack(anchor="w")
        tk.Label(title_block,
                 text="Profile switcher · CPU affinity · font tools",
                 fg=COLORS["muted"], bg=COLORS["panel"],
                 font=FONT_SMALL).pack(anchor="w", pady=(2, 0))

        badge_row = tk.Frame(hdr_inner, bg=COLORS["panel"])
        badge_row.pack(side="right", anchor="ne")

        self.version_label = tk.Label(
            badge_row, text=f"v{APP_VERSION}",
            fg=COLORS["accent2"], bg=COLORS["input_bg"],
            font=FONT_SMALL, cursor="hand2", padx=10, pady=4)
        self.version_label.pack(side="right")
        self.version_label.bind("<Button-1>", lambda _: self._check_updates_manual())

        # ── Main columns ──
        body = tk.Frame(self, bg=COLORS["bg"])
        body.pack(fill="both", expand=True, padx=16, pady=14)

        left = tk.Frame(body, bg=COLORS["bg"])
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))

        right = tk.Frame(body, bg=COLORS["bg"], width=240)
        right.pack(side="right", fill="y", padx=(8, 0))
        right.pack_propagate(False)

        # ── PROFILES ──
        self._section(left, "Profiles")
        self.profile_frame = self._card(left)
        self.profile_frame.pack(fill="x", pady=(0, 10))

        add_row = tk.Frame(left, bg=COLORS["bg"])
        add_row.pack(fill="x", pady=(0, 12))
        StyledButton(add_row, "Add Profile", self._add_profile,
                     color=COLORS["accent"], width=140, height=34,
                     bg=COLORS["bg"]).pack(side="left")

        # ── SETTINGS ──
        self._section(left, "Settings")
        settings = self._card(left)
        settings.pack(fill="x", pady=(0, 10))

        row = tk.Frame(settings, bg=COLORS["panel"])
        row.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(row, text="Launch mode", fg=COLORS["muted"],
                 bg=COLORS["panel"], font=FONT_SMALL, width=16, anchor="w").pack(side="left")
        self.launch_mode = tk.StringVar(value=self.cfg.get("launch_mode", "steam"))
        for val, lbl in [("steam", "Steam"), ("pearl", "Pearl Abyss")]:
            tk.Radiobutton(row, text=lbl, variable=self.launch_mode, value=val,
                           bg=COLORS["panel"], fg=COLORS["text"],
                           selectcolor=COLORS["input_bg"], activebackground=COLORS["panel"],
                           font=FONT_SMALL, command=self._save_settings).pack(side="left", padx=10)

        crow = tk.Frame(settings, bg=COLORS["panel"])
        crow.pack(fill="x", padx=14, pady=4)
        tk.Label(crow, text="Custom exe", fg=COLORS["muted"],
                 bg=COLORS["panel"], font=FONT_SMALL, width=16, anchor="w").pack(side="left")
        self.custom_exe = tk.StringVar(value=self.cfg.get("custom_exe", ""))
        tk.Entry(crow, textvariable=self.custom_exe, bg=COLORS["input_bg"],
                 fg=COLORS["text"], insertbackground=COLORS["text"],
                 font=FONT_SMALL, relief="flat", width=34).pack(side="left", padx=(0, 6))
        tk.Button(crow, text="Browse", command=self._browse_exe,
                  bg=COLORS["panel_alt"], fg=COLORS["text"], font=FONT_SMALL,
                  activebackground=COLORS["hover"], relief="flat",
                  cursor="hand2", padx=10).pack(side="left")

        arow = tk.Frame(settings, bg=COLORS["panel"])
        arow.pack(fill="x", padx=14, pady=4)
        tk.Label(arow, text="CPU affinity", fg=COLORS["muted"],
                 bg=COLORS["panel"], font=FONT_SMALL, width=16, anchor="w").pack(side="left")
        self.affinity_var = tk.StringVar(value=self.cfg.get("affinity", "5550"))
        tk.Entry(arow, textvariable=self.affinity_var, bg=COLORS["input_bg"],
                 fg=COLORS["accent2"], insertbackground=COLORS["text"],
                 font=FONT_MONO, relief="flat", width=10).pack(side="left", padx=(0, 8))
        tk.Label(arow, text="hex mask · 0 disables",
                 fg=COLORS["muted"], bg=COLORS["panel"], font=FONT_SMALL).pack(side="left")

        urow = tk.Frame(settings, bg=COLORS["panel"])
        urow.pack(fill="x", padx=14, pady=(4, 12))
        tk.Label(urow, text="Updates", fg=COLORS["muted"],
                 bg=COLORS["panel"], font=FONT_SMALL, width=16, anchor="w").pack(side="left")
        self.auto_update = tk.BooleanVar(value=self.cfg.get("auto_update", True))
        tk.Checkbutton(urow, variable=self.auto_update, command=self._save_settings,
                       bg=COLORS["panel"], activebackground=COLORS["panel"],
                       selectcolor=COLORS["input_bg"], fg=COLORS["text"]).pack(side="left")
        tk.Label(urow, text="check GitHub on launch",
                 fg=COLORS["muted"], bg=COLORS["panel"], font=FONT_SMALL).pack(side="left", padx=(4, 0))

        # ── GAME FONT ──
        self._section(left, "Game Font")
        font_panel = self._card(left)
        font_panel.pack(fill="x", pady=(0, 10))

        font_top = tk.Frame(font_panel, bg=COLORS["panel"])
        font_top.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(font_top, text="Replace prestringtable/font/pearl.ttf",
                 fg=COLORS["muted"], bg=COLORS["panel"], font=FONT_SMALL).pack(side="left")
        tk.Button(font_top, text="Refresh", command=self._refresh_fonts,
                  bg=COLORS["panel_alt"], fg=COLORS["text"], font=FONT_SMALL,
                  activebackground=COLORS["hover"], relief="flat",
                  cursor="hand2", padx=8).pack(side="right", padx=(4, 0))
        tk.Button(font_top, text="Open Folder", command=self._open_font_folder,
                  bg=COLORS["panel_alt"], fg=COLORS["text"], font=FONT_SMALL,
                  activebackground=COLORS["hover"], relief="flat",
                  cursor="hand2", padx=8).pack(side="right")

        self.font_frame = tk.Frame(font_panel, bg=COLORS["panel"])
        self.font_frame.pack(fill="x", padx=14, pady=(0, 12))

        # ── LOG ──
        self._section(left, "Activity")
        log_frame = self._card(left)
        log_frame.pack(fill="both", expand=True)
        self.log_box = tk.Text(log_frame, bg=COLORS["input_bg"], fg=COLORS["muted"],
                               font=FONT_MONO, relief="flat", height=6,
                               state="disabled", wrap="word",
                               highlightthickness=1, highlightbackground=COLORS["border"],
                               padx=8, pady=8)
        self.log_box.pack(fill="both", expand=True, padx=10, pady=10)
        self.log_box.tag_config("ok",   foreground=COLORS["green"])
        self.log_box.tag_config("warn", foreground=COLORS["yellow"])
        self.log_box.tag_config("err",  foreground=COLORS["red"])
        self.log_box.tag_config("info", foreground=COLORS["accent2"])

        # ── RIGHT: LAUNCH CARD ──
        launch_card = tk.Frame(right, bg=COLORS["panel"], highlightthickness=1,
                               highlightbackground=COLORS["border"])
        launch_card.pack(fill="x", pady=(22, 10))

        tk.Label(launch_card, text="Ready to play",
                 fg=COLORS["muted"], bg=COLORS["panel"],
                 font=FONT_SMALL).pack(pady=(18, 2))

        tk.Label(launch_card, text="Active profile",
                 fg=COLORS["muted"], bg=COLORS["panel"],
                 font=FONT_SMALL).pack(pady=(8, 0))
        self.active_label = tk.Label(launch_card, text=self.active_mode or "None",
                                    fg=COLORS["accent2"], bg=COLORS["panel"],
                                    font=FONT_HEADER)
        self.active_label.pack(pady=(2, 0))

        tk.Frame(launch_card, bg=COLORS["border"], height=1).pack(fill="x", padx=16, pady=14)

        self.launch_btn = StyledButton(launch_card, "Launch Black Desert",
                                       self._launch, color=COLORS["green"],
                                       width=208, height=46)
        self.launch_btn.pack(pady=(0, 6))

        tk.Label(launch_card, text="Uses selected profile before launch",
                 fg=COLORS["muted"], bg=COLORS["panel"],
                 font=("Segoe UI", 8)).pack(pady=(0, 10))

        tk.Frame(launch_card, bg=COLORS["border"], height=1).pack(fill="x", padx=16, pady=4)

        tk.Label(launch_card, text="Selected profile",
                 fg=COLORS["muted"], bg=COLORS["panel"],
                 font=FONT_SMALL).pack(pady=(10, 0))
        self.selected_label = tk.Label(launch_card, text="—",
                                       fg=COLORS["text"], bg=COLORS["panel"],
                                       font=FONT_BODY)
        self.selected_label.pack(pady=(2, 18))

        self.selected_profile = tk.StringVar()

        gh = tk.Label(right, text="View on GitHub",
                      fg=COLORS["muted"], bg=COLORS["bg"],
                      font=FONT_SMALL, cursor="hand2")
        gh.pack(pady=6)
        gh.bind("<Enter>", lambda _: gh.config(fg=COLORS["accent2"]))
        gh.bind("<Leave>", lambda _: gh.config(fg=COLORS["muted"]))
        gh.bind("<Button-1>", lambda _: webbrowser.open(
            "https://github.com/Zuptex/BDOLauncher"))

    def _card(self, parent):
        frame = tk.Frame(parent, bg=COLORS["panel"], highlightthickness=1,
                         highlightbackground=COLORS["border"])
        return frame

    def _section(self, parent, title):
        row = tk.Frame(parent, bg=COLORS["bg"])
        row.pack(fill="x", pady=(4, 6))
        tk.Frame(row, bg=COLORS["accent"], width=3, height=14).pack(side="left", padx=(0, 8))
        tk.Label(row, text=title.upper(), fg=COLORS["text"],
                 bg=COLORS["bg"], font=FONT_HEADER).pack(side="left")

    # ── PROFILES ─────────────────────────────────────────────────────────────

    def _scan_profiles_dir(self):
        """Auto-register any .nip files in the profiles/ folder not already in config."""
        if not PROFILES_DIR.exists():
            return
        profiles = self.cfg.get("profiles", {})
        hidden_files = set(self.cfg.get("hidden_profile_files", []) or [])
        known_paths = {Path(p).resolve() for p in profiles.values()}
        added = []
        for nip in sorted(PROFILES_DIR.glob("*.nip")):
            if nip.name in hidden_files:
                continue
            if nip.resolve() not in known_paths:
                # Use filename without extension as the display name
                name = nip.stem
                # Avoid name collisions
                unique_name = name
                i = 2
                while unique_name in profiles:
                    unique_name = f"{name} ({i})"
                    i += 1
                profiles[unique_name] = str(nip)
                added.append(unique_name)
        if added:
            self.cfg.set("profiles", profiles)
            self.cfg.save()

    def _refresh_profiles(self):
        for w in self.profile_frame.winfo_children():
            w.destroy()

        profiles = self.cfg.get("profiles", {})
        if not profiles:
            tk.Label(self.profile_frame, text="No profiles found. Add one above.",
                     fg=COLORS["muted"], bg=COLORS["panel"],
                     font=FONT_SMALL).pack(pady=8)
        else:
            # restore last selection if possible
            saved = (self.cfg.get("selected_profile", "") or "").strip()
            if saved and saved in profiles:
                self.selected_profile.set(saved)
                self.selected_label.config(text=saved)
            for name, path in profiles.items():
                is_active = (name.upper() == (self.active_mode or "").upper())
                is_selected = (name == self.selected_profile.get())
                ProfileRow(self.profile_frame, name, path,
                           on_apply=self._apply_profile,
                           on_delete=self._delete_profile,
                           on_select=self._select_profile,
                           is_active=is_active,
                           is_selected=is_selected)

        # auto-select first if nothing selected
        if not self.selected_profile.get() and profiles:
            first = next(iter(profiles))
            self._select_profile(first, refresh=False)

    def _select_profile(self, name: str, refresh: bool = True):
        """Set the currently selected profile (used for Launch / Apply)."""
        name = (name or "").strip()
        if not name:
            return
        self.selected_profile.set(name)
        self.selected_label.config(text=name)
        self.cfg.set("selected_profile", name)
        self.cfg.save()
        if refresh:
            self._refresh_profiles()

    def _add_profile(self):
        win = tk.Toplevel(self)
        win.title("Add Profile")
        win.configure(bg=COLORS["bg"])
        win.geometry("480x200")
        win.resizable(False, False)
        win.grab_set()

        shell = tk.Frame(win, bg=COLORS["panel"], highlightthickness=1,
                         highlightbackground=COLORS["border"])
        shell.pack(fill="both", expand=True, padx=16, pady=16)

        tk.Label(shell, text="Add Profile", fg=COLORS["text"],
                 bg=COLORS["panel"], font=FONT_HEADER).grid(row=0, column=0, columnspan=3,
                                                            padx=14, pady=(14, 10), sticky="w")

        tk.Label(shell, text="Name", fg=COLORS["muted"],
                 bg=COLORS["panel"], font=FONT_SMALL).grid(row=1, column=0, padx=14, pady=6, sticky="w")
        name_var = tk.StringVar()
        tk.Entry(shell, textvariable=name_var, bg=COLORS["input_bg"],
                 fg=COLORS["text"], insertbackground=COLORS["text"],
                 font=FONT_BODY, relief="flat", width=32).grid(row=1, column=1, columnspan=2, padx=8, sticky="w")

        tk.Label(shell, text=".nip file", fg=COLORS["muted"],
                 bg=COLORS["panel"], font=FONT_SMALL).grid(row=2, column=0, padx=14, pady=6, sticky="w")
        path_var = tk.StringVar()
        tk.Entry(shell, textvariable=path_var, bg=COLORS["input_bg"],
                 fg=COLORS["text"], insertbackground=COLORS["text"],
                 font=FONT_SMALL, relief="flat", width=32).grid(row=2, column=1, padx=8, sticky="w")

        def browse():
            f = filedialog.askopenfilename(
                title="Select .nip profile",
                filetypes=[("NIP Profile", "*.nip"), ("All Files", "*.*")]
            )
            if f:
                path_var.set(f)

        tk.Button(shell, text="Browse", command=browse,
                  bg=COLORS["panel_alt"], fg=COLORS["text"],
                  font=FONT_SMALL, relief="flat", cursor="hand2",
                  padx=10).grid(row=2, column=2, padx=4)

        def save():
            n = name_var.get().strip()
            p = path_var.get().strip()
            if not n or not p:
                messagebox.showerror("Error", "Name and path required.", parent=win)
                return
            src = Path(p)
            if not src.exists():
                messagebox.showerror("Error", "Profile file not found.", parent=win)
                return

            # Copy into profiles dir
            dest = PROFILES_DIR / src.name
            PROFILES_DIR.mkdir(exist_ok=True)
            try:
                # If the user selected a file already inside profiles/, avoid same-file copy.
                if src.resolve() != dest.resolve():
                    shutil.copy2(src, dest)
            except Exception as e:
                messagebox.showerror("Error", f"Could not save profile file:\n{e}", parent=win)
                return

            profiles = self.cfg.get("profiles", {})
            profiles[n] = str(dest)
            self.cfg.set("profiles", profiles)
            # If the user is re-adding a previously hidden managed file, unhide it.
            hidden = set(self.cfg.get("hidden_profile_files", []) or [])
            if dest.name in hidden:
                hidden.remove(dest.name)
                self.cfg.set("hidden_profile_files", sorted(hidden))
            self.cfg.save()
            self._refresh_profiles()
            self._log(f"Profile '{n}' added.", "ok")
            win.destroy()

        StyledButton(shell, "Save Profile", save, color=COLORS["green"],
                     width=130, height=34).grid(row=3, column=2, padx=14, pady=16, sticky="e")

    def _delete_profile(self, name):
        if not messagebox.askyesno("Delete Profile", f"Remove profile '{name}'?"):
            return
        profiles = self.cfg.get("profiles", {})
        path = profiles.get(name)
        profiles.pop(name, None)
        self.cfg.set("profiles", profiles)
        # If this profile is a managed file inside profiles/, hide it (do not delete)
        try:
            if path:
                p = Path(path)
                if p.exists():
                    try:
                        in_managed_dir = p.resolve().is_relative_to(PROFILES_DIR.resolve())
                    except Exception:
                        in_managed_dir = p.resolve().parent == PROFILES_DIR.resolve()
                    if in_managed_dir:
                        hidden = set(self.cfg.get("hidden_profile_files", []) or [])
                        hidden.add(p.name)
                        self.cfg.set("hidden_profile_files", sorted(hidden))
        except Exception:
            pass
        self.cfg.save()
        if self.selected_profile.get() == name:
            self.selected_profile.set("")
            self.selected_label.config(text="—")
        self._refresh_profiles()
        self._log(f"Profile '{name}' removed.", "warn")

    def _apply_profile(self, name):
        """Apply a named profile via NPI (no launch)."""
        # Keep "selected" in sync with what the user applies.
        self._select_profile(name)
        profiles = self.cfg.get("profiles", {})
        path = profiles.get(name)
        if not path or not Path(path).exists():
            self._log(f"Profile file missing for '{name}'.", "err")
            return
        self._run_npi(name, path)

    def _apply_selected(self):
        name = self.selected_profile.get()
        if not name:
            self._log("No profile selected.", "warn")
            return
        self._apply_profile(name)

    def _run_npi(self, name, path, on_done=None):
        """Apply an NPI profile in a background thread. Calls on_done() when finished."""
        if not NPI_PATH.exists():
            self._log("nvidiaProfileInspector.exe not found!", "err")
            if on_done:
                on_done(success=False)
            return

        last = self._read_last_mode()
        if last and last.upper() == name.upper():
            self._log(f"{name} already active — skipping import.", "info")
            if on_done:
                on_done(success=True)
            return

        def _worker():
            self._log(f"Applying profile: {name}…", "info")
            try:
                result = subprocess.run(
                    [str(NPI_PATH), "-importProfile", str(path)],
                    timeout=30,
                    creationflags=subprocess.CREATE_NO_WINDOW
                )
                if result.returncode == 0:
                    self._write_last_mode(name)
                    self.active_mode = name
                    self.after(0, lambda: self.active_label.config(
                        text=name, fg=COLORS["accent2"]))
                    self.after(0, self._refresh_profiles)
                    self._log(f"Profile '{name}' applied.", "ok")
                    if on_done:
                        on_done(success=True)
                else:
                    self._log(f"NPI exited with code {result.returncode}.", "err")
                    if on_done:
                        on_done(success=False)
            except subprocess.TimeoutExpired:
                self._log("NPI timed out after 30s — profile may not have applied.", "warn")
                if on_done:
                    on_done(success=True)   # proceed anyway
            except Exception as e:
                self._log(f"NPI error: {e}", "err")
                if on_done:
                    on_done(success=False)

        threading.Thread(target=_worker, daemon=True).start()

    # ── LAUNCH ───────────────────────────────────────────────────────────────

    def _launch(self):
        # Resolve exe path first so we can bail early before touching NPI
        mode = self.launch_mode.get()
        custom = self.custom_exe.get().strip()
        if custom and Path(custom).exists():
            exe = Path(custom)
        elif mode == "steam":
            exe = STEAM_PATH
        else:
            exe = PEARL_PATH

        if not exe.exists():
            self._log(f"Game exe not found: {exe}", "err")
            messagebox.showerror("Not Found",
                                  f"Game launcher not found at:\n{exe}\n\n"
                                  "Set a custom path in Settings.")
            return

        self._save_settings()
        affinity = self.affinity_var.get().strip()

        def do_launch(success=True):
            try:
                affinity_mask = self._parse_affinity_hex(affinity)
            except ValueError as ve:
                self._log(f"Invalid affinity: {ve}", "err")
                messagebox.showerror("Invalid CPU Affinity", str(ve))
                return

            affinity_display = affinity if affinity_mask is not None else "none"
            self._log(f"Launching BDO (affinity={affinity_display})…", "info")
            try:
                work_dir = str(exe.parent)
                args = [str(exe)]
                if mode == "steam":
                    args.append("-steam")

                proc = subprocess.Popen(args, cwd=work_dir)
                if affinity_mask is not None:
                    # Best-effort: process may exit quickly if it fails to start.
                    try:
                        self._set_process_affinity(proc.pid, affinity_mask)
                        self._log(f"Applied CPU affinity mask 0x{affinity_mask:X}.", "ok")
                    except Exception as e:
                        self._log(f"Could not set affinity: {e}", "warn")
                self._log("BDO launched!", "ok")
                # Exit the launcher after a successful spawn.
                self.after(600, self.destroy)
            except Exception as e:
                self._log(f"Launch error: {e}", "err")
                messagebox.showerror("Launch Failed", f"Could not launch:\n{exe}\n\nError:\n{e}")

        # Apply profile in background, then launch when done
        name = self.selected_profile.get()
        if name:
            profiles = self.cfg.get("profiles", {})
            path = profiles.get(name, "")
            if Path(path).exists():
                last = self._read_last_mode()
                if last and last.upper() == name.upper():
                    # Profile already active, launch immediately
                    threading.Thread(target=do_launch, daemon=True).start()
                else:
                    # Apply profile first, then launch in the on_done callback
                    self._run_npi(name, path, on_done=lambda success: 
                                  threading.Thread(target=do_launch, daemon=True).start())
            else:
                self._log(f"Profile file missing for '{name}', launching anyway.", "warn")
                threading.Thread(target=do_launch, daemon=True).start()
        else:
            threading.Thread(target=do_launch, daemon=True).start()

    # ── SETTINGS ─────────────────────────────────────────────────────────────

    def _save_settings(self):
        self.cfg.set("launch_mode", self.launch_mode.get())
        self.cfg.set("affinity",    self.affinity_var.get().strip())
        self.cfg.set("auto_update", self.auto_update.get())
        self.cfg.set("custom_exe",  self.custom_exe.get().strip())
        self.cfg.save()

    def _browse_exe(self):
        f = filedialog.askopenfilename(
            title="Select BDO Launcher exe",
            filetypes=[("Executable", "*.exe"), ("All Files", "*.*")]
        )
        if f:
            self.custom_exe.set(f)
            self._save_settings()

    # ── GAME FONT ────────────────────────────────────────────────────────────

    def _get_game_dir(self):
        """Resolve the current BDO install directory the same way _launch() does."""
        custom = self.custom_exe.get().strip()
        if custom and Path(custom).exists():
            return Path(custom).parent
        if self.launch_mode.get() == "steam":
            return STEAM_PATH.parent
        return PEARL_PATH.parent

    def _font_dir(self):
        return self._get_game_dir() / FONT_SUBDIR

    def _pearl_font_path(self):
        return self._font_dir() / FONT_FILENAME

    def _refresh_fonts(self):
        for w in self.font_frame.winfo_children():
            w.destroy()

        fdir = self._font_dir()
        if not fdir.exists():
            tk.Label(self.font_frame, text=f"Font folder not found:\n{fdir}",
                     fg=COLORS["muted"], bg=COLORS["panel"],
                     font=FONT_SMALL, justify="left").pack(pady=8, anchor="w")
            return

        target = self._pearl_font_path()
        if not target.exists():
            row = tk.Frame(self.font_frame, bg=COLORS["panel"])
            row.pack(fill="x", pady=1)
            tk.Label(row, text="pearl.ttf not found in font folder.",
                     fg=COLORS["muted"], bg=COLORS["panel"],
                     font=FONT_SMALL).pack(side="left", padx=(4, 8))
            tk.Button(row, text="Add…", command=lambda: self._replace_font(target),
                      bg=COLORS["accent"], fg="white", font=FONT_SMALL,
                      relief="flat", padx=8, cursor="hand2").pack(side="right", padx=4, pady=4)
            return

        backup = target.with_name(target.name + BACKUP_SUFFIX)
        FontRow(self.font_frame, target, backup.exists(),
                on_replace=self._replace_font, on_restore=self._restore_font)

    def _open_font_folder(self):
        fdir = self._font_dir()
        if not fdir.exists():
            messagebox.showerror("Not Found", f"Font folder not found:\n{fdir}")
            return
        os.startfile(str(fdir))

    def _replace_font(self, target: Path):
        f = filedialog.askopenfilename(
            title="Select replacement font (will be installed as pearl.ttf)",
            filetypes=[("Font files", "*.ttf *.otf"), ("All Files", "*.*")]
        )
        if not f:
            return
        src = Path(f)
        backup = target.with_name(target.name + BACKUP_SUFFIX)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists() and not backup.exists():
                shutil.copy2(target, backup)
            shutil.copy2(src, target)
        except Exception as e:
            self._log(f"Font replace failed: {e}", "err")
            messagebox.showerror("Error", f"Could not replace font:\n{e}")
            return
        self._log(f"pearl.ttf replaced with '{src.name}'.", "ok")
        self._refresh_fonts()

    def _restore_font(self, target: Path):
        backup = target.with_name(target.name + BACKUP_SUFFIX)
        if not backup.exists():
            self._log("No backup found for pearl.ttf.", "warn")
            return
        try:
            shutil.copy2(backup, target)
        except Exception as e:
            self._log(f"Font restore failed: {e}", "err")
            messagebox.showerror("Error", f"Could not restore font:\n{e}")
            return
        self._log("pearl.ttf restored to original.", "ok")
        self._refresh_fonts()

    # ── UPDATES ──────────────────────────────────────────────────────────────

    def _check_updates_bg(self):
        if not self.cfg.get("auto_update", True):
            return
        def _check():
            result = check_for_updates()
            if result:
                self.after(0, lambda: self._prompt_update(result))
        threading.Thread(target=_check, daemon=True).start()

    def _check_updates_manual(self):
        self._log("Checking for updates…", "info")
        def _check():
            result = check_for_updates()
            if result:
                self.after(0, lambda: self._prompt_update(result))
            else:
                self.after(0, lambda: self._log("You are on the latest version.", "ok"))
        threading.Thread(target=_check, daemon=True).start()

    def _prompt_update(self, info):
        answer = messagebox.askyesno(
            "Update Available",
            f"Version {info['version']} is available!\n\n"
            f"Changes:\n{info['notes']}\n\n"
            "Open the releases page to download?"
        )
        if answer:
            webbrowser.open(info["url"])

    # ── HELPERS ──────────────────────────────────────────────────────────────

    def _read_last_mode(self):
        if LAST_MODE.exists():
            return LAST_MODE.read_text().strip()
        return None

    def _write_last_mode(self, name):
        LAST_MODE.write_text(name)

    def _log(self, msg, tag="info"):
        self.log_box.config(state="normal")
        ts = time.strftime("%H:%M:%S")
        self.log_box.insert("end", f"[{ts}] {msg}\n", tag)
        self.log_box.see("end")
        self.log_box.config(state="disabled")


if __name__ == "__main__":
    app = App()
    app.mainloop()
