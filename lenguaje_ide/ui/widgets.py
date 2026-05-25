"""Widgets reutilizables: scroll vertical, botones con hover y tabs estilo VS Code."""
from __future__ import annotations

import tkinter as tk
from typing import Callable

from .theme import COLORS, ICON_FONT, UI_BOLD_SMALL, UI_REGULAR, UI_SMALL, UI_TINY


# ----------------------------------------------------------------------------
# Pill / badge sencillo (compat con código previo)
# ----------------------------------------------------------------------------

def pill(master, text: str, fg: str | None = None, bg: str | None = None, border: str | None = None):
    return tk.Label(
        master,
        text=text,
        bg=bg or COLORS["panel_bg"],
        fg=fg or COLORS["text"],
        font=UI_TINY,
        padx=10,
        pady=4,
        bd=0,
        highlightthickness=0,
    )


# ----------------------------------------------------------------------------
# Frame con scroll vertical (heredado del código anterior)
# ----------------------------------------------------------------------------

def _dispatch_mousewheel(event):
    """Handler global de rueda: enruta al VerticalScrolledFrame bajo el cursor.

    ``bind_all`` se asocia al bindtag "all", de modo que sólo puede haber UN
    callback registrado a la vez. Antes, cada instancia de
    ``VerticalScrolledFrame`` reinstalaba su propio handler en ``__init__`` y
    sobrescribía a las anteriores. Cuando se cerraba un diálogo, el callback
    quedaba apuntando a un canvas ya destruido y la rueda dejaba de funcionar
    sobre el panel de problemas, el explorador, etc.

    Esta función se registra UNA sola vez (gobernado por la bandera
    ``VerticalScrolledFrame._global_wheel_installed``). En cada evento sube por
    la cadena de ``master`` hasta encontrar un ``VerticalScrolledFrame`` y
    delega el scroll a ese canvas en concreto.
    """
    try:
        widget = event.widget.winfo_containing(event.x_root, event.y_root)
    except (tk.TclError, AttributeError):
        widget = None
    # Fallback: si winfo_containing no encuentra nada (cursor fuera del
    # display, headless tests, etc.) usamos directamente event.widget.
    if widget is None:
        widget = event.widget
    while widget is not None:
        if isinstance(widget, VerticalScrolledFrame):
            try:
                widget.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except tk.TclError:
                pass  # canvas destruido entre eventos; ignorar
            return
        widget = getattr(widget, "master", None)


class VerticalScrolledFrame(tk.Frame):
    # Bandera de clase: la instalación del dispatcher global es idempotente.
    _global_wheel_installed = False

    def __init__(self, master, bg: str, **kwargs):
        super().__init__(master, bg=bg, **kwargs)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.scrollbar = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.inner.bind(
            "<Configure>", lambda event: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        self.window_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.bind("<Configure>", self._resize_inner)
        # Instala el dispatcher global UNA vez en todo el intérprete Tk.
        if not VerticalScrolledFrame._global_wheel_installed:
            VerticalScrolledFrame._global_wheel_installed = True
            self.bind_all("<MouseWheel>", _dispatch_mousewheel)

    def _resize_inner(self, event):
        self.canvas.itemconfigure(self.window_id, width=event.width)

    def scroll_to_top(self):
        self.canvas.yview_moveto(0)


# ----------------------------------------------------------------------------
# Botón con hover (Frame+Label en lugar de tk.Button) — control total del estilo
# ----------------------------------------------------------------------------

class HoverButton(tk.Frame):
    """Botón rectangular con tres estados (normal/hover/pressed) y look plano."""

    def __init__(
        self,
        master,
        text: str,
        command: Callable[[], None] | None = None,
        *,
        bg: str | None = None,
        fg: str | None = None,
        hover_bg: str | None = None,
        font=UI_REGULAR,
        padx: int = 12,
        pady: int = 6,
        anchor: str = "center",
        cursor: str = "hand2",
    ):
        self._bg = bg or COLORS["panel_bg"]
        self._hover_bg = hover_bg or COLORS["hover_bg"]
        super().__init__(master, bg=self._bg, bd=0, highlightthickness=0)
        self._command = command
        self.label = tk.Label(
            self,
            text=text,
            bg=self._bg,
            fg=fg or COLORS["text"],
            font=font,
            padx=padx,
            pady=pady,
            anchor=anchor,
            cursor=cursor,
        )
        self.label.pack(fill="both", expand=True)
        for widget in (self, self.label):
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)
            widget.bind("<Button-1>", self._on_click)

    def _on_enter(self, _event=None):
        self.configure(bg=self._hover_bg)
        self.label.configure(bg=self._hover_bg)

    def _on_leave(self, _event=None):
        self.configure(bg=self._bg)
        self.label.configure(bg=self._bg)

    def _on_click(self, _event=None):
        if self._command is not None:
            self._command()

    def set_text(self, text: str):
        self.label.configure(text=text)


