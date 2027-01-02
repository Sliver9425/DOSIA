import json

import httpx

from app.contexts.notifications.domain.models import PushMessage
from app.contexts.notifications.infrastructure.expo_sender import ExpoPushSender


def messages(count: int) -> list[PushMessage]:
    return [
        PushMessage(f"ExponentPushToken[token-{i:04d}-abcdef]", "t", "b", {"k": "v"})
        for i in range(count)
    ]


def sender_with(handler, access_token: str = "") -> ExpoPushSender:  # noqa: ANN001
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return ExpoPushSender(access_token=access_token, client=client)


async def test_messages_are_sent_in_batches_of_100_with_the_expected_shape() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        batch = json.loads(request.content)
        return httpx.Response(200, json={"data": [{"status": "ok", "id": str(i)} for i in range(len(batch))]})

    outcomes = await sender_with(handler, "secret-token").send(messages(150))

    assert [len(json.loads(request.content)) for request in requests] == [100, 50]
    assert json.loads(requests[0].content)[0] == {
        "to": "ExponentPushToken[token-0000-abcdef]",
        "title": "t",
        "body": "b",
        "data": {"k": "v"},
        "sound": "default",
        "priority": "high",
        "ttl": 86400,
    }
    assert requests[0].headers["authorization"] == "Bearer secret-token"
    assert requests[0].headers["accept"] == "application/json"
    assert len(outcomes) == 150
    assert all(outcome.delivered for outcome in outcomes)

    requests.clear()
    await sender_with(handler).send(messages(1))
    assert "authorization" not in requests[0].headers  # sin token de acceso no se envía


async def test_tickets_are_mapped_to_delivered_dead_or_failed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": [
                    {"status": "ok", "id": "1"},
                    {"status": "error", "message": "gone", "details": {"error": "DeviceNotRegistered"}},
                    {"status": "error", "message": "slow", "details": {"error": "MessageRateExceeded"}},
                ]
            },
        )

    outcomes = await sender_with(handler).send(messages(3))

    assert [outcome.token for outcome in outcomes] == [message.to for message in messages(3)]
    assert [(o.delivered, o.token_is_dead) for o in outcomes] == [(True, False), (False, True), (False, False)]


async def test_transport_and_format_failures_mark_everything_as_failed_but_not_dead() -> None:
    def network_down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    handlers = (
        lambda request: httpx.Response(500),
        lambda request: httpx.Response(200, text="no es json"),
        lambda request: httpx.Response(200, json={"data": []}),  # menos tickets que mensajes
        lambda request: httpx.Response(400, json={"errors": [{"code": "BAD_REQUEST"}]}),
        network_down,
    )
    for handler in handlers:
        outcomes = await sender_with(handler).send(messages(2))
        assert [(o.delivered, o.token_is_dead) for o in outcomes] == [(False, False)] * 2