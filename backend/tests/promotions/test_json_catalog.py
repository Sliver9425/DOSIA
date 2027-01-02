import json
from datetime import date
from pathlib import Path
from typing import Any

from app.contexts.promotions.infrastructure.json_catalog import (
    EmptyPromotionCatalog,
    JsonPromotionCatalog,
    load_promotions,
)


def item(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "demo-1",
        "pharmacy_name": "Farmacia Demo",
        "title": "10% de descuento",
        "description": "Texto de ejemplo",
        "keywords": ["losartan"],
        "discount_percent": 10,
        "valid_until": "2027-12-31",
    }
    return base | overrides


def write(tmp_path: Path, content: Any) -> Path:
    path = tmp_path / "promotions.json"
    path.write_text(json.dumps(content), encoding="utf-8")
    return path


def test_valid_promotions_are_loaded(tmp_path: Path) -> None:
    content = {"promotions": [item(), item(id="demo-2", discount_percent=None, valid_from="2027-01-01")]}

    promotions = load_promotions(write(tmp_path, content))

    assert [p.id for p in promotions] == ["demo-1", "demo-2"]
    assert promotions[0].valid_until == date(2027, 12, 31)
    assert promotions[1].discount_percent is None
    assert promotions[1].valid_from == date(2027, 1, 1)


def test_invalid_entries_are_skipped_without_breaking_the_rest(tmp_path: Path) -> None:
    items = [
        item(id="ok"),
        item(id="dup"),
        item(id="dup"),
        item(id="bad-discount", discount_percent=150),
        item(id="bad-date", valid_until="31/12/2027"),
        item(id="no-keywords", keywords=[]),
        item(id="bad-type", keywords="losartan"),
        {"id": "incomplete"},
        "not-an-object",
        item(id="x" * 41),
    ]

    promotions = load_promotions(write(tmp_path, {"promotions": items}))

    assert [p.id for p in promotions] == ["ok", "dup"]


async def test_missing_or_broken_files_give_an_empty_catalog(tmp_path: Path) -> None:
    assert load_promotions(tmp_path / "missing.json") == []
    broken = tmp_path / "broken.json"
    broken.write_text("{no es json", encoding="utf-8")
    assert load_promotions(broken) == []
    assert load_promotions(write(tmp_path, {"promotions": "x"})) == []
    assert load_promotions(write(tmp_path, ["a"])) == []
    assert await JsonPromotionCatalog(tmp_path / "missing.json").list_all() == []
    assert await EmptyPromotionCatalog().list_all() == []


def test_the_shipped_demo_file_is_valid_and_clearly_fictitious() -> None:
    path = Path(__file__).parents[2] / "data" / "promotions_demo.json"
    raw = json.loads(path.read_text(encoding="utf-8"))

    promotions = load_promotions(path)

    assert len(promotions) == len(raw["promotions"]) >= 5  # ninguna entrada se omitió
    assert all("Demo" in promotion.pharmacy_name for promotion in promotions)