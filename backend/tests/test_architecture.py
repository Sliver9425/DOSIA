import ast
import pathlib

FORBIDDEN = {"fastapi", "sqlalchemy", "httpx", "groq", "asyncpg", "pydantic_settings"}
CONTEXTS = pathlib.Path(__file__).resolve().parents[1] / "app" / "contexts"


def imported_modules(py_file: pathlib.Path) -> list[str]:
    names: list[str] = []
    for node in ast.walk(ast.parse(py_file.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


def context_names() -> list[str]:
    return [d.name for d in CONTEXTS.iterdir() if d.is_dir() and not d.name.startswith("__")]


def test_domain_and_application_do_not_import_frameworks() -> None:
    offenders: list[str] = []
    for layer in ("domain", "application"):
        for py_file in CONTEXTS.glob(f"*/{layer}/**/*.py"):
            offenders += [
                f"{py_file}: {name}"
                for name in imported_modules(py_file)
                if name.split(".")[0] in FORBIDDEN
            ]
    assert not offenders, f"Violación hexagonal: {offenders}"


def test_contexts_do_not_import_each_other() -> None:
    offenders: list[str] = []
    names = context_names()
    for context in names:
        others = set(names) - {context}
        for py_file in (CONTEXTS / context).rglob("*.py"):
            for name in imported_modules(py_file):
                parts = name.split(".")
                if parts[:2] == ["app", "contexts"] and len(parts) > 2 and parts[2] in others:
                    offenders.append(f"{py_file}: {name}")
    assert not offenders, f"Un contexto importa a otro: {offenders}"