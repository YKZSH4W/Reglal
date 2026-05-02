from __future__ import annotations

import re
from .models import CompiledRule, ParseError, ParseResult, RuleDefinition, Token

SUPPORTED_LANGUAGES = ["javascript", "python", "java", "cpp", "typescript", "reglal"]
KEYWORDS = {"regla", "en", "severidad", "patron", "mensaje"}
SEVERITIES = {"error", "warning", "info"}


def create_syntax_error(message: str, token: Token | None = None) -> ParseError:
    return ParseError(
        type="syntax",
        message=message,
        line=token.line if token else 1,
        column=token.column if token else 1,
    )


class _Scanner:
    def __init__(self, text: str):
        self.text = text
        self.index = 0
        self.line = 1
        self.column = 1
        self.tokens: list[Token] = []
        self.errors: list[ParseError] = []

    def current(self) -> str | None:
        if self.index >= len(self.text):
            return None
        return self.text[self.index]

    def next(self) -> str | None:
        if self.index + 1 >= len(self.text):
            return None
        return self.text[self.index + 1]

    def advance(self, count: int = 1) -> None:
        for _ in range(count):
            if self.index >= len(self.text):
                return
            if self.text[self.index] == "\n":
                self.line += 1
                self.column = 1
            else:
                self.column += 1
            self.index += 1

    def add_token(self, token_type: str, value, start_line: int, start_column: int) -> None:
        self.tokens.append(Token(token_type, value, start_line, start_column))

    def scan(self) -> tuple[list[Token], list[ParseError]]:
        while self.index < len(self.text):
            char = self.current()
            if char is None:
                break

            if char in {" ", "\t", "\r"}:
                self.advance()
                continue

            if char == "\n":
                self.advance()
                continue

            if char == "/" and self.next() == "/":
                while self.index < len(self.text) and self.current() != "\n":
                    self.advance()
                continue

            if char in {"{", "}", ":", ","}:
                self.add_token(char, char, self.line, self.column)
                self.advance()
                continue

            if char in {'"', "'"}:
                self._scan_string(char)
                continue

            if char == "/":
                self._scan_regex()
                continue

            if re.match(r"[A-Za-z_]", char):
                self._scan_ident_or_keyword()
                continue

            self.errors.append(
                ParseError(type="syntax", message=f'Carácter inesperado: "{char}"', line=self.line, column=self.column)
            )
            self.advance()

        self.tokens.append(Token("EOF", "", self.line, self.column))
        return self.tokens, self.errors

    def _scan_string(self, quote: str) -> None:
        start_line = self.line
        start_column = self.column
        self.advance()
        value = ""
        closed = False
        while self.index < len(self.text):
            current = self.current()
            if current is None:
                break
            if current == "\\":
                escaped = self.next()
                if escaped is not None:
                    value += current + escaped
                    self.advance(2)
                    continue
            if current == quote:
                closed = True
                self.advance()
                break
            value += current
            self.advance()
        if not closed:
            self.errors.append(ParseError(type="syntax", message="Cadena sin cerrar.", line=start_line, column=start_column))
        else:
            self.add_token("STRING", value, start_line, start_column)

    def _scan_regex(self) -> None:
        start_line = self.line
        start_column = self.column
        self.advance()
        pattern = ""
        escaped = False
        closed = False
        while self.index < len(self.text):
            current = self.current()
            if current is None:
                break
            if not escaped and current == "/":
                closed = True
                self.advance()
                break
            if current == "\\" and not escaped:
                escaped = True
                pattern += current
                self.advance()
                continue
            escaped = False
            pattern += current
            self.advance()

        if not closed:
            self.errors.append(
                ParseError(type="syntax", message="Expresión regular sin cerrar.", line=start_line, column=start_column)
            )
            return

        flags = ""
        while self.index < len(self.text):
            current = self.current()
            if current is None or not re.match(r"[A-Za-z]", current):
                break
            flags += current
            self.advance()

        self.add_token("REGEX", {"pattern": pattern, "flags": flags}, start_line, start_column)

    def _scan_ident_or_keyword(self) -> None:
        start_line = self.line
        start_column = self.column
        value = ""
        while self.index < len(self.text):
            current = self.current()
            if current is None or not re.match(r"[A-Za-z0-9_\-]", current):
                break
            value += current
            self.advance()
        token_type = "KEYWORD" if value in KEYWORDS else "IDENT"
        self.add_token(token_type, value, start_line, start_column)


