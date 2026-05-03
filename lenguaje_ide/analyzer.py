from __future__ import annotations

import bisect
import re
from collections import Counter, defaultdict
from dataclasses import asdict
from typing import Iterable

from .models import AnalysisResult, Issue, ParseResult, WorkspaceFile
from .reglal import compile_rules

BUILTIN_RULES_TEXT = r'''
// Reglas base del proyecto Lenguaje IDE
regla no-var {
    en: javascript, typescript
    severidad: warning
    patron: /\bvar\b/g
    mensaje: "Evita usar var. Usa let o const."
}

regla no-console {
    en: javascript, typescript
    severidad: info
    patron: /\bconsole\.log\s*\(/g
    mensaje: "Evita dejar console.log en código de producción."
}

regla no-eval-js {
    en: javascript, typescript
    severidad: error
    patron: /\beval\s*\(/g
    mensaje: "Nunca uses eval(); es un riesgo de seguridad."
}

regla no-print-debug {
    en: python
    severidad: info
    patron: /\bprint\s*\(/g
    mensaje: "Evita dejar print() de depuración en código final."
}

regla no-eval-py {
    en: python
    severidad: error
    patron: /\beval\s*\(/g
    mensaje: "Nunca uses eval() en Python."
}

regla no-exec-py {
    en: python
    severidad: error
    patron: /\bexec\s*\(/g
    mensaje: "exec() ejecuta código dinámico y debe evitarse."
}

regla wildcard-import {
    en: python
    severidad: warning
    patron: /from\s+[A-Za-z0-9_\.]+\s+import\s+\*/g
    mensaje: "Evita wildcard import; reduce claridad y puede contaminar el espacio de nombres."
}

regla system-out {
    en: java
    severidad: info
    patron: /System\.out\.println\s*\(/g
    mensaje: "System.out.println suele indicar depuración temporal."
}

regla using-namespace-std {
    en: cpp
    severidad: warning
    patron: /using\s+namespace\s+std\s*;/g
    mensaje: "Evita using namespace std en código mantenible."
}

regla no-gets {
    en: cpp
    severidad: error
    patron: /\bgets\s*\(/g
    mensaje: "gets() es inseguro y está obsoleto."
}

regla typescript-any {
    en: typescript
    severidad: warning
    patron: /:\s*any\b|<\s*any\s*>/g
    mensaje: "Evita any; pierde seguridad de tipos."
}
'''

DEFAULT_OPTIONS = {
    "max_line_length": 120,
    "flag_generic_names": True,
}

RULE_EXPLANATIONS = {
    "no-var": "var tiene alcance confuso y suele producir errores de mantenimiento.",
    "no-console": "Los mensajes de depuración deberían retirarse antes de entregar el código.",
    "no-eval-js": "eval ejecuta texto como código y abre riesgos de seguridad.",
    "no-eval-py": "eval ejecuta texto arbitrario y puede comprometer el sistema.",
    "no-exec-py": "exec también ejecuta código dinámico y complica la trazabilidad.",
    "wildcard-import": "Importar todo oculta el origen real de los símbolos.",
    "system-out": "Los println de depuración ensucian la salida del programa.",
    "using-namespace-std": "Importar todo std puede generar colisiones y confusión.",
    "no-gets": "gets está obsoleta porque no limita el tamaño de entrada.",
    "typescript-any": "any elimina la ventaja principal de TypeScript: el tipado.",
    "comparaciones": "Las comparaciones estrictas evitan conversiones implícitas difíciles de rastrear.",
    "bare-except": "Capturar todo impide saber qué error real ocurrió.",
    "global-state": "El estado global aumenta el acoplamiento entre partes del programa.",
    "catch-exception": "Capturar Exception de forma genérica vuelve opaco el manejo de errores.",
    "string-comparison": "En Java, usar == con String compara referencias en lugar de contenido.",
    "public-field": "Los atributos públicos facilitan cambios inesperados desde cualquier clase.",
    "raw-new": "La memoria manual requiere más cuidado y es fácil olvidar liberar recursos.",
    "goto": "goto dificulta seguir el flujo lógico del programa.",
    "long-line": "Las líneas muy largas reducen legibilidad y dificultan revisión.",
    "tabs": "La indentación consistente ayuda a leer y mantener el código.",
    "indentation": "La indentación irregular genera ruido visual y errores de estructura.",
    "todo": "Un TODO indica trabajo pendiente que conviene planear o resolver.",
    "descriptive-names": "Los nombres genéricos no expresan intención ni contexto.",
    "commented-functions": "Las funciones clave deberían documentar intención o comportamiento.",
    "missing-tests": "Sin pruebas es más difícil detectar regresiones.",
    "missing-readme": "Un README ayuda a entender el proyecto y su ejecución.",
}

