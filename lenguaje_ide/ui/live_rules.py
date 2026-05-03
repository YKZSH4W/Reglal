"""Panel inferior tipo VS Code para escribir reglas ReglaL mientras se edita código.

El usuario escribe reglas en sintaxis DSL en este panel; tras un breve debounce
se valida la sintaxis y, si todo es correcto, las reglas se aplican al
workspace al instante (`on_apply` recibe el texto serializado completo).

Este panel mantiene un acoplamiento débil con el editor:
- ``set_content`` permite refrescarlo desde una fuente externa (p. ej. cuando
  se modifican reglas desde el diálogo CRUD o se guarda ``reglas.rgl`` desde una
  pestaña). El refresh suprime el ciclo de modificación para no relanzar
  ``on_apply``.
- ``on_apply`` se invoca tras cada validación exitosa derivada de un cambio
  hecho POR EL USUARIO en el propio panel.
"""
from __future__ import annotations

import tkinter as tk
from typing import Callable

from ..reglal import compile_rules, parse
from .theme import (
    CODE_FONT,
    COLORS,
    GUTTER_FONT,
    UI_BOLD_SMALL,
    UI_TINY,
)
from .widgets import HoverButton


class LiveRulesPanel(tk.Frame):
    """Editor compacto para escribir reglas ReglaL en vivo."""

    _DEBOUNCE_MS = 400

    def __init__(
        self,
        master,
        *,
        on_apply: Callable[[str], None],
        on_toggle: Callable[[], None] | None = None,
    ):
        super().__init__(master, bg=COLORS["panel_bg"], bd=0, highlightthickness=0)
        self._on_apply = on_apply
        self._on_toggle = on_toggle
        self._validate_after_id: str | None = None
        self._suppress_dirty = False  # bloquea la recursión durante refresh externo
        self._build()

    # ---- construcción ----------------------------------------------------------

    def _build(self):
        # Borde superior — separa visualmente del editor de código de arriba.
        top_border = tk.Frame(self, bg=COLORS["border"], height=1)
        top_border.pack(fill="x", side="top")

        # Header con título, indicador de estado y acciones.
        header = tk.Frame(self, bg=COLORS["title_bg"], height=30)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        title_block = tk.Frame(header, bg=COLORS["title_bg"])
        title_block.pack(side="left", padx=10)
        tk.Label(
            title_block, text="📝", bg=COLORS["title_bg"], fg=COLORS["accent"],
            font=("Segoe UI", 11),
        ).pack(side="left", padx=(0, 6))
        tk.Label(
            title_block, text="REGLAL · REGLAS EN VIVO",
            bg=COLORS["title_bg"], fg=COLORS["text_strong"], font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        tk.Label(
            title_block, text="·  Se aplican al validar",
            bg=COLORS["title_bg"], fg=COLORS["text_muted"], font=UI_TINY,
        ).pack(side="left", padx=(8, 0))

        # Acciones a la derecha: aplicar ahora (manual) y colapsar.
        actions = tk.Frame(header, bg=COLORS["title_bg"])
        actions.pack(side="right", padx=6)
        if self._on_toggle is not None:
            HoverButton(
                actions, "✕", command=self._on_toggle,
                bg=COLORS["title_bg"], hover_bg=COLORS["hover_bg"],
                fg=COLORS["text_muted"], font=("Segoe UI", 10, "bold"),
                padx=8, pady=2,
            ).pack(side="right", padx=(4, 0))
        HoverButton(
            actions, "Aplicar ahora", command=self._apply_now,
            bg=COLORS["title_bg"], hover_bg=COLORS["hover_bg"],
            fg=COLORS["text_muted"], font=UI_TINY, padx=8, pady=2,
        ).pack(side="right", padx=(4, 0))

        self.status_label = tk.Label(
            actions, text="… Esperando", bg=COLORS["title_bg"],
            fg=COLORS["text_muted"], font=UI_BOLD_SMALL, padx=10,
        )
        self.status_label.pack(side="right")

        # Cuerpo: gutter + editor.
        body = tk.Frame(self, bg=COLORS["editor_bg"])
        body.pack(fill="both", expand=True)
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)

        self.line_numbers = tk.Text(
            body, width=4, bg=COLORS["editor_bg"], fg=COLORS["text_dim"],
            font=GUTTER_FONT, padx=8, pady=8, state="disabled", bd=0,
            highlightthickness=0, takefocus=0, wrap="none",
        )
        self.line_numbers.grid(row=0, column=0, sticky="ns")
        self.line_numbers.tag_configure("error", foreground=COLORS["error"])
        self.line_numbers.tag_configure("current", foreground=COLORS["text_strong"])

        self.code_editor = tk.Text(
            body, bg=COLORS["editor_bg"], fg=COLORS["text"],
            insertbackground=COLORS["text_strong"], font=CODE_FONT,
            padx=10, pady=8, bd=0, highlightthickness=0, undo=True, wrap="none",
            tabs=(28,),
            selectbackground="#264f78", selectforeground=COLORS["text_strong"],
        )
        self.code_editor.grid(row=0, column=1, sticky="nsew")

        scroll = tk.Scrollbar(body, orient="vertical", command=self._on_scroll)
        scroll.grid(row=0, column=2, sticky="ns")
        self.code_editor.configure(yscrollcommand=self._on_yscroll)
        self._scroll = scroll

        self.code_editor.bind("<<Modified>>", self._on_modified)
        self.code_editor.bind("<Tab>", self._on_tab)

    # ---- API pública -----------------------------------------------------------

    def set_content(self, text: str):
        """Refresca el contenido desde una fuente externa sin disparar apply."""
        text = text or ""
        if self.code_editor.get("1.0", "end-1c") == text:
            return  # no-op: evita reset de cursor/scroll al sincronizar
        self._suppress_dirty = True
        # Cancela cualquier validación pendiente: este cambio no es del usuario.
        if self._validate_after_id is not None:
            try:
                self.after_cancel(self._validate_after_id)
            except tk.TclError:
                pass
            self._validate_after_id = None
        self.code_editor.delete("1.0", "end")
        self.code_editor.insert("1.0", text)
        self.code_editor.edit_modified(False)
        self._suppress_dirty = False
        self._sync_line_numbers()
        # Actualiza el indicador de estado sin llamar on_apply.
        self._validate(apply_if_valid=False)

    def get_content(self) -> str:
        return self.code_editor.get("1.0", "end-1c")

    # ---- handlers --------------------------------------------------------------

    def _on_modified(self, _event=None):
        if self._suppress_dirty:
            self.code_editor.edit_modified(False)
            return
        if not self.code_editor.edit_modified():
            return
        self.code_editor.edit_modified(False)
        self._sync_line_numbers()
        if self._validate_after_id is not None:
            try:
                self.after_cancel(self._validate_after_id)
            except tk.TclError:
                pass
        self.status_label.configure(text="… Validando", fg=COLORS["text_muted"])
        self._validate_after_id = self.after(self._DEBOUNCE_MS, self._validate_and_apply)

    def _validate_and_apply(self):
        self._validate_after_id = None
        self._validate(apply_if_valid=True)

    def _apply_now(self):
        if self._validate_after_id is not None:
            try:
                self.after_cancel(self._validate_after_id)
            except tk.TclError:
                pass
            self._validate_after_id = None
        self._validate(apply_if_valid=True)

    def _on_tab(self, _event):
        # Alinea con el estilo de reglas.rgl (2 espacios) en lugar de tab.
        self.code_editor.insert("insert", "  ")
        return "break"

    # ---- validación ------------------------------------------------------------

    def _validate(self, *, apply_if_valid: bool):
        text = self.code_editor.get("1.0", "end-1c")
        self._clear_error_marks()
        if not text.strip():
            self.status_label.configure(text="… Sin reglas", fg=COLORS["text_muted"])
            return

        result = parse(text)
        if result.errors:
            err = result.errors[0]
            self._mark_error_lines([e.line for e in result.errors])
            extra = f" (+{len(result.errors) - 1})" if len(result.errors) > 1 else ""
            self.status_label.configure(
                text=f"⊗ L{err.line}:C{err.column} {err.message}{extra}",
                fg=COLORS["error"],
            )
            return

        compiled = compile_rules(text)
        if compiled.errors:
            err = compiled.errors[0]
            self._mark_error_lines([e.line for e in compiled.errors])
            self.status_label.configure(
                text=f"⊗ L{err.line} {err.message}",
                fg=COLORS["error"],
            )
            return

        count = len(compiled.rules)
        verb = "aplicada" if apply_if_valid else "cargada"
        self.status_label.configure(
            text=f"✓ {count} regla{'s' if count != 1 else ''} {verb}{'s' if count != 1 else ''}",
            fg=COLORS["ok"],
        )

        if apply_if_valid:
            try:
                self._on_apply(text)
            except Exception as exc:  # noqa: BLE001
                # No debería ocurrir si compile_rules pasó, pero blindamos por si acaso.
                self.status_label.configure(
                    text=f"⊗ Error al aplicar: {exc}", fg=COLORS["error"],
                )

    # ---- gutter ----------------------------------------------------------------

    def _sync_line_numbers(self):
        content = self.code_editor.get("1.0", "end-1c")
        line_count = max(1, len(content.splitlines()) or 1)
        text = "\n".join(str(i) for i in range(1, line_count + 1))
        self.line_numbers.configure(state="normal")
        self.line_numbers.delete("1.0", "end")
        self.line_numbers.insert("1.0", text)
        self.line_numbers.configure(state="disabled")
        self.line_numbers.yview_moveto(self.code_editor.yview()[0])

    def _on_scroll(self, *args):
        self.code_editor.yview(*args)
        self.line_numbers.yview(*args)

    def _on_yscroll(self, *args):
        self._scroll.set(*args)
        self.line_numbers.yview_moveto(args[0])

    def _mark_error_lines(self, lines: list[int]):
        self.line_numbers.configure(state="normal")
        self.line_numbers.tag_remove("error", "1.0", "end")
        for line in lines:
            try:
                self.line_numbers.tag_add("error", f"{line}.0", f"{line}.end")
            except tk.TclError:
                pass
        self.line_numbers.configure(state="disabled")

    def _clear_error_marks(self):
        self.line_numbers.configure(state="normal")
        self.line_numbers.tag_remove("error", "1.0", "end")
        self.line_numbers.configure(state="disabled")