class _Parser:
    def __init__(self, text: str):
        self.tokens, lexical_errors = lex(text)
        self.errors = list(lexical_errors)
        self.position = 0

    def peek(self) -> Token:
        return self.tokens[self.position]

    def consume(self) -> Token:
        token = self.tokens[self.position]
        self.position += 1
        return token

    def expect(self, token_type: str, value=None) -> Token | None:
        token = self.peek()
        if token.type != token_type or (value is not None and token.value != value):
            message = f'Se esperaba "{value}".' if value is not None else f"Se esperaba {token_type}."
            self.errors.append(create_syntax_error(message, token))
            return None
        return self.consume()

    def match(self, token_type: str, value=None) -> Token | None:
        token = self.peek()
        if token.type == token_type and (value is None or token.value == value):
            self.position += 1
            return token
        return None

    def parse_language_list(self) -> list[str]:
        languages: list[str] = []
        first = self.expect("IDENT")
        if first:
            languages.append(str(first.value).lower())
        while self.match(","):
            item = self.expect("IDENT")
            if item:
                languages.append(str(item.value).lower())
        return languages

    def parse_field(self, rule: RuleDefinition, seen_fields: set[str]) -> RuleDefinition:
        token = self.peek()
        if token.type != "KEYWORD":
            # Token inesperado dentro de la regla: registrar y avanzar para no entrar en bucle.
            self.errors.append(create_syntax_error(
                f'Se esperaba un campo (en, severidad, patron, mensaje) pero se encontró "{token.value}".',
                token,
            ))
            if token.type != "EOF":
                self.consume()
            return rule
        key_token = self.consume()
        key = str(key_token.value)
        self.expect(":")

        if key in seen_fields:
            self.errors.append(create_syntax_error(f'El campo "{key}" está repetido.', key_token))
        seen_fields.add(key)

        if key == "en":
            rule.languages = self.parse_language_list()
            return rule
        if key == "severidad":
            severity_token = self.expect("IDENT")
            if severity_token:
                severity = str(severity_token.value).lower()
                if severity not in SEVERITIES:
                    self.errors.append(create_syntax_error(f'Severidad no válida: "{severity_token.value}".', severity_token))
                else:
                    rule.severity = severity
            return rule
        if key == "patron":
            regex_token = self.expect("REGEX")
            if regex_token:
                rule.pattern = regex_token.value["pattern"]
                rule.flags = regex_token.value.get("flags") or "g"
            return rule
        if key == "mensaje":
            string_token = self.expect("STRING")
            if string_token:
                rule.message = unescape_quoted(str(string_token.value))
            return rule

        self.errors.append(create_syntax_error(f'Campo no permitido: "{key}".', key_token))
        return rule

    def parse_rule(self) -> RuleDefinition:
        start = self.expect("KEYWORD", "regla")
        name_token = self.expect("IDENT")
        rule = RuleDefinition(name=name_token.value if name_token else "sin_nombre")

        self.expect("{")
        seen_fields: set[str] = set()
        while self.peek().type not in {"}", "EOF"}:
            rule = self.parse_field(rule, seen_fields)
        self.expect("}")

        validate_rule(rule, self.errors, start or name_token or self.peek())
        return rule

    def parse(self) -> ParseResult:
        rules: list[RuleDefinition] = []
        while self.peek().type != "EOF":
            token = self.peek()
            if token.type == "KEYWORD" and token.value == "regla":
                rules.append(self.parse_rule())
            else:
                self.errors.append(create_syntax_error('Cada bloque debe iniciar con la palabra clave "regla".', token))
                self.consume()
        return ParseResult(rules=rules, errors=self.errors, tokens=self.tokens)


def unescape_quoted(value: str) -> str:
    return (
        value.replace(r"\n", "\n")
        .replace(r"\t", "\t")
        .replace(r'\"', '"')
        .replace(r"\'", "'")
    )


