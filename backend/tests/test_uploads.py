from datetime import timedelta
from pathlib import Path

from app.integrations.storage import get_storage, make_local_token
from app.models.upload import Upload
from app.models.user import UserRole
from app.services.upload_service import cleanup_stale_pending
from tests.conftest import API, auth_header, login

JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00" + b"\x00" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200
PDF = b"%PDF-1.4\n" + b"0" * 200


def _presign(client, h, purpose="EMERGENCY_IMAGE", ct="image/jpeg", size=None, filename="photo.jpg", **extra):
    body = {"purpose": purpose, "filename": filename, "content_type": ct,
            "file_size": size if size is not None else len(JPEG), **extra}
    return client.post(f"{API}/uploads/presign", headers=h, json=body)


def _upload(client, h, data=JPEG, purpose="EMERGENCY_IMAGE", ct="image/jpeg", put_ct=None, **extra):
    """presign + PUT; returns (presign_json, put_response)."""
    p = _presign(client, h, purpose=purpose, ct=ct, size=len(data), **extra)
    assert p.status_code == 201, p.text
    body = p.json()
    put = client.put(body["upload_url"], content=data,
                     headers={"Content-Type": put_ct or body["headers"]["Content-Type"]})
    return body, put


def _user(client, make_user, email, role=UserRole.USER):
    make_user(email, role=role)
    return auth_header(login(client, email))


def test_full_upload_flow(client, make_user):
    h = _user(client, make_user, "up@example.com")
    body, put = _upload(client, h)
    assert put.status_code == 200
    assert body["method"] == "PUT" and body["expires_in"] > 0

    r = client.post(f"{API}/uploads/confirm", headers=h, json={"upload_id": body["upload_id"]})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "CONFIRMED" and r.json()["file_size"] == len(JPEG)
    # Retrying confirm is safe.
    assert client.post(f"{API}/uploads/confirm", headers=h,
                       json={"upload_id": body["upload_id"]}).status_code == 200

    r = client.get(f"{API}/uploads/{body['upload_id']}/download-url", headers=h)
    assert r.status_code == 200
    file = client.get(r.json()["url"])
    assert file.status_code == 200 and file.content == JPEG
    assert file.headers["content-type"] == "image/jpeg"


def test_presign_validation(client, make_user):
    h = _user(client, make_user, "val@example.com")
    r = _presign(client, h, ct="image/gif")
    assert r.status_code == 400 and r.json()["code"] == "unsupported_file_type"
    r = _presign(client, h, size=2 * 1024 * 1024)  # MAX_IMAGE_MB=1 in tests
    assert r.status_code == 400 and r.json()["code"] == "file_too_large"
    r = _presign(client, h, ct="application/pdf")  # PDFs only for animal documents
    assert r.status_code == 400
    r = _presign(client, h, document_type="PRESCRIPTION")
    assert r.status_code == 400 and r.json()["code"] == "invalid_document_type"
    r = _presign(client, h, purpose="ANIMAL_DOCUMENT", ct="application/pdf", filename="cert.pdf",
                 document_type="VACCINATION_CERTIFICATE")
    assert r.status_code == 201
    r = _presign(client, h, purpose="RESCUE_COMPLETION_IMAGE")
    assert r.status_code == 403  # only rescuers
    assert client.post(f"{API}/uploads/presign", json={}).status_code == 401


def test_rescuer_can_upload_completion_photo(client, make_user):
    h = _user(client, make_user, "res@example.com", UserRole.RESCUER)
    assert _presign(client, h, purpose="RESCUE_COMPLETION_IMAGE").status_code == 201


def test_filename_is_sanitised_and_key_is_server_generated(client, make_user, db_session):
    h = _user(client, make_user, "fn@example.com")
    body = _presign(client, h, filename="..\\..\\evil/../dog.jpg").json()
    upload = db_session.get(Upload, body["upload_id"])
    assert upload.original_filename == "dog.jpg"
    assert upload.storage_key.startswith("emergency-reports/") and upload.storage_key.endswith(".jpg")
    assert ".." not in upload.storage_key


def test_confirm_before_upload(client, make_user):
    h = _user(client, make_user, "early@example.com")
    body = _presign(client, h).json()
    r = client.post(f"{API}/uploads/confirm", headers=h, json={"upload_id": body["upload_id"]})
    assert r.status_code == 400 and r.json()["code"] == "file_not_uploaded"


