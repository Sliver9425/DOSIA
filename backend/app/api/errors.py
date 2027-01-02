import re

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.contexts.alerts.domain import exceptions as alerts_errors
from app.contexts.assistant.domain import exceptions as assistant_errors
from app.contexts.caregiving.domain import exceptions as caregiving_errors
from app.contexts.dispenser_iot.domain import exceptions as dispenser_errors
from app.contexts.notifications.domain import exceptions as notifications_errors
from app.contexts.photos.domain import exceptions as photos_errors
from app.contexts.prescription.domain import exceptions as prescription_errors
from app.contexts.prescription_reader.domain import exceptions as reader_errors
from app.core.errors import DomainError
from app.core.schemas import ErrorBody, ErrorResponse

STATUS_BY_ERROR: dict[type[DomainError], int] = {
    prescription_errors.InvalidValueError: 422,
    prescription_errors.InvalidOccurrenceError: 422,
    prescription_errors.FutureTimestampError: 422,
    prescription_errors.PrescriptionNotFoundError: 404,
    prescription_errors.ScheduleNotFoundError: 404,
    prescription_errors.ScheduleConflictError: 409,
    prescription_errors.BusinessRuleViolationError: 409,
    prescription_errors.IdempotencyConflictError: 409,
    prescription_errors.DoseAlreadyRegisteredError: 409,
    prescription_errors.DuplicateClientEventError: 409,
    dispenser_errors.InvalidDeviceDataError: 422,
    dispenser_errors.DispenserNotFoundError: 404,
    dispenser_errors.DispenserLimitReachedError: 409,
    dispenser_errors.DeviceAlreadyRegisteredError: 409,
    dispenser_errors.DispenserUnavailableError: 409,
    dispenser_errors.InvalidStateTransitionError: 409,
    dispenser_errors.DeviceNotConnectedError: 409,
    dispenser_errors.InvalidDeviceCredentialError: 401,
    dispenser_errors.PlannedDoseNotFoundError: 404,
    dispenser_errors.DoseAlreadyCompletedError: 409,
    dispenser_errors.DispenseAlreadyRequestedError: 409,
    dispenser_errors.DoseRecordingFailedError: 409,
    caregiving_errors.InvalidCareDataError: 422,
    caregiving_errors.InvalidInvitationError: 404,
    caregiving_errors.CareLinkNotFoundError: 404,
    caregiving_errors.AlreadyLinkedError: 409,
    caregiving_errors.CareLimitReachedError: 409,
    caregiving_errors.TooManyAttemptsError: 429,
    alerts_errors.AlertNotFoundError: 404,
    assistant_errors.AssistantUnavailableError: 503,
    assistant_errors.InvalidLLMRequestError: 422,
    assistant_errors.LLMProviderError: 502,
    assistant_errors.EmbeddingUnavailableError: 503,
    assistant_errors.InvalidQuestionError: 422,
    assistant_errors.AssistantQuotaExceededError: 429,
    photos_errors.InvalidImageError: 422,
    photos_errors.PhotoTooLargeError: 413,
    photos_errors.PhotoNotFoundError: 404,
    photos_errors.PrescriptionNotFoundError: 404,
    photos_errors.PhotoLimitReachedError: 409,
    photos_errors.StorageUnavailableError: 503,
    reader_errors.ConsentRequiredError: 422,
    reader_errors.PhotoNotFoundError: 404,
    reader_errors.UnreadablePhotoError: 422,
    reader_errors.DraftUnavailableError: 503,
    reader_errors.DraftQuotaExceededError: 429,
    notifications_errors.InvalidPushTokenError: 422,
}


def error_code(exc: DomainError) -> str:
    """ScheduleConflictError -> 'schedule_conflict'. Estable para que mobile la use."""
    name = type(exc).__name__.removesuffix("Error")
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def status_for(exc: DomainError) -> int:
    for cls in type(exc).__mro__:
        if cls in STATUS_BY_ERROR:
            return STATUS_BY_ERROR[cls]
    return 400


async def handle_domain_error(_: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, DomainError):
        raise exc
    body = ErrorResponse(error=ErrorBody(code=error_code(exc), message=str(exc)))
    return JSONResponse(status_code=status_for(exc), content=body.model_dump())


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, handle_domain_error)