class PrimaryButton(HoverButton):
    """Botón de acción principal (color de acento)."""

    def __init__(self, master, text: str, command=None, **kwargs):
        super().__init__(
            master,
            text=text,
            command=command,
            bg=kwargs.pop("bg", COLORS["accent"]),
            hover_bg=kwargs.pop("hover_bg", COLORS["accent_hover"]),
            fg=kwargs.pop("fg", "#ffffff"),
            font=kwargs.pop("font", UI_BOLD_SMALL),
            padx=kwargs.pop("padx", 14),
            pady=kwargs.pop("pady", 6),
            **kwargs,
        )


class GhostButton(HoverButton):
    """Botón discreto con borde implícito (sin fill cuando no hay hover)."""

    def __init__(self, master, text: str, command=None, *, parent_bg: str | None = None, **kwargs):
        bg = parent_bg or COLORS["title_bg"]
        super().__init__(
            master,
            text=text,
            command=command,
            bg=kwargs.pop("bg", bg),
            hover_bg=kwargs.pop("hover_bg", COLORS["hover_bg"]),
            fg=kwargs.pop("fg", COLORS["text"]),
            font=kwargs.pop("font", UI_SMALL),
            padx=kwargs.pop("padx", 12),
            pady=kwargs.pop("pady", 6),
            **kwargs,
        )


# ----------------------------------------------------------------------------
# Activity bar — barra vertical de íconos al estilo VS Code
# ----------------------------------------------------------------------------

class IconButton(tk.Frame):
    """Botón cuadrado con un emoji/símbolo grande, opcional indicador de selección."""

    def __init__(
        self,
        master,
        icon: str,
        command: Callable[[], None] | None = None,
        *,
        tooltip: str = "",
        size: int = 48,
    ):
        super().__init__(master, bg=COLORS["activity_bg"], width=size, height=size, bd=0, highlightthickness=0)
        self.grid_propagate(False)
        self.pack_propagate(False)
        self._command = command
        self._selected = False
        self._tooltip = tooltip

        # Indicador izquierdo (barra blanca) que aparece cuando está seleccionado.
        self._indicator = tk.Frame(self, bg=COLORS["activity_bg"], width=2)
        self._indicator.pack(side="left", fill="y")
        self.label = tk.Label(
            self,
            text=icon,
            bg=COLORS["activity_bg"],
            fg=COLORS["text_muted"],
            font=ICON_FONT,
            cursor="hand2",
        )
        self.label.pack(fill="both", expand=True)
        for widget in (self, self.label):
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)
            widget.bind("<Button-1>", self._on_click)

    def _on_enter(self, _event=None):
        if not self._selected:
            self.label.configure(fg=COLORS["text_strong"])

    def _on_leave(self, _event=None):
        if not self._selected:
            self.label.configure(fg=COLORS["text_muted"])

    def _on_click(self, _event=None):
        if self._command is not None:
            self._command()

    def set_selected(self, selected: bool):
        self._selected = selected
        self.label.configure(fg=COLORS["text_strong"] if selected else COLORS["text_muted"])
        self._indicator.configure(bg=COLORS["text_strong"] if selected else COLORS["activity_bg"])


