"""Prueba la lectura de una foto de receta o caja, sin base de datos ni Backblaze.

Uso (desde /backend; necesita el modelo de visión de Ollama o GROQ_VISION_MODEL):
    python -m scripts.vision_smoke ruta/foto.jpg [--kind prescription|box] [--only groq|ollama]

La salida contiene lo que dice la foto: no la compartas ni la subas a ningún sitio.
"""

import argparse
import asyncio
import logging
from pathlib import Path


async def run(path: Path, kind: str, only: str | None) -> None:
    from app.contexts.assistant.interfaces.dependencies import (
        build_groq_vision_adapter,
        build_ollama_vision_adapter,
        get_vision_gateway,
    )
    from app.contexts.photos.infrastructure.pillow_processor import PillowImageProcessor
    from app.contexts.prescription_reader.application.draft_parsing import parse_draft
    from app.contexts.prescription_reader.application.prompts import SYSTEM_PROMPT, instruction_for
    from app.integrations.prescription_reader import AssistantVisionAdapter

    image = await PillowImageProcessor().process(path.read_bytes())  # igual que en la API
    providers = {"groq": build_groq_vision_adapter, "ollama": build_ollama_vision_adapter}
    gateway = providers[only]() if only else get_vision_gateway()
    answer = await AssistantVisionAdapter(gateway).read(
        system=SYSTEM_PROMPT, instruction=instruction_for(kind), image=image.data
    )
    print(f"Respondió: {answer.provider}\n--- Respuesta cruda del modelo ---\n{answer.text}")
    print("--- Borrador tras validar ---")
    for medication in parse_draft(answer.text, kind):
        horas = ", ".join(t.strftime("%H:%M") for t in medication.times) or "(sin horas)"
        print(
            f"* {medication.name} {medication.strength or ''} | pastillas: {medication.pills} | "
            f"horas: {horas} | días: {list(medication.days)} | duración: {medication.duration_days} "
            f"| confianza: {medication.confidence.value}"
        )
        for note in medication.notes:
            print(f"    - {note}")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Prueba de lectura de recetas por foto")
    parser.add_argument("photo", type=Path)
    parser.add_argument("--kind", choices=("prescription", "box"), default="prescription")
    parser.add_argument("--only", choices=("groq", "ollama"))
    args = parser.parse_args()
    asyncio.run(run(args.photo, args.kind, args.only))


if __name__ == "__main__":
    main()