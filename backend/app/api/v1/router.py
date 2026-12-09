from fastapi import APIRouter

from app.api.v1 import me
from app.contexts.prescription.interfaces.router import router as prescription_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(me.router)
api_router.include_router(prescription_router)