RULE_SUGGESTIONS = {
    "no-var": "Cambia var por let o const según necesites mutabilidad.",
    "no-console": "Usa logging controlado o elimina la salida temporal.",
    "no-eval-js": "Reemplaza eval por una estructura segura o una función explícita.",
    "no-eval-py": "Evita eval; usa funciones, diccionarios o validación previa.",
    "no-exec-py": "Prefiere funciones registradas o un intérprete controlado.",
    "wildcard-import": "Importa solo los símbolos que realmente uses.",
    "system-out": "Sustituye la depuración directa por un logger o pruebas.",
    "using-namespace-std": "Usa std:: de forma explícita.",
    "no-gets": "Usa fgets, std::getline o una alternativa segura.",
    "typescript-any": "Declara tipos específicos o usa unknown.",
    "comparaciones": "En JavaScript y TypeScript usa === y !==.",
    "bare-except": "Captura excepciones concretas y maneja cada caso.",
    "global-state": "Encapsula el estado en objetos o parámetros.",
    "catch-exception": "Atrapa clases de excepción más específicas.",
    "string-comparison": "Usa equals() para comparar cadenas en Java.",
    "public-field": "Haz el atributo private y expón getters/setters si hace falta.",
    "raw-new": "Prefiere RAII, stack objects o smart pointers.",
    "goto": "Sustituye goto por funciones, bucles o returns claros.",
    "long-line": "Divide la línea en varias expresiones o extrae variables.",
    "tabs": "Usa 4 espacios en lugar de tabuladores.",
    "indentation": "Mantén indentación uniforme de 4 espacios.",
    "todo": "Resuelve el pendiente o documenta cuándo se atenderá.",
    "descriptive-names": "Elige nombres que expliquen el propósito real.",
    "commented-functions": "Agrega un comentario breve o docstring antes de la función.",
    "missing-tests": "Agrega al menos un archivo de pruebas para validar comportamiento.",
    "missing-readme": "Incluye un README con objetivo, ejecución y estructura.",
}


def line_starts(text: str) -> list[int]:
    starts = [0]
    for index, char in enumerate(text):
        if char == "\n":
            starts.append(index + 1)
    return starts


def position_from_index(index: int, starts: list[int]) -> tuple[int, int]:
    line_index = bisect.bisect_right(starts, index) - 1
    line = line_index + 1
    column = index - starts[line_index] + 1
    return line, column


def severity_weight(severity: str) -> int:
    return {"error": 3, "warning": 2, "info": 1}.get(severity, 0)


def attach_help(issue: Issue) -> Issue:
    if not issue.suggestion:
        issue.suggestion = RULE_SUGGESTIONS.get(issue.rule, "Revisa esta incidencia y ajusta el código de forma más clara y segura.")
    return issue


def add_issue(issues: list[Issue], issue: Issue) -> None:
    issues.append(attach_help(issue))


def apply_regex_rules(language: str, code: str, compiled_rules, issues: list[Issue], file_name: str = "") -> None:
    starts = line_starts(code)
    lines = code.splitlines() or [""]
    for rule in compiled_rules:
        if language not in rule.languages:
            continue
        matches = list(rule.regex.finditer(code))
        for match in matches[:50]:
            line, column = position_from_index(match.start(), starts)
            excerpt = lines[line - 1] if 0 <= line - 1 < len(lines) else ""
            add_issue(
                issues,
                Issue(
                    severity=rule.severity,
                    line=line,
                    column=column,
                    message=rule.message,
                    rule=rule.name,
                    excerpt=excerpt,
                    file_name=file_name,
                ),
            )


