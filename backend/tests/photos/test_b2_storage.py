import io
from typing import Any

import pytest
from botocore.exceptions import ClientError

from app.contexts.photos.domain.exceptions import StorageUnavailableError
from app.contexts.photos.infrastructure.b2_storage import B2PhotoStorage, UnconfiguredPhotoStorage

ENDPOINT = "https://s3.us-west-004.backblazeb2.com"


class FakeS3Client:
    def __init__(self, *, fail: bool = False) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.fail = fail

    def _record(self, name: str, kwargs: dict[str, Any]) -> None:
        self.calls.append((name, kwargs))
        if self.fail:
            raise ClientError({"Error": {"Code": "InternalError"}}, name)

    def put_object(self, **kwargs: Any) -> None:
        self._record("put_object", kwargs)

    def delete_object(self, **kwargs: Any) -> None:
        self._record("delete_object", kwargs)

    def get_object(self, **kwargs: Any) -> dict[str, Any]:
        self._record("get_object", kwargs)
        return {"Body": io.BytesIO(b"jpeg-bytes")}


def storage(client: Any) -> B2PhotoStorage:
    return B2PhotoStorage(
        endpoint_url=ENDPOINT, region="us-west-004", key_id="k", application_key="s",
        bucket="dosia-fotos", client=client,
    )


async def test_put_and_delete_use_the_bucket_and_report_failures_as_unavailable() -> None:
    client = FakeS3Client()
    await storage(client).put("p/1.jpg", b"data", "image/jpeg")
    await storage(client).delete("p/1.jpg")
    assert client.calls == [
        ("put_object", {"Bucket": "dosia-fotos", "Key": "p/1.jpg", "Body": b"data", "ContentType": "image/jpeg"}),
        ("delete_object", {"Bucket": "dosia-fotos", "Key": "p/1.jpg"}),
    ]

    broken = storage(FakeS3Client(fail=True))
    with pytest.raises(StorageUnavailableError):
        await broken.put("p/1.jpg", b"data", "image/jpeg")
    with pytest.raises(StorageUnavailableError):
        await broken.delete("p/1.jpg")

    unconfigured = UnconfiguredPhotoStorage()
    with pytest.raises(StorageUnavailableError):
        await unconfigured.put("k", b"", "image/jpeg")
    with pytest.raises(StorageUnavailableError):
        unconfigured.presigned_url("k", 300)


def test_presigned_urls_are_signed_locally_and_expire() -> None:
    real = B2PhotoStorage(
        endpoint_url=ENDPOINT, region="us-west-004", key_id="keyid", application_key="secret",
        bucket="dosia-fotos",
    )
    url = real.presigned_url("paciente/foto.jpg", 300)
    assert "backblazeb2.com" in url
    assert "dosia-fotos" in url
    assert "paciente/foto.jpg" in url
    assert "X-Amz-Signature=" in url
    assert "X-Amz-Expires=300" in url
    assert "secret" not in url


async def test_get_returns_the_object_body_and_reports_failures() -> None:
    client = FakeS3Client()
    assert await storage(client).get("p/1.jpg") == b"jpeg-bytes"
    assert client.calls == [("get_object", {"Bucket": "dosia-fotos", "Key": "p/1.jpg"})]
    with pytest.raises(StorageUnavailableError):
        await storage(FakeS3Client(fail=True)).get("p/1.jpg")