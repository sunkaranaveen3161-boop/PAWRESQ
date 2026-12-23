"""File storage backends.

Both backends hand out short-lived links, so clients upload/download the same way:
  upload   -> HTTP PUT <upload_url> with header Content-Type: <content_type> and the raw bytes
  download -> HTTP GET <download_url>

- S3Storage:    real AWS S3 presigned URLs (private bucket).
- LocalStorage: files under LOCAL_UPLOAD_DIR, served by this API through signed, expiring links
                (see /api/v1/uploads/local-storage). For development and tests only.
"""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Protocol
from urllib.parse import quote

import jwt

from app.core.config import get_settings

_LOCAL_TOKEN_TYPE = "local_storage"


class Storage(Protocol):
    def presign_put(self, key: str, content_type: str, max_bytes: int, expires: int) -> str: ...
    def presign_get(self, key: str, content_type: str, expires: int) -> str: ...
    def size(self, key: str) -> int | None: ...
    def read_head(self, key: str, n: int) -> bytes: ...
    def delete(self, key: str) -> None: ...


# --------------------------------------------------------------------------- local


def make_local_token(action: str, key: str, content_type: str, max_bytes: int, expires: int) -> str:
    s = get_settings()
    payload = {
        "type": _LOCAL_TOKEN_TYPE,
        "act": action,  # "put" or "get"
        "key": key,
        "ct": content_type,
        "max": max_bytes,
        "exp": datetime.now(timezone.utc) + timedelta(seconds=expires),
    }
    return jwt.encode(payload, s.JWT_SECRET_KEY, algorithm=s.JWT_ALGORITHM)


def read_local_token(token: str, action: str) -> dict | None:
    s = get_settings()
    try:
        data = jwt.decode(token, s.JWT_SECRET_KEY, algorithms=[s.JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None
    if data.get("type") != _LOCAL_TOKEN_TYPE or data.get("act") != action:
        return None
    return data


class LocalStorage:
    def __init__(self, root: str, base_url: str):
        self.root = Path(root).resolve()
        self.base_url = base_url.rstrip("/")

    def path_for(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if self.root not in path.parents:  # keys are server-generated; this is defence in depth
            raise ValueError("Invalid storage key")
        return path

    def _url(self, token: str) -> str:
        return f"{self.base_url}/api/v1/uploads/local-storage?token={quote(token)}"

    def presign_put(self, key: str, content_type: str, max_bytes: int, expires: int) -> str:
        return self._url(make_local_token("put", key, content_type, max_bytes, expires))

    def presign_get(self, key: str, content_type: str, expires: int) -> str:
        return self._url(make_local_token("get", key, content_type, 0, expires))

    def size(self, key: str) -> int | None:
        path = self.path_for(key)
        return path.stat().st_size if path.is_file() else None

    def read_head(self, key: str, n: int) -> bytes:
        with open(self.path_for(key), "rb") as f:
            return f.read(n)

    def delete(self, key: str) -> None:
        self.path_for(key).unlink(missing_ok=True)


# --------------------------------------------------------------------------- S3


class S3Storage:
    def __init__(self, bucket: str, region: str, access_key: str | None, secret_key: str | None,
                 endpoint_url: str | None = None):
        import boto3
        from botocore.config import Config

        self.bucket = bucket
        self.client = boto3.client(
            "s3",
            region_name=region,
            aws_access_key_id=access_key or None,
            aws_secret_access_key=secret_key or None,
            endpoint_url=endpoint_url or None,
            config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
        )

    def presign_put(self, key: str, content_type: str, max_bytes: int, expires: int) -> str:
        # Size can't be enforced by a presigned PUT; it is checked in confirm() via size().
        return self.client.generate_presigned_url(
            "put_object",
            Params={"Bucket": self.bucket, "Key": key, "ContentType": content_type},
            ExpiresIn=expires,
        )

    def presign_get(self, key: str, content_type: str, expires: int) -> str:
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key, "ResponseContentType": content_type,
                    "ResponseContentDisposition": "inline"},
            ExpiresIn=expires,
        )

    def size(self, key: str) -> int | None:
        from botocore.exceptions import ClientError

        try:
            return self.client.head_object(Bucket=self.bucket, Key=key)["ContentLength"]
        except ClientError as e:
            if e.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                return None
            raise

    def read_head(self, key: str, n: int) -> bytes:
        obj = self.client.get_object(Bucket=self.bucket, Key=key, Range=f"bytes=0-{n - 1}")
        return obj["Body"].read()

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)


@lru_cache
def get_storage() -> Storage:
    s = get_settings()
    if s.STORAGE_BACKEND == "s3":
        return S3Storage(s.S3_BUCKET, s.AWS_REGION, s.AWS_ACCESS_KEY_ID, s.AWS_SECRET_ACCESS_KEY,
                         s.S3_ENDPOINT_URL)
    return LocalStorage(s.LOCAL_UPLOAD_DIR, s.PUBLIC_BASE_URL)
