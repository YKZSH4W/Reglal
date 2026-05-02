"""Pantalla de bienvenida estilo "Get started" de VS Code."""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox
from typing import TYPE_CHECKING

from .theme import (
    COLORS,
    UI_BOLD,
    UI_BOLD_LARGE,
    UI_BOLD_MEDIUM,
    UI_HERO,
    UI_LARGE,
    UI_REGULAR,
    UI_SMALL,
    UI_TINY,
)
from .widgets import HoverButton, PrimaryButton, VerticalScrolledFrame

if TYPE_CHECKING:
    from .app import LenguajeIDEApp


class HomePage(tk.Frame):
    def __init__(self, master, controller: "LenguajeIDEApp"):
        super().__init__(master, bg=COLORS["editor_bg"])
        self.controller = controller
        self.scroller = VerticalScrolledFrame(self, bg=COLORS["editor_bg"])
        self.scroller.pack(fill="both", expand=True)
        self.build()

    # ----------------------------------------------------------------------------
    # Construcción
    # ----------------------------------------------------------------------------

    def build(self):
        shell = tk.Frame(self.scroller.inner, bg=COLORS["editor_bg"])
        shell.pack(fill="both", expand=True, padx=48, pady=36)

        self._build_topbar(shell)
        self._build_hero(shell)
        self._build_quick_actions(shell)
        self._build_features(shell)
        self._build_languages(shell)
        self._build_footer(shell)

    def _build_topbar(self, master):
        bar = tk.Frame(master, bg=COLORS["editor_bg"])
        bar.pack(fill="x", pady=(0, 28))

        brand = tk.Frame(bar, bg=COLORS["editor_bg"])
        brand.pack(side="left")
        tk.Label(
            brand, text="L/E", bg=COLORS["editor_bg"], fg=COLORS["accent"],
            font=("Segoe UI", 22, "bold"),
        ).pack(side="left", padx=(0, 12))
        text_block = tk.Frame(brand, bg=COLORS["editor_bg"])
        text_block.pack(side="left")
        tk.Label(
            text_block, text="Lenguaje IDE",
            bg=COLORS["editor_bg"], fg=COLORS["text_strong"], font=UI_BOLD_LARGE,
        ).pack(anchor="w")
        tk.Label(
            text_block, text="Detector de malas prácticas con DSL ReglaL",
            bg=COLORS["editor_bg"], fg=COLORS["text_muted"], font=UI_SMALL,
        ).pack(anchor="w")

        right = tk.Frame(bar, bg=COLORS["editor_bg"])
        right.pack(side="right")
        self._chip(right, "v1.0 · Python + Tkinter").pack(side="right")

    def _build_hero(self, master):
        hero = tk.Frame(master, bg=COLORS["editor_bg"])
        hero.pack(fill="x", pady=(0, 36))
        hero.grid_columnconfigure(0, weight=3)
        hero.grid_columnconfigure(1, weight=2)

        copy = tk.Frame(hero, bg=COLORS["editor_bg"])
        copy.grid(row=0, column=0, sticky="nsew", padx=(0, 28))

        self._chip(copy, "Diseño UX · análisis estático multi‑lenguaje", accent=True).pack(anchor="w", pady=(0, 18))

        tk.Label(
            copy, text="Escribe código.\nDetecta malas prácticas.\nDefine tus propias reglas.",
            bg=COLORS["editor_bg"], fg=COLORS["text_strong"], font=UI_HERO, justify="left",
        ).pack(anchor="w")

        description = (
            "Lenguaje IDE inspecciona tu código en tiempo real. Soporta JavaScript, "
            "Python, Java, C++, TypeScript y un mini‑lenguaje propio (ReglaL) para "
            "declarar reglas legibles."
        )
        tk.Label(
            copy, text=description, bg=COLORS["editor_bg"], fg=COLORS["text"],
            font=UI_REGULAR, justify="left", wraplength=560,
        ).pack(anchor="w", pady=(20, 24))

        cta = tk.Frame(copy, bg=COLORS["editor_bg"])
        cta.pack(anchor="w")
        PrimaryButton(
            cta, "Comenzar a programar →",
            command=self.controller.show_editor,
            padx=20, pady=10, font=UI_BOLD,
        ).pack(side="left", padx=(0, 10))
        HoverButton(
            cta, "Ver lenguajes",
            command=lambda: messagebox.showinfo(
                "Lenguajes soportados",
                "JavaScript\nPython\nJava\nC++\nTypeScript\nReglaL",
            ),
            bg=COLORS["panel_bg"], hover_bg=COLORS["hover_bg"],
            fg=COLORS["text"], padx=18, pady=10, font=UI_BOLD,
        ).pack(side="left")

        self._build_preview_card(hero)

    def _build_preview_card(self, hero):
        card = tk.Frame(hero, bg=COLORS["panel_bg"], bd=0, highlightthickness=1, highlightbackground=COLORS["border"])
        card.grid(row=0, column=1, sticky="nsew")

        chrome = tk.Frame(card, bg=COLORS["title_bg"], height=30)
        chrome.pack(fill="x")
        chrome.pack_propagate(False)
        for color in (COLORS["error"], COLORS["warn"], COLORS["ok"]):
            tk.Label(chrome, text="●", bg=COLORS["title_bg"], fg=color, font=UI_SMALL, padx=2).pack(side="left", padx=(8, 0))
        tk.Label(chrome, text="main.js", bg=COLORS["title_bg"], fg=COLORS["text_muted"], font=UI_TINY).pack(side="right", padx=10)

        body = tk.Frame(card, bg=COLORS["editor_bg"])
        body.pack(fill="both", expand=True)

        gutter = tk.Frame(body, bg=COLORS["editor_bg"])
        gutter.pack(side="left", fill="y", padx=(8, 0))
        for n in range(1, 9):
            tk.Label(gutter, text=str(n), bg=COLORS["editor_bg"], fg=COLORS["text_dim"], font=("Consolas", 10)).pack(anchor="e", padx=4)

        code = tk.Label(
            body, justify="left", anchor="nw",
            text=(
                "var total = 0;\n"
                "function foo(user) {\n"
                "  console.log(\"debug\");\n"
                "  if (user == null) {\n"
                "    eval(\"total++\");\n"
                "  }\n"
                "  return total;\n"
                "}"
            ),
            bg=COLORS["editor_bg"], fg=COLORS["text"], font=("Consolas", 11),
            padx=10, pady=8,
        )
        code.pack(side="left", fill="both", expand=True)

        problems = tk.Frame(card, bg=COLORS["panel_bg"])
        problems.pack(fill="x", padx=10, pady=(6, 10))
        for text, color in [
            ("⚠  Evita usar var", COLORS["warn"]),
            ("ⓘ  Quita console.log de producción", COLORS["info"]),
            ("⊗  Nunca uses eval()", COLORS["error"]),
        ]:
            row = tk.Frame(problems, bg=COLORS["panel_bg"])
            row.pack(fill="x", pady=2)
            tk.Label(
                row, text=text, bg=COLORS["panel_bg"], fg=color, font=UI_TINY, anchor="w",
            ).pack(fill="x", padx=4)

    def _build_quick_actions(self, master):
        section = tk.Frame(master, bg=COLORS["editor_bg"])
        section.pack(fill="x", pady=(0, 32))

        tk.Label(
            section, text="Empezar rápido",
            bg=COLORS["editor_bg"], fg=COLORS["text_strong"], font=UI_BOLD_MEDIUM,
        ).pack(anchor="w", pady=(0, 12))

        grid = tk.Frame(section, bg=COLORS["editor_bg"])
        grid.pack(fill="x")
        for col, (icon, title, subtitle, command) in enumerate([
            ("📂", "Abrir editor", "Workspace con archivos de ejemplo", self.controller.show_editor),
            ("📐", "Editor de reglas", "Crea o ajusta reglas ReglaL", self._open_rules),
            ("📊", "Reporte del proyecto", "Conteo, plan y exportación", self._open_report),
        ]):
            self._action_card(grid, icon, title, subtitle, command).grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 12, 0))
            grid.grid_columnconfigure(col, weight=1)

    def _action_card(self, master, icon, title, subtitle, command):
        card = tk.Frame(master, bg=COLORS["panel_bg"], bd=0, highlightthickness=1, highlightbackground=COLORS["border"])
        inner = tk.Frame(card, bg=COLORS["panel_bg"], padx=16, pady=14)
        inner.pack(fill="both", expand=True)
        head = tk.Frame(inner, bg=COLORS["panel_bg"])
        head.pack(fill="x")
        tk.Label(head, text=icon, bg=COLORS["panel_bg"], fg=COLORS["accent"], font=("Segoe UI", 18)).pack(side="left", padx=(0, 10))
        tk.Label(head, text=title, bg=COLORS["panel_bg"], fg=COLORS["text_strong"], font=UI_BOLD).pack(side="left", anchor="w")
        tk.Label(
            inner, text=subtitle, bg=COLORS["panel_bg"], fg=COLORS["text_muted"],
            font=UI_TINY, justify="left", wraplength=240, anchor="w",
        ).pack(anchor="w", pady=(8, 0))

        def hover(_event, on):
            bg = COLORS["hover_bg"] if on else COLORS["panel_bg"]
            for widget in (card, inner, head, *head.winfo_children(), *inner.winfo_children()):
                try:
                    widget.configure(bg=bg)
                except tk.TclError:
                    pass
        for widget in (card, inner, head, *head.winfo_children(), *inner.winfo_children()):
            widget.bind("<Enter>", lambda e: hover(e, True))
            widget.bind("<Leave>", lambda e: hover(e, False))
            widget.bind("<Button-1>", lambda _e, c=command: c())
        card.configure(cursor="hand2")
        return card

    def _build_features(self, master):
        section = tk.Frame(master, bg=COLORS["editor_bg"])
        section.pack(fill="x", pady=(0, 32))

        tk.Label(
            section, text="¿Qué hace este IDE?",
            bg=COLORS["editor_bg"], fg=COLORS["text_strong"], font=UI_BOLD_MEDIUM,
        ).pack(anchor="w", pady=(0, 6))
        tk.Label(
            section,
            text=(
                "Combina un mini‑lenguaje declarativo (ReglaL) con heurísticas por lenguaje "
                "para entregar mensajes claros al estudiante y un panel filtrable al docente."
            ),
            bg=COLORS["editor_bg"], fg=COLORS["text_muted"], font=UI_SMALL,
            wraplength=900, justify="left",
        ).pack(anchor="w", pady=(0, 16))

        grid = tk.Frame(section, bg=COLORS["editor_bg"])
        grid.pack(fill="x")
        for col, (icon, title, body) in enumerate([
            ("🧩", "DSL legible",
             "Reglas con palabras clave: nombre, lenguajes, severidad, patrón y mensaje."),
            ("⚡", "Análisis en tiempo real",
             "Cada cambio dispara una nueva pasada con resaltado de severidad."),
            ("🎓", "Modo principiante / avanzado",
             "Mensajes guiados para estudiantes; vista compacta para profesores."),
        ]):
            self._info_card(grid, icon, title, body).grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 12, 0))
            grid.grid_columnconfigure(col, weight=1)

    def _info_card(self, master, icon, title, body):
        card = tk.Frame(master, bg=COLORS["panel_bg"], bd=0, highlightthickness=1, highlightbackground=COLORS["border"])
        inner = tk.Frame(card, bg=COLORS["panel_bg"], padx=16, pady=16)
        inner.pack(fill="both", expand=True)
        tk.Label(inner, text=icon, bg=COLORS["panel_bg"], fg=COLORS["accent"], font=("Segoe UI", 22)).pack(anchor="w", pady=(0, 8))
        tk.Label(inner, text=title, bg=COLORS["panel_bg"], fg=COLORS["text_strong"], font=UI_BOLD).pack(anchor="w")
        tk.Label(
            inner, text=body, bg=COLORS["panel_bg"], fg=COLORS["text_muted"],
            font=UI_TINY, justify="left", wraplength=270, anchor="w",
        ).pack(anchor="w", pady=(6, 0))
        return card

    def _build_languages(self, master):
        section = tk.Frame(master, bg=COLORS["editor_bg"])
        section.pack(fill="x", pady=(0, 32))

        tk.Label(
            section, text="Lenguajes soportados",
            bg=COLORS["editor_bg"], fg=COLORS["text_strong"], font=UI_BOLD_MEDIUM,
        ).pack(anchor="w", pady=(0, 12))

        grid = tk.Frame(section, bg=COLORS["editor_bg"])
        grid.pack(fill="x")
        items = [
            ("JS", "JavaScript", "#f7df1e"),
            ("PY", "Python", "#3776ab"),
            ("JV", "Java", "#e76f00"),
            ("C+", "C++", "#9b4f96"),
            ("TS", "TypeScript", "#3178c6"),
            ("RL", "ReglaL", COLORS["accent"]),
        ]
        for col, (badge, name, color) in enumerate(items):
            card = tk.Frame(grid, bg=COLORS["panel_bg"], bd=0, highlightthickness=1, highlightbackground=COLORS["border"])
            card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))
            grid.grid_columnconfigure(col, weight=1)
            inner = tk.Frame(card, bg=COLORS["panel_bg"], padx=12, pady=14)
            inner.pack(fill="both", expand=True)
            badge_lbl = tk.Label(
                inner, text=badge, bg=color, fg="#0b1020",
                font=("Consolas", 11, "bold"), padx=8, pady=2,
            )
            badge_lbl.pack(anchor="w")
            tk.Label(inner, text=name, bg=COLORS["panel_bg"], fg=COLORS["text"], font=UI_SMALL).pack(anchor="w", pady=(6, 0))

    def _build_footer(self, master):
        bar = tk.Frame(master, bg=COLORS["editor_bg"])
        bar.pack(fill="x", pady=(8, 16))
        tk.Label(
            bar, text="Listo para ejecutarse como aplicación de escritorio en Python.",
            bg=COLORS["editor_bg"], fg=COLORS["text_dim"], font=UI_TINY,
        ).pack(anchor="w")

    # ----------------------------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------------------------

    def _chip(self, master, text: str, accent: bool = False):
        bg = COLORS["accent"] if accent else COLORS["panel_bg"]
        fg = "#ffffff" if accent else COLORS["text"]
        return tk.Label(
            master, text=text, bg=bg, fg=fg, font=UI_TINY,
            padx=12, pady=4, bd=0, highlightthickness=0,
        )

    def _open_rules(self):
        # Cambiar al editor y abrir el diálogo de reglas.
        self.controller.show_editor()
        self.after(80, self.controller.editor_page.open_rules_editor)

    def _open_report(self):
        self.controller.show_editor()
        self.after(80, self.controller.editor_page.open_report)

    def on_show(self):
        self.scroller.scroll_to_top()
