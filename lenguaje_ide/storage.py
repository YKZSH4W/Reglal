from __future__ import annotations

import json
from pathlib import Path

from .models import Settings, WorkspaceFile

BASE_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_DIR = BASE_DIR / "workspace"
STATE_FILE = WORKSPACE_DIR / "session.json"
REPORTS_DIR = BASE_DIR / "reportes"

CUSTOM_RULES_FILE = "reglas.rgl"


def default_files() -> list[WorkspaceFile]:
    return [
        WorkspaceFile(
            id="main.js",
            name="main.js",
            language="javascript",
            content="""// TODO: revisar nombres y seguridad
var total = 0;
function foo(usuario) {
    console.log(\"debug\");
    if (usuario == null) {
        eval(\"total = total + 1\");
    }
    return total;
}
""",
        ),
        WorkspaceFile(
            id="app.py",
            name="app.py",
            language="python",
            content="""from math import *
global contador

def test(x):
    print(\"debug\")
    try:
        return eval(x)
    except:
        return None
""",
        ),
        WorkspaceFile(
            id="Example.java",
            name="Example.java",
            language="java",
            content="""public class Example {
    public String name;

    public static void main(String[] args) {
        System.out.println(\"debug\");
        String a = \"hola\";
        if (a == \"hola\") {
            System.out.println(\"comparacion incorrecta\");
        }
        try {
            int x = 1 / 0;
        } catch (Exception e) {}
    }
}
""",
        ),
        WorkspaceFile(
            id="main.cpp",
            name="main.cpp",
            language="cpp",
            content="""#include <iostream>
using namespace std;

int main() {
    char name[20];
    gets(name);
    int* value = new int(5);
    goto salida;
salida:
    cout << name << endl;
    delete value;
    return 0;
}
""",
        ),
        WorkspaceFile(
            id="app.ts",
            name="app.ts",
            language="typescript",
            content="""var items: any = [];
function tmp(data: any) {
  console.log(\"debug\");
  if (data == null) {
    eval(\"items.push(data)\");
  }
  return items;
}
""",
        ),
        WorkspaceFile(
            id=CUSTOM_RULES_FILE,
            name=CUSTOM_RULES_FILE,
            language="reglal",
            content="""// Reglas personalizadas del proyecto
regla no-alert {
  en: javascript, typescript
  severidad: info
  patron: /\\balert\\s*\\(/g
  mensaje: \"Evita alert(); interrumpe la experiencia del usuario.\"
}

regla no-pass {
  en: python
  severidad: info
  patron: /^\\s*pass\\s*$/gm
  mensaje: \"Revisa si pass puede reemplazarse por una implementación real.\"
}
""",
        ),
    ]


def default_settings() -> Settings:
    return Settings()


def ensure_directories() -> None:
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def save_state(files: list[WorkspaceFile], settings: Settings) -> None:
    ensure_directories()
    payload = {
        "files": [file.to_dict() for file in files],
        "settings": settings.to_dict(),
    }
    STATE_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for file in files:
        (WORKSPACE_DIR / file.name).write_text(file.content, encoding="utf-8")


def load_state() -> tuple[list[WorkspaceFile], Settings]:
    ensure_directories()
    if not STATE_FILE.exists():
        files = default_files()
        settings = default_settings()
        save_state(files, settings)
        return files, settings

    try:
        payload = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        raw_files = payload.get("files", [])
        files = [WorkspaceFile(**item) for item in raw_files] if raw_files else default_files()
        raw_settings = payload.get("settings", {})
        settings = Settings(**{**default_settings().to_dict(), **raw_settings})
        return files, settings
    except (json.JSONDecodeError, OSError, TypeError, KeyError):
        # session.json ausente, corrupto o con esquema inválido → reiniciar.
        files = default_files()
        settings = default_settings()
        save_state(files, settings)
        return files, settings


def infer_language_from_name(name: str) -> str:
    lower = name.lower()
    if lower.endswith(".py"):
        return "python"
    if lower.endswith(".java"):
        return "java"
    if lower.endswith((".cpp", ".cc", ".cxx")):
        return "cpp"
    if lower.endswith(".ts"):
        return "typescript"
    if lower.endswith(".rgl"):
        return "reglal"
    return "javascript"


def starter_for_language(language: str) -> str:
    starters = {
        "javascript": "function nuevaFuncion() {\n  return true;\n}\n",
        "python": "def nueva_funcion():\n    return True\n",
        "java": "public class NuevoArchivo {\n    public static void main(String[] args) {\n    }\n}\n",
        "cpp": "#include <iostream>\n\nint main() {\n    return 0;\n}\n",
        "typescript": "function nuevaFuncion(valor: string): string {\n  return valor;\n}\n",
        "reglal": "regla nueva-regla {\n  en: javascript\n  severidad: warning\n  patron: /TODO/g\n  mensaje: \"Describe la observación que quieres mostrar.\"\n}\n",
    }
    return starters.get(language, "")


def normalized_extension(language: str) -> str:
    return {
        "javascript": ".js",
        "python": ".py",
        "java": ".java",
        "cpp": ".cpp",
        "typescript": ".ts",
        "reglal": ".rgl",
    }.get(language, ".txt")
