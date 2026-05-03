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
    CODE_FONT,
    CODE_FONT_SMALL,
    COLORS,
    GUTTER_FONT,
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
        self.geometry("1040x780")
        # El formulario asistido (panel derecho) necesita ~630 px de alto para
        # mostrar todos los campos + botones "Aplicar/Eliminar regla". Súmale
        # encabezado (~70), barra inferior (~50) y padding (~30) → 780 mínimo.
        self.minsize(900, 760)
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

        # IMPORTANTE: la barra inferior se empaqueta ANTES que body con
        # side="bottom" para que Tk le reserve su slab antes que al área
        # expandible. Si no, al reducir la ventana al mínimo, los botones
        # quedaban fuera del viewport.
        bottom = tk.Frame(outer, bg=COLORS["panel_bg"])
        bottom.pack(side="bottom", fill="x", pady=(14, 0))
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

        body = tk.Frame(outer, bg=COLORS["panel_bg"])
        body.pack(fill="both", expand=True)
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1, minsize=300)
        body.grid_columnconfigure(1, weight=2, minsize=440)

        self._build_rule_list(body)
        self._build_form(body)

    def _build_rule_list(self, master):
        column = tk.Frame(master, bg=COLORS["panel_bg"])
        column.grid(row=0, column=0, sticky="nsew", padx=(0, 14))

        head = tk.Frame(column, bg=COLORS["panel_bg"])
        head.pack(fill="x")
        tk.Label(
            head, text="REGLAS EXISTENTES",
            bg=COLORS["panel_bg"], fg=COLORS["text_muted"], font=("Segoe UI", 9, "bold"),
        ).pack(side="left", pady=(0, 4))

        # Cluster de "Nueva regla" — modo asistido (formulario) o desde código (DSL).
        new_btns = tk.Frame(head, bg=COLORS["panel_bg"])
        new_btns.pack(side="right")
        HoverButton(
            new_btns, "📝 Código", command=self.new_rule_from_code,
            bg=COLORS["panel_bg"], hover_bg=COLORS["hover_bg"],
            fg=COLORS["text"], font=UI_BOLD_SMALL, padx=8, pady=2,
        ).pack(side="right", padx=(4, 0))
        HoverButton(
            new_btns, "+ Asistida", command=self.new_rule_assisted,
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

    def new_rule_assisted(self):
        """Crea una regla en blanco editable mediante el formulario asistido."""
        blank = RuleDefinition(
            name=self._unique_default_name(), languages=["javascript"], severity="warning",
            pattern="TODO", flags="g", message="Describe la observación.",
        )
        self.rules.append(blank)
        self.selected_index = len(self.rules) - 1
        self.render_rule_list()
        self.select_rule(self.selected_index)
        self.set_status("Regla nueva agregada (modo asistido). Ajusta los campos y aplica.")

    # Alias retro-compatible.
    new_rule = new_rule_assisted

    def new_rule_from_code(self):
        """Abre un editor tipo archivo donde el usuario escribe la(s) regla(s) en DSL."""
        CodeRuleDialog(self, on_save=self._accept_rules_from_code)

    def _unique_default_name(self) -> str:
        """Genera 'nueva-regla', 'nueva-regla-2', ... evitando colisiones."""
        existing = {rule.name for rule in self.rules}
        if "nueva-regla" not in existing:
            return "nueva-regla"
        index = 2
        while f"nueva-regla-{index}" in existing:
            index += 1
        return f"nueva-regla-{index}"

    def _accept_rules_from_code(self, new_rules: list[RuleDefinition]) -> tuple[int, int]:
        """Inserta o reemplaza las reglas provenientes del editor de código.

        Retorna ``(agregadas, reemplazadas)``. Si la persistencia inmediata falla
        por otra causa, las reglas igualmente quedan en memoria para que el
        usuario pueda corregir y volver a guardar desde el diálogo principal.
        """
        added = 0
        replaced = 0
        for rule in new_rules:
            existing_index = next(
                (i for i, r in enumerate(self.rules) if r.name == rule.name), None,
            )
            if existing_index is None:
                self.rules.append(rule)
                added += 1
            else:
                self.rules[existing_index] = rule
                replaced += 1

        # Selecciona la última regla insertada para feedback visual.
        if new_rules:
            target_name = new_rules[-1].name
            self.selected_index = next(
                (i for i, r in enumerate(self.rules) if r.name == target_name), None,
            )
        self.render_rule_list()
        if self.selected_index is not None:
            self.select_rule(self.selected_index)

        # Persistencia inmediata para cumplir "funcionar al momento".
        ok = self._persist()
        if ok:
            parts = []
            if added:
                parts.append(f"{added} agregada{'s' if added != 1 else ''}")
            if replaced:
                parts.append(f"{replaced} reemplazada{'s' if replaced != 1 else ''}")
            summary = " · ".join(parts) if parts else "sin cambios"
            self.set_status(f"Regla(s) desde código aplicada(s): {summary}.")
        return added, replaced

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
        # Si hay cambios pendientes en el formulario asistido, intentar aplicarlos.
        if self.selected_index is not None:
            rule, error = self._build_rule_from_form()
            if error is not None:
                self.set_status(error, error=True)
                return
            self.rules[self.selected_index] = rule
        if self._persist():
            self.destroy()

    def _persist(self) -> bool:
        """Serializa, valida y persiste todas las reglas vía ``on_save``.

        Retorna ``True`` si el guardado pasó la validación (y por tanto la UI
        del editor recibió el nuevo texto), ``False`` si hubo error.
        """
        text = format_rules(self.rules)
        validation = compile_rules(text)
        if validation.errors:
            first = validation.errors[0]
            self.set_status(
                f"No se guardó: error generado al serializar (L{first.line}): {first.message}",
                error=True,
            )
            return False
        self.on_save(text)
        return True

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


# ============================================================================
# CodeRuleDialog — editor "tipo archivo" para definir reglas en DSL ReglaL
# ============================================================================

_RULE_TEMPLATE = """regla mi-regla {
  en: javascript
  severidad: warning
  patron: /TODO/g
  mensaje: "Revisa este TODO antes de cerrar el archivo."
}
"""


class CodeRuleDialog(tk.Toplevel):
    """Editor de código para escribir reglas ReglaL desde cero.

    Acepta una o varias reglas en sintaxis DSL. Valida en vivo (debounced)
    mientras el usuario escribe, y al guardar entrega la lista de reglas
    parseadas al diálogo padre, que las aplica de inmediato.
    """

    _DEBOUNCE_MS = 250

    def __init__(
        self,
        parent: RulesDialog,
        on_save: Callable[[list[RuleDefinition]], tuple[int, int]],
    ):
        super().__init__(parent)
        self.parent_dialog = parent
        self.on_save = on_save
        self.title("Nueva regla — editor de código (ReglaL)")
        self.configure(bg=COLORS["panel_bg"])
        self.geometry("820x620")
        # Aumentado: 440 px era insuficiente; los botones quedaban cortados.
        self.minsize(660, 560)
        self.transient(parent)
        self.grab_set()

        self._validate_after_id: str | None = None
        self._last_valid_rules: list[RuleDefinition] = []
        self._is_valid = False

        self._build()
        self._insert_template_text(_RULE_TEMPLATE)
        # Foco al editor para que el usuario pueda escribir de inmediato.
        self.after(50, lambda: (self.code_editor.focus_set(),
                                self.code_editor.mark_set("insert", "1.0")))

    # ---- construcción ----------------------------------------------------------

    def _build(self):
        outer = tk.Frame(self, bg=COLORS["panel_bg"], padx=18, pady=16)
        outer.pack(fill="both", expand=True)

        # Encabezado.
        tk.Label(
            outer, text="📝  Nueva regla desde código",
            bg=COLORS["panel_bg"], fg=COLORS["text_strong"], font=UI_BOLD_LARGE,
        ).pack(anchor="w")
        tk.Label(
            outer,
            text="Escribe una o varias reglas en sintaxis ReglaL. Se validan en tiempo real y se aplican al guardar.",
            bg=COLORS["panel_bg"], fg=COLORS["text_muted"], font=UI_SMALL,
            wraplength=700, justify="left",
        ).pack(anchor="w", pady=(4, 12))

        # ── Acciones y panel de estado: se empaquetan PRIMERO con side="bottom"
        #    para que Tk les reserve su slab antes que al editor expandible. Si
        #    no, al reducir la ventana al mínimo los botones quedan cortados.

        # Acciones (al fondo).
        actions = tk.Frame(outer, bg=COLORS["panel_bg"])
        actions.pack(side="bottom", fill="x", pady=(12, 0))
        HoverButton(
            actions, "Cancelar", command=self.destroy,
            bg=COLORS["panel_bg"], hover_bg=COLORS["hover_bg"],
            fg=COLORS["text"], font=UI_BOLD, padx=14, pady=8,
        ).pack(side="right", padx=(6, 0))
        self.save_button = PrimaryButton(
            actions, "Guardar y aplicar", command=self._save, padx=14, pady=8,
        )
        self.save_button.pack(side="right")

        # Panel de estado (justo encima de las acciones).
        self.status_pane = tk.Frame(
            outer, bg=COLORS["editor_bg"], bd=0,
            highlightthickness=1, highlightbackground=COLORS["border"],
        )
        self.status_pane.pack(side="bottom", fill="x")
        self.status_text = tk.Label(
            self.status_pane, text="", bg=COLORS["editor_bg"], fg=COLORS["text"],
            font=UI_SMALL, anchor="w", justify="left", padx=12, pady=8,
            wraplength=700,
        )
        self.status_text.pack(fill="x")

        # Toolbar (plantilla + indicador rápido).
        toolbar = tk.Frame(outer, bg=COLORS["panel_bg"])
        toolbar.pack(fill="x")
        HoverButton(
            toolbar, "📄 Insertar plantilla",
            command=lambda: self._insert_template_text(_RULE_TEMPLATE, replace=True),
            bg=COLORS["panel_bg"], hover_bg=COLORS["hover_bg"],
            fg=COLORS["text"], font=UI_SMALL, padx=10, pady=4,
        ).pack(side="left")
        HoverButton(
            toolbar, "🧹 Vaciar editor",
            command=self._clear_editor,
            bg=COLORS["panel_bg"], hover_bg=COLORS["hover_bg"],
            fg=COLORS["text_muted"], font=UI_SMALL, padx=10, pady=4,
        ).pack(side="left", padx=(6, 0))
        self.headline_label = tk.Label(
            toolbar, text="✓ Sintaxis válida",
            bg=COLORS["panel_bg"], fg=COLORS["ok"], font=UI_BOLD_SMALL,
        )
        self.headline_label.pack(side="right")

        # Editor con gutter de números de línea (toma el espacio restante).
        editor_holder = tk.Frame(
            outer, bg=COLORS["editor_bg"], bd=0,
            highlightthickness=1, highlightbackground=COLORS["border"],
        )
        editor_holder.pack(fill="both", expand=True, pady=(10, 8))
        editor_holder.grid_rowconfigure(0, weight=1)
        editor_holder.grid_columnconfigure(1, weight=1)

        self.line_numbers = tk.Text(
            editor_holder, width=4, bg=COLORS["editor_bg"], fg=COLORS["text_dim"],
            font=GUTTER_FONT, padx=8, pady=10, state="disabled", bd=0,
            highlightthickness=0, takefocus=0, wrap="none",
        )
        self.line_numbers.grid(row=0, column=0, sticky="ns")
        self.line_numbers.tag_configure("error", foreground=COLORS["error"])

        self.code_editor = tk.Text(
            editor_holder, bg=COLORS["editor_bg"], fg=COLORS["text"],
            insertbackground=COLORS["text_strong"], font=CODE_FONT,
            padx=12, pady=10, bd=0, highlightthickness=0, undo=True, wrap="none",
            tabs=(28,),
            selectbackground="#264f78", selectforeground=COLORS["text_strong"],
        )
        self.code_editor.grid(row=0, column=1, sticky="nsew")

        scroll = tk.Scrollbar(editor_holder, orient="vertical", command=self._on_scroll)
        scroll.grid(row=0, column=2, sticky="ns")
        self.code_editor.configure(yscrollcommand=self._on_editor_yscroll)
        self._editor_scroll = scroll

        self.code_editor.bind("<<Modified>>", self._on_text_changed)
        self.code_editor.bind("<KeyRelease>", lambda _e: self._sync_line_numbers())
        self.code_editor.bind("<Tab>", self._on_tab)

    # ---- contenido -------------------------------------------------------------

    def _insert_template_text(self, text: str, replace: bool = False):
        if replace:
            self.code_editor.delete("1.0", "end")
        self.code_editor.insert("end", text)
        self.code_editor.edit_modified(True)
        self._sync_line_numbers()

    def _clear_editor(self):
        self.code_editor.delete("1.0", "end")
        self.code_editor.edit_modified(True)
        self._sync_line_numbers()

    def _on_tab(self, _event):
        # Insertar 2 espacios (estilo del archivo reglas.rgl) en lugar de un tab.
        self.code_editor.insert("insert", "  ")
        return "break"

    def _on_text_changed(self, _event=None):
        if not self.code_editor.edit_modified():
            return
        self.code_editor.edit_modified(False)
        self._sync_line_numbers()
        # Debounce de la validación para no parsear en cada tecla.
        if self._validate_after_id is not None:
            try:
                self.after_cancel(self._validate_after_id)
            except tk.TclError:
                pass
        self._validate_after_id = self.after(self._DEBOUNCE_MS, self._validate_now)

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

    def _on_editor_yscroll(self, *args):
        self._editor_scroll.set(*args)
        self.line_numbers.yview_moveto(args[0])

    # ---- validación ------------------------------------------------------------

    def _validate_now(self):
        self._validate_after_id = None
        text = self.code_editor.get("1.0", "end-1c").strip()

        # Limpiar marcas de error previas en el gutter.
        self.line_numbers.configure(state="normal")
        self.line_numbers.tag_remove("error", "1.0", "end")
        self.line_numbers.configure(state="disabled")

        if not text:
            self._set_invalid("Escribe una regla para empezar.", muted=True)
            return

        result = parse(text)
        if result.errors:
            err = result.errors[0]
            extra = (
                f" (+{len(result.errors) - 1} más)" if len(result.errors) > 1 else ""
            )
            self._mark_error_lines([e.line for e in result.errors])
            self._set_invalid(f"⊗ Línea {err.line}, col {err.column}: {err.message}{extra}")
            return

        if not result.rules:
            self._set_invalid("No se detectó ninguna regla. Cada bloque debe iniciar con la palabra clave 'regla'.")
            return

        # Confirmar que las reglas también compilan (regex válidos, etc.).
        compiled = compile_rules(text)
        if compiled.errors:
            err = compiled.errors[0]
            self._mark_error_lines([e.line for e in compiled.errors])
            self._set_invalid(f"⊗ Línea {err.line}: {err.message}")
            return

        # Validación pasada.
        self._last_valid_rules = list(compiled.rules)
        self._is_valid = True
        names = ", ".join(rule.name for rule in compiled.rules)
        count = len(compiled.rules)
        self.headline_label.configure(text="✓ Sintaxis válida", fg=COLORS["ok"])
        self.status_text.configure(
            text=f"{count} regla{'s' if count != 1 else ''} detectada{'s' if count != 1 else ''}: {names}",
            fg=COLORS["text"],
        )

    def _set_invalid(self, message: str, muted: bool = False):
        self._is_valid = False
        self._last_valid_rules = []
        color = COLORS["text_muted"] if muted else COLORS["error"]
        self.headline_label.configure(
            text="… Sin reglas" if muted else "⊗ Sintaxis inválida",
            fg=color,
        )
        self.status_text.configure(text=message, fg=color)

    def _mark_error_lines(self, lines: list[int]):
        self.line_numbers.configure(state="normal")
        for line in lines:
            try:
                self.line_numbers.tag_add("error", f"{line}.0", f"{line}.end")
            except tk.TclError:
                pass
        self.line_numbers.configure(state="disabled")

    # ---- guardar ---------------------------------------------------------------

    def _save(self):
        # Forzar validación inmediata por si el usuario presiona antes del debounce.
        if self._validate_after_id is not None:
            try:
                self.after_cancel(self._validate_after_id)
            except tk.TclError:
                pass
            self._validate_after_id = None
        self._validate_now()

        if not self._is_valid or not self._last_valid_rules:
            # _validate_now ya pintó el mensaje de error en el panel de estado.
            return

        # Detectar choques de nombre con reglas que ya existen en el padre.
        existing = {rule.name for rule in self.parent_dialog.rules}
        clashes = [rule.name for rule in self._last_valid_rules if rule.name in existing]
        if clashes:
            ok = messagebox.askyesno(
                "Reemplazar regla existente",
                "Las siguientes reglas ya existen y serán reemplazadas:\n\n  · "
                + "\n  · ".join(clashes)
                + "\n\n¿Continuar?",
                parent=self,
            )
            if not ok:
                return

        added, replaced = self.on_save(self._last_valid_rules)
        # El padre (RulesDialog) ya muestra el resumen; solo cerramos.
        self.destroy()

