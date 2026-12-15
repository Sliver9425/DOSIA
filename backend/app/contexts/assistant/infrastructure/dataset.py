import json
from pathlib import Path

from app.contexts.assistant.domain.knowledge import InteractionDocument, Severity


def load_documents(path: Path) -> list[InteractionDocument]:
    """Lee un JSON `{"documents": [{title, content, drugs, severity, source}, ...]}`."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    documents = []
    for index, item in enumerate(raw["documents"], start=1):
        try:
            documents.append(
                InteractionDocument(
                    title=item["title"].strip(),
                    content=item["content"].strip(),
                    drugs=tuple(drug.strip().lower() for drug in item["drugs"]),
                    severity=Severity(item["severity"]),
                    source=item["source"].strip(),
                )
            )
        except (KeyError, ValueError, AttributeError) as exc:
            raise ValueError(f"Documento #{index} inválido: {exc}") from exc
    return documents