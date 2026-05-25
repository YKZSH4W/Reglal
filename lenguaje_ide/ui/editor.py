"""Editor principal estilo VS Code: activity bar, tabs, panel de problemas y status bar."""
from __future__ import annotations

import os
import subprocess
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import TYPE_CHECKING

from .. import analyzer
from ..analyzer import beginner_issue_text, compact_issue_text
from ..models import AnalysisResult, Issue, Settings, WorkspaceFile
from ..reglal import compile_rules, language_display_name
from ..storage import (
    CUSTOM_RULES_FILE,
    REPORTS_DIR,
    infer_language_from_name,
    normalized_extension,
    save_state,
    starter_for_language,
)
from .dialogs import ReportDialog, SettingsDialog
from .live_rules import LiveRulesPanel
from .theme import (
    CODE_FONT,
    COLORS,
    GUTTER_FONT,
    UI_BOLD,
    UI_BOLD_SMALL,
    UI_REGULAR,
    UI_SMALL,
    UI_TINY,
)
from .widgets import (
    EditorTab,
    GhostButton,
    HoverButton,
    IconButton,
    PrimaryButton,
    SectionHeader,
    VerticalScrolledFrame,
)

if TYPE_CHECKING:
    from .app import LenguajeIDEApp


# Iconografía (Segoe UI Emoji + símbolos Unicode).
ICON_FILES = "📁"
ICON_SEARCH = "🔎"
ICON_PROBLEMS = "⚠"
ICON_RULES = "📐"
ICON_LIVE_RULES = "📝"
ICON_SETTINGS = "⚙"
ICON_HOME = "⌂"
ICON_RUN = "▶"
ICON_SAVE = "💾"
ICON_NEW = "＋"
ICON_ERROR = "⊗"
ICON_WARNING = "⚠"
ICON_INFO = "ⓘ"
ICON_OK = "✓"
ICON_CLOSE = "×"


SEVERITY_GLYPH = {"error": ICON_ERROR, "warning": ICON_WARNING, "info": ICON_INFO}
SEVERITY_COLOR = {"error": COLORS["error"], "warning": COLORS["warn"], "info": COLORS["info"]}


