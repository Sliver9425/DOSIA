"""Simula un pastillero para probar el WebSocket sin el gemelo digital.

Uso (desde /backend, con el servidor en marcha):
    python -m scripts.ws_demo_client --device-id dosia-xxxxxxxxxxxx --credential dsk_xxx
"""

import argparse
import asyncio
import contextlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any

import websockets


def envelope(message_type: str, payload: dict[str, Any]) -> str:
    sent_at = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    return json.dumps(
        {"type": message_type, "id": str(uuid.uuid4()), "sent_at": sent_at, "payload": payload}
    )


async def send_heartbeats(ws: Any, battery: int, interval: float) -> None:
    while True:
        payload = {"battery_percent": battery, "state": "idle"}
        await ws.send(envelope("TELEMETRY_HEARTBEAT", payload))
        await asyncio.sleep(interval)


async def run(url: str, battery: int, interval: float) -> None:
    try:
        async with websockets.connect(url) as ws:
            print("Conectado. Ctrl+C para salir.")
            heartbeats = asyncio.create_task(send_heartbeats(ws, battery, interval))
            try:
                async for raw in ws:
                    print("<-", raw)
                    message = json.loads(raw)
                    if message["type"] == "DISPENSE_DOSE":
                        dose_id = message["payload"]["dose_id"]
                        await ws.send(envelope("DOSE_DISPENSED", {"dose_id": dose_id}))
                        await asyncio.sleep(3)  # el paciente tarda en retirar la pastilla
                        await ws.send(envelope("DOSE_TAKEN", {"dose_id": dose_id}))
                    elif message["type"] == "PING":
                        payload = {"battery_percent": battery, "state": "idle"}
                        await ws.send(envelope("TELEMETRY_HEARTBEAT", payload))
            finally:
                heartbeats.cancel()
    except websockets.exceptions.ConnectionClosed as exc:
        code = exc.rcvd.code if exc.rcvd else None
        print(f"Conexión cerrada por el servidor (código {code}).")
    except websockets.exceptions.InvalidHandshake as exc:
        print(f"Conexión rechazada: {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Simula un pastillero Dosia")
    parser.add_argument("--device-id", required=True)
    parser.add_argument("--credential", required=True)
    parser.add_argument("--host", default="localhost:8000")
    parser.add_argument("--battery", type=int, default=80)
    parser.add_argument("--interval", type=float, default=30.0, help="segundos entre latidos")
    args = parser.parse_args()
    url = f"ws://{args.host}/ws/dispenser/{args.device_id}?token={args.credential}"
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run(url, args.battery, args.interval))


if __name__ == "__main__":
    main()