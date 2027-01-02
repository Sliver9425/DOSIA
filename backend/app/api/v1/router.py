from fastapi import APIRouter

from app.api.v1 import me
from app.contexts.alerts.interfaces.router import alerts_router, patient_alerts_router
from app.contexts.assistant.interfaces.router import router as assistant_router
from app.contexts.caregiving.interfaces.router import caregiver_router, patient_care_router
from app.contexts.dispenser_iot.interfaces.router import (
    dispensers_router,
    patient_dispensers_router,
)
from app.contexts.notifications.interfaces.router import router as notifications_router
from app.contexts.photos.interfaces.router import (
    patient_photos_router,
    photos_router,
    prescription_photos_router,
)
from app.contexts.prescription.interfaces.prescriptions_router import (
    patient_prescriptions_router,
    prescriptions_router,
)
from app.contexts.prescription.interfaces.router import patients_router
from app.contexts.prescription.interfaces.router import router as prescription_router
from app.contexts.prescription_reader.interfaces.router import (
    router as prescription_reader_router,
)
from app.contexts.promotions.interfaces.router import router as promotions_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(me.router)
api_router.include_router(prescription_router)
api_router.include_router(patients_router)
api_router.include_router(alerts_router)
api_router.include_router(patient_alerts_router)
api_router.include_router(prescriptions_router)
api_router.include_router(patient_prescriptions_router)
api_router.include_router(patient_dispensers_router)
api_router.include_router(dispensers_router)
api_router.include_router(patient_care_router)
api_router.include_router(caregiver_router)
api_router.include_router(assistant_router)
api_router.include_router(patient_photos_router)
api_router.include_router(photos_router)
api_router.include_router(prescription_photos_router)
api_router.include_router(prescription_reader_router)
api_router.include_router(notifications_router)
api_router.include_router(promotions_router)