"""Exporta el contrato OpenAPI a docs/openapi.json.

Uso (desde /backend):  python -m scripts.export_openapi
"""

import json
import os
from pathlib import Path

from fastapi import FastAPI

# La exportación no se conecta a la BD, pero Settings exige DATABASE_URL
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/openapi")

CONTRACT_PATH = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


def render_openapi(app: FastAPI) -> str:
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def main() -> None:
    from app.main import create_app

    CONTRACT_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONTRACT_PATH.write_text(render_openapi(create_app()), encoding="utf-8", newline="\n")
    print(f"OpenAPI exportado en {CONTRACT_PATH}")


if __name__ == "__main__":
    main()