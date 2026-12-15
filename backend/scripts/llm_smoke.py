"""Prueba el asistente de IA de extremo a extremo.

Uso (desde /backend):
    python -m scripts.llm_smoke "¿Puedo tomar ibuprofeno con losartán?" [--only groq|ollama]
"""

import argparse
import asyncio
import logging

from app.contexts.assistant.domain.models import ChatMessage, ChatRole, LLMRequest


async def run(prompt: str, only: str | None) -> None:
    from app.contexts.assistant.interfaces.dependencies import (
        build_groq_adapter,
        build_ollama_adapter,
        get_llm_gateway,
    )

    request = LLMRequest(
        messages=(
            ChatMessage(
                ChatRole.SYSTEM,
                'Responde SOLO con JSON: {"answer": "<respuesta breve en español sencillo>"}',
            ),
            ChatMessage(ChatRole.USER, prompt),
        )
    )
    provider = {"groq": build_groq_adapter, "ollama": build_ollama_adapter}[only]() if only else get_llm_gateway()
    response = await provider.complete(request)
    print(f"Respondió: {response.provider.value} ({response.model})")
    print(response.text)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Prueba de la capa de IA")
    parser.add_argument("prompt")
    parser.add_argument("--only", choices=("groq", "ollama"), help="probar un solo proveedor")
    args = parser.parse_args()
    asyncio.run(run(args.prompt, args.only))


if __name__ == "__main__":
    main()