def test_fake_file_type_is_rejected_and_removed(client, make_user):
    h = _user(client, make_user, "fake@example.com")
    # Declares PNG but sends JPEG bytes.
    body, put = _upload(client, h, data=JPEG, ct="image/png")
    assert put.status_code == 200
    r = client.post(f"{API}/uploads/confirm", headers=h, json={"upload_id": body["upload_id"]})
    assert r.status_code == 400 and r.json()["code"] == "invalid_file_content"
    # Row and file are gone.
    r = client.post(f"{API}/uploads/confirm", headers=h, json={"upload_id": body["upload_id"]})
    assert r.status_code == 404


def test_local_put_checks(client, make_user):
    h = _user(client, make_user, "put@example.com")
    _, put = _upload(client, h, put_ct="image/png")  # wrong Content-Type header
    assert put.status_code == 400 and put.json()["code"] == "content_type_mismatch"

    body = _presign(client, h, size=100).json()  # declared small, but the limit is 1 MB
    big = client.put(body["upload_url"], content=b"\xff\xd8\xff" + b"0" * (1024 * 1024 + 10),
                     headers={"Content-Type": "image/jpeg"})
    assert big.status_code == 413

    bad = client.put(f"{API}/uploads/local-storage?token=garbage", content=JPEG,
                     headers={"Content-Type": "image/jpeg"})
    assert bad.status_code == 403
    expired = make_local_token("put", "emergency-reports/x.jpg", "image/jpeg", 1000, expires=-10)
    r = client.put(f"{API}/uploads/local-storage", params={"token": expired}, content=JPEG,
                   headers={"Content-Type": "image/jpeg"})
    assert r.status_code == 403
    # A download link cannot be used to upload.
    get_token = make_local_token("get", "emergency-reports/x.jpg", "image/jpeg", 0, expires=60)
    r = client.put(f"{API}/uploads/local-storage", params={"token": get_token}, content=JPEG,
                   headers={"Content-Type": "image/jpeg"})
    assert r.status_code == 403


def test_download_permissions(client, make_user):
    owner = _user(client, make_user, "owner@example.com")
    other = _user(client, make_user, "other@example.com")
    admin = _user(client, make_user, "admin@example.com", UserRole.ADMIN)

    emerg, _ = _upload(client, owner)
    doc, _ = _upload(client, owner, data=PDF, purpose="ANIMAL_DOCUMENT", ct="application/pdf",
                     filename="cert.pdf")
    for b in (emerg, doc):
        assert client.post(f"{API}/uploads/confirm", headers=owner,
                           json={"upload_id": b["upload_id"]}).status_code == 200

    url = f"{API}/uploads/{emerg['upload_id']}/download-url"
    assert client.get(url, headers=other).status_code == 404
    assert client.get(url, headers=admin).status_code == 200  # admin reviews emergency photos

    url = f"{API}/uploads/{doc['upload_id']}/download-url"
    assert client.get(url, headers=owner).status_code == 200
    assert client.get(url, headers=admin).status_code == 404  # private animal records
    assert client.get(url, headers=other).status_code == 404


def test_pending_upload_limit(client, make_user):
    h = _user(client, make_user, "many@example.com")
    for _ in range(3):  # MAX_PENDING_UPLOADS_PER_USER=3 in tests
        assert _presign(client, h).status_code == 201
    r = _presign(client, h)
    assert r.status_code == 429 and r.json()["code"] == "too_many_pending_uploads"


def test_delete_upload(client, make_user, db_session):
    owner = _user(client, make_user, "del@example.com")
    other = _user(client, make_user, "del2@example.com")
    body, _ = _upload(client, owner)
    key = db_session.get(Upload, body["upload_id"]).storage_key
    path = get_storage().path_for(key)
    assert path.is_file()

    assert client.delete(f"{API}/uploads/{body['upload_id']}", headers=other).status_code == 404
    assert client.delete(f"{API}/uploads/{body['upload_id']}", headers=owner).status_code == 204
    assert not path.is_file()
    assert db_session.get(Upload, body["upload_id"]) is None


def test_cleanup_stale_pending(client, make_user, db_session):
    h = _user(client, make_user, "stale@example.com")
    old, _ = _upload(client, h)
    fresh = _presign(client, h).json()
    upload = db_session.get(Upload, old["upload_id"])
    upload.created_at = upload.created_at - timedelta(hours=48)
    db_session.commit()
    path = Path(get_storage().path_for(upload.storage_key))

    assert cleanup_stale_pending(db_session, get_storage()) == 1
    assert db_session.get(Upload, old["upload_id"]) is None and not path.exists()
    assert db_session.get(Upload, fresh["upload_id"]) is not None
