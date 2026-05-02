"""Aplicación raíz Tk: contiene HomePage y EditorPage, configura el tema ttk."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from ..storage import load_state, save_state
from .editor import EditorPage
from .home import HomePage
from .theme import COLORS, UI_SMALL


class LenguajeIDEApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Lenguaje IDE")
        self.geometry("1480x920")
        self.minsize(1180, 720)
        self.configure(bg=COLORS["editor_bg"])
        self.setup_ttk_style()

        self.files, self.settings = load_state()
        self.current_file_id = self.files[0].id if self.files else ""

        container = tk.Frame(self, bg=COLORS["editor_bg"])
        container.pack(fill="both", expand=True)
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        self.home_page = HomePage(container, self)
        self.editor_page = EditorPage(container, self)
        for frame in (self.home_page, self.editor_page):
            frame.grid(row=0, column=0, sticky="nsew")

        self.show_home()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def setup_ttk_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        # Combobox: superficie oscura, sin borde marcado, foco azul.
        style.configure(
            "TCombobox",
            fieldbackground=COLORS["panel_bg"],
            background=COLORS["panel_bg"],
            foreground=COLORS["text"],
            bordercolor=COLORS["border"],
            arrowcolor=COLORS["text"],
            lightcolor=COLORS["panel_bg"],
            darkcolor=COLORS["panel_bg"],
            selectbackground=COLORS["active_selection_bg"],
            selectforeground=COLORS["text_strong"],
            padding=5,
            relief="flat",
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", COLORS["panel_bg"]), ("focus", COLORS["editor_bg"])],
            foreground=[("readonly", COLORS["text"])],
            bordercolor=[("focus", COLORS["focus_border"])],
            lightcolor=[("focus", COLORS["focus_border"])],
            darkcolor=[("focus", COLORS["focus_border"])],
        )

        # Lista del Combobox cuando se despliega — se aplica vía option_add.
        self.option_add("*TCombobox*Listbox.background", COLORS["panel_bg"])
        self.option_add("*TCombobox*Listbox.foreground", COLORS["text"])
        self.option_add("*TCombobox*Listbox.selectBackground", COLORS["active_selection_bg"])
        self.option_add("*TCombobox*Listbox.selectForeground", COLORS["text_strong"])
        self.option_add("*TCombobox*Listbox.font", UI_SMALL)
        self.option_add("*TCombobox*Listbox.bd", 0)

        # Scrollbar oscura.
        style.configure(
            "TScrollbar",
            background=COLORS["panel_bg"],
            troughcolor=COLORS["editor_bg"],
            bordercolor=COLORS["editor_bg"],
            arrowcolor=COLORS["text_muted"],
            relief="flat",
        )
        style.map(
            "TScrollbar",
            background=[("active", COLORS["hover_bg"])],
            arrowcolor=[("active", COLORS["text_strong"])],
        )

    def show_home(self):
        self.home_page.tkraise()
        self.home_page.on_show()

    def show_editor(self):
        self.editor_page.tkraise()
        self.editor_page.on_show()

    def on_close(self):
        try:
            save_state(self.files, self.settings)
        finally:
            self.destroy()