def apply_common_heuristics(language: str, code: str, options: dict, issues: list[Issue], file_name: str = "") -> None:
    lines = code.splitlines() or [""]
    # Solo nombres claramente "placeholder"; se omite "data" y "test" porque
    # son válidos en muchos dominios (modelos, pytest, fixtures, etc.).
    # El lookbehind evita que se dispare en accesos por atributo (obj.tmp).
    generic_name_regex = re.compile(r"(?<!\.)\b(foo|bar|baz|qux|tmp|temp)\b")
    todo_regex = re.compile(r"\b(TODO|FIXME)\b")

    for index, line in enumerate(lines, start=1):
        if len(line) > int(options.get("max_line_length", 120)):
            add_issue(
                issues,
                Issue(
                    severity="warning",
                    line=index,
                    column=int(options.get("max_line_length", 120)) + 1,
                    message=f"La línea supera el límite configurado de {int(options.get('max_line_length', 120))} caracteres.",
                    rule="long-line",
                    excerpt=line,
                    file_name=file_name,
                ),
            )
        if "\t" in line:
            add_issue(
                issues,
                Issue(
                    severity="info",
                    line=index,
                    column=line.index("\t") + 1,
                    message="Evita tabulaciones duras; usa espacios para una indentación consistente.",
                    rule="tabs",
                    excerpt=line,
                    file_name=file_name,
                ),
            )
        if line.strip():
            leading_spaces = len(line) - len(line.lstrip(" "))
            if line.startswith(" ") and leading_spaces % 4 != 0:
                add_issue(
                    issues,
                    Issue(
                        severity="warning",
                        line=index,
                        column=1,
                        message="La indentación no es múltiplo de 4 espacios.",
                        rule="indentation",
                        excerpt=line,
                        file_name=file_name,
                    ),
                )
        todo_match = todo_regex.search(line)
        if todo_match:
            add_issue(
                issues,
                Issue(
                    severity="info",
                    line=index,
                    column=todo_match.start() + 1,
                    message="Existe un TODO/FIXME pendiente en esta línea.",
                    rule="todo",
                    excerpt=line,
                    file_name=file_name,
                ),
            )
        if options.get("flag_generic_names", True):
            generic_match = generic_name_regex.search(line)
            if generic_match:
                add_issue(
                    issues,
                    Issue(
                        severity="warning",
                        line=index,
                        column=generic_match.start() + 1,
                        message="Usa nombres más descriptivos para variables o funciones.",
                        rule="descriptive-names",
                        excerpt=line,
                        file_name=file_name,
                    ),
                )

    apply_language_heuristics(language, lines, issues, file_name=file_name)
    apply_comment_heuristics(language, lines, issues, file_name=file_name)


def apply_language_heuristics(language: str, lines: list[str], issues: list[Issue], file_name: str = "") -> None:
    eqeqeq_pattern = re.compile(r"(?:^|[^=!<>])(==|!=)(?=[^=]|$)")
    for line_no, line in enumerate(lines, start=1):
        if language in {"javascript", "typescript"}:
            match = eqeqeq_pattern.search(line)
            if match:
                add_issue(
                    issues,
                    Issue(
                        severity="warning",
                        line=line_no,
                        column=match.start(1) + 1,
                        message="Usa === o !== para comparaciones estrictas.",
                        rule="eqeqeq",
                        excerpt=line,
                        file_name=file_name,
                    ),
                )

        if language == "python":
            if re.search(r"^\s*except\s*:", line):
                add_issue(
                    issues,
                    Issue(
                        severity="warning",
                        line=line_no,
                        column=line.find("except") + 1,
                        message="Evita usar except: sin especificar la excepción.",
                        rule="bare-except",
                        excerpt=line,
                        file_name=file_name,
                    ),
                )
            if re.search(r"^\s*global\s+\w+", line):
                add_issue(
                    issues,
                    Issue(
                        severity="warning",
                        line=line_no,
                        column=line.find("global") + 1,
                        message="El uso de global aumenta el acoplamiento del programa.",
                        rule="global-state",
                        excerpt=line,
                        file_name=file_name,
                    ),
                )

        if language == "java":
            if re.search(r"catch\s*\(\s*Exception\s+\w+\s*\)", line):
                add_issue(
                    issues,
                    Issue(
                        severity="warning",
                        line=line_no,
                        column=line.find("catch") + 1,
                        message="Capturar Exception de forma genérica oculta errores específicos.",
                        rule="catch-exception",
                        excerpt=line,
                        file_name=file_name,
                    ),
                )
            if re.search(r"if\s*\([^)]*==[^)]*\)", line):
                add_issue(
                    issues,
                    Issue(
                        severity="warning",
                        line=line_no,
                        column=line.find("==") + 1,
                        message="Revisa el uso de ==; para String suele preferirse equals().",
                        rule="string-comparison",
                        excerpt=line,
                        file_name=file_name,
                    ),
                )
            if re.search(r"public\s+(?!class|interface|enum)(?!static final)(?:static\s+)?[A-Za-z0-9_<>\[\]]+\s+[A-Za-z0-9_]+\s*;", line):
                add_issue(
                    issues,
                    Issue(
                        severity="warning",
                        line=line_no,
                        column=line.find("public") + 1,
                        message="Evita exponer atributos mutables como public.",
                        rule="public-field",
                        excerpt=line,
                        file_name=file_name,
                    ),
                )

        if language == "cpp":
            raw_new_match = re.search(r"\bnew\s+[A-Za-z_]", line)
            if raw_new_match:
                add_issue(
                    issues,
                    Issue(
                        severity="warning",
                        line=line_no,
                        column=raw_new_match.start() + 1,
                        message="Considera smart pointers o RAII en lugar de new/delete manual.",
                        rule="raw-new",
                        excerpt=line,
                        file_name=file_name,
                    ),
                )
            goto_match = re.search(r"\bgoto\b", line)
            if goto_match:
                add_issue(
                    issues,
                    Issue(
                        severity="warning",
                        line=line_no,
                        column=goto_match.start() + 1,
                        message="Evita goto; dificulta el flujo y el mantenimiento del programa.",
                        rule="goto",
                        excerpt=line,
                        file_name=file_name,
                    ),
                )


