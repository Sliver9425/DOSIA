import asyncio
from collections.abc import Callable
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.contexts.photos.domain.exceptions import StorageUnavailableError


class B2PhotoStorage:
    """Backblaze B2 por su API compatible con S3. Bucket privado; descargas con URL firmada."""

    def __init__(
        self,
        *,
        endpoint_url: str,
        region: str,
        key_id: str,
        application_key: str,
        bucket: str,
        client: Any | None = None,
    ) -> None:
        self._bucket = bucket
        self._client = client or boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            region_name=region,
            aws_access_key_id=key_id,
            aws_secret_access_key=application_key,
            config=Config(
                signature_version="s3v4",
                connect_timeout=5,
                read_timeout=20,
                retries={"max_attempts": 3, "mode": "standard"},
                # boto3 >= 1.36 añade sumas de verificación que B2 puede rechazar
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        await self._call(
            self._client.put_object, Bucket=self._bucket, Key=key, Body=data, ContentType=content_type
        )

    async def delete(self, key: str) -> None:
        await self._call(self._client.delete_object, Bucket=self._bucket, Key=key)

    async def get(self, key: str) -> bytes:
        response = await self._call(self._client.get_object, Bucket=self._bucket, Key=key)
        try:
            return await asyncio.to_thread(response["Body"].read)
        except (BotoCoreError, ClientError) as exc:
            raise StorageUnavailableError(f"Storage error: {type(exc).__name__}") from exc

    def presigned_url(self, key: str, expires_seconds: int) -> str:
        # Cálculo local: no hace llamadas de red
        return self._client.generate_presigned_url(
            "get_object", Params={"Bucket": self._bucket, "Key": key}, ExpiresIn=expires_seconds
        )

    @staticmethod
    async def _call(function: Callable[..., Any], **kwargs: Any) -> Any:
        try:
            return await asyncio.to_thread(function, **kwargs)  # boto3 es síncrono
        except (BotoCoreError, ClientError) as exc:
            raise StorageUnavailableError(f"Storage error: {type(exc).__name__}") from exc


class UnconfiguredPhotoStorage:
    """Se usa si faltan las credenciales de B2: la app arranca y las fotos responden 503."""

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        raise StorageUnavailableError("Photo storage is not configured")

    async def delete(self, key: str) -> None:
        raise StorageUnavailableError("Photo storage is not configured")

    async def get(self, key: str) -> bytes:
        raise StorageUnavailableError("Photo storage is not configured")

    def presigned_url(self, key: str, expires_seconds: int) -> str:
        raise StorageUnavailableError("Photo storage is not configured")