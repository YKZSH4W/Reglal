"""Diálogos modales: configuración y reporte final, con paleta VS Code Dark+."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog
from typing import TYPE_CHECKING

from .. import analyzer
from ..models import Settings
from ..storage import REPORTS_DIR
from .theme import (
    CODE_FONT_SMALL,
    COLORS,
    UI_BOLD,
    UI_BOLD_LARGE,
    UI_REGULAR,
    UI_SMALL,
    UI_TINY,
)
from .widgets import HoverButton, PrimaryButton

if TYPE_CHECKING:
    from .editor import EditorPage


# ----------------------------------------------------------------------------
# Settings dialog
# ----------------------------------------------------------------------------

class SettingsDialog(tk.Toplevel):
    def __init__(self, parent: "EditorPage", settings: Settings, on_save):
        super().__init__(parent)
        self.parent = parent
        self.on_save = on_save
        self.title("Configuración del análisis")
        self.configure(bg=COLORS["panel_bg"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        frame = tk.Frame(self, bg=COLORS["panel_bg"], padx=22, pady=20)
        frame.pack(fill="both", expand=True)

        tk.Label(
            frame, text="Configuración del análisis",
            bg=COLORS["panel_bg"], fg=COLORS["text_strong"], font=UI_BOLD_LARGE,
        ).pack(anchor="w")
        tk.Label(
            frame, text="Ajusta el modo de uso y las heurísticas del detector.",
            bg=COLORS["panel_bg"], fg=COLORS["text_muted"], font=UI_SMALL,
        ).pack(anchor="w", pady=(4, 18))

        # Modo
        self.mode_var = tk.StringVar(value=settings.mode)
        section = self._section(frame, "Modo de uso")
        for value, label in (("principiante", "Principiante — explicaciones largas y sugerencias."),
                             ("avanzado", "Avanzado — vista compacta y filtrable.")):
            tk.Radiobutton(
                section, text=label, variable=self.mode_var, value=value,
                bg=COLORS["panel_bg"], fg=COLORS["text"], selectcolor=COLORS["editor_bg"],
                activebackground=COLORS["panel_bg"], activeforeground=COLORS["text_strong"],
                font=UI_SMALL, anchor="w",
            ).pack(anchor="w", padx=12, pady=4)

        # Heurísticas
        h = self._section(frame, "Heurísticas")
        line_row = tk.Frame(h, bg=COLORS["panel_bg"])
        line_row.pack(fill="x", padx=12, pady=(8, 4))
        tk.Label(line_row, text="Límite de longitud por línea",
                 bg=COLORS["panel_bg"], fg=COLORS["text"], font=UI_SMALL).pack(side="left")
        self.line_length_var = tk.IntVar(value=settings.max_line_length)
        tk.Entry(
            line_row, textvariable=self.line_length_var, width=8,
            bg=COLORS["editor_bg"], fg=COLORS["text"], insertbackground=COLORS["text_strong"],
            font=CODE_FONT_SMALL, bd=0, highlightthickness=1,
            highlightbackground=COLORS["border"], highlightcolor=COLORS["focus_border"],
        ).pack(side="right")

        self.generic_var = tk.BooleanVar(value=settings.flag_generic_names)
        tk.Checkbutton(
            h, text="Marcar nombres genéricos (foo, bar, tmp, temp).",
            variable=self.generic_var, bg=COLORS["panel_bg"], fg=COLORS["text"],
            selectcolor=COLORS["editor_bg"], activebackground=COLORS["panel_bg"],
            activeforeground=COLORS["text_strong"], font=UI_SMALL, anchor="w",
        ).pack(anchor="w", padx=12, pady=4)

        self.auto_var = tk.BooleanVar(value=settings.autoanalysis)
        tk.Checkbutton(
            h, text="Autoanálisis mientras se escribe.",
            variable=self.auto_var, bg=COLORS["panel_bg"], fg=COLORS["text"],
            selectcolor=COLORS["editor_bg"], activebackground=COLORS["panel_bg"],
            activeforeground=COLORS["text_strong"], font=UI_SMALL, anchor="w",
        ).pack(anchor="w", padx=12, pady=(4, 8))

        actions = tk.Frame(frame, bg=COLORS["panel_bg"])
        actions.pack(fill="x", pady=(18, 0))
        HoverButton(
            actions, "Cancelar", command=self.destroy,
            bg=COLORS["panel_bg"], hover_bg=COLORS["hover_bg"],
            fg=COLORS["text"], font=UI_BOLD, padx=14, pady=8,
        ).pack(side="right", padx=(6, 0))
        PrimaryButton(
            actions, "Guardar cambios", command=self.save, padx=14, pady=8,
        ).pack(side="right")

    def _section(self, parent, title: str):
        wrapper = tk.Frame(parent, bg=COLORS["panel_bg"])
        wrapper.pack(fill="x", pady=(8, 4))
        tk.Label(
            wrapper, text=title.upper(),
            bg=COLORS["panel_bg"], fg=COLORS["text_muted"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 6))
        body = tk.Frame(wrapper, bg=COLORS["panel_bg"], bd=0,
                        highlightthickness=1, highlightbackground=COLORS["border"])
        body.pack(fill="x")
        inner = tk.Frame(body, bg=COLORS["panel_bg"], pady=4)
        inner.pack(fill="x")
        return inner

    def save(self):
        settings = Settings(
            max_line_length=int(self.line_length_var.get() or 120),
            flag_generic_names=bool(self.generic_var.get()),
            mode=self.mode_var.get(),
            autoanalysis=bool(self.auto_var.get()),
            severity_filter=self.parent.severity_filter_var.get(),
            rule_filter=self.parent.rule_filter_var.get(),
        )
        self.on_save(settings)
        self.destroy()


# ----------------------------------------------------------------------------
# Report dialog
# ----------------------------------------------------------------------------

class ReportDialog(tk.Toplevel):
    def __init__(self, parent: "EditorPage", report_data: dict):
        super().__init__(parent)
        self.parent = parent
        self.report_data = report_data
        self.title("Reporte final del proyecto")
        self.configure(bg=COLORS["panel_bg"])
        self.geometry("960x680")
        # Antes no se imponía minsize: el usuario podía encoger la ventana hasta
        # ocultar los botones de acción del fondo.
        self.minsize(720, 520)
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self.build()

    def build(self):
        outer = tk.Frame(self, bg=COLORS["panel_bg"], padx=22, pady=20)
        outer.pack(fill="both", expand=True)

        tk.Label(
            outer, text="Reporte final del proyecto",
            bg=COLORS["panel_bg"], fg=COLORS["text_strong"], font=UI_BOLD_LARGE,
        ).pack(anchor="w")
        tk.Label(
            outer, text="Conteo por severidad, reglas recurrentes, estructura básica y plan de mejora.",
            bg=COLORS["panel_bg"], fg=COLORS["text_muted"], font=UI_SMALL,
        ).pack(anchor="w", pady=(4, 18))

        # IMPORTANTE: las acciones se empaquetan PRIMERO con side="bottom"
        # para reservarles su slab antes que al text_box expandible. Si no,
        # al reducir la ventana al mínimo, los botones quedaban fuera.
        actions = tk.Frame(outer, bg=COLORS["panel_bg"])
        actions.pack(side="bottom", fill="x", pady=(12, 0))
        HoverButton(
            actions, "Cerrar", command=self.destroy,
            bg=COLORS["panel_bg"], hover_bg=COLORS["hover_bg"],
            fg=COLORS["text"], font=UI_BOLD, padx=14, pady=8,
        ).pack(side="right", padx=(6, 0))
        PrimaryButton(
            actions, "Exportar TXT", command=self.export, padx=14, pady=8,
        ).pack(side="right")

        # Resumen por severidad (debajo del header).
        summary = tk.Frame(outer, bg=COLORS["panel_bg"])
        summary.pack(fill="x")
        for title, key, color in [
            ("Errores", "error", COLORS["error"]),
            ("Warnings", "warning", COLORS["warn"]),
            ("Info", "info", COLORS["info"]),
        ]:
            card = tk.Frame(
                summary, bg=COLORS["editor_bg"], bd=0,
                highlightthickness=1, highlightbackground=COLORS["border"],
            )
            card.pack(side="left", fill="x", expand=True, padx=(0, 10))
            tk.Label(card, text=title.upper(), bg=COLORS["editor_bg"],
                     fg=COLORS["text_muted"], font=("Segoe UI", 9, "bold"),
                     ).pack(anchor="w", padx=14, pady=(10, 0))
            tk.Label(card, text=str(self.report_data["counts"].get(key, 0)),
                     bg=COLORS["editor_bg"], fg=color, font=("Segoe UI", 22, "bold"),
                     ).pack(anchor="w", padx=14, pady=(2, 12))

        # Cuerpo principal con el texto del reporte (toma el espacio restante).
        text_box = tk.Text(
            outer, bg=COLORS["editor_bg"], fg=COLORS["text"], font=CODE_FONT_SMALL,
            wrap="word", padx=16, pady=14, bd=0, highlightthickness=1,
            highlightbackground=COLORS["border"], insertbackground=COLORS["text_strong"],
        )
        text_box.pack(fill="both", expand=True, pady=(18, 0))
        text_box.insert("1.0", self.render_report_text())
        text_box.configure(state="disabled")

    def render_report_text(self) -> str:
        lines: list[str] = []
        lines.append("REPORTE FINAL · LENGUAJE IDE")
        lines.append("=" * 72)
        lines.append("")
        counts = self.report_data["counts"]
        lines.append(f"Errores:  {counts.get('error', 0)}")
        lines.append(f"Warnings: {counts.get('warning', 0)}")
        lines.append(f"Info:     {counts.get('info', 0)}")
        lines.append("")
        lines.append("Top de reglas recurrentes")
        lines.append("-" * 72)
        for rule, count in self.report_data["by_rule"].most_common(10):
            suggestion = analyzer.RULE_SUGGESTIONS.get(rule, "Corrige primero esta incidencia.")
            lines.append(f"{count:>3} · {rule} · {suggestion}")
        lines.append("")
        lines.append("Archivos con más incidencias")
        lines.append("-" * 72)
        for file_name, count in self.report_data["by_file"].most_common(10):
            lines.append(f"{count:>3} · {file_name}")
        lines.append("")
        lines.append("Hallazgos de estructura del proyecto")
        lines.append("-" * 72)
        if self.report_data["structure_issues"]:
            for issue in self.report_data["structure_issues"]:
                lines.append(f"[{issue.severity.upper()}] {issue.message}")
                lines.append(f"Sugerencia: {issue.suggestion}")
        else:
            lines.append("No se encontraron problemas de estructura básica.")
        lines.append("")
        lines.append("Plan de mejora recomendado")
        lines.append("-" * 72)
        for idx, item in enumerate(self.report_data["improvement_plan"], start=1):
            lines.append(f"{idx}. {item['rule']} ({item['count']} apariciones)")
            lines.append(f"   {item['suggestion']}")
        lines.append("")
        lines.append("Detalle breve de incidencias")
        lines.append("-" * 72)
        for issue in self.report_data["all_issues"][:40]:
            origin = issue.file_name or "Proyecto"
            lines.append(f"[{origin}] {issue.severity.upper()} L{issue.line}:C{issue.column} · {issue.rule}")
            lines.append(f"  {issue.message}")
        return "\n".join(lines)

    def export(self):
        default_path = REPORTS_DIR / "reporte_final_lenguaje_ide.txt"
        path = filedialog.asksaveasfilename(
            title="Exportar reporte final", defaultextension=".txt",
            initialfile=default_path.name, initialdir=str(REPORTS_DIR),
            filetypes=[("Texto", "*.txt"), ("Todos", "*.*")],
        )
        if not path:
            return
        Path(path).write_text(self.render_report_text(), encoding="utf-8")
        try:
            self.parent._set_status_main(f"Reporte exportado: {Path(path).name}", state="ok")
        except AttributeError:
            pass
