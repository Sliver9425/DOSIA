from uuid import uuid4

import pytest

from app.contexts.dispenser_iot.domain.exceptions import InvalidDeviceDataError
from app.contexts.dispenser_iot.domain.value_objects import (
    COMPARTMENT_COUNT,
    MAX_PILLS_PER_DISPENSE,
    DispenseCommand,
)


def test_dispense_command_validates_pills_and_compartment() -> None:
    DispenseCommand(dose_id=uuid4(), pills=1)
    DispenseCommand(
        dose_id=uuid4(), pills=MAX_PILLS_PER_DISPENSE, compartment=COMPARTMENT_COUNT
    )
    invalid = (
        {"pills": 0},
        {"pills": MAX_PILLS_PER_DISPENSE + 1},
        {"pills": 1, "compartment": 0},
        {"pills": 1, "compartment": COMPARTMENT_COUNT + 1},
    )
    for kwargs in invalid:
        with pytest.raises(InvalidDeviceDataError):
            DispenseCommand(dose_id=uuid4(), **kwargs)