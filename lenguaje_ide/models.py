from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Token:
    type: str
    value: Any
    line: int
    column: int


@dataclass
class ParseError:
    type: str
    message: str
    line: int = 1
    column: int = 1


@dataclass
class RuleDefinition:
    name: str
    languages: list[str] = field(default_factory=list)
    severity: str = "warning"
    pattern: str = ""
    flags: str = "g"
    message: str = ""


@dataclass
class CompiledRule(RuleDefinition):
    regex: Any | None = None


@dataclass
class Issue:
    severity: str
    line: int
    column: int
    message: str
    rule: str
    excerpt: str = ""
    file_name: str = ""
    suggestion: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class WorkspaceFile:
    id: str
    name: str
    language: str
    content: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Settings:
    max_line_length: int = 120
    flag_generic_names: bool = True
    mode: str = "principiante"
    autoanalysis: bool = True
    severity_filter: str = "Todas"
    rule_filter: str = "Todas"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ParseResult:
    rules: list[RuleDefinition]
    errors: list[ParseError]
    tokens: list[Token]
    compiled_rules: list[CompiledRule] = field(default_factory=list)


@dataclass
class AnalysisResult:
    issues: list[Issue]
    compiled_rules: list[CompiledRule]
    parse_result: ParseResult | None = None