def validate_rule(rule: RuleDefinition, errors: list[ParseError], token: Token | None) -> None:
    if not rule.name or not rule.name.strip():
        errors.append(create_syntax_error("Cada regla necesita un nombre.", token))

    if not rule.languages:
        errors.append(create_syntax_error(f'La regla "{rule.name}" debe incluir al menos un lenguaje en "en:".', token))
    else:
        for language in rule.languages:
            if language not in SUPPORTED_LANGUAGES:
                errors.append(create_syntax_error(f'Lenguaje no soportado en ReglaL: "{language}".', token))

    if not rule.pattern:
        errors.append(create_syntax_error(f'La regla "{rule.name}" necesita un patrón en "patron:".', token))
    else:
        try:
            compile_pattern(rule.pattern, rule.flags)
        except re.error as exc:
            errors.append(create_syntax_error(f'Expresión regular inválida en "{rule.name}": {exc}', token))

    if not rule.message:
        errors.append(create_syntax_error(f'La regla "{rule.name}" debe incluir un mensaje.', token))


def lex(text: str) -> tuple[list[Token], list[ParseError]]:
    return _Scanner(text).scan()


def parse(text: str) -> ParseResult:
    return _Parser(text).parse()


def ensure_global(flags: str | None) -> str:
    flags = flags or ""
    return flags if "g" in flags else f"{flags}g"


def python_re_flags(flags: str | None) -> int:
    flags = flags or ""
    value = 0
    if "i" in flags:
        value |= re.IGNORECASE
    if "m" in flags:
        value |= re.MULTILINE
    if "s" in flags:
        value |= re.DOTALL
    if "x" in flags:
        value |= re.VERBOSE
    return value


def compile_pattern(pattern: str, flags: str | None = None) -> re.Pattern[str]:
    return re.compile(pattern, python_re_flags(flags))


def compile_rules(text: str) -> ParseResult:
    parsed = parse(text)
    compiled: list[CompiledRule] = []
    if not parsed.errors:
        for rule in parsed.rules:
            try:
                compiled.append(
                    CompiledRule(
                        name=rule.name,
                        languages=list(rule.languages),
                        severity=rule.severity,
                        pattern=rule.pattern,
                        flags=ensure_global(rule.flags),
                        message=rule.message,
                        regex=compile_pattern(rule.pattern, rule.flags),
                    )
                )
            except re.error as exc:
                parsed.errors.append(
                    create_syntax_error(f'Expresión regular inválida en "{rule.name}": {exc}', None)
                )
    parsed.compiled_rules = compiled
    return parsed


def _escape_pattern_for_dsl(pattern: str) -> str:
    out: list[str] = []
    i = 0
    while i < len(pattern):
        char = pattern[i]
        if char == "\\" and i + 1 < len(pattern):
            out.append(char)
            out.append(pattern[i + 1])
            i += 2
            continue
        if char == "/":
            out.append("\\/")
        else:
            out.append(char)
        i += 1
    return "".join(out)


def _escape_message_for_dsl(message: str) -> str:
    return message.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")


def format_rule(rule: RuleDefinition) -> str:
    """Serializa una regla al formato textual de ReglaL."""
    languages = ", ".join(rule.languages) if rule.languages else ""
    flags = rule.flags or "g"
    pattern = _escape_pattern_for_dsl(rule.pattern)
    message = _escape_message_for_dsl(rule.message)
    return (
        f"regla {rule.name} {{\n"
        f"  en: {languages}\n"
        f"  severidad: {rule.severity}\n"
        f"  patron: /{pattern}/{flags}\n"
        f'  mensaje: "{message}"\n'
        f"}}\n"
    )


def format_rules(rules: list[RuleDefinition], header: str = "// Reglas personalizadas del proyecto") -> str:
    body = "\n".join(format_rule(rule) for rule in rules)
    return f"{header}\n{body}" if rules else f"{header}\n"


def language_display_name(language: str) -> str:
    mapping = {
        "javascript": "JavaScript",
        "python": "Python",
        "java": "Java",
        "cpp": "C++",
        "typescript": "TypeScript",
        "reglal": "ReglaL",
    }
    return mapping.get(language, language)
