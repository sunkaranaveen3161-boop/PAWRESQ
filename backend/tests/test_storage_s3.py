"""S3 backend tested against moto's in-memory fake S3 (no AWS account needed)."""
import boto3
import pytest
from moto import mock_aws

from app.core.exceptions import AppError
from app.integrations.storage import S3Storage
from app.models.upload import UploadPurpose, UploadStatus
from app.schemas.upload import PresignRequest
from app.services import upload_service

BUCKET = "pawresq-test-bucket"
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 100


@pytest.fixture()
def s3():
    with mock_aws():
        boto3.client("s3", region_name="ap-south-1").create_bucket(
            Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "ap-south-1"}
        )
        yield S3Storage(BUCKET, "ap-south-1", "testing", "testing")


def test_s3_presigned_urls(s3):
    put_url = s3.presign_put("emergency-reports/a.jpg", "image/jpeg", 1000, 300)
    get_url = s3.presign_get("emergency-reports/a.jpg", "image/jpeg", 300)
    for url in (put_url, get_url):
        assert BUCKET in url and "emergency-reports/a.jpg" in url and "X-Amz-Signature" in url
        assert "X-Amz-Expires=300" in url


def test_s3_object_operations(s3):
    assert s3.size("missing.jpg") is None
    s3.client.put_object(Bucket=BUCKET, Key="k.jpg", Body=JPEG)
    assert s3.size("k.jpg") == len(JPEG)
    assert s3.read_head("k.jpg", 4) == JPEG[:4]
    s3.delete("k.jpg")
    assert s3.size("k.jpg") is None


def test_confirm_flow_with_s3(s3, db_session, make_user):
    user = make_user("s3@example.com")
    resp = upload_service.create_presigned_upload(
        db_session, s3, user,
        PresignRequest(purpose=UploadPurpose.EMERGENCY_IMAGE, filename="dog.jpg",
                       content_type="image/jpeg", file_size=len(JPEG)),
    )
    assert "X-Amz-Signature" in resp.upload_url
    upload = upload_service.get_owned_upload(db_session, user, resp.upload_id)

    # Simulate the client's PUT to the presigned URL.
    s3.client.put_object(Bucket=BUCKET, Key=upload.storage_key, Body=JPEG, ContentType="image/jpeg")
    confirmed = upload_service.confirm_upload(db_session, s3, user, resp.upload_id)
    assert confirmed.status == UploadStatus.CONFIRMED

    # A non-image disguised as JPEG is rejected and deleted from S3.
    resp2 = upload_service.create_presigned_upload(
        db_session, s3, user,
        PresignRequest(purpose=UploadPurpose.EMERGENCY_IMAGE, filename="x.jpg",
                       content_type="image/jpeg", file_size=10),
    )
    key2 = upload_service.get_owned_upload(db_session, user, resp2.upload_id).storage_key
    s3.client.put_object(Bucket=BUCKET, Key=key2, Body=b"MZ-not-an-image")
    with pytest.raises(AppError) as exc:
        upload_service.confirm_upload(db_session, s3, user, resp2.upload_id)
    assert exc.value.code == "invalid_file_content"
    assert s3.size(key2) is None
