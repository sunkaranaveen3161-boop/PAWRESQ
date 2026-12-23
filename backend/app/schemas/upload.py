from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.upload import DocumentType, UploadPurpose, UploadStatus


class PresignRequest(BaseModel):
    purpose: UploadPurpose
    filename: str = Field(min_length=1, max_length=255, description="Original file name, for display only")
    content_type: str = Field(description="image/jpeg, image/png, image/webp, or application/pdf (documents)")
    file_size: int = Field(gt=0, description="Size in bytes")
    document_type: DocumentType | None = Field(None, description="Only for ANIMAL_DOCUMENT")


class PresignResponse(BaseModel):
    upload_id: int
    upload_url: str
    method: str = "PUT"
    headers: dict[str, str] = Field(description="Headers the client must send with the PUT")
    expires_in: int
    max_bytes: int


class ConfirmRequest(BaseModel):
    upload_id: int


class UploadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    purpose: UploadPurpose
    original_filename: str
    content_type: str
    file_size: int
    document_type: DocumentType | None
    status: UploadStatus
    created_at: datetime
    confirmed_at: datetime | None


class DownloadUrl(BaseModel):
    url: str
    expires_in: int
