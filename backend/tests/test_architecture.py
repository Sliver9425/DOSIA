import ast
import pathlib

FORBIDDEN = {"fastapi", "sqlalchemy", "httpx", "groq", "asyncpg", "pydantic_settings"}
CONTEXTS = pathlib.Path(__file__).resolve().parents[1] / "app" / "contexts"


def test_domain_and_application_do_not_import_frameworks() -> None:
    offenders: list[str] = []
    for layer in ("domain", "application"):
        for py_file in CONTEXTS.glob(f"*/{layer}/**/*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                else:
                    continue
                offenders += [f"{py_file}: {n}" for n in names if n.split(".")[0] in FORBIDDEN]
    assert not offenders, f"Violación hexagonal: {offenders}"