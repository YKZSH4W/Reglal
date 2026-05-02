"""Diálogo para crear, editar y eliminar reglas ReglaL desde el IDE."""
from __future__ import annotations

import re
import tkinter as tk
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING, Callable

from ..models import RuleDefinition
from ..reglal import (
    SEVERITIES,
    SUPPORTED_LANGUAGES,
    compile_pattern,
    compile_rules,
    format_rules,
    parse,
)
from .theme import (
    CODE_FONT_SMALL,
    COLORS,
    UI_BOLD,
    UI_BOLD_LARGE,
    UI_BOLD_SMALL,
    UI_REGULAR,
    UI_SMALL,
    UI_TINY,
)
from .widgets import HoverButton, PrimaryButton, VerticalScrolledFrame

if TYPE_CHECKING:
    from .editor import EditorPage


_NAME_REGEX = re.compile(r"^[A-Za-z_][A-Za-z0-9_\-]*$")


class RulesDialog(tk.Toplevel):
    def __init__(self, parent: "EditorPage", current_text: str, on_save: Callable[[str], None]):
        super().__init__(parent)
        self.parent = parent
        self.on_save = on_save
        self.title("Editor de reglas (ReglaL)")
        self.configure(bg=COLORS["panel_bg"])
        self.geometry("1000x660")
        self.minsize(880, 560)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        result = parse(current_text or "")
        self.rules: list[RuleDefinition] = list(result.rules)
        self.initial_parse_errors = list(result.errors)
        self.selected_index: int | None = None
        self._suppress_dirty = False

        self.build()
        if self.rules:
            self.select_rule(0)
        else:
            self.clear_form()
        if self.initial_parse_errors:
            first = self.initial_parse_errors[0]
            self.set_status(
                f"reglas.rgl tenía errores antes de abrir: L{first.line} {first.message}",
                error=True,
            )

    # ---- construcción ----------------------------------------------------------

    def build(self):
        outer = tk.Frame(self, bg=COLORS["panel_bg"], padx=20, pady=18)
        outer.pack(fill="both", expand=True)

        tk.Label(
            outer, text="Editor de reglas (ReglaL)",
            bg=COLORS["panel_bg"], fg=COLORS["text_strong"], font=UI_BOLD_LARGE,
        ).pack(anchor="w")
        tk.Label(
            outer,
            text="Crea, edita y elimina reglas personalizadas. Al guardar se reescribe reglas.rgl.",
            bg=COLORS["panel_bg"], fg=COLORS["text_muted"], font=UI_SMALL,
        ).pack(anchor="w", pady=(4, 16))

        body = tk.Frame(outer, bg=COLORS["panel_bg"])
        body.pack(fill="both", expand=True)
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1, minsize=300)
        body.grid_columnconfigure(1, weight=2, minsize=440)

        self._build_rule_list(body)
        self._build_form(body)

        bottom = tk.Frame(outer, bg=COLORS["panel_bg"])
        bottom.pack(fill="x", pady=(14, 0))
        self.status_label = tk.Label(
            bottom, text="Listo.", bg=COLORS["panel_bg"], fg=COLORS["text_muted"],
            font=UI_TINY, anchor="w", justify="left",
        )
        self.status_label.pack(side="left", fill="x", expand=True)
        HoverButton(
            bottom, "Cancelar", command=self.destroy,
            bg=COLORS["panel_bg"], hover_bg=COLORS["hover_bg"],
            fg=COLORS["text"], font=UI_BOLD, padx=14, pady=8,
        ).pack(side="right", padx=(6, 0))
        PrimaryButton(
            bottom, "Guardar y cerrar", command=self.save_and_close, padx=14, pady=8,
        ).pack(side="right")

    def _build_rule_list(self, master):
        column = tk.Frame(master, bg=COLORS["panel_bg"])
        column.grid(row=0, column=0, sticky="nsew", padx=(0, 14))

        head = tk.Frame(column, bg=COLORS["panel_bg"])
        head.pack(fill="x")
        tk.Label(
            head, text="REGLAS EXISTENTES",
            bg=COLORS["panel_bg"], fg=COLORS["text_muted"], font=("Segoe UI", 9, "bold"),
        ).pack(side="left", pady=(0, 4))
        HoverButton(
            head, "+ Nueva regla", command=self.new_rule,
            bg=COLORS["panel_bg"], hover_bg=COLORS["hover_bg"],
            fg=COLORS["accent"], font=UI_BOLD_SMALL, padx=8, pady=2,
        ).pack(side="right")

        container = tk.Frame(column, bg=COLORS["editor_bg"], bd=0,
                             highlightthickness=1, highlightbackground=COLORS["border"])
        container.pack(fill="both", expand=True, pady=(6, 0))
        self.rule_list_container = VerticalScrolledFrame(container, bg=COLORS["editor_bg"])
        self.rule_list_container.pack(fill="both", expand=True)
        self.render_rule_list()

    def _build_form(self, master):
        column = tk.Frame(
            master, bg=COLORS["editor_bg"], bd=0,
            highlightthickness=1, highlightbackground=COLORS["border"],
        )
        column.grid(row=0, column=1, sticky="nsew")

        inner = tk.Frame(column, bg=COLORS["editor_bg"], padx=18, pady=14)
        inner.pack(fill="both", expand=True)

        tk.Label(
            inner, text="DETALLE DE LA REGLA",
            bg=COLORS["editor_bg"], fg=COLORS["text_muted"], font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 12))

        self.name_var = tk.StringVar()
        self.languages_var = tk.StringVar()
        self.severity_var = tk.StringVar(value="warning")
        self.pattern_var = tk.StringVar()
        self.flags_var = tk.StringVar(value="g")

        self._add_field(inner, "Nombre", self.name_var, hint="Letras, dígitos, _ o -; sin espacios.")
        self._add_field(
            inner, "Lenguajes", self.languages_var,
            hint=f"Separados por coma. Soportados: {', '.join(SUPPORTED_LANGUAGES)}",
        )

        sev_row = tk.Frame(inner, bg=COLORS["editor_bg"])
        sev_row.pack(fill="x", pady=(10, 0))
        tk.Label(
            sev_row, text="Severidad", bg=COLORS["editor_bg"], fg=COLORS["text"], font=UI_SMALL,
        ).pack(side="left")
        ttk.Combobox(
            sev_row, values=sorted(SEVERITIES), state="readonly",
            textvariable=self.severity_var, width=14,
        ).pack(side="left", padx=(12, 0))

        self._add_field(inner, "Patrón (regex)", self.pattern_var, hint="Sin las / del DSL. Ejemplo: \\bvar\\b")
        self._add_field(inner, "Flags", self.flags_var, hint="Combinación de g, i, m, s, x. Vacío = g.")

        tk.Label(
            inner, text="Mensaje", bg=COLORS["editor_bg"], fg=COLORS["text"], font=UI_SMALL,
        ).pack(anchor="w", pady=(12, 4))
        self.message_text = tk.Text(
            inner, height=4, bg=COLORS["panel_bg"], fg=COLORS["text"],
            insertbackground=COLORS["text_strong"], font=CODE_FONT_SMALL, bd=0,
            highlightthickness=1, highlightbackground=COLORS["border"],
            highlightcolor=COLORS["focus_border"], wrap="word",
        )
        self.message_text.pack(fill="x")

        actions = tk.Frame(inner, bg=COLORS["editor_bg"])
        actions.pack(fill="x", pady=(16, 0))
        PrimaryButton(
            actions, "Aplicar a la regla", command=self.apply_form_to_selected,
            padx=12, pady=8,
        ).pack(side="left")
        self.delete_button = HoverButton(
            actions, "Eliminar regla", command=self.delete_selected,
            bg=COLORS["editor_bg"], hover_bg=COLORS["hover_bg"],
            fg=COLORS["error"], font=UI_BOLD_SMALL, padx=12, pady=8,
        )
        self.delete_button.pack(side="left", padx=8)

    def _add_field(self, master, label: str, var: tk.StringVar, hint: str = ""):
        row = tk.Frame(master, bg=COLORS["editor_bg"])
        row.pack(fill="x", pady=(10, 0))
        tk.Label(row, text=label, bg=COLORS["editor_bg"], fg=COLORS["text"], font=UI_SMALL).pack(anchor="w")
        tk.Entry(
            row, textvariable=var, bg=COLORS["panel_bg"], fg=COLORS["text"],
            insertbackground=COLORS["text_strong"], font=CODE_FONT_SMALL, bd=0,
            highlightthickness=1, highlightbackground=COLORS["border"],
            highlightcolor=COLORS["focus_border"],
        ).pack(fill="x", pady=(4, 0), ipady=4)
        if hint:
            tk.Label(row, text=hint, bg=COLORS["editor_bg"], fg=COLORS["text_muted"], font=UI_TINY).pack(anchor="w", pady=(2, 0))

    # ---- lista de reglas -------------------------------------------------------

    def render_rule_list(self):
        for child in self.rule_list_container.inner.winfo_children():
            child.destroy()

        if not self.rules:
            tk.Label(
                self.rule_list_container.inner,
                text="No hay reglas personalizadas. Usa “+ Nueva regla”.",
                bg=COLORS["editor_bg"], fg=COLORS["text_muted"], font=UI_SMALL,
                justify="left", wraplength=240, padx=12, pady=14,
            ).pack(fill="x")
            return

        for index, rule in enumerate(self.rules):
            active = index == self.selected_index
            bg = COLORS["active_selection_bg"] if active else COLORS["editor_bg"]
            row = tk.Frame(self.rule_list_container.inner, bg=bg, bd=0, highlightthickness=0)
            row.pack(fill="x")

            indicator = tk.Frame(row, bg=COLORS["accent"] if active else bg, width=2)
            indicator.pack(side="left", fill="y")

            inner = tk.Frame(row, bg=bg)
            inner.pack(side="left", fill="x", expand=True, padx=8, pady=8)
            tk.Label(
                inner, text=rule.name or "(sin nombre)",
                bg=bg, fg=COLORS["text_strong"] if active else COLORS["text"], font=UI_BOLD_SMALL, anchor="w",
            ).pack(anchor="w")
            languages = ", ".join(rule.languages) or "—"
            severity_color = {
                "error": COLORS["error"], "warning": COLORS["warn"], "info": COLORS["info"]
            }.get(rule.severity, COLORS["text_muted"])
            sub = tk.Frame(inner, bg=bg)
            sub.pack(anchor="w", pady=(2, 0))
            tk.Label(sub, text=f"● {rule.severity.upper()}", bg=bg, fg=severity_color, font=UI_TINY).pack(side="left")
            tk.Label(sub, text=f"  {languages}", bg=bg, fg=COLORS["text_muted"], font=UI_TINY).pack(side="left")

            for widget in (row, indicator, inner, *inner.winfo_children(),
                           *(c for h in inner.winfo_children() if isinstance(h, tk.Frame) for c in h.winfo_children())):
                widget.bind("<Button-1>", lambda _e, i=index: self.select_rule(i))
                if not active:
                    widget.bind("<Enter>", lambda _e, r=row, i=inner: self._row_hover(r, i, True))
                    widget.bind("<Leave>", lambda _e, r=row, i=inner: self._row_hover(r, i, False))

    def _row_hover(self, row, inner, hover: bool):
        bg = COLORS["hover_bg"] if hover else COLORS["editor_bg"]
        row.configure(bg=bg)
        inner.configure(bg=bg)
        for child in inner.winfo_children():
            try:
                child.configure(bg=bg)
                if isinstance(child, tk.Frame):
                    for sub in child.winfo_children():
                        sub.configure(bg=bg)
            except tk.TclError:
                pass

    # ---- comportamiento --------------------------------------------------------

    def select_rule(self, index: int):
        if not (0 <= index < len(self.rules)):
            return
        self.selected_index = index
        rule = self.rules[index]
        self._suppress_dirty = True
        self.name_var.set(rule.name)
        self.languages_var.set(", ".join(rule.languages))
        self.severity_var.set(rule.severity if rule.severity in SEVERITIES else "warning")
        self.pattern_var.set(rule.pattern)
        self.flags_var.set(rule.flags or "g")
        self.message_text.delete("1.0", "end")
        self.message_text.insert("1.0", rule.message)
        self._suppress_dirty = False
        self.render_rule_list()
        self.set_status(f"Editando regla “{rule.name}”.")

    def new_rule(self):
        blank = RuleDefinition(
            name="nueva-regla", languages=["javascript"], severity="warning",
            pattern="TODO", flags="g", message="Describe la observación.",
        )
        self.rules.append(blank)
        self.selected_index = len(self.rules) - 1
        self.render_rule_list()
        self.select_rule(self.selected_index)
        self.set_status("Regla nueva agregada. Ajusta los campos y aplica los cambios.")

    def clear_form(self):
        self.selected_index = None
        self._suppress_dirty = True
        for var in (self.name_var, self.languages_var, self.pattern_var):
            var.set("")
        self.severity_var.set("warning")
        self.flags_var.set("g")
        self.message_text.delete("1.0", "end")
        self._suppress_dirty = False

    def apply_form_to_selected(self):
        if self.selected_index is None:
            self.set_status("Selecciona o crea una regla antes de aplicar cambios.", error=True)
            return
        rule, error = self._build_rule_from_form()
        if error is not None:
            self.set_status(error, error=True)
            return
        self.rules[self.selected_index] = rule
        self.render_rule_list()
        self.set_status(f"Regla “{rule.name}” actualizada.")

    def delete_selected(self):
        if self.selected_index is None:
            return
        rule = self.rules[self.selected_index]
        if not messagebox.askyesno("Eliminar regla", f"¿Eliminar la regla “{rule.name}”?", parent=self):
            return
        del self.rules[self.selected_index]
        self.selected_index = None
        if self.rules:
            self.select_rule(0)
        else:
            self.clear_form()
        self.render_rule_list()
        self.set_status("Regla eliminada.")

    def save_and_close(self):
        if self.selected_index is not None:
            rule, error = self._build_rule_from_form()
            if error is not None:
                self.set_status(error, error=True)
                return
            self.rules[self.selected_index] = rule

        text = format_rules(self.rules)
        validation = compile_rules(text)
        if validation.errors:
            first = validation.errors[0]
            self.set_status(
                f"No se guardó: error generado al serializar (L{first.line}): {first.message}",
                error=True,
            )
            return
        self.on_save(text)
        self.destroy()

    # ---- validación ------------------------------------------------------------

    def _build_rule_from_form(self) -> tuple[RuleDefinition, str | None]:
        name = self.name_var.get().strip()
        languages_raw = self.languages_var.get().strip()
        severity = self.severity_var.get().strip().lower()
        pattern = self.pattern_var.get()
        flags = self.flags_var.get().strip() or "g"
        message = self.message_text.get("1.0", "end-1c").strip()

        if not name:
            return RuleDefinition(name=""), "El nombre es obligatorio."
        if not _NAME_REGEX.match(name):
            return RuleDefinition(name=""), "El nombre solo admite letras, dígitos, guion y guion bajo, y no puede iniciar con dígito."
        languages = [item.strip().lower() for item in languages_raw.split(",") if item.strip()]
        if not languages:
            return RuleDefinition(name=""), "Indica al menos un lenguaje (separado por coma)."
        invalid = [lang for lang in languages if lang not in SUPPORTED_LANGUAGES]
        if invalid:
            return RuleDefinition(name=""), f"Lenguaje no soportado: {', '.join(invalid)}"
        if severity not in SEVERITIES:
            return RuleDefinition(name=""), f"Severidad inválida. Usa una de: {', '.join(sorted(SEVERITIES))}."
        if not pattern:
            return RuleDefinition(name=""), "El patrón regex no puede estar vacío."
        try:
            compile_pattern(pattern, flags)
        except re.error as exc:
            return RuleDefinition(name=""), f"Regex inválido: {exc}"
        if not message:
            return RuleDefinition(name=""), "El mensaje es obligatorio."

        for index, other in enumerate(self.rules):
            if index != self.selected_index and other.name == name:
                return RuleDefinition(name=""), f"Ya existe otra regla con el nombre “{name}”."

        return RuleDefinition(
            name=name, languages=languages, severity=severity,
            pattern=pattern, flags=flags, message=message,
        ), None

    def set_status(self, text: str, error: bool = False):
        self.status_label.configure(
            text=text,
            fg=COLORS["error"] if error else COLORS["text_muted"],
        )