# ----------------------------------------------------------------------------
# Editor tabs — pestañas tipo VS Code
# ----------------------------------------------------------------------------

class EditorTab(tk.Frame):
    def __init__(
        self,
        master,
        text: str,
        on_select: Callable[[], None],
        on_close: Callable[[], None] | None = None,
        *,
        active: bool = False,
    ):
        super().__init__(master, bd=0, highlightthickness=0)
        self._on_select = on_select
        self._on_close = on_close
        self._active = active

        self.label = tk.Label(self, text=text, font=UI_SMALL, padx=12, pady=6, cursor="hand2")
        self.label.pack(side="left")

        self.close_btn = None
        if on_close is not None:
            self.close_btn = tk.Label(
                self, text="×", font=("Segoe UI", 12, "bold"),
                padx=6, pady=2, cursor="hand2",
            )
            self.close_btn.pack(side="left", padx=(0, 6))
            self.close_btn.bind("<Enter>", self._close_enter)
            self.close_btn.bind("<Leave>", self._close_leave)
            self.close_btn.bind("<Button-1>", self._close_click)

        for widget in (self, self.label):
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)
            widget.bind("<Button-1>", self._on_click_select)

        # Línea inferior que aparece debajo de la tab activa.
        self._underline = tk.Frame(self, height=1, bd=0, highlightthickness=0)
        self._underline.pack(side="bottom", fill="x")

        self._apply_state()

    def _apply_state(self):
        bg = COLORS["tab_active_bg"] if self._active else COLORS["tab_bg"]
        fg = COLORS["text_strong"] if self._active else COLORS["text_muted"]
        self.configure(bg=bg)
        self.label.configure(bg=bg, fg=fg)
        if self.close_btn is not None:
            self.close_btn.configure(bg=bg, fg=COLORS["text_muted"])
        self._underline.configure(bg=COLORS["accent"] if self._active else bg)

    def _on_enter(self, _event=None):
        if not self._active:
            hover = COLORS["hover_bg"]
            self.configure(bg=hover)
            self.label.configure(bg=hover, fg=COLORS["text"])
            if self.close_btn is not None:
                self.close_btn.configure(bg=hover)

    def _on_leave(self, _event=None):
        self._apply_state()

    def _on_click_select(self, _event=None):
        self._on_select()

    def _close_enter(self, _event=None):
        self.close_btn.configure(bg=COLORS["selection_bg"], fg=COLORS["text_strong"])

    def _close_leave(self, _event=None):
        bg = COLORS["tab_active_bg"] if self._active else COLORS["tab_bg"]
        self.close_btn.configure(bg=bg, fg=COLORS["text_muted"])

    def _close_click(self, _event=None):
        if self._on_close is not None:
            self._on_close()
        return "break"  # evita que dispare el select


# ----------------------------------------------------------------------------
# Sección con encabezado tipo "EXPLORER", "PROBLEMS"
# ----------------------------------------------------------------------------

class SectionHeader(tk.Frame):
    def __init__(self, master, title: str, *, bg: str | None = None, action_text: str = "", on_action=None):
        background = bg or COLORS["panel_bg"]
        super().__init__(master, bg=background, bd=0, highlightthickness=0)
        tk.Label(
            self, text=title.upper(), bg=background, fg=COLORS["text_muted"],
            font=("Segoe UI", 9, "bold"), padx=12, pady=8, anchor="w",
        ).pack(side="left", fill="x", expand=True)
        if action_text and on_action is not None:
            HoverButton(
                self, action_text, command=on_action,
                bg=background, hover_bg=COLORS["hover_bg"],
                fg=COLORS["text_muted"], font=UI_TINY, padx=6, pady=2,
            ).pack(side="right", padx=4)