def _function_line_pattern(language: str) -> re.Pattern[str] | None:
    patterns = {
        "python": re.compile(r"^\s*def\s+[A-Za-z_][A-Za-z0-9_]*\s*\("),
        "javascript": re.compile(r"^\s*(function\s+[A-Za-z_][A-Za-z0-9_]*\s*\(|(?:const|let|var)\s+[A-Za-z_][A-Za-z0-9_]*\s*=\s*\([^)]*\)\s*=>)"),
        "typescript": re.compile(r"^\s*(function\s+[A-Za-z_][A-Za-z0-9_]*\s*\(|(?:const|let|var)\s+[A-Za-z_][A-Za-z0-9_]*\s*=\s*\([^)]*\)\s*=>)"),
        "java": re.compile(r"^\s*(public|private|protected)?\s*(static\s+)?[A-Za-z0-9_<>,\[\]]+\s+[A-Za-z_][A-Za-z0-9_]*\s*\([^;]*\)\s*\{"),
        "cpp": re.compile(r"^\s*[A-Za-z_:<>~][A-Za-z0-9_:<>~\*&\s]*\s+[A-Za-z_][A-Za-z0-9_]*\s*\([^;]*\)\s*\{"),
    }
    return patterns.get(language)


def apply_comment_heuristics(language: str, lines: list[str], issues: list[Issue], file_name: str = "") -> None:
    pattern = _function_line_pattern(language)
    if pattern is None:
        return

    for line_no, line in enumerate(lines, start=1):
        if not pattern.search(line):
            continue
        previous = line_no - 2
        found_comment = False
        while previous >= 0 and not lines[previous].strip():
            previous -= 1
        if previous >= 0:
            prev_line = lines[previous].strip()
            if prev_line.startswith(("#", "//", "/*", "*", "\"\"\"", "'''")):
                found_comment = True
        if language == "python" and line_no < len(lines):
            next_line = lines[line_no].strip() if line_no < len(lines) else ""
            if next_line.startswith(("\"\"\"", "'''")):
                found_comment = True
        if not found_comment:
            add_issue(
                issues,
                Issue(
                    severity="info",
                    line=line_no,
                    column=1,
                    message="La función no tiene comentario o documentación mínima visible.",
                    rule="commented-functions",
                    excerpt=line,
                    file_name=file_name,
                ),
            )


def validate_reglal(code: str, file_name: str = "") -> AnalysisResult:
    result = compile_rules(code)
    issues: list[Issue] = []
    for index, error in enumerate(result.errors, start=1):
        add_issue(
            issues,
            Issue(
                severity="error",
                line=error.line or 1,
                column=error.column or 1,
                message=error.message,
                rule=f"reglal-{index}",
                file_name=file_name,
            ),
        )

    names: set[str] = set()
    for index, rule in enumerate(result.rules, start=1):
        if rule.name in names:
            add_issue(
                issues,
                Issue(
                    severity="warning",
                    line=1,
                    column=1,
                    message=f'La regla "{rule.name}" está repetida; revisa nombres duplicados.',
                    rule=f"duplicate-rule-{index}",
                    file_name=file_name,
                ),
            )
        names.add(rule.name)

    return AnalysisResult(issues=sorted(issues, key=_issue_sort_key), compiled_rules=result.compiled_rules, parse_result=result)


