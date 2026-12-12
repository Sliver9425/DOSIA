from app.contexts.dispenser_iot.domain.value_objects import DeviceId
from app.contexts.dispenser_iot.interfaces.dependencies import get_dispenser_gateway


def test_gateway_is_a_process_wide_singleton() -> None:
    gateway = get_dispenser_gateway()
    assert gateway is get_dispenser_gateway()
    assert gateway.is_connected(DeviceId("dosia-001")) is False