"""Paleta y tipografías inspiradas en VS Code Dark+, adaptadas a Tkinter.

Tkinter no soporta canales alpha ni temas dinámicos; los valores aquí son
opacos y elegidos para mantener contraste y jerarquía similar a VS Code.
"""
from __future__ import annotations


COLORS = {
    # Superficies principales (orden creciente de elevación visual).
    "editor_bg": "#1e1e1e",        # área del editor
    "panel_bg": "#252526",          # sidebar, panel inferior
    "activity_bg": "#333333",       # activity bar lateral izquierda
    "title_bg": "#3c3c3c",          # title bar / header
    "tab_bg": "#2d2d2d",            # tabs inactivas
    "tab_active_bg": "#1e1e1e",     # tab activa (mismo que editor)
    "hover_bg": "#2a2d2e",          # hover en items de listas
    "selection_bg": "#37373d",      # selección en lista
    "active_selection_bg": "#04395e",  # ítem activo seleccionado

    # Bordes y separadores (sin alpha; tonos neutros).
    "border": "#3f3f46",
    "border_soft": "#2a2a2a",
    "focus_border": "#007acc",

    # Texto.
    "text": "#cccccc",
    "text_strong": "#ffffff",
    "text_muted": "#858585",
    "text_dim": "#6f6f6f",

    # Acentos.
    "accent": "#0e639c",            # botón primario
    "accent_hover": "#1177bb",
    "accent_active": "#0a4f7c",
    "link": "#3794ff",

    # Status bar (VS Code azul).
    "status_bg": "#007acc",
    "status_fg": "#ffffff",
    "status_hover_bg": "#1f8ad2",

    # Severidad (Problems panel y badges).
    "error": "#f14c4c",
    "error_bg": "#5a1d1d",
    "warn": "#cca700",
    "warn_bg": "#5a4a00",
    "info": "#75beff",
    "info_bg": "#1c3c5a",
    "ok": "#73c991",

    # Compatibilidad con código antiguo (alias).
    # Estos alias existen para no romper imports previos a la fase UI.
    "bg": "#1e1e1e",
    "bg_soft": "#252526",
    "bg_panel": "#333333",
    "card": "#2d2d2d",
    "line": "#3f3f46",
    "muted": "#858585",
    "accent2": "#0e639c",
    "success": "#73c991",
    "chip": "#2d2d2d",
    "code": "#1e1e1e",
}


# Tipografía. Segoe UI es nativa en Windows; en otras plataformas Tk hace fallback.
FONT_FAMILY_UI = "Segoe UI"
FONT_FAMILY_MONO = "Consolas"

UI_TINY = (FONT_FAMILY_UI, 9)
UI_SMALL = (FONT_FAMILY_UI, 10)
UI_REGULAR = (FONT_FAMILY_UI, 11)
UI_MEDIUM = (FONT_FAMILY_UI, 12)
UI_LARGE = (FONT_FAMILY_UI, 14)
UI_TITLE = (FONT_FAMILY_UI, 18, "bold")
UI_HERO = (FONT_FAMILY_UI, 30, "bold")

UI_BOLD_SMALL = (FONT_FAMILY_UI, 10, "bold")
UI_BOLD = (FONT_FAMILY_UI, 11, "bold")
UI_BOLD_MEDIUM = (FONT_FAMILY_UI, 12, "bold")
UI_BOLD_LARGE = (FONT_FAMILY_UI, 14, "bold")

CODE_FONT = (FONT_FAMILY_MONO, 12)
CODE_FONT_SMALL = (FONT_FAMILY_MONO, 11)
# IMPORTANTE: el gutter de números de línea DEBE usar la misma fuente que el
# editor de código. Tk renderiza cada widget Text con su propia altura de línea
# (derivada de la fuente), así que si el gutter usa una fuente más pequeña, el
# scroll se desincroniza progresivamente con el editor de código.
GUTTER_FONT = CODE_FONT
ICON_FONT = (FONT_FAMILY_UI, 18)
ICON_FONT_SMALL = (FONT_FAMILY_UI, 14)

# Aliases retro-compatibles con módulos antiguos (home.py, dialogs.py, etc.).
MONO = CODE_FONT
MONO_SMALL = CODE_FONT_SMALL
SANS = UI_REGULAR
SANS_BOLD = UI_BOLD
TITLE = UI_HERO
SECTION = (FONT_FAMILY_UI, 19, "bold")
CARD_TITLE = UI_BOLD_MEDIUM
SMALL = UI_TINY
