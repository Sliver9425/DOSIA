import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health
from app.api.errors import register_exception_handlers
from app.api.v1.router import api_router
from app.contexts.dispenser_iot.interfaces.jobs import purge_old_telemetry
from app.contexts.dispenser_iot.interfaces.ws import router as dispenser_ws_router
from app.contexts.photos.interfaces.jobs import purge_orphan_photos
from app.core.background import run_periodically
from app.core.config import get_settings
from app.core.database import get_engine
from app.integrations.missed_doses import check_missed_doses


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    tasks: list[asyncio.Task[None]] = []
    if settings.background_tasks_enabled:
        tasks.append(
            asyncio.create_task(
                run_periodically(
                    purge_old_telemetry,
                    interval_seconds=settings.telemetry_purge_interval_seconds,
                    name="telemetry-purge",
                )
            )
        )
        tasks.append(
            asyncio.create_task(
                run_periodically(
                    check_missed_doses,
                    interval_seconds=settings.missed_check_interval_seconds,
                    name="missed-doses",
                )
            )
        )
        tasks.append(
            asyncio.create_task(
                run_periodically(
                    purge_orphan_photos,
                    interval_seconds=settings.photo_purge_interval_seconds,
                    name="photos-purge",
                )
            )
        )
    yield
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await get_engine().dispose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(api_router)
    app.include_router(dispenser_ws_router)
    return app


app = create_app()