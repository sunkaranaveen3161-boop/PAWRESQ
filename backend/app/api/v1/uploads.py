import os
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.exceptions import AppError, BadRequest, NotFound
from app.database.connection import get_db
from app.integrations.storage import (
    LocalStorage,
    Storage,
    get_storage,
    read_local_token,
)
from app.models.user import User
from app.schemas.upload import (
    ConfirmRequest,
    DownloadUrl,
    PresignRequest,
    PresignResponse,
    UploadOut,
)
from app.services import upload_service

router = APIRouter(prefix="/uploads", tags=["Uploads"])


@router.post("/presign", response_model=PresignResponse, status_code=status.HTTP_201_CREATED)
def presign_upload(
    data: PresignRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
):
    """Step 1: get a short-lived link. Then PUT the raw file bytes to `upload_url` with the
    returned `headers`, and call /uploads/confirm."""
    return upload_service.create_presigned_upload(db, storage, user, data)


@router.post("/confirm", response_model=UploadOut)
def confirm_upload(
    data: ConfirmRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
):
    """Step 3: the backend checks the stored file's real size and type. Safe to retry."""
    return upload_service.confirm_upload(db, storage, user, data.upload_id)


@router.get("/{upload_id}/download-url", response_model=DownloadUrl)
def download_url(
    upload_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
):
    url, expires = upload_service.get_download_url(db, storage, user, upload_id)
    return DownloadUrl(url=url, expires_in=expires)


@router.delete("/{upload_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_upload(
    upload_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
):
    upload_service.delete_upload(db, storage, user, upload_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----------------------------------------------------------------------------------------
# Local storage only (STORAGE_BACKEND=local): these stand in for S3's presigned URLs.
# Authorisation is the signed, expiring token in the link, exactly like an S3 presigned URL.
# ----------------------------------------------------------------------------------------


def _local_storage(storage: Storage = Depends(get_storage)) -> LocalStorage:
    if not isinstance(storage, LocalStorage):
        raise NotFound()
    return storage


@router.put("/local-storage", include_in_schema=False)
async def local_put(
    request: Request,
    token: str = Query(...),
    storage: LocalStorage = Depends(_local_storage),
):
    claims = read_local_token(token, "put")
    if claims is None:
        raise AppError(403, "invalid_upload_link", "Upload link is invalid or has expired")
    sent_type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if sent_type != claims["ct"]:
        raise BadRequest("content_type_mismatch", f"Content-Type must be {claims['ct']}")

    path = storage.path_for(claims["key"])
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{uuid.uuid4().hex}.part")
    written = 0
    try:
        with open(tmp, "wb") as f:
            async for chunk in request.stream():
                written += len(chunk)
                if written > claims["max"]:
                    raise AppError(413, "file_too_large", "File is larger than allowed")
                f.write(chunk)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    return Response(status_code=200)


@router.get("/local-storage", include_in_schema=False)
def local_get(token: str = Query(...), storage: LocalStorage = Depends(_local_storage)):
    claims = read_local_token(token, "get")
    if claims is None:
        raise AppError(403, "invalid_download_link", "Download link is invalid or has expired")
    path = storage.path_for(claims["key"])
    if not path.is_file():
        raise NotFound("File")
    return FileResponse(
        path,
        media_type=claims["ct"],
        headers={"Content-Disposition": "inline", "X-Content-Type-Options": "nosniff",
                 "Cache-Control": "private, max-age=300"},
    )