def analyze(language: str, code: str, options: dict | None = None, custom_rules_text: str = "", file_name: str = "") -> AnalysisResult:
    merged = {**DEFAULT_OPTIONS, **(options or {})}
    if language == "reglal":
        return validate_reglal(code, file_name=file_name)

    builtin = compile_rules(BUILTIN_RULES_TEXT)
    custom = compile_rules(custom_rules_text) if custom_rules_text.strip() else ParseResult(rules=[], errors=[], tokens=[], compiled_rules=[])

    issues: list[Issue] = []
    apply_regex_rules(language, code, builtin.compiled_rules, issues, file_name=file_name)
    if custom.compiled_rules:
        apply_regex_rules(language, code, custom.compiled_rules, issues, file_name=file_name)
    apply_common_heuristics(language, code, merged, issues, file_name=file_name)

    issues.sort(key=_issue_sort_key)
    return AnalysisResult(issues=issues, compiled_rules=[*builtin.compiled_rules, *custom.compiled_rules], parse_result=custom)


def analyze_workspace(files: list[WorkspaceFile], settings: dict | None = None) -> dict:
    custom_rules_text = ""
    for file in files:
        if file.language == "reglal" or file.name.lower() == "reglas.rgl":
            custom_rules_text = file.content
            break

    file_results: dict[str, AnalysisResult] = {}
    all_issues: list[Issue] = []
    for file in files:
        result = analyze(file.language, file.content, options=settings or {}, custom_rules_text=custom_rules_text, file_name=file.name)
        file_results[file.name] = result
        all_issues.extend(result.issues)

    structure_issues = analyze_project_structure(files)
    all_issues.extend(structure_issues)
    all_issues.sort(key=_issue_sort_key)

    grouped = group_counts(all_issues)
    by_rule = Counter(issue.rule for issue in all_issues)
    by_file = Counter(issue.file_name or "Proyecto" for issue in all_issues)

    improvement_plan = []
    for rule, count in by_rule.most_common(5):
        suggestion = RULE_SUGGESTIONS.get(rule, "Corrige primero esta incidencia recurrente.")
        improvement_plan.append({"rule": rule, "count": count, "suggestion": suggestion})

    return {
        "file_results": file_results,
        "all_issues": all_issues,
        "counts": grouped,
        "by_rule": by_rule,
        "by_file": by_file,
        "improvement_plan": improvement_plan,
        "structure_issues": structure_issues,
    }


_TEST_FILE_PATTERNS = [
    re.compile(r"^test_.+\.py$"),
    re.compile(r"^.+_test\.py$"),
    re.compile(r"^.+\.(test|spec)\.[jt]sx?$"),
    re.compile(r"^.+_test\.(cpp|cc|cxx)$"),
    re.compile(r"^test_.+\.(cpp|cc|cxx)$"),
    re.compile(r"^.+(Test|Tests)\.java$"),
    re.compile(r"^Test.+\.java$"),
]


def _looks_like_test_file(name: str) -> bool:
    lower = name.lower()
    if "/tests/" in lower or "/__tests__/" in lower or lower.startswith(("tests/", "__tests__/")):
        return True
    base = lower.rsplit("/", 1)[-1]
    return any(pattern.match(base) for pattern in _TEST_FILE_PATTERNS)


def analyze_project_structure(files: list[WorkspaceFile]) -> list[Issue]:
    issues: list[Issue] = []
    names = [file.name.lower() for file in files]
    if not any(name == "readme.md" for name in names):
        add_issue(
            issues,
            Issue(
                severity="info",
                line=1,
                column=1,
                message="No se detectó README.md en el proyecto.",
                rule="missing-readme",
                file_name="Proyecto",
            ),
        )
    if not any(_looks_like_test_file(file.name) for file in files):
        add_issue(
            issues,
            Issue(
                severity="warning",
                line=1,
                column=1,
                message="No se detectaron archivos de prueba (test_*.py, *_test.py, *.test.js, *Test.java, etc.).",
                rule="missing-tests",
                file_name="Proyecto",
            ),
        )
    return issues


def group_counts(issues: Iterable[Issue]) -> dict[str, int]:
    counts = {"error": 0, "warning": 0, "info": 0}
    for issue in issues:
        counts[issue.severity] = counts.get(issue.severity, 0) + 1
    return counts


def _issue_sort_key(issue: Issue):
    return (-severity_weight(issue.severity), issue.file_name or "", issue.line, issue.column)


def compact_issue_text(issue: Issue) -> str:
    return f"L{issue.line}:C{issue.column} · {issue.rule} · {issue.message}"


def beginner_issue_text(issue: Issue) -> str:
    explanation = RULE_EXPLANATIONS.get(issue.rule, "El sistema detectó una práctica que conviene revisar.")
    suggestion = issue.suggestion or RULE_SUGGESTIONS.get(issue.rule, "Corrige esta parte del código de forma más clara.")
    return f"{issue.message}\n\n¿Por qué importa? {explanation}\nSugerencia: {suggestion}"
