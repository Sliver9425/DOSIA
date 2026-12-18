from datetime import datetime
from typing import Annotated, Self
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Response, UploadFile, status
from pydantic import BaseModel

from app.contexts.photos.application.photos import PhotoView
from app.contexts.photos.domain.exceptions import PhotoTooLargeError
from app.contexts.photos.domain.models import PhotoKind
from app.contexts.photos.interfaces.dependencies import PhotoUseCases, get_photo_use_cases
from app.core.config import get_settings
from app.core.schemas import ErrorResponse
from app.integrations.access import ActingPatient, PathPatient

patient_photos_router = APIRouter(prefix="/patients", tags=["photos"])
photos_router = APIRouter(prefix="/photos", tags=["photos"])
prescription_photos_router = APIRouter(prefix="/prescriptions", tags=["photos"])

UseCasesDep = Annotated[PhotoUseCases, Depends(get_photo_use_cases)]
PHOTO_ERRORS = {404: {"model": ErrorResponse, "description": "photo_not_found, prescription_not_found"}}


class PhotoResponse(BaseModel):
    id: UUID
    kind: PhotoKind
    content_type: str
    size_bytes: int
    width: int
    height: int
    created_at: datetime
    url: str
    url_expires_at: datetime

    @classmethod
    def from_view(cls, view: PhotoView) -> Self:
        photo = view.photo
        return cls(
            id=photo.id,
            kind=photo.kind,
            content_type=photo.content_type,
            size_bytes=photo.size_bytes,
            width=photo.width,
            height=photo.height,
            created_at=photo.created_at,
            url=view.url,
            url_expires_at=view.url_expires_at,
        )


@patient_photos_router.post(
    "/{patient_id}/photos",
    response_model=PhotoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Subir la foto de una receta o de la caja de un medicamento",
    description=(
        "Multipart: `file` (JPEG, PNG o WebP, hasta 8 MB) y `kind` (`prescription` o `box`). "
        "La imagen se reduce y se le quitan los metadatos. Se guarda sin enlazar: usa "
        "`PUT /prescriptions/{id}/photos/{photo_id}` para asociarla a una receta (si en 7 días no "
        "se enlaza, se borra). La `url` es temporal (5 minutos)."
    ),
    responses={
        409: {"model": ErrorResponse, "description": "photo_limit_reached"},
        413: {"model": ErrorResponse, "description": "photo_too_large"},
        422: {"model": ErrorResponse, "description": "invalid_image"},
        503: {"model": ErrorResponse, "description": "storage_unavailable"},
    },
)
async def upload_photo(
    patient_id: PathPatient,
    kind: Annotated[PhotoKind, Form()],
    file: UploadFile,
    use_cases: UseCasesDep,
) -> PhotoResponse:
    limit = get_settings().photo_max_upload_bytes
    raw = await file.read(limit + 1)
    if len(raw) > limit:
        raise PhotoTooLargeError(f"The photo cannot exceed {limit} bytes")
    return PhotoResponse.from_view(await use_cases.upload.execute(patient_id, kind, raw))


@photos_router.get(
    "/{photo_id}",
    response_model=PhotoResponse,
    summary="Ver una foto (con una URL nueva de 5 minutos)",
    description="Un cuidador vinculado debe indicar `patient_id` en la consulta.",
    responses=PHOTO_ERRORS,
)
async def get_photo(photo_id: UUID, patient_id: ActingPatient, use_cases: UseCasesDep) -> PhotoResponse:
    return PhotoResponse.from_view(await use_cases.get.execute(patient_id, photo_id))


@photos_router.delete(
    "/{photo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Borrar una foto definitivamente",
    responses={**PHOTO_ERRORS, 503: {"model": ErrorResponse, "description": "storage_unavailable"}},
)
async def delete_photo(photo_id: UUID, patient_id: ActingPatient, use_cases: UseCasesDep) -> Response:
    await use_cases.delete.execute(patient_id, photo_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@prescription_photos_router.get(
    "/{prescription_id}/photos",
    response_model=list[PhotoResponse],
    summary="Fotos de una receta",
    responses=PHOTO_ERRORS,
)
async def list_prescription_photos(
    prescription_id: UUID, patient_id: ActingPatient, use_cases: UseCasesDep
) -> list[PhotoResponse]:
    views = await use_cases.list_for_prescription.execute(patient_id, prescription_id)
    return [PhotoResponse.from_view(view) for view in views]


@prescription_photos_router.put(
    "/{prescription_id}/photos/{photo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Asociar una foto a una receta (idempotente)",
    description="Una misma foto puede asociarse a varias recetas.",
    responses=PHOTO_ERRORS,
)
async def attach_photo(
    prescription_id: UUID, photo_id: UUID, patient_id: ActingPatient, use_cases: UseCasesDep
) -> Response:
    await use_cases.attach.execute(patient_id, prescription_id, photo_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@prescription_photos_router.delete(
    "/{prescription_id}/photos/{photo_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Quitar una foto de una receta (no la borra)",
    responses=PHOTO_ERRORS,
)
async def detach_photo(
    prescription_id: UUID, photo_id: UUID, patient_id: ActingPatient, use_cases: UseCasesDep
) -> Response:
    await use_cases.detach.execute(patient_id, prescription_id, photo_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)