class EditorPage(tk.Frame):
    def __init__(self, master, controller: "LenguajeIDEApp"):
        super().__init__(master, bg=COLORS["editor_bg"])
        self.controller = controller
        self.current_file_id = controller.current_file_id
        self.last_result = AnalysisResult(issues=[], compiled_rules=[], parse_result=None)
        self._analysis_after_id = None
        self._loading_file = False

        # IDs de archivos abiertos como tabs (subconjunto de controller.files).
        self.open_file_ids: list[str] = [file.id for file in controller.files]

        # Estado de UI
        self._sidebar_view = "files"   # "files" | "problems" — qué muestra la sidebar
        self._sidebar_visible = True
        self._live_rules_visible = True   # panel inferior de reglas en vivo
        self._console_visible = False     # consola de ejecución
        self._run_process: subprocess.Popen | None = None
        self._activity_buttons: dict[str, IconButton] = {}
        self._tab_widgets: dict[str, EditorTab] = {}
        self._file_row_widgets: dict[str, tk.Widget] = {}

        # Variables persistidas en settings.
        self.severity_filter_var = tk.StringVar(value=controller.settings.severity_filter)
        self.rule_filter_var = tk.StringVar(value=controller.settings.rule_filter)

        self.build()

    # ============================================================================
    # Layout principal
    # ============================================================================

    def build(self):
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._build_titlebar()
        self._build_main_area()
        self._build_statusbar()

        self.refresh_open_tabs()
        self.render_file_list()
        self.open_file(self.controller.current_file_id)
        # Carga inicial del panel inferior con el reglas.rgl actual.
        self._refresh_live_rules_panel()

    # ----------------------------------------------------------------------------
    # Title bar (header superior)
    # ----------------------------------------------------------------------------

    def _build_titlebar(self):
        bar = tk.Frame(self, bg=COLORS["title_bg"], height=36)
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_propagate(False)
        bar.pack_propagate(False)

        # Marca a la izquierda.
        brand = tk.Frame(bar, bg=COLORS["title_bg"])
        brand.pack(side="left", padx=12)
        tk.Label(
            brand, text="L/E", bg=COLORS["title_bg"], fg=COLORS["accent"],
            font=("Segoe UI", 13, "bold"),
        ).pack(side="left", padx=(0, 8), pady=4)
        tk.Label(
            brand, text="Lenguaje IDE", bg=COLORS["title_bg"], fg=COLORS["text_strong"],
            font=UI_REGULAR,
        ).pack(side="left", pady=4)
        tk.Label(
            brand, text=" · ReglaL", bg=COLORS["title_bg"], fg=COLORS["text_muted"],
            font=UI_TINY,
        ).pack(side="left", pady=4)

        # Indicadores intermedios (archivo activo).
        self.titlebar_subtitle = tk.Label(
            bar, text="", bg=COLORS["title_bg"], fg=COLORS["text_muted"], font=UI_TINY,
        )
        self.titlebar_subtitle.pack(side="left", padx=18)

        # Acciones a la derecha — botones planos estilo menú.
        actions = tk.Frame(bar, bg=COLORS["title_bg"])
        actions.pack(side="right", padx=8)
        GhostButton(actions, f"{ICON_RUN}  Ejecutar", command=self.run_current_file,
                    parent_bg=COLORS["title_bg"]).pack(side="left", padx=2, pady=4)
        GhostButton(actions, f"{ICON_SAVE}  Guardar", command=self.save_current_file,
                    parent_bg=COLORS["title_bg"]).pack(side="left", padx=2, pady=4)
        GhostButton(actions, f"{ICON_HOME}  Inicio", command=self.controller.show_home,
                    parent_bg=COLORS["title_bg"]).pack(side="left", padx=2, pady=4)

    # ----------------------------------------------------------------------------
    # Main: activity bar + sidebar + editor area
    # ----------------------------------------------------------------------------

    def _build_main_area(self):
        main = tk.Frame(self, bg=COLORS["editor_bg"])
        main.grid(row=1, column=0, sticky="nsew")
        main.grid_rowconfigure(0, weight=1)
        main.grid_columnconfigure(2, weight=1)
        self._main = main

        self._build_activity_bar(main)
        self._build_sidebar(main)
        self._build_editor_area(main)

    def _build_activity_bar(self, master):
        bar = tk.Frame(master, bg=COLORS["activity_bg"], width=48)
        bar.grid(row=0, column=0, sticky="ns")
        bar.grid_propagate(False)
        bar.pack_propagate(False)

        for view, icon, tooltip in [
            ("files", ICON_FILES, "Explorador"),
            ("problems", ICON_PROBLEMS, "Problemas detectados"),
        ]:
            btn = IconButton(bar, icon, command=lambda v=view: self.switch_sidebar_view(v))
            btn.pack(side="top")
            self._activity_buttons[view] = btn

        # Toggle del panel inferior de reglas en vivo.
        live_btn = IconButton(bar, ICON_LIVE_RULES, command=self.toggle_live_rules)
        live_btn.pack(side="top")
        self._activity_buttons["live_rules"] = live_btn

        # Botones de acciones (anclados al fondo).
        for icon, command in [
            (ICON_RULES, self.open_rules_editor),
            (ICON_SETTINGS, self.open_settings),
            (ICON_HOME, self.controller.show_home),
        ]:
            btn = IconButton(bar, icon, command=command)
            btn.pack(side="bottom")

        self._activity_buttons[self._sidebar_view].set_selected(True)
        self._activity_buttons["live_rules"].set_selected(self._live_rules_visible)

    def _build_sidebar(self, master):
        self.sidebar = tk.Frame(master, bg=COLORS["panel_bg"], width=240)
        self.sidebar.grid(row=0, column=1, sticky="ns")
        self.sidebar.grid_propagate(False)
        self.sidebar.pack_propagate(False)

        # Vista "files".
        self.files_view = tk.Frame(self.sidebar, bg=COLORS["panel_bg"])
        SectionHeader(
            self.files_view, "Explorador", action_text=f"{ICON_NEW} Nuevo", on_action=self.create_new_file,
        ).pack(fill="x")
        self.file_list_container = VerticalScrolledFrame(self.files_view, bg=COLORS["panel_bg"])
        self.file_list_container.pack(fill="both", expand=True)

        # Vista "problems" (lista filtrable).
        self.problems_view = tk.Frame(self.sidebar, bg=COLORS["panel_bg"])
        SectionHeader(
            self.problems_view, "Problemas",
            action_text="Reporte", on_action=self.open_report,
        ).pack(fill="x")
        filter_row = tk.Frame(self.problems_view, bg=COLORS["panel_bg"])
        filter_row.pack(fill="x", padx=10, pady=(4, 8))
        self.severity_filter = ttk.Combobox(
            filter_row, values=["Todas", "error", "warning", "info"],
            state="readonly", textvariable=self.severity_filter_var, width=10,
        )
        self.severity_filter.pack(side="left", padx=(0, 6))
        self.severity_filter.bind("<<ComboboxSelected>>", lambda _e: self.render_problems())
        self.rule_filter = ttk.Combobox(
            filter_row, values=["Todas"], state="readonly",
            textvariable=self.rule_filter_var, width=12,
        )
        self.rule_filter.pack(side="left")
        self.rule_filter.bind("<<ComboboxSelected>>", lambda _e: self.render_problems())

        export_row = tk.Frame(self.problems_view, bg=COLORS["panel_bg"])
        export_row.pack(fill="x", padx=10, pady=(0, 8))
        HoverButton(export_row, "Exportar resumen", command=self.export_current_summary,
                    bg=COLORS["panel_bg"], hover_bg=COLORS["hover_bg"],
                    fg=COLORS["text_muted"], font=UI_TINY, padx=6, pady=4).pack(side="left")

        self.problem_container = VerticalScrolledFrame(self.problems_view, bg=COLORS["panel_bg"])
        self.problem_container.pack(fill="both", expand=True)

        self._show_sidebar_view(self._sidebar_view)

    def _build_editor_area(self, master):
        area = tk.Frame(master, bg=COLORS["editor_bg"])
        area.grid(row=0, column=2, sticky="nsew")
        area.grid_rowconfigure(2, weight=1)
        area.grid_columnconfigure(0, weight=1)

        # Tabs
        tab_strip_holder = tk.Frame(area, bg=COLORS["panel_bg"], height=34)
        tab_strip_holder.grid(row=0, column=0, sticky="ew")
        tab_strip_holder.grid_propagate(False)
        tab_strip_holder.pack_propagate(False)

        self.tab_strip = tk.Frame(tab_strip_holder, bg=COLORS["panel_bg"])
        self.tab_strip.pack(side="left", fill="both", expand=True)

        # Indicadores a la derecha de las tabs.
        right_meta = tk.Frame(tab_strip_holder, bg=COLORS["panel_bg"])
        right_meta.pack(side="right", padx=10)
        self.rules_meta_label = tk.Label(
            right_meta, text="0 reglas", bg=COLORS["panel_bg"], fg=COLORS["text_muted"], font=UI_TINY,
        )
        self.rules_meta_label.pack(side="right")

        # Breadcrumb / path
        self.breadcrumb = tk.Label(
            area, text="", anchor="w", bg=COLORS["editor_bg"], fg=COLORS["text_muted"],
            font=UI_TINY, padx=14, pady=4,
        )
        self.breadcrumb.grid(row=1, column=0, sticky="ew")

        # Editor + line numbers + scrollbar
        editor_holder = tk.Frame(area, bg=COLORS["editor_bg"])
        editor_holder.grid(row=2, column=0, sticky="nsew")
        editor_holder.grid_rowconfigure(0, weight=1)
        editor_holder.grid_columnconfigure(1, weight=1)

        self.line_numbers = tk.Text(
            editor_holder, width=5, bg=COLORS["editor_bg"], fg=COLORS["text_dim"],
            font=GUTTER_FONT, padx=10, pady=14, state="disabled", bd=0,
            highlightthickness=0, takefocus=0, wrap="none",
            # spacing1/spacing3 deben coincidir con los del code_editor de abajo;
            # de lo contrario cada línea del gutter mide 2 px menos y los números
            # se desfasan respecto al código tras hacer scroll.
            spacing1=1, spacing3=1,
        )
        self.line_numbers.grid(row=0, column=0, sticky="ns")
        self.line_numbers.tag_configure("current", foreground=COLORS["text_strong"])

        self.code_editor = tk.Text(
            editor_holder, bg=COLORS["editor_bg"], fg=COLORS["text"],
            insertbackground=COLORS["text_strong"], font=CODE_FONT,
            padx=14, pady=14, bd=0, highlightthickness=0, undo=True, wrap="none",
            tabs=(28,), spacing1=1, spacing3=1,
            selectbackground="#264f78", selectforeground=COLORS["text_strong"],
        )
        self.code_editor.grid(row=0, column=1, sticky="nsew")
        self.code_editor.tag_configure("current_line", background="#2a2d2e")

        self.editor_scroll = tk.Scrollbar(editor_holder, orient="vertical", command=self.on_scrollbar)
        self.editor_scroll.grid(row=0, column=2, sticky="ns")
        self.code_editor.configure(yscrollcommand=self.on_editor_scroll)

        self.code_editor.bind("<<Modified>>", self.on_code_modified)
        self.code_editor.bind("<KeyRelease>", self.on_caret_move)
        self.code_editor.bind("<ButtonRelease-1>", self.on_caret_move)
        self.code_editor.bind("<MouseWheel>", self.sync_line_numbers_from_editor)

        # ── Panel inferior: editor en vivo de reglas ReglaL ─────────────────
        # Altura fija (~230px) y grid_propagate(False) para que no se estire
        # con el contenido del Text interno. Usa sticky="ew" para que el ancho
        # siga al área del editor pero el alto se mantenga.
        self.live_rules_panel = LiveRulesPanel(
            area,
            on_apply=self._on_live_rules_apply,
            on_toggle=self.toggle_live_rules,
        )
        self.live_rules_panel.configure(height=230)
        self.live_rules_panel.grid_propagate(False)
        self.live_rules_panel.grid(row=3, column=0, sticky="ew")
        # Fila 2 (editor) absorbe el espacio extra; filas 3 y 4 mantienen su altura.
        area.grid_rowconfigure(3, weight=0)
        area.grid_rowconfigure(4, weight=0)

        self._build_console_panel(area)

    # ----------------------------------------------------------------------------
    # Panel de consola de ejecución
    # ----------------------------------------------------------------------------

    def _build_console_panel(self, area):
        self.console_panel = tk.Frame(area, bg=COLORS["panel_bg"])
        self.console_panel.configure(height=220)
        self.console_panel.grid_propagate(False)
        self.console_panel.grid(row=4, column=0, sticky="ew")
        self.console_panel.grid_remove()

        # Cabecera
        header = tk.Frame(self.console_panel, bg=COLORS["activity_bg"], height=28)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header, text=f"{ICON_RUN} Consola",
            bg=COLORS["activity_bg"], fg=COLORS["text_strong"], font=UI_BOLD_SMALL, padx=10,
        ).pack(side="left", pady=4)

        self._console_title = tk.Label(
            header, text="", bg=COLORS["activity_bg"], fg=COLORS["text_muted"], font=UI_TINY,
        )
        self._console_title.pack(side="left")

        self._console_kill_btn = tk.Label(
            header, text="■ Detener", bg=COLORS["activity_bg"],
            fg=COLORS["warn"], font=UI_TINY, padx=8, cursor="hand2",
        )
        self._console_kill_btn.pack(side="right", pady=4, padx=4)
        self._console_kill_btn.bind("<Button-1>", lambda _e: self._kill_process())
        self._console_kill_btn.bind("<Enter>", lambda _e: self._console_kill_btn.configure(fg=COLORS["text_strong"]))
        self._console_kill_btn.bind("<Leave>", lambda _e: self._console_kill_btn.configure(fg=COLORS["warn"]))

        close_lbl = tk.Label(
            header, text=ICON_CLOSE, bg=COLORS["activity_bg"],
            fg=COLORS["text_muted"], font=UI_SMALL, padx=10, cursor="hand2",
        )
        close_lbl.pack(side="right", pady=4)
        close_lbl.bind("<Button-1>", lambda _e: self.hide_console())
        close_lbl.bind("<Enter>", lambda _e: close_lbl.configure(fg=COLORS["text_strong"]))
        close_lbl.bind("<Leave>", lambda _e: close_lbl.configure(fg=COLORS["text_muted"]))

        # Área de texto
        body = tk.Frame(self.console_panel, bg="#0c0c0c")
        body.pack(fill="both", expand=True)

        self.console_text = tk.Text(
            body, bg="#0c0c0c", fg="#cccccc", insertbackground="#cccccc",
            font=CODE_FONT, padx=12, pady=8, bd=0, highlightthickness=0,
            state="disabled", wrap="word",
        )
        self.console_text.pack(side="left", fill="both", expand=True)

        _csb = tk.Scrollbar(body, orient="vertical", command=self.console_text.yview)
        _csb.pack(side="right", fill="y")
        self.console_text.configure(yscrollcommand=_csb.set)

        self.console_text.tag_configure("error", foreground="#f14c4c")
        self.console_text.tag_configure("success", foreground="#73c991")
        self.console_text.tag_configure("info", foreground="#858585")
        self.console_text.tag_configure("cmd", foreground="#569cd6")

    def show_console(self):
        self._console_visible = True
        self.console_panel.grid()

    def hide_console(self):
        self._kill_process()
        self._console_visible = False
        self.console_panel.grid_remove()

    def _console_write(self, text: str, tag: str | None = None):
        self.console_text.configure(state="normal")
        if tag:
            self.console_text.insert("end", text, tag)
        else:
            self.console_text.insert("end", text)
        self.console_text.configure(state="disabled")
        self.console_text.see("end")

    def _console_clear(self):
        self.console_text.configure(state="normal")
        self.console_text.delete("1.0", "end")
        self.console_text.configure(state="disabled")

    def _kill_process(self):
        if self._run_process and self._run_process.poll() is None:
            try:
                self._run_process.terminate()
            except Exception:
                pass

    # ----------------------------------------------------------------------------
    # Ejecución de código
    # ----------------------------------------------------------------------------

    _SUPPORTED_LANGS = {"python", "javascript", "java"}

    def run_current_file(self):
        current = self.current_file()
        lang = current.language

        self.show_console()
        self._console_clear()
        self._console_title.configure(text=f"  ·  {current.name}")

        if lang not in self._SUPPORTED_LANGS:
            self._console_write(
                f"No se puede ejecutar directamente el lenguaje: {lang}\n"
                "Se soporta Python, JavaScript (Node.js) y Java (JDK).\n",
                "info",
            )
            return

        self._set_status_main(f"Ejecutando {current.name}…", state="warn")

        if lang == "java":
            threading.Thread(target=self._run_java, args=(current,), daemon=True).start()
        else:
            interp = ["python"] if lang == "python" else ["node"]
            ext = ".py" if lang == "python" else ".js"
            threading.Thread(
                target=self._run_interpreted,
                args=(current, interp, ext),
                daemon=True,
            ).start()

    def _popen_kwargs(self) -> dict:
        kw: dict = {}
        if os.name == "nt":
            kw["creationflags"] = subprocess.CREATE_NO_WINDOW
        return kw

    def _stream_proc(self, proc: subprocess.Popen, file_name: str):
        """Lee stdout+stderr del proceso y los escribe en la consola. Bloquea hasta que termina."""
        self._run_process = proc
        for line in proc.stdout:
            self.after(0, lambda l=line: self._console_write(l))
        proc.wait()
        code = proc.returncode
        if code == 0:
            self.after(0, lambda: self._console_write(
                f"\nProceso finalizado con código {code}\n", "success"))
            self.after(0, lambda: self._set_status_main(
                f"{file_name} terminó correctamente", state="ok"))
        else:
            self.after(0, lambda: self._console_write(
                f"\nProceso finalizado con código {code}\n", "error"))
            self.after(0, lambda: self._set_status_main(
                f"{file_name} terminó con error (código {code})", state="error"))

    def _run_interpreted(self, current, interp: list[str], ext: str):
        tmp = tempfile.NamedTemporaryFile(mode="w", suffix=ext, delete=False, encoding="utf-8")
        try:
            tmp.write(current.content)
            tmp_path = tmp.name
        finally:
            tmp.close()

        cmd = interp + [tmp_path]
        self.after(0, lambda: self._console_write(f"$ {' '.join(cmd)}\n\n", "cmd"))
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                **self._popen_kwargs(),
            )
            self._stream_proc(proc, current.name)
        except FileNotFoundError:
            self.after(0, lambda: self._console_write(
                f"Error: '{interp[0]}' no encontrado. "
                "Verifica que esté instalado y en el PATH.\n", "error"))
            self.after(0, lambda: self._set_status_main("Intérprete no encontrado", state="error"))
        finally:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass

    def _run_java(self, current):
        import re
        import shutil

        # Extrae el nombre de la clase pública (o la primera clase declarada).
        match = re.search(r'\bpublic\s+class\s+(\w+)', current.content)
        if not match:
            match = re.search(r'\bclass\s+(\w+)', current.content)
        if not match:
            self.after(0, lambda: self._console_write(
                "Error: no se encontró ninguna declaración 'class' en el código.\n", "error"))
            self.after(0, lambda: self._set_status_main("Java: clase no encontrada", state="error"))
            return

        class_name = match.group(1)
        tmp_dir = tempfile.mkdtemp()
        java_file = os.path.join(tmp_dir, f"{class_name}.java")

        try:
            with open(java_file, "w", encoding="utf-8") as f:
                f.write(current.content)

            # Compilación
            compile_cmd = ["javac", java_file]
            self.after(0, lambda: self._console_write(f"$ {' '.join(compile_cmd)}\n", "cmd"))
            try:
                compile_proc = subprocess.Popen(
                    compile_cmd,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace",
                    **self._popen_kwargs(),
                )
            except FileNotFoundError:
                self.after(0, lambda: self._console_write(
                    "Error: 'javac' no encontrado. Verifica que el JDK esté instalado y en el PATH.\n", "error"))
                self.after(0, lambda: self._set_status_main("Java: JDK no encontrado", state="error"))
                return

            compile_out, _ = compile_proc.communicate()
            if compile_out:
                # Limpia la ruta del temp dir para que los errores se lean mejor
                clean_out = compile_out.replace(tmp_dir + os.sep, "")
                self.after(0, lambda o=clean_out: self._console_write(o, "error"))

            if compile_proc.returncode != 0:
                self.after(0, lambda: self._console_write(
                    "\nCompilación fallida.\n", "error"))
                self.after(0, lambda: self._set_status_main("Java: error de compilación", state="error"))
                return

            self.after(0, lambda: self._console_write("Compilación exitosa.\n\n", "success"))

            # Ejecución
            run_cmd = ["java", "-cp", tmp_dir, class_name]
            self.after(0, lambda: self._console_write(f"$ {' '.join(run_cmd)}\n\n", "cmd"))
            try:
                run_proc = subprocess.Popen(
                    run_cmd,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace",
                    **self._popen_kwargs(),
                )
                self._stream_proc(run_proc, current.name)
            except FileNotFoundError:
                self.after(0, lambda: self._console_write(
                    "Error: 'java' no encontrado en el PATH.\n", "error"))
                self.after(0, lambda: self._set_status_main("Java: JRE no encontrado", state="error"))
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)

    # ----------------------------------------------------------------------------
    # Status bar (azul VS Code)
    # ----------------------------------------------------------------------------

    def _build_statusbar(self):
        bar = tk.Frame(self, bg=COLORS["status_bg"], height=26)
        bar.grid(row=2, column=0, sticky="ew")
        bar.grid_propagate(False)
        bar.pack_propagate(False)

        left = tk.Frame(bar, bg=COLORS["status_bg"])
        left.pack(side="left", padx=10)

        def seg(parent, text, font=UI_TINY):
            label = tk.Label(parent, text=text, bg=COLORS["status_bg"], fg=COLORS["status_fg"], font=font, padx=8)
            label.pack(side="left")
            return label

        self.status_main = seg(left, f"{ICON_OK} Listo", font=UI_TINY)
        self.status_errors = seg(left, f"{ICON_ERROR} 0", font=UI_TINY)
        self.status_warnings = seg(left, f"{ICON_WARNING} 0", font=UI_TINY)

        right = tk.Frame(bar, bg=COLORS["status_bg"])
        right.pack(side="right", padx=10)
        self.status_position = seg(right, "Ln 1, Col 1", font=UI_TINY)
        self.status_indent = seg(right, "Espacios: 4", font=UI_TINY)
        self.status_lang = seg(right, "JavaScript", font=UI_TINY)
        self.status_mode = seg(right, "Modo: Principiante", font=UI_TINY)
        self.status_encoding = seg(right, "UTF-8", font=UI_TINY)

    # ============================================================================
    # Sidebar: cambio de vista
    # ============================================================================

    def switch_sidebar_view(self, view: str):
        if view == self._sidebar_view and self._sidebar_visible:
            # Click sobre la vista activa → colapsar / restaurar.
            self._sidebar_visible = False
            self.sidebar.grid_remove()
            self._activity_buttons[view].set_selected(False)
            return

        for key, btn in self._activity_buttons.items():
            btn.set_selected(key == view)
        self._sidebar_view = view
        if not self._sidebar_visible:
            self.sidebar.grid()
            self._sidebar_visible = True
        self._show_sidebar_view(view)

    def _show_sidebar_view(self, view: str):
        for child in (self.files_view, self.problems_view):
            child.pack_forget()
        if view == "files":
            self.files_view.pack(fill="both", expand=True)
        elif view == "problems":
            self.problems_view.pack(fill="both", expand=True)

    # ============================================================================
    # File explorer
    # ============================================================================

    def render_file_list(self):
        for child in self.file_list_container.inner.winfo_children():
            child.destroy()
        self._file_row_widgets.clear()
        for file in self.controller.files:
            self._file_row(file)

    def _file_row(self, file: WorkspaceFile):
        active = file.id == self.controller.current_file_id
        bg = COLORS["active_selection_bg"] if active else COLORS["panel_bg"]
        fg = COLORS["text_strong"] if active else COLORS["text"]

        row = tk.Frame(self.file_list_container.inner, bg=bg, bd=0, highlightthickness=0)
        row.pack(fill="x")
        icon = self._icon_for_file(file)
        icon_lbl = tk.Label(row, text=icon, bg=bg, fg=COLORS["text_muted"], font=UI_SMALL, padx=10, pady=4)
        icon_lbl.pack(side="left")
        name_lbl = tk.Label(row, text=file.name, bg=bg, fg=fg, font=UI_REGULAR, padx=2, pady=4, anchor="w")
        name_lbl.pack(side="left", fill="x", expand=True)

        for widget in (row, icon_lbl, name_lbl):
            widget.bind("<Enter>", lambda _e, r=row, i=icon_lbl, n=name_lbl, a=active:
                        self._row_hover(r, i, n, hover=True, active=a))
            widget.bind("<Leave>", lambda _e, r=row, i=icon_lbl, n=name_lbl, a=active:
                        self._row_hover(r, i, n, hover=False, active=a))
            widget.bind("<Button-1>", lambda _e, fid=file.id: self._open_from_explorer(fid))
        self._file_row_widgets[file.id] = row

    def _row_hover(self, row, icon_lbl, name_lbl, hover: bool, active: bool):
        if active:
            return
        bg = COLORS["hover_bg"] if hover else COLORS["panel_bg"]
        row.configure(bg=bg)
        icon_lbl.configure(bg=bg)
        name_lbl.configure(bg=bg)

    def _open_from_explorer(self, file_id: str):
        if file_id not in self.open_file_ids:
            self.open_file_ids.append(file_id)
        self.open_file(file_id)

    def _icon_for_file(self, file: WorkspaceFile) -> str:
        mapping = {
            "javascript": "JS", "typescript": "TS", "python": "PY",
            "java": "JV", "cpp": "C+", "reglal": "RL",
        }
        return mapping.get(file.language, "··")

    # ============================================================================
    # Tabs del editor
    # ============================================================================

    def refresh_open_tabs(self):
        for child in self.tab_strip.winfo_children():
            child.destroy()
        self._tab_widgets.clear()
        # Mantener el orden y filtrar archivos que sigan existiendo.
        existing_ids = {file.id for file in self.controller.files}
        self.open_file_ids = [fid for fid in self.open_file_ids if fid in existing_ids]
        if self.controller.current_file_id and self.controller.current_file_id not in self.open_file_ids:
            self.open_file_ids.append(self.controller.current_file_id)

        for fid in self.open_file_ids:
            file = self._file_by_id(fid)
            if file is None:
                continue
            tab = EditorTab(
                self.tab_strip,
                text=file.name,
                on_select=lambda f=fid: self.open_file(f),
                on_close=lambda f=fid: self._close_tab(f),
                active=(fid == self.controller.current_file_id),
            )
            tab.pack(side="left")
            self._tab_widgets[fid] = tab

    def _close_tab(self, file_id: str):
        if file_id not in self.open_file_ids:
            return
        self.open_file_ids.remove(file_id)
        if file_id == self.controller.current_file_id:
            if self.open_file_ids:
                self.open_file(self.open_file_ids[-1])
            elif self.controller.files:
                self.open_file(self.controller.files[0].id)
        self.refresh_open_tabs()

    def _file_by_id(self, file_id: str) -> WorkspaceFile | None:
        for file in self.controller.files:
            if file.id == file_id:
                return file
        return None

    # ============================================================================
    # Apertura, edición, guardado y análisis
    # ============================================================================

    def on_show(self):
        self.refresh_open_tabs()
        self.render_file_list()
        self.open_file(self.controller.current_file_id)
        self._update_mode_meta()

    def current_file(self) -> WorkspaceFile:
        for file in self.controller.files:
            if file.id == self.controller.current_file_id:
                return file
        return self.controller.files[0]

    def open_file(self, file_id: str):
        if not file_id:
            return
        if file_id not in {file.id for file in self.controller.files}:
            return
        self.controller.current_file_id = file_id
        self.current_file_id = file_id
        if file_id not in self.open_file_ids:
            self.open_file_ids.append(file_id)

        current = self.current_file()
        self._loading_file = True
        self.code_editor.delete("1.0", "end")
        self.code_editor.insert("1.0", current.content)
        self.code_editor.edit_modified(False)
        self._loading_file = False

        self.titlebar_subtitle.configure(text=f"  ▸ {current.name}  ·  {language_display_name(current.language)}")
        self.breadcrumb.configure(text=f"workspace  ›  {current.name}")
        self.status_lang.configure(text=language_display_name(current.language))

        self.refresh_open_tabs()
        self.render_file_list()
        self.update_line_numbers()
        self._highlight_current_line()
        self.update_caret_info()
        self.analyze_current_file()
        self.code_editor.focus_set()

    def on_code_modified(self, _event=None):
        if self._loading_file:
            self.code_editor.edit_modified(False)
            return
        if not self.code_editor.edit_modified():
            return
        current = self.current_file()
        current.content = self.code_editor.get("1.0", "end-1c")
        self.update_line_numbers()
        self._highlight_current_line()
        self.update_caret_info()
        self.code_editor.edit_modified(False)
        if self.controller.settings.autoanalysis:
            self.schedule_analysis()
        else:
            self._set_status_main("Edición sin analizar (autoanálisis OFF)", state="warn")

    def on_caret_move(self, _event=None):
        self.update_caret_info()
        self._highlight_current_line()

    def schedule_analysis(self):
        if self._analysis_after_id is not None:
            self.after_cancel(self._analysis_after_id)
        self._analysis_after_id = self.after(250, self.analyze_current_file)

    def get_custom_rules_text(self) -> str:
        for file in self.controller.files:
            if file.name == CUSTOM_RULES_FILE or file.language == "reglal":
                return file.content
        return ""

    def analyze_current_file(self):
        if self._analysis_after_id is not None:
            try:
                self.after_cancel(self._analysis_after_id)
            except tk.TclError:
                pass
            self._analysis_after_id = None
        current = self.current_file()
        result = analyzer.analyze(
            current.language,
            current.content,
            options=self.controller.settings.to_dict(),
            custom_rules_text=self.get_custom_rules_text(),
            file_name=current.name,
        )
        self.last_result = result
        self.rules_meta_label.configure(text=f"{len(result.compiled_rules)} reglas")
        if current.language == "reglal":
            has_error = any(issue.severity == "error" for issue in result.issues)
            self._set_status_main(
                "ReglaL inválido" if has_error else "ReglaL OK",
                state="error" if has_error else "ok",
            )
        else:
            self._set_status_main("Análisis OK", state="ok")
        self.update_rule_filter_options()
        self.render_problems()

    def update_rule_filter_options(self):
        current_value = self.rule_filter_var.get() or "Todas"
        values = ["Todas"] + sorted({issue.rule for issue in self.last_result.issues})
        self.rule_filter.configure(values=values)
        if current_value in values:
            self.rule_filter_var.set(current_value)
        else:
            self.rule_filter_var.set("Todas")

    def filtered_issues(self) -> list[Issue]:
        severity = self.severity_filter_var.get()
        rule = self.rule_filter_var.get()
        issues = self.last_result.issues
        if severity and severity != "Todas":
            issues = [issue for issue in issues if issue.severity == severity]
        if rule and rule != "Todas":
            issues = [issue for issue in issues if issue.rule == rule]
        return issues

    def render_problems(self):
        for child in self.problem_container.inner.winfo_children():
            child.destroy()
        issues = self.filtered_issues()
        counts = analyzer.group_counts(self.last_result.issues)
        self.status_errors.configure(text=f"{ICON_ERROR} {counts.get('error', 0)}")
        self.status_warnings.configure(text=f"{ICON_WARNING} {counts.get('warning', 0)}")

        if not issues:
            tk.Label(
                self.problem_container.inner,
                text="Sin problemas detectados con los filtros actuales.",
                bg=COLORS["panel_bg"], fg=COLORS["text_muted"], font=UI_TINY,
                padx=12, pady=10, wraplength=210, justify="left",
            ).pack(fill="x")
            return

        for issue in issues:
            self._issue_card(issue)

    def _issue_card(self, issue: Issue):
        severity_color = SEVERITY_COLOR.get(issue.severity, COLORS["text_muted"])
        glyph = SEVERITY_GLYPH.get(issue.severity, ICON_INFO)

        card = tk.Frame(self.problem_container.inner, bg=COLORS["panel_bg"], bd=0, highlightthickness=0)
        card.pack(fill="x", padx=2, pady=1)

        # Indicador izquierdo de severidad.
        indicator = tk.Frame(card, bg=severity_color, width=2)
        indicator.pack(side="left", fill="y")

        body = tk.Frame(card, bg=COLORS["panel_bg"])
        body.pack(side="left", fill="x", expand=True, padx=8, pady=6)

        header = tk.Frame(body, bg=COLORS["panel_bg"])
        header.pack(fill="x")
        tk.Label(header, text=glyph, bg=COLORS["panel_bg"], fg=severity_color, font=UI_SMALL).pack(side="left")
        tk.Label(
            header, text=f"L{issue.line}:C{issue.column}",
            bg=COLORS["panel_bg"], fg=COLORS["text_muted"], font=UI_TINY,
        ).pack(side="left", padx=6)
        tk.Label(
            header, text=issue.rule,
            bg=COLORS["panel_bg"], fg=COLORS["text_muted"], font=UI_TINY,
        ).pack(side="right")

        body_text = (
            beginner_issue_text(issue) if self.controller.settings.mode == "principiante"
            else compact_issue_text(issue)
        )
        tk.Label(
            body, text=body_text,
            bg=COLORS["panel_bg"], fg=COLORS["text"], font=UI_TINY,
            justify="left", anchor="w", wraplength=200,
        ).pack(fill="x", pady=(4, 0))

        for widget in (card, body, indicator, *body.winfo_children(),
                       *(child for h in body.winfo_children() if isinstance(h, tk.Frame) for child in h.winfo_children())):
            widget.bind("<Enter>", lambda _e, c=card, b=body: self._issue_hover(c, b, True))
            widget.bind("<Leave>", lambda _e, c=card, b=body: self._issue_hover(c, b, False))
            widget.bind("<Button-1>", lambda _e, l=issue.line, col=issue.column: self.jump_to_line(l, col))

    def _issue_hover(self, card, body, hover: bool):
        bg = COLORS["hover_bg"] if hover else COLORS["panel_bg"]
        card.configure(bg=bg)
        body.configure(bg=bg)
        for child in body.winfo_children():
            try:
                child.configure(bg=bg)
                if isinstance(child, tk.Frame):
                    for sub in child.winfo_children():
                        sub.configure(bg=bg)
            except tk.TclError:
                pass

    def jump_to_line(self, line: int, column: int):
        index = f"{line}.{max(0, column - 1)}"
        self.code_editor.mark_set("insert", index)
        self.code_editor.see(index)
        self.line_numbers.yview_moveto(self.code_editor.yview()[0])
        self.code_editor.focus_set()
        self.update_caret_info()
        self._highlight_current_line()

    # ============================================================================
    # Editor: scroll, gutter, current line, posición
    # ============================================================================

    def on_editor_scroll(self, *args):
        self.editor_scroll.set(*args)
        self.line_numbers.yview_moveto(args[0])

    def on_scrollbar(self, *args):
        self.code_editor.yview(*args)
        self.line_numbers.yview(*args)

    def sync_line_numbers_from_editor(self, _event=None):
        self.after(1, lambda: self.line_numbers.yview_moveto(self.code_editor.yview()[0]))

    def update_line_numbers(self):
        content = self.code_editor.get("1.0", "end-1c")
        line_count = max(1, len(content.splitlines()) or 1)
        lines = "\n".join(str(i) for i in range(1, line_count + 1))
        self.line_numbers.configure(state="normal")
        self.line_numbers.delete("1.0", "end")
        self.line_numbers.insert("1.0", lines)
        self.line_numbers.tag_remove("current", "1.0", "end")
        self.line_numbers.configure(state="disabled")
        self.line_numbers.yview_moveto(self.code_editor.yview()[0])
        # Re-aplicar el resaltado de la línea actual del gutter.
        self._highlight_current_line()

    def _highlight_current_line(self):
        try:
            insert_index = self.code_editor.index("insert")
            line, _ = insert_index.split(".")
            self.code_editor.tag_remove("current_line", "1.0", "end")
            self.code_editor.tag_add("current_line", f"{line}.0", f"{line}.0 lineend +1c")
            self.code_editor.tag_lower("current_line")  # detrás del texto y selección
            # Gutter: marcar la línea actual con color destacado.
            self.line_numbers.configure(state="normal")
            self.line_numbers.tag_remove("current", "1.0", "end")
            self.line_numbers.tag_add("current", f"{line}.0", f"{line}.end")
            self.line_numbers.configure(state="disabled")
        except tk.TclError:
            pass

    def update_caret_info(self, _event=None):
        try:
            index = self.code_editor.index("insert")
        except tk.TclError:
            return
        line, column = index.split(".")
        self.status_position.configure(text=f"Ln {line}, Col {int(column) + 1}")

    # ============================================================================
    # Acciones (file/save/settings/etc.)
    # ============================================================================

    def create_new_file(self):
        name = simpledialog.askstring("Nuevo archivo", "Nombre del nuevo archivo (ejemplo: util.py):", parent=self)
        if not name:
            return
        safe_name = name.strip()
        if any(file.name == safe_name for file in self.controller.files):
            messagebox.showwarning("Archivo existente", "Ya existe un archivo con ese nombre.")
            return
        language = infer_language_from_name(safe_name)
        new_file = WorkspaceFile(id=safe_name, name=safe_name, language=language, content=starter_for_language(language))
        self.controller.files.append(new_file)
        self.controller.current_file_id = new_file.id
        self.open_file_ids.append(new_file.id)
        save_state(self.controller.files, self.controller.settings)
        self.refresh_open_tabs()
        self.render_file_list()
        self.open_file(new_file.id)

    def save_current_file(self):
        current = self.current_file()
        current.content = self.code_editor.get("1.0", "end-1c")
        if current.language == "reglal" or current.name == CUSTOM_RULES_FILE:
            validation = compile_rules(current.content)
            if validation.errors:
                messagebox.showwarning(
                    "ReglaL inválido",
                    "No se guardó reglas.rgl porque contiene errores sintácticos o semánticos.",
                )
                self._set_status_main("Guardado bloqueado: ReglaL inválido", state="error")
                return
        save_state(self.controller.files, self.controller.settings)
        self.render_file_list()
        self._set_status_main(f"{current.name} guardado", state="ok")
        self.analyze_current_file()
        # Si se guardó reglas.rgl desde el editor principal, refleja el cambio
        # también en el panel inferior de reglas en vivo.
        if current.language == "reglal" or current.name == CUSTOM_RULES_FILE:
            self._refresh_live_rules_panel()

    def export_current_summary(self):
        current = self.current_file()
        issues = self.filtered_issues()
        default_path = REPORTS_DIR / f"resumen_{current.name}.txt"
        path = filedialog.asksaveasfilename(
            title="Exportar resumen actual", defaultextension=".txt",
            initialfile=default_path.name, initialdir=str(REPORTS_DIR),
            filetypes=[("Texto", "*.txt"), ("Todos", "*.*")],
        )
        if not path:
            return
        lines = [f"Resumen de incidencias · {current.name}", "=" * 48, ""]
        for issue in issues:
            lines.append(f"[{issue.severity.upper()}] L{issue.line}:C{issue.column} · {issue.rule}")
            lines.append(issue.message)
            if issue.suggestion:
                lines.append(f"Sugerencia: {issue.suggestion}")
            if issue.excerpt:
                lines.append(f"Contexto: {issue.excerpt.strip()}")
            lines.append("")
        Path(path).write_text("\n".join(lines), encoding="utf-8")
        self._set_status_main(f"Resumen exportado: {Path(path).name}", state="ok")

    def open_report(self):
        report_data = analyzer.analyze_workspace(self.controller.files, settings=self.controller.settings.to_dict())
        ReportDialog(self, report_data)

    def open_settings(self):
        SettingsDialog(self, self.controller.settings, on_save=self.apply_settings)

    def open_rules_editor(self):
        from .rules import RulesDialog
        RulesDialog(
            self, current_text=self.get_custom_rules_text(), on_save=self.apply_rules_changes,
        )

    def apply_settings(self, settings: Settings):
        self.controller.settings = settings
        self._update_mode_meta()
        save_state(self.controller.files, self.controller.settings)
        self.analyze_current_file()

    def apply_rules_changes(self, new_rules_text: str):
        target = next(
            (f for f in self.controller.files
             if f.name == CUSTOM_RULES_FILE or f.language == "reglal"),
            None,
        )
        if target is None:
            target = WorkspaceFile(
                id=CUSTOM_RULES_FILE, name=CUSTOM_RULES_FILE,
                language="reglal", content=new_rules_text,
            )
            self.controller.files.append(target)
        else:
            target.content = new_rules_text
        save_state(self.controller.files, self.controller.settings)
        self.refresh_open_tabs()
        self.render_file_list()
        if self.controller.current_file_id == target.id:
            self._loading_file = True
            self.code_editor.delete("1.0", "end")
            self.code_editor.insert("1.0", target.content)
            self.code_editor.edit_modified(False)
            self._loading_file = False
        self._set_status_main("Reglas actualizadas", state="ok")
        self.analyze_current_file()
        # Mantiene el panel inferior de reglas en vivo sincronizado.
        # set_content es no-op si el texto coincide con el ya cargado.
        self._refresh_live_rules_panel()

    # ============================================================================
    # Live rules panel — toggle, sync y callback de apply
    # ============================================================================

    def _on_live_rules_apply(self, text: str):
        """Callback del LiveRulesPanel cuando el usuario produce reglas válidas.

        Persiste el texto vía ``apply_rules_changes`` (mismo camino que el
        diálogo de reglas), lo que dispara reanálisis y guardado en disco.
        """
        self.apply_rules_changes(text)

    def _refresh_live_rules_panel(self):
        """Recarga el panel inferior con el contenido vigente de reglas.rgl."""
        if not hasattr(self, "live_rules_panel"):
            return
        self.live_rules_panel.set_content(self.get_custom_rules_text())

    def toggle_live_rules(self):
        """Muestra u oculta el panel inferior de reglas en vivo."""
        self._live_rules_visible = not self._live_rules_visible
        if self._live_rules_visible:
            self.live_rules_panel.grid()
        else:
            self.live_rules_panel.grid_remove()
        if "live_rules" in self._activity_buttons:
            self._activity_buttons["live_rules"].set_selected(self._live_rules_visible)

    # ============================================================================
    # Status bar helpers
    # ============================================================================

    def _set_status_main(self, text: str, state: str = "ok"):
        glyph = {"ok": ICON_OK, "warn": ICON_WARNING, "error": ICON_ERROR}.get(state, ICON_INFO)
        self.status_main.configure(text=f"{glyph} {text}")

    def _update_mode_meta(self):
        mode_text = "Principiante" if self.controller.settings.mode == "principiante" else "Avanzado"
        autoanalysis_text = "ON" if self.controller.settings.autoanalysis else "OFF"
        self.status_mode.configure(text=f"Modo: {mode_text} · Auto: {autoanalysis_text}")
