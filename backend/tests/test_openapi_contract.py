from app.main import create_app
from scripts.export_openapi import CONTRACT_PATH, render_openapi


def test_committed_openapi_contract_is_up_to_date() -> None:
    assert CONTRACT_PATH.exists(), "Falta docs/openapi.json: python -m scripts.export_openapi"
    assert CONTRACT_PATH.read_text(encoding="utf-8") == render_openapi(create_app()), (
        "Contrato desactualizado. Ejecuta: python -m scripts.export_openapi "
        "y commitea docs/openapi.json"
    )