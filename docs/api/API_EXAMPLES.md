# PAWRESQ API: recorded examples

Real requests and responses recorded by `python -m scripts.api_walkthrough` against a running server (MySQL, local storage). IDs, dates and links will differ on your machine. Long lists are cut to 3 items. Every request except register/login/refresh/health sends `Authorization: Bearer <access_token>`.

## Health

### Health check

`GET /health`

Response `200`:

```json
{
  "status": "ok"
}
```

## Auth

### Register

`POST /api/v1/auth/register`

Request:
```json
{
  "name": "Ravi Kumar",
  "email": "walkthrough-user@example.com",
  "phone": "+919876543210",
  "password": "Walkthrough123"
}
```

Response `201`:

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiI1OSIsInJvbGUiOiJVU0VSIiwidmVyIjowLCJ0eXBlIjoiYWNjZXNzIiwiaWF0IjoxNzk3ODY1MjcyLCJleHAiOjE3OTc4NjcwNzIsImp0aSI6IjQwNzhlYzNmYWM3NjQ4NzhiNDNjMjQ2MzMxZjM3OTQ4In0.LJMcDG778LQ0o9oDoYlSMmn5X69XDe6JN5bnF-SVMjM",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiI1OSIsInJvbGUiOiJVU0VSIiwidmVyIjowLCJ0eXBlIjoicmVmcmVzaCIsImlhdCI6MTc5Nzg2NTI3MiwiZXhwIjoxNzk4NDcwMDcyLCJqdGkiOiJmMzZhNTQ0Yjg3MTA0YzM4OTIyYmYzYzFhMTQxODM2YSJ9.XHKaPkoxsL53MEill2ipHnfi9d6VZ9x8lzZmpSNadQ0",
  "token_type": "bearer",
  "expires_in": 1800,
  "user": {
    "id": 59,
    "name": "Ravi Kumar",
    "email": "walkthrough-user@example.com",
    "phone": "+919876543210",
    "role": "USER",
    "account_status": "ACTIVE",
    "created_at": "2026-12-21T15:01:13"
  }
}
```

### Register (email taken)

`POST /api/v1/auth/register`

Request:
```json
{
  "name": "Ravi",
  "email": "walkthrough-user@example.com",
  "password": "Walkthrough123"
}
```

Response `409`:

```json
{
  "detail": "An account with this email already exists",
  "code": "email_taken"
}
```

### Register (invalid data)

`POST /api/v1/auth/register`

Request:
```json
{
  "name": "R",
  "email": "not-an-email",
  "password": "short"
}
```

Response `422`:

```json
{
  "detail": "Request validation failed",
  "code": "validation_error",
  "errors": [
    {
      "type": "string_too_short",
      "loc": [
        "body",
        "name"
      ],
      "msg": "String should have at least 2 characters",
      "input": "R",
      "ctx": {
        "min_length": 2
      }
    },
    {
      "type": "value_error",
      "loc": [
        "body",
        "email"
      ],
      "msg": "value is not a valid email address: An email address must have an @-sign.",
      "input": "not-an-email",
      "ctx": {
        "reason": "An email address must have an @-sign."
      }
    },
    {
      "type": "string_too_short",
      "loc": [
        "body",
        "password"
      ],
      "msg": "String should have at least 8 characters",
      "input": "short",
      "ctx": {
        "min_length": 8
      }
    }
  ]
}
```

### Login (wrong password)

`POST /api/v1/auth/login`

Request:
```json
{
  "email": "walkthrough-user@example.com",
  "password": "Wrong1234"
}
```

Response `401`:

```json
{
  "detail": "Incorrect email or password",
  "code": "invalid_credentials"
}
```

### Login

`POST /api/v1/auth/login`

Request:
```json
{
  "email": "walkthrough-user@example.com",
  "password": "Walkthrough123"
}
```

Response `200`:

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiI1OSIsInJvbGUiOiJVU0VSIiwidmVyIjowLCJ0eXBlIjoiYWNjZXNzIiwiaWF0IjoxNzk3ODY1MjczLCJleHAiOjE3OTc4NjcwNzMsImp0aSI6IjQ2M2U0NmVmZWVkYTQ3YWFiOGVkNWIxYTRmZmQwNWQwIn0.0AdNedtcm7db0RvWQe-86qX3YGi3Z9qOPt2cELpMhJU",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiI1OSIsInJvbGUiOiJVU0VSIiwidmVyIjowLCJ0eXBlIjoicmVmcmVzaCIsImlhdCI6MTc5Nzg2NTI3MywiZXhwIjoxNzk4NDcwMDczLCJqdGkiOiJkMmVmMjgwM2UzM2E0Yjc2YjQ4ZGM0YjdkMTMwYWU5ZiJ9.xuC0TUqc3n0IrXxigDO1FMhS3ZERMut36zgFKLirOko",
  "token_type": "bearer",
  "expires_in": 1800,
  "user": {
    "id": 59,
    "name": "Ravi Kumar",
    "email": "walkthrough-user@example.com",
    "phone": "+919876543210",
    "role": "USER",
    "account_status": "ACTIVE",
    "created_at": "2026-12-21T15:01:13"
  }
}
```

### Me

`GET /api/v1/auth/me`

Response `200`:

```json
{
  "id": 59,
  "name": "Ravi Kumar",
  "email": "walkthrough-user@example.com",
  "phone": "+919876543210",
  "role": "USER",
  "account_status": "ACTIVE",
  "created_at": "2026-12-21T15:01:13"
}
```

### Refresh tokens

`POST /api/v1/auth/refresh`

Request:
```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiI1OSIsInJvbGUiOiJVU0VSIiwidmVyIjowLCJ0eXBlIjoicmVmcmVzaCIsImlhdCI6MTc5Nzg2NTI3MywiZXhwIjoxNzk4NDcwMDczLCJqdGkiOiJkMmVmMjgwM2UzM2E0Yjc2YjQ4ZGM0YjdkMTMwYWU5ZiJ9.xuC0TUqc3n0IrXxigDO1FMhS3ZERMut36zgFKLirOko"
}
```

Response `200`:

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiI1OSIsInJvbGUiOiJVU0VSIiwidmVyIjowLCJ0eXBlIjoiYWNjZXNzIiwiaWF0IjoxNzk3ODY1MjczLCJleHAiOjE3OTc4NjcwNzMsImp0aSI6IjVmNWE2MDM4NzRjYjQzNzI4MmM3N2JhZmI1MzYxYzc3In0.6H9VMeHLiWMDZxdGX1ab8fzhM431oMUifbnulThayq0",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiI1OSIsInJvbGUiOiJVU0VSIiwidmVyIjowLCJ0eXBlIjoicmVmcmVzaCIsImlhdCI6MTc5Nzg2NTI3MywiZXhwIjoxNzk4NDcwMDczLCJqdGkiOiI2YjcxNzYzYzMxZTU0YjhjOTA1ZTIwYjg0NjQ2ZmJhNSJ9.uLLq5i6PxFx9XMwh5AOjafBL8efS_zIv_52HzNlCrNo",
  "token_type": "bearer",
  "expires_in": 1800
}
```

### No token

`GET /api/v1/users/me`

Response `401`:

```json
{
  "detail": "Not authenticated",
  "code": "not_authenticated"
}
```

## Users

### My profile

`GET /api/v1/users/me`

Response `200`:

```json
{
  "id": 59,
  "name": "Ravi Kumar",
  "email": "walkthrough-user@example.com",
  "phone": "+919876543210",
  "role": "USER",
  "account_status": "ACTIVE",
  "created_at": "2026-12-21T15:01:13"
}
```

### Update my profile

`PUT /api/v1/users/me`

Request:
```json
{
  "name": "Ravi Kumar",
  "phone": "+919876500000"
}
```

Response `200`:

```json
{
  "id": 59,
  "name": "Ravi Kumar",
  "email": "walkthrough-user@example.com",
  "phone": "+919876500000",
  "role": "USER",
  "account_status": "ACTIVE",
  "created_at": "2026-12-21T15:01:13"
}
```

### Change password

`PUT /api/v1/users/me/password`

Request:
```json
{
  "current_password": "Walkthrough123",
  "new_password": "Walkthrough123x"
}
```

Response `200`:

```json
{
  "message": "Password changed. Please log in again."
}
```

## Rescuers

### Register as rescuer

`POST /api/v1/rescuers/register`

Request:
```json
{
  "name": "Arjun Rescue",
  "email": "walkthrough-rescuer1@example.com",
  "phone": "+919111122222",
  "password": "Walkthrough123",
  "experience": "3 years with a street-dog rescue group",
  "supported_animal_types": [
    "DOG",
    "CAT"
  ],
  "address": "Gachibowli, Hyderabad",
  "latitude": 17.445,
  "longitude": 78.35
}
```

Response `201`:

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiI2MSIsInJvbGUiOiJSRVNDVUVSIiwidmVyIjowLCJ0eXBlIjoiYWNjZXNzIiwiaWF0IjoxNzk3ODY1Mjc1LCJleHAiOjE3OTc4NjcwNzUsImp0aSI6ImU2MTExM2FiNGU1MDQyNjdiNGEwMmZjYjcxMjBiODZkIn0.7mwnf4j_4rIyYbNE5NrEmSRvhbniG4vIMTh6lPprwow",
  "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiI2MSIsInJvbGUiOiJSRVNDVUVSIiwidmVyIjowLCJ0eXBlIjoicmVmcmVzaCIsImlhdCI6MTc5Nzg2NTI3NSwiZXhwIjoxNzk4NDcwMDc1LCJqdGkiOiIyNTUxZGEzZmRkYmQ0ZDZkOTNkNTYxZDBhOWViM2NkYiJ9.7YUkMF7CLwrZhpCFf-IF_ZETq-EL4CWwiuEaMwOE_Uo",
  "token_type": "bearer",
  "expires_in": 1800,
  "user": {
    "id": 61,
    "name": "Arjun Rescue",
    "email": "walkthrough-rescuer1@example.com",
    "phone": "+919111122222",
    "role": "RESCUER",
    "account_status": "ACTIVE",
    "created_at": "2026-12-21T15:01:16"
  }
}
```

## Admin Rescuers

### Pending applications

`GET /api/v1/admin/rescuers?approval_status=PENDING`

Response `200`:

```json
{
  "items": [
    {
      "user_id": 62,
      "experience": null,
      "supported_animal_types": [
        "DOG"
      ],
      "address": null,
      "latitude": 17.43,
      "longitude": 78.34,
      "last_location_updated_at": "2026-12-21T15:01:16",
      "availability_status": "UNAVAILABLE",
      "approval_status": "PENDING",
      "rejection_note": null,
      "created_at": "2026-12-21T15:01:16",
      "user": {
        "id": 62,
        "name": "Meena Rescue",
        "email": "walkthrough-rescuer2@example.com",
        "phone": "+919222233333",
        "role": "RESCUER",
        "account_status": "ACTIVE",
        "created_at": "2026-12-21T15:01:16"
      }
    },
    {
      "user_id": 61,
      "experience": "3 years with a street-dog rescue group",
      "supported_animal_types": [
        "DOG",
        "CAT"
      ],
      "address": "Gachibowli, Hyderabad",
      "latitude": 17.445,
      "longitude": 78.35,
      "last_location_updated_at": "2026-12-21T15:01:16",
      "availability_status": "UNAVAILABLE",
      "approval_status": "PENDING",
      "rejection_note": null,
      "created_at": "2026-12-21T15:01:16",
      "user": {
        "id": 61,
        "name": "Arjun Rescue",
        "email": "walkthrough-rescuer1@example.com",
        "phone": "+919111122222",
        "role": "RESCUER",
        "account_status": "ACTIVE",
        "created_at": "2026-12-21T15:01:16"
      }
    }
  ],
  "total": 2,
  "page": 1,
  "page_size": 20
}
```

### Approve rescuer

`PUT /api/v1/admin/rescuers/61/approval`

Request:
```json
{
  "approval_status": "APPROVED"
}
```

Response `200`:

```json
{
  "user_id": 61,
  "experience": "3 years with a street-dog rescue group",
  "supported_animal_types": [
    "DOG",
    "CAT"
  ],
  "address": "Gachibowli, Hyderabad",
  "latitude": 17.445,
  "longitude": 78.35,
  "last_location_updated_at": "2026-12-21T15:01:16",
  "availability_status": "UNAVAILABLE",
  "approval_status": "APPROVED",
  "rejection_note": null,
  "created_at": "2026-12-21T15:01:16",
  "user": {
    "id": 61,
    "name": "Arjun Rescue",
    "email": "walkthrough-rescuer1@example.com",
    "phone": "+919111122222",
    "role": "RESCUER",
    "account_status": "ACTIVE",
    "created_at": "2026-12-21T15:01:16"
  }
}
```

## Rescuers

### My rescuer profile

`GET /api/v1/rescuers/profile`

Response `200`:

```json
{
  "user_id": 61,
  "experience": "3 years with a street-dog rescue group",
  "supported_animal_types": [
    "DOG",
    "CAT"
  ],
  "address": "Gachibowli, Hyderabad",
  "latitude": 17.445,
  "longitude": 78.35,
  "last_location_updated_at": "2026-12-21T15:01:16",
  "availability_status": "UNAVAILABLE",
  "approval_status": "APPROVED",
  "rejection_note": null,
  "created_at": "2026-12-21T15:01:16"
}
```

### Update rescuer profile

`PUT /api/v1/rescuers/profile`

Request:
```json
{
  "experience": "3 years; trained in safe handling",
  "address": "Gachibowli"
}
```

Response `200`:

```json
{
  "user_id": 61,
  "experience": "3 years; trained in safe handling",
  "supported_animal_types": [
    "DOG",
    "CAT"
  ],
  "address": "Gachibowli",
  "latitude": 17.445,
  "longitude": 78.35,
  "last_location_updated_at": "2026-12-21T15:01:16",
  "availability_status": "UNAVAILABLE",
  "approval_status": "APPROVED",
  "rejection_note": null,
  "created_at": "2026-12-21T15:01:16"
}
```

### Go available

`PUT /api/v1/rescuers/availability`

Request:
```json
{
  "availability_status": "AVAILABLE"
}
```

Response `200`:

```json
{
  "user_id": 61,
  "experience": "3 years; trained in safe handling",
  "supported_animal_types": [
    "DOG",
    "CAT"
  ],
  "address": "Gachibowli",
  "latitude": 17.445,
  "longitude": 78.35,
  "last_location_updated_at": "2026-12-21T15:01:16",
  "availability_status": "AVAILABLE",
  "approval_status": "APPROVED",
  "rejection_note": null,
  "created_at": "2026-12-21T15:01:16"
}
```

### Update location

`PUT /api/v1/rescuers/location`

Request:
```json
{
  "latitude": 17.445,
  "longitude": 78.35
}
```

Response `200`:

```json
{
  "user_id": 61,
  "experience": "3 years; trained in safe handling",
  "supported_animal_types": [
    "DOG",
    "CAT"
  ],
  "address": "Gachibowli",
  "latitude": 17.445,
  "longitude": 78.35,
  "last_location_updated_at": "2026-12-21T15:01:16",
  "availability_status": "AVAILABLE",
  "approval_status": "APPROVED",
  "rejection_note": null,
  "created_at": "2026-12-21T15:01:16"
}
```

## Uploads

### Presign (emergency photo)

`POST /api/v1/uploads/presign`

Request:
```json
{
  "purpose": "EMERGENCY_IMAGE",
  "filename": "injured_dog.png",
  "content_type": "image/png",
  "file_size": 1410869
}
```

Response `201`:

```json
{
  "upload_id": 65,
  "upload_url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6InB1dCIsImtleSI6ImVtZXJnZW5jeS1yZXBvcnRzLzIwMjYvMTIvMjE4NjY3MTVmNzQ0NGIxNGI4N2E5ZGEwODI2MmU0NDMucG5nIiwiY3QiOiJpbWFnZS9wbmciLCJtYXgiOjEwNDg1NzYwLCJleHAiOjE3OTc4NjU1NzZ9.POFs9eQMAQJIRHp-8v2X-u5Q8Nd2FMnEH-w3HaJCOig",
  "method": "PUT",
  "headers": {
    "Content-Type": "image/png"
  },
  "expires_in": 300,
  "max_bytes": 10485760
}
```

### Confirm upload

`POST /api/v1/uploads/confirm`

Request:
```json
{
  "upload_id": 65
}
```

Response `200`:

```json
{
  "id": 65,
  "purpose": "EMERGENCY_IMAGE",
  "original_filename": "injured_dog.png",
  "content_type": "image/png",
  "file_size": 1410869,
  "document_type": null,
  "status": "CONFIRMED",
  "created_at": "2026-12-21T15:01:16",
  "confirmed_at": "2026-12-21T15:01:17"
}
```

### Download URL

`GET /api/v1/uploads/65/download-url`

Response `200`:

```json
{
  "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImVtZXJnZW5jeS1yZXBvcnRzLzIwMjYvMTIvMjE4NjY3MTVmNzQ0NGIxNGI4N2E5ZGEwODI2MmU0NDMucG5nIiwiY3QiOiJpbWFnZS9wbmciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTU3Nn0.TyaXNahOqBR5fIlhmKJ53uhbip1LXpAmJJrnngC5Luw",
  "expires_in": 300
}
```

## Emergency

### Create report

`POST /api/v1/emergency-reports`

Request:
```json
{
  "animal_type": "DOG",
  "emergency_type": "INJURED",
  "description": "Brown dog limping near the bus stop, bleeding from the front leg",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "address": "Gachibowli bus stop, near the flyover",
  "contact_phone": "+919876500000",
  "image_upload_ids": [
    65
  ]
}
```

Response `201`:

```json
{
  "id": 45,
  "report_code": "ER-1045",
  "animal_type": "DOG",
  "emergency_type": "INJURED",
  "address": "Gachibowli bus stop, near the flyover",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "status": "AWAITING_RESCUER",
  "assigned_rescuer_id": null,
  "created_at": "2026-12-21T15:01:17",
  "updated_at": "2026-12-21T15:01:17",
  "description": "Brown dog limping near the bus stop, bleeding from the front leg",
  "contact_phone": "+919876500000",
  "ai_description": null,
  "ai_description_status": "PENDING",
  "closed_at": null,
  "reporter": {
    "id": 59,
    "name": "Ravi Kumar",
    "phone": "+919876500000"
  },
  "assigned_rescuer": null,
  "images": [
    {
      "upload_id": 65,
      "purpose": "EMERGENCY_IMAGE",
      "content_type": "image/png",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImVtZXJnZW5jeS1yZXBvcnRzLzIwMjYvMTIvMjE4NjY3MTVmNzQ0NGIxNGI4N2E5ZGEwODI2MmU0NDMucG5nIiwiY3QiOiJpbWFnZS9wbmciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTU3Nn0.TyaXNahOqBR5fIlhmKJ53uhbip1LXpAmJJrnngC5Luw",
      "expires_in": 300
    }
  ],
  "history": [
    {
      "from_status": null,
      "to_status": "SUBMITTED",
      "changed_by_user_id": 59,
      "note": null,
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "SUBMITTED",
      "to_status": "AWAITING_RESCUER",
      "changed_by_user_id": null,
      "note": "Waiting for a nearby rescuer to accept",
      "created_at": "2026-12-21T15:01:17"
    }
  ]
}
```

### My reports

`GET /api/v1/emergency-reports/my`

Response `200`:

```json
{
  "items": [
    {
      "id": 45,
      "report_code": "ER-1045",
      "animal_type": "DOG",
      "emergency_type": "INJURED",
      "address": "Gachibowli bus stop, near the flyover",
      "latitude": 17.4401,
      "longitude": 78.3489,
      "status": "AWAITING_RESCUER",
      "assigned_rescuer_id": null,
      "created_at": "2026-12-21T15:01:17",
      "updated_at": "2026-12-21T15:01:17"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

### Update report (before a rescuer accepts)

`PUT /api/v1/emergency-reports/45`

Request:
```json
{
  "description": "Brown dog limping, bleeding from the front left leg"
}
```

Response `200`:

```json
{
  "id": 45,
  "report_code": "ER-1045",
  "animal_type": "DOG",
  "emergency_type": "INJURED",
  "address": "Gachibowli bus stop, near the flyover",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "status": "AWAITING_RESCUER",
  "assigned_rescuer_id": null,
  "created_at": "2026-12-21T15:01:17",
  "updated_at": "2026-12-21T15:01:17",
  "description": "Brown dog limping, bleeding from the front left leg",
  "contact_phone": "+919876500000",
  "ai_description": null,
  "ai_description_status": "PENDING",
  "closed_at": null,
  "reporter": {
    "id": 59,
    "name": "Ravi Kumar",
    "phone": "+919876500000"
  },
  "assigned_rescuer": null,
  "images": [
    {
      "upload_id": 65,
      "purpose": "EMERGENCY_IMAGE",
      "content_type": "image/png",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImVtZXJnZW5jeS1yZXBvcnRzLzIwMjYvMTIvMjE4NjY3MTVmNzQ0NGIxNGI4N2E5ZGEwODI2MmU0NDMucG5nIiwiY3QiOiJpbWFnZS9wbmciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTU3Nn0.TyaXNahOqBR5fIlhmKJ53uhbip1LXpAmJJrnngC5Luw",
      "expires_in": 300
    }
  ],
  "history": [
    {
      "from_status": null,
      "to_status": "SUBMITTED",
      "changed_by_user_id": 59,
      "note": null,
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "SUBMITTED",
      "to_status": "AWAITING_RESCUER",
      "changed_by_user_id": null,
      "note": "Waiting for a nearby rescuer to accept",
      "created_at": "2026-12-21T15:01:17"
    }
  ]
}
```

## Rescuers

### My requests (NOTIFIED)

`GET /api/v1/rescuers/assignments?status=NOTIFIED`

Response `200`:

```json
{
  "items": [
    {
      "id": 85,
      "emergency_report_id": 45,
      "rescuer_id": 61,
      "assignment_status": "NOTIFIED",
      "distance_km": 0.56,
      "assignment_round": 1,
      "assigned_by_admin_id": null,
      "notified_at": "2026-12-21T15:01:17",
      "responded_at": null,
      "accepted_at": null,
      "rejection_reason": null,
      "report": {
        "id": 45,
        "report_code": "ER-1045",
        "animal_type": "DOG",
        "emergency_type": "INJURED",
        "address": "Gachibowli bus stop, near the flyover",
        "latitude": 17.4401,
        "longitude": 78.3489,
        "status": "AWAITING_RESCUER",
        "assigned_rescuer_id": null,
        "created_at": "2026-12-21T15:01:17",
        "updated_at": "2026-12-21T15:01:17"
      }
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

## Emergency

### Rescuer views the case

`GET /api/v1/emergency-reports/45`

Response `200`:

```json
{
  "id": 45,
  "report_code": "ER-1045",
  "animal_type": "DOG",
  "emergency_type": "INJURED",
  "address": "Gachibowli bus stop, near the flyover",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "status": "AWAITING_RESCUER",
  "assigned_rescuer_id": null,
  "created_at": "2026-12-21T15:01:17",
  "updated_at": "2026-12-21T15:01:17",
  "description": "Brown dog limping, bleeding from the front left leg",
  "contact_phone": null,
  "ai_description": null,
  "ai_description_status": "PENDING",
  "closed_at": null,
  "reporter": {
    "id": 59,
    "name": "Ravi Kumar",
    "phone": null
  },
  "assigned_rescuer": null,
  "images": [
    {
      "upload_id": 65,
      "purpose": "EMERGENCY_IMAGE",
      "content_type": "image/png",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImVtZXJnZW5jeS1yZXBvcnRzLzIwMjYvMTIvMjE4NjY3MTVmNzQ0NGIxNGI4N2E5ZGEwODI2MmU0NDMucG5nIiwiY3QiOiJpbWFnZS9wbmciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTU3Nn0.TyaXNahOqBR5fIlhmKJ53uhbip1LXpAmJJrnngC5Luw",
      "expires_in": 300
    }
  ],
  "history": [
    {
      "from_status": null,
      "to_status": "SUBMITTED",
      "changed_by_user_id": 59,
      "note": null,
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "SUBMITTED",
      "to_status": "AWAITING_RESCUER",
      "changed_by_user_id": null,
      "note": "Waiting for a nearby rescuer to accept",
      "created_at": "2026-12-21T15:01:17"
    }
  ]
}
```

## Rescuers

### Accept request

`POST /api/v1/rescuers/assignments/85/accept`

Response `200`:

```json
{
  "id": 45,
  "report_code": "ER-1045",
  "animal_type": "DOG",
  "emergency_type": "INJURED",
  "address": "Gachibowli bus stop, near the flyover",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "status": "ACCEPTED",
  "assigned_rescuer_id": 61,
  "created_at": "2026-12-21T15:01:17",
  "updated_at": "2026-12-21T15:01:17",
  "description": "Brown dog limping, bleeding from the front left leg",
  "contact_phone": "+919876500000",
  "ai_description": null,
  "ai_description_status": "PENDING",
  "closed_at": null,
  "reporter": {
    "id": 59,
    "name": "Ravi Kumar",
    "phone": "+919876500000"
  },
  "assigned_rescuer": {
    "id": 61,
    "name": "Arjun Rescue",
    "phone": "+919111122222"
  },
  "images": [
    {
      "upload_id": 65,
      "purpose": "EMERGENCY_IMAGE",
      "content_type": "image/png",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImVtZXJnZW5jeS1yZXBvcnRzLzIwMjYvMTIvMjE4NjY3MTVmNzQ0NGIxNGI4N2E5ZGEwODI2MmU0NDMucG5nIiwiY3QiOiJpbWFnZS9wbmciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTU3N30.1iM4OJ3mO_68AvrnNFgWPn0BMYECEgK0nc6TJQhylYc",
      "expires_in": 300
    }
  ],
  "history": [
    {
      "from_status": null,
      "to_status": "SUBMITTED",
      "changed_by_user_id": 59,
      "note": null,
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "SUBMITTED",
      "to_status": "AWAITING_RESCUER",
      "changed_by_user_id": null,
      "note": "Waiting for a nearby rescuer to accept",
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "AWAITING_RESCUER",
      "to_status": "ACCEPTED",
      "changed_by_user_id": 61,
      "note": "Accepted by Arjun Rescue",
      "created_at": "2026-12-21T15:01:17"
    }
  ]
}
```

### Accept (someone else was first)

`POST /api/v1/rescuers/assignments/86/accept`

Response `409`:

```json
{
  "detail": "This case has already been taken or closed",
  "code": "case_already_taken"
}
```

### Status ON_THE_WAY

`PUT /api/v1/rescuers/emergencies/45/status`

Request:
```json
{
  "status": "ON_THE_WAY"
}
```

Response `200`:

```json
{
  "id": 45,
  "report_code": "ER-1045",
  "animal_type": "DOG",
  "emergency_type": "INJURED",
  "address": "Gachibowli bus stop, near the flyover",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "status": "ON_THE_WAY",
  "assigned_rescuer_id": 61,
  "created_at": "2026-12-21T15:01:17",
  "updated_at": "2026-12-21T15:01:17",
  "description": "Brown dog limping, bleeding from the front left leg",
  "contact_phone": "+919876500000",
  "ai_description": null,
  "ai_description_status": "PENDING",
  "closed_at": null,
  "reporter": {
    "id": 59,
    "name": "Ravi Kumar",
    "phone": "+919876500000"
  },
  "assigned_rescuer": {
    "id": 61,
    "name": "Arjun Rescue",
    "phone": "+919111122222"
  },
  "images": [
    {
      "upload_id": 65,
      "purpose": "EMERGENCY_IMAGE",
      "content_type": "image/png",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImVtZXJnZW5jeS1yZXBvcnRzLzIwMjYvMTIvMjE4NjY3MTVmNzQ0NGIxNGI4N2E5ZGEwODI2MmU0NDMucG5nIiwiY3QiOiJpbWFnZS9wbmciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTU3N30.1iM4OJ3mO_68AvrnNFgWPn0BMYECEgK0nc6TJQhylYc",
      "expires_in": 300
    }
  ],
  "history": [
    {
      "from_status": null,
      "to_status": "SUBMITTED",
      "changed_by_user_id": 59,
      "note": null,
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "SUBMITTED",
      "to_status": "AWAITING_RESCUER",
      "changed_by_user_id": null,
      "note": "Waiting for a nearby rescuer to accept",
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "AWAITING_RESCUER",
      "to_status": "ACCEPTED",
      "changed_by_user_id": 61,
      "note": "Accepted by Arjun Rescue",
      "created_at": "2026-12-21T15:01:17"
    },
    "... 1 more"
  ]
}
```

### Status RESCUED (with photo)

`PUT /api/v1/rescuers/emergencies/45/status`

Request:
```json
{
  "status": "RESCUED",
  "note": "Taken to City Animal Hospital",
  "completion_image_ids": [
    66
  ]
}
```

Response `200`:

```json
{
  "id": 45,
  "report_code": "ER-1045",
  "animal_type": "DOG",
  "emergency_type": "INJURED",
  "address": "Gachibowli bus stop, near the flyover",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "status": "RESCUED",
  "assigned_rescuer_id": 61,
  "created_at": "2026-12-21T15:01:17",
  "updated_at": "2026-12-21T15:01:17",
  "description": "Brown dog limping, bleeding from the front left leg",
  "contact_phone": "+919876500000",
  "ai_description": null,
  "ai_description_status": "PENDING",
  "closed_at": null,
  "reporter": {
    "id": 59,
    "name": "Ravi Kumar",
    "phone": "+919876500000"
  },
  "assigned_rescuer": {
    "id": 61,
    "name": "Arjun Rescue",
    "phone": "+919111122222"
  },
  "images": [
    {
      "upload_id": 65,
      "purpose": "EMERGENCY_IMAGE",
      "content_type": "image/png",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImVtZXJnZW5jeS1yZXBvcnRzLzIwMjYvMTIvMjE4NjY3MTVmNzQ0NGIxNGI4N2E5ZGEwODI2MmU0NDMucG5nIiwiY3QiOiJpbWFnZS9wbmciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTU3N30.1iM4OJ3mO_68AvrnNFgWPn0BMYECEgK0nc6TJQhylYc",
      "expires_in": 300
    },
    {
      "upload_id": 66,
      "purpose": "RESCUE_COMPLETION_IMAGE",
      "content_type": "image/jpeg",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6InJlc2N1ZS1jb21wbGV0aW9uLzIwMjYvMTIvZjllNTAzZjY0ODZmNDRiYjlkNWZiNjhmMGI1YzljYjQuanBnIiwiY3QiOiJpbWFnZS9qcGVnIiwibWF4IjowLCJleHAiOjE3OTc4NjU1Nzd9.q4N0XvOVRa45x4PG_UTi1yGVcfpJ7X7t2F4FVw6YBm4",
      "expires_in": 300
    }
  ],
  "history": [
    {
      "from_status": null,
      "to_status": "SUBMITTED",
      "changed_by_user_id": 59,
      "note": null,
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "SUBMITTED",
      "to_status": "AWAITING_RESCUER",
      "changed_by_user_id": null,
      "note": "Waiting for a nearby rescuer to accept",
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "AWAITING_RESCUER",
      "to_status": "ACCEPTED",
      "changed_by_user_id": 61,
      "note": "Accepted by Arjun Rescue",
      "created_at": "2026-12-21T15:01:17"
    },
    "... 2 more"
  ]
}
```

## Emergency

### Report detail (reporter)

`GET /api/v1/emergency-reports/45`

Response `200`:

```json
{
  "id": 45,
  "report_code": "ER-1045",
  "animal_type": "DOG",
  "emergency_type": "INJURED",
  "address": "Gachibowli bus stop, near the flyover",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "status": "RESCUED",
  "assigned_rescuer_id": 61,
  "created_at": "2026-12-21T15:01:17",
  "updated_at": "2026-12-21T15:01:17",
  "description": "Brown dog limping, bleeding from the front left leg",
  "contact_phone": "+919876500000",
  "ai_description": null,
  "ai_description_status": "PENDING",
  "closed_at": null,
  "reporter": {
    "id": 59,
    "name": "Ravi Kumar",
    "phone": "+919876500000"
  },
  "assigned_rescuer": {
    "id": 61,
    "name": "Arjun Rescue",
    "phone": "+919111122222"
  },
  "images": [
    {
      "upload_id": 65,
      "purpose": "EMERGENCY_IMAGE",
      "content_type": "image/png",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImVtZXJnZW5jeS1yZXBvcnRzLzIwMjYvMTIvMjE4NjY3MTVmNzQ0NGIxNGI4N2E5ZGEwODI2MmU0NDMucG5nIiwiY3QiOiJpbWFnZS9wbmciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTU3N30.1iM4OJ3mO_68AvrnNFgWPn0BMYECEgK0nc6TJQhylYc",
      "expires_in": 300
    },
    {
      "upload_id": 66,
      "purpose": "RESCUE_COMPLETION_IMAGE",
      "content_type": "image/jpeg",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6InJlc2N1ZS1jb21wbGV0aW9uLzIwMjYvMTIvZjllNTAzZjY0ODZmNDRiYjlkNWZiNjhmMGI1YzljYjQuanBnIiwiY3QiOiJpbWFnZS9qcGVnIiwibWF4IjowLCJleHAiOjE3OTc4NjU1Nzd9.q4N0XvOVRa45x4PG_UTi1yGVcfpJ7X7t2F4FVw6YBm4",
      "expires_in": 300
    }
  ],
  "history": [
    {
      "from_status": null,
      "to_status": "SUBMITTED",
      "changed_by_user_id": 59,
      "note": null,
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "SUBMITTED",
      "to_status": "AWAITING_RESCUER",
      "changed_by_user_id": null,
      "note": "Waiting for a nearby rescuer to accept",
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "AWAITING_RESCUER",
      "to_status": "ACCEPTED",
      "changed_by_user_id": 61,
      "note": "Accepted by Arjun Rescue",
      "created_at": "2026-12-21T15:01:17"
    },
    "... 2 more"
  ]
}
```

### Admin closes the case

`POST /api/v1/emergency-reports/45/close`

Request:
```json
{
  "note": "Rescued and treated"
}
```

Response `200`:

```json
{
  "id": 45,
  "report_code": "ER-1045",
  "animal_type": "DOG",
  "emergency_type": "INJURED",
  "address": "Gachibowli bus stop, near the flyover",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "status": "CLOSED",
  "assigned_rescuer_id": 61,
  "created_at": "2026-12-21T15:01:17",
  "updated_at": "2026-12-21T15:01:18",
  "description": "Brown dog limping, bleeding from the front left leg",
  "contact_phone": "+919876500000",
  "ai_description": null,
  "ai_description_status": "PENDING",
  "closed_at": "2026-12-21T15:01:18",
  "reporter": {
    "id": 59,
    "name": "Ravi Kumar",
    "phone": "+919876500000"
  },
  "assigned_rescuer": {
    "id": 61,
    "name": "Arjun Rescue",
    "phone": "+919111122222"
  },
  "images": [
    {
      "upload_id": 65,
      "purpose": "EMERGENCY_IMAGE",
      "content_type": "image/png",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImVtZXJnZW5jeS1yZXBvcnRzLzIwMjYvMTIvMjE4NjY3MTVmNzQ0NGIxNGI4N2E5ZGEwODI2MmU0NDMucG5nIiwiY3QiOiJpbWFnZS9wbmciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTU3N30.1iM4OJ3mO_68AvrnNFgWPn0BMYECEgK0nc6TJQhylYc",
      "expires_in": 300
    },
    {
      "upload_id": 66,
      "purpose": "RESCUE_COMPLETION_IMAGE",
      "content_type": "image/jpeg",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6InJlc2N1ZS1jb21wbGV0aW9uLzIwMjYvMTIvZjllNTAzZjY0ODZmNDRiYjlkNWZiNjhmMGI1YzljYjQuanBnIiwiY3QiOiJpbWFnZS9qcGVnIiwibWF4IjowLCJleHAiOjE3OTc4NjU1Nzd9.q4N0XvOVRa45x4PG_UTi1yGVcfpJ7X7t2F4FVw6YBm4",
      "expires_in": 300
    }
  ],
  "history": [
    {
      "from_status": null,
      "to_status": "SUBMITTED",
      "changed_by_user_id": 59,
      "note": null,
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "SUBMITTED",
      "to_status": "AWAITING_RESCUER",
      "changed_by_user_id": null,
      "note": "Waiting for a nearby rescuer to accept",
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "from_status": "AWAITING_RESCUER",
      "to_status": "ACCEPTED",
      "changed_by_user_id": 61,
      "note": "Accepted by Arjun Rescue",
      "created_at": "2026-12-21T15:01:17"
    },
    "... 3 more"
  ]
}
```

## Notifications

### List

`GET /api/v1/notifications?page_size=5`

Response `200`:

```json
{
  "items": [
    {
      "id": 479,
      "title": "Report closed",
      "message": "ER-1045 has been closed. Note: Rescued and treated",
      "notification_type": "EMERGENCY_CLOSED",
      "related_entity_type": "EMERGENCY_REPORT",
      "related_entity_id": 45,
      "is_read": false,
      "created_at": "2026-12-21T15:01:18"
    },
    {
      "id": 476,
      "title": "Animal rescued",
      "message": "Arjun Rescue has rescued the animal (ER-1045). Thank you for reporting!",
      "notification_type": "EMERGENCY_STATUS_CHANGED",
      "related_entity_type": "EMERGENCY_REPORT",
      "related_entity_id": 45,
      "is_read": false,
      "created_at": "2026-12-21T15:01:17"
    },
    {
      "id": 475,
      "title": "Rescuer on the way",
      "message": "Arjun Rescue is on the way to ER-1045.",
      "notification_type": "EMERGENCY_STATUS_CHANGED",
      "related_entity_type": "EMERGENCY_REPORT",
      "related_entity_id": 45,
      "is_read": false,
      "created_at": "2026-12-21T15:01:17"
    },
    "... 2 more"
  ],
  "total": 5,
  "page": 1,
  "page_size": 5
}
```

### Unread count

`GET /api/v1/notifications/unread-count`

Response `200`:

```json
{
  "unread": 5
}
```

### Mark one read

`PUT /api/v1/notifications/479/read`

Response `200`:

```json
{
  "id": 479,
  "title": "Report closed",
  "message": "ER-1045 has been closed. Note: Rescued and treated",
  "notification_type": "EMERGENCY_CLOSED",
  "related_entity_type": "EMERGENCY_REPORT",
  "related_entity_id": 45,
  "is_read": true,
  "created_at": "2026-12-21T15:01:18"
}
```

### Mark all read

`PUT /api/v1/notifications/read-all`

Response `200`:

```json
{
  "message": "4 notifications marked as read"
}
```

## Rescuers

### Reject request

`POST /api/v1/rescuers/assignments/87/reject`

Request:
```json
{
  "reason": "Too far from my current location"
}
```

Response `200`:

```json
{
  "id": 87,
  "emergency_report_id": 46,
  "rescuer_id": 61,
  "assignment_status": "REJECTED",
  "distance_km": 0.34,
  "assignment_round": 1,
  "assigned_by_admin_id": null,
  "notified_at": "2026-12-21T15:01:18",
  "responded_at": "2026-12-21T15:01:18",
  "accepted_at": null,
  "rejection_reason": "Too far from my current location"
}
```

## Admin Emergencies

### List UNDER_REVIEW

`GET /api/v1/admin/emergency-reports?status=UNDER_REVIEW`

Response `200`:

```json
{
  "items": [
    {
      "id": 46,
      "report_code": "ER-1046",
      "animal_type": "DOG",
      "emergency_type": "TRAPPED",
      "address": "Lane behind DLF building",
      "latitude": 17.4421,
      "longitude": 78.3489,
      "status": "UNDER_REVIEW",
      "assigned_rescuer_id": null,
      "created_at": "2026-12-21T15:01:18",
      "updated_at": "2026-12-21T15:01:18"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

### Available rescuers for a case

`GET /api/v1/admin/available-rescuers?emergency_id=46`

Response `200`:

```json
[
  {
    "user_id": 61,
    "name": "Arjun Rescue",
    "phone": "+919111122222",
    "distance_km": 0.34,
    "availability_status": "AVAILABLE",
    "supports_animal_type": true,
    "location_fresh": true,
    "busy": false,
    "eligible": true
  },
  {
    "user_id": 62,
    "name": "Meena Rescue",
    "phone": "+919222233333",
    "distance_km": 1.35,
    "availability_status": "AVAILABLE",
    "supports_animal_type": true,
    "location_fresh": true,
    "busy": false,
    "eligible": true
  }
]
```

### Assign a rescuer

`POST /api/v1/admin/emergency-reports/46/assign`

Request:
```json
{
  "rescuer_id": 61,
  "note": "Closest rescuer, please take this"
}
```

Response `200`:

```json
{
  "id": 46,
  "report_code": "ER-1046",
  "animal_type": "DOG",
  "emergency_type": "TRAPPED",
  "address": "Lane behind DLF building",
  "latitude": 17.4421,
  "longitude": 78.3489,
  "status": "ASSIGNED",
  "assigned_rescuer_id": 61,
  "created_at": "2026-12-21T15:01:18",
  "updated_at": "2026-12-21T15:01:18",
  "description": "Puppy stuck in a drain",
  "contact_phone": "+919876500000",
  "ai_description": null,
  "ai_description_status": "PENDING",
  "closed_at": null,
  "reporter": {
    "id": 59,
    "name": "Ravi Kumar",
    "phone": "+919876500000"
  },
  "assigned_rescuer": {
    "id": 61,
    "name": "Arjun Rescue",
    "phone": "+919111122222"
  },
  "images": [
    {
      "upload_id": 67,
      "purpose": "EMERGENCY_IMAGE",
      "content_type": "image/jpeg",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImVtZXJnZW5jeS1yZXBvcnRzLzIwMjYvMTIvMmM0NmU0ZDAyMTc3NDU5M2JkYzNhOWI0MzI2YTczNTkuanBnIiwiY3QiOiJpbWFnZS9qcGVnIiwibWF4IjowLCJleHAiOjE3OTc4NjU1Nzh9.ug9lgfyALUIAz4xc6n5JCF37M1x8g35Uzs8QfW6qLzw",
      "expires_in": 300
    }
  ],
  "history": [
    {
      "from_status": null,
      "to_status": "SUBMITTED",
      "changed_by_user_id": 59,
      "note": null,
      "created_at": "2026-12-21T15:01:18"
    },
    {
      "from_status": "SUBMITTED",
      "to_status": "AWAITING_RESCUER",
      "changed_by_user_id": null,
      "note": "Waiting for a nearby rescuer to accept",
      "created_at": "2026-12-21T15:01:18"
    },
    {
      "from_status": "AWAITING_RESCUER",
      "to_status": "UNDER_REVIEW",
      "changed_by_user_id": null,
      "note": "Every notified rescuer declined",
      "created_at": "2026-12-21T15:01:18"
    },
    "... 1 more"
  ]
}
```

### Reassign to another rescuer

`POST /api/v1/admin/emergency-reports/46/reassign`

Request:
```json
{
  "rescuer_id": 62
}
```

Response `200`:

```json
{
  "id": 46,
  "report_code": "ER-1046",
  "animal_type": "DOG",
  "emergency_type": "TRAPPED",
  "address": "Lane behind DLF building",
  "latitude": 17.4421,
  "longitude": 78.3489,
  "status": "ASSIGNED",
  "assigned_rescuer_id": 62,
  "created_at": "2026-12-21T15:01:18",
  "updated_at": "2026-12-21T15:01:18",
  "description": "Puppy stuck in a drain",
  "contact_phone": "+919876500000",
  "ai_description": null,
  "ai_description_status": "PENDING",
  "closed_at": null,
  "reporter": {
    "id": 59,
    "name": "Ravi Kumar",
    "phone": "+919876500000"
  },
  "assigned_rescuer": {
    "id": 62,
    "name": "Meena Rescue",
    "phone": "+919222233333"
  },
  "images": [
    {
      "upload_id": 67,
      "purpose": "EMERGENCY_IMAGE",
      "content_type": "image/jpeg",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImVtZXJnZW5jeS1yZXBvcnRzLzIwMjYvMTIvMmM0NmU0ZDAyMTc3NDU5M2JkYzNhOWI0MzI2YTczNTkuanBnIiwiY3QiOiJpbWFnZS9qcGVnIiwibWF4IjowLCJleHAiOjE3OTc4NjU1Nzh9.ug9lgfyALUIAz4xc6n5JCF37M1x8g35Uzs8QfW6qLzw",
      "expires_in": 300
    }
  ],
  "history": [
    {
      "from_status": null,
      "to_status": "SUBMITTED",
      "changed_by_user_id": 59,
      "note": null,
      "created_at": "2026-12-21T15:01:18"
    },
    {
      "from_status": "SUBMITTED",
      "to_status": "AWAITING_RESCUER",
      "changed_by_user_id": null,
      "note": "Waiting for a nearby rescuer to accept",
      "created_at": "2026-12-21T15:01:18"
    },
    {
      "from_status": "AWAITING_RESCUER",
      "to_status": "UNDER_REVIEW",
      "changed_by_user_id": null,
      "note": "Every notified rescuer declined",
      "created_at": "2026-12-21T15:01:18"
    },
    "... 2 more"
  ]
}
```

## Rescuers

### Cancel after accepting

`POST /api/v1/rescuers/assignments/90/cancel`

Request:
```json
{
  "reason": "Vehicle broke down"
}
```

Response `200`:

```json
{
  "id": 90,
  "emergency_report_id": 46,
  "rescuer_id": 62,
  "assignment_status": "CANCELLED",
  "distance_km": 1.35,
  "assignment_round": 3,
  "assigned_by_admin_id": 58,
  "notified_at": "2026-12-21T15:01:18",
  "responded_at": "2026-12-21T15:01:18",
  "accepted_at": "2026-12-21T15:01:18",
  "rejection_reason": "Vehicle broke down"
}
```

## Admin Emergencies

### Send the request again (nobody new to ask)

`POST /api/v1/admin/emergency-reports/46/notify-rescuers`

Request:
```json
{
  "radius_km": 15
}
```

Response `409`:

```json
{
  "detail": "No new eligible rescuer within 15 km. Try a larger radius or assign someone.",
  "code": "no_eligible_rescuers"
}
```

### Assignment history

`GET /api/v1/admin/emergency-reports/46/assignment-history`

Response `200`:

```json
[
  {
    "id": 87,
    "emergency_report_id": 46,
    "rescuer_id": 61,
    "assignment_status": "REJECTED",
    "distance_km": 0.34,
    "assignment_round": 1,
    "assigned_by_admin_id": null,
    "notified_at": "2026-12-21T15:01:18",
    "responded_at": "2026-12-21T15:01:18",
    "accepted_at": null,
    "rejection_reason": "Too far from my current location",
    "rescuer_name": "Arjun Rescue"
  },
  {
    "id": 88,
    "emergency_report_id": 46,
    "rescuer_id": 62,
    "assignment_status": "REJECTED",
    "distance_km": 1.35,
    "assignment_round": 1,
    "assigned_by_admin_id": null,
    "notified_at": "2026-12-21T15:01:18",
    "responded_at": "2026-12-21T15:01:18",
    "accepted_at": null,
    "rejection_reason": "Too far from my current location",
    "rescuer_name": "Meena Rescue"
  },
  {
    "id": 89,
    "emergency_report_id": 46,
    "rescuer_id": 61,
    "assignment_status": "CANCELLED",
    "distance_km": 0.34,
    "assignment_round": 2,
    "assigned_by_admin_id": 58,
    "notified_at": "2026-12-21T15:01:18",
    "responded_at": null,
    "accepted_at": null,
    "rejection_reason": "Reassigned by admin",
    "rescuer_name": "Arjun Rescue"
  },
  "... 1 more"
]
```

### Send the request again (wider radius)

`POST /api/v1/admin/emergency-reports/47/notify-rescuers`

Request:
```json
{
  "radius_km": 15
}
```

Response `200`:

```json
{
  "notified": 1,
  "radius_km": 15.0,
  "status": "AWAITING_RESCUER"
}
```

## Admin Users

### List users

`GET /api/v1/admin/users?role=RESCUER`

Response `200`:

```json
{
  "items": [
    {
      "id": 62,
      "name": "Meena Rescue",
      "email": "walkthrough-rescuer2@example.com",
      "phone": "+919222233333",
      "role": "RESCUER",
      "account_status": "ACTIVE",
      "created_at": "2026-12-21T15:01:16"
    },
    {
      "id": 61,
      "name": "Arjun Rescue",
      "email": "walkthrough-rescuer1@example.com",
      "phone": "+919111122222",
      "role": "RESCUER",
      "account_status": "ACTIVE",
      "created_at": "2026-12-21T15:01:16"
    }
  ],
  "total": 2,
  "page": 1,
  "page_size": 20
}
```

### Deactivate a user

`PUT /api/v1/admin/users/63/status`

Request:
```json
{
  "account_status": "INACTIVE"
}
```

Response `200`:

```json
{
  "id": 63,
  "name": "Temp User",
  "email": "walkthrough-temp@example.com",
  "phone": null,
  "role": "USER",
  "account_status": "INACTIVE",
  "created_at": "2026-12-21T15:01:33"
}
```

## Auth

### Login (deactivated account)

`POST /api/v1/auth/login`

Request:
```json
{
  "email": "walkthrough-temp@example.com",
  "password": "Walkthrough123"
}
```

Response `403`:

```json
{
  "detail": "Account is deactivated",
  "code": "forbidden"
}
```

## Admin Users

### Stats

`GET /api/v1/admin/stats`

Response `200`:

```json
{
  "generated_at": "2026-12-21T15:01:33.314970",
  "users": {
    "total": 8,
    "by_role": {
      "USER": 4,
      "RESCUER": 2,
      "ADMIN": 2
    },
    "inactive": 1,
    "new_last_7_days": 8
  },
  "rescuers": {
    "by_approval": {
      "PENDING": 0,
      "APPROVED": 2,
      "REJECTED": 0
    },
    "available_now": 2
  },
  "emergencies": {
    "total": 3,
    "open": 2,
    "needs_admin": 1,
    "by_status": {
      "SUBMITTED": 0,
      "AWAITING_RESCUER": 1,
      "UNDER_REVIEW": 1,
      "ASSIGNED": 0,
      "ACCEPTED": 0,
      "ON_THE_WAY": 0,
      "RESCUED": 0,
      "UNABLE_TO_RESCUE": 0,
      "CLOSED": 1
    },
    "last_24_hours": 3,
    "last_7_days": 3
  },
  "lost_found": {
    "active_lost": 0,
    "active_found": 0,
    "reunited": 0,
    "resolved": 0,
    "matches_suggested": 0
  }
}
```

### Stats (not an admin)

`GET /api/v1/admin/stats`

Response `403`:

```json
{
  "detail": "You do not have permission to perform this action",
  "code": "forbidden"
}
```

## Lost Found

### Post LOST

`POST /api/v1/lost-found`

Request:
```json
{
  "report_type": "LOST",
  "animal_type": "DOG",
  "animal_name": "Bruno",
  "breed": "Indie",
  "colour": "Brown",
  "identifying_marks": "White patch on chest, red collar",
  "description": "Ran away during fireworks",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "location_description": "Gachibowli stadium road",
  "incident_date": "2026-12-21",
  "contact_details": "+919876500000",
  "image_upload_ids": [
    69
  ]
}
```

Response `201`:

```json
{
  "id": 18,
  "report_code": "LF-1018",
  "user_id": 59,
  "report_type": "LOST",
  "animal_type": "DOG",
  "animal_name": "Bruno",
  "breed": "Indie",
  "colour": "Brown",
  "location_description": "Gachibowli stadium road",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "incident_date": "2026-12-21",
  "status": "ACTIVE",
  "created_at": "2026-12-21T15:01:35",
  "distance_km": null,
  "thumbnail": {
    "upload_id": 69,
    "purpose": "LOST_FOUND_IMAGE",
    "content_type": "image/jpeg",
    "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9mNjJkYWQwMjdlZDI0ZjkxYjRhMzBiNjdjMGMxNDgyZS5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTU5NX0.ZBjXnMal6A5KK4RbbHjgcCM4LLbJK_7-RY0dAxtHDPY",
    "expires_in": 300
  },
  "identifying_marks": "White patch on chest, red collar",
  "description": "Ran away during fireworks",
  "contact_details": "+919876500000",
  "reporter_name": "Ravi Kumar",
  "matching_status": "PENDING",
  "resolved_at": null,
  "updated_at": "2026-12-21T15:01:35",
  "images": [
    {
      "upload_id": 69,
      "purpose": "LOST_FOUND_IMAGE",
      "content_type": "image/jpeg",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9mNjJkYWQwMjdlZDI0ZjkxYjRhMzBiNjdjMGMxNDgyZS5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTU5NX0.ZBjXnMal6A5KK4RbbHjgcCM4LLbJK_7-RY0dAxtHDPY",
      "expires_in": 300
    }
  ]
}
```

### Report detail

`GET /api/v1/lost-found/18`

Response `200`:

```json
{
  "id": 18,
  "report_code": "LF-1018",
  "user_id": 59,
  "report_type": "LOST",
  "animal_type": "DOG",
  "animal_name": "Bruno",
  "breed": "Indie",
  "colour": "Brown",
  "location_description": "Gachibowli stadium road",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "incident_date": "2026-12-21",
  "status": "ACTIVE",
  "created_at": "2026-12-21T15:01:35",
  "distance_km": null,
  "thumbnail": {
    "upload_id": 69,
    "purpose": "LOST_FOUND_IMAGE",
    "content_type": "image/jpeg",
    "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9mNjJkYWQwMjdlZDI0ZjkxYjRhMzBiNjdjMGMxNDgyZS5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.4sAyGXrxNwaLAuNSlAgeOnAkEPc9cloF5LAM-Kf7tGU",
    "expires_in": 300
  },
  "identifying_marks": "White patch on chest, red collar",
  "description": "Ran away during fireworks",
  "contact_details": "+919876500000",
  "reporter_name": "Ravi Kumar",
  "matching_status": "DONE",
  "resolved_at": null,
  "updated_at": "2026-12-21T15:01:51",
  "images": [
    {
      "upload_id": 69,
      "purpose": "LOST_FOUND_IMAGE",
      "content_type": "image/jpeg",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9mNjJkYWQwMjdlZDI0ZjkxYjRhMzBiNjdjMGMxNDgyZS5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.4sAyGXrxNwaLAuNSlAgeOnAkEPc9cloF5LAM-Kf7tGU",
      "expires_in": 300
    }
  ]
}
```

### Browse active posts

`GET /api/v1/lost-found?report_type=FOUND`

Response `200`:

```json
{
  "items": [
    {
      "id": 19,
      "report_code": "LF-1019",
      "user_id": 60,
      "report_type": "FOUND",
      "animal_type": "DOG",
      "animal_name": null,
      "breed": null,
      "colour": "brown",
      "location_description": "Near Kothaguda junction",
      "latitude": 17.4551,
      "longitude": 78.3539,
      "incident_date": "2026-12-21",
      "status": "ACTIVE",
      "created_at": "2026-12-21T15:01:35",
      "distance_km": null,
      "thumbnail": {
        "upload_id": 70,
        "purpose": "LOST_FOUND_IMAGE",
        "content_type": "image/jpeg",
        "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9iNTQzMTNjNWM4MjU0NGI3OWUxMjFmZjMwYzU2NWE4MC5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.IUVZ0qYPcFbli6Z8-aX4OdeQ9MJ9JQIumCMSgVC3ulI",
        "expires_in": 300
      }
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

### Nearby search

`GET /api/v1/lost-found?lat=17.4401&lng=78.3489&radius_km=5`

Response `200`:

```json
{
  "items": [
    {
      "id": 18,
      "report_code": "LF-1018",
      "user_id": 59,
      "report_type": "LOST",
      "animal_type": "DOG",
      "animal_name": "Bruno",
      "breed": "Indie",
      "colour": "Brown",
      "location_description": "Gachibowli stadium road",
      "latitude": 17.4401,
      "longitude": 78.3489,
      "incident_date": "2026-12-21",
      "status": "ACTIVE",
      "created_at": "2026-12-21T15:01:35",
      "distance_km": 0.0,
      "thumbnail": {
        "upload_id": 69,
        "purpose": "LOST_FOUND_IMAGE",
        "content_type": "image/jpeg",
        "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9mNjJkYWQwMjdlZDI0ZjkxYjRhMzBiNjdjMGMxNDgyZS5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.4sAyGXrxNwaLAuNSlAgeOnAkEPc9cloF5LAM-Kf7tGU",
        "expires_in": 300
      }
    },
    {
      "id": 19,
      "report_code": "LF-1019",
      "user_id": 60,
      "report_type": "FOUND",
      "animal_type": "DOG",
      "animal_name": null,
      "breed": null,
      "colour": "brown",
      "location_description": "Near Kothaguda junction",
      "latitude": 17.4551,
      "longitude": 78.3539,
      "incident_date": "2026-12-21",
      "status": "ACTIVE",
      "created_at": "2026-12-21T15:01:35",
      "distance_km": 1.75,
      "thumbnail": {
        "upload_id": 70,
        "purpose": "LOST_FOUND_IMAGE",
        "content_type": "image/jpeg",
        "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9iNTQzMTNjNWM4MjU0NGI3OWUxMjFmZjMwYzU2NWE4MC5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.IUVZ0qYPcFbli6Z8-aX4OdeQ9MJ9JQIumCMSgVC3ulI",
        "expires_in": 300
      }
    }
  ],
  "total": 2,
  "page": 1,
  "page_size": 20
}
```

### My posts

`GET /api/v1/lost-found/my`

Response `200`:

```json
{
  "items": [
    {
      "id": 18,
      "report_code": "LF-1018",
      "user_id": 59,
      "report_type": "LOST",
      "animal_type": "DOG",
      "animal_name": "Bruno",
      "breed": "Indie",
      "colour": "Brown",
      "location_description": "Gachibowli stadium road",
      "latitude": 17.4401,
      "longitude": 78.3489,
      "incident_date": "2026-12-21",
      "status": "ACTIVE",
      "created_at": "2026-12-21T15:01:35",
      "distance_km": null,
      "thumbnail": {
        "upload_id": 69,
        "purpose": "LOST_FOUND_IMAGE",
        "content_type": "image/jpeg",
        "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9mNjJkYWQwMjdlZDI0ZjkxYjRhMzBiNjdjMGMxNDgyZS5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.4sAyGXrxNwaLAuNSlAgeOnAkEPc9cloF5LAM-Kf7tGU",
        "expires_in": 300
      }
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

### Update post

`PUT /api/v1/lost-found/18`

Request:
```json
{
  "identifying_marks": "White chest patch"
}
```

Response `200`:

```json
{
  "id": 18,
  "report_code": "LF-1018",
  "user_id": 59,
  "report_type": "LOST",
  "animal_type": "DOG",
  "animal_name": "Bruno",
  "breed": "Indie",
  "colour": "Brown",
  "location_description": "Gachibowli stadium road",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "incident_date": "2026-12-21",
  "status": "ACTIVE",
  "created_at": "2026-12-21T15:01:35",
  "distance_km": null,
  "thumbnail": {
    "upload_id": 69,
    "purpose": "LOST_FOUND_IMAGE",
    "content_type": "image/jpeg",
    "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9mNjJkYWQwMjdlZDI0ZjkxYjRhMzBiNjdjMGMxNDgyZS5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.4sAyGXrxNwaLAuNSlAgeOnAkEPc9cloF5LAM-Kf7tGU",
    "expires_in": 300
  },
  "identifying_marks": "White chest patch",
  "description": "Ran away during fireworks",
  "contact_details": "+919876500000",
  "reporter_name": "Ravi Kumar",
  "matching_status": "DONE",
  "resolved_at": null,
  "updated_at": "2026-12-21T15:01:52",
  "images": [
    {
      "upload_id": 69,
      "purpose": "LOST_FOUND_IMAGE",
      "content_type": "image/jpeg",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9mNjJkYWQwMjdlZDI0ZjkxYjRhMzBiNjdjMGMxNDgyZS5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.4sAyGXrxNwaLAuNSlAgeOnAkEPc9cloF5LAM-Kf7tGU",
      "expires_in": 300
    }
  ]
}
```

### Potential matches

`GET /api/v1/lost-found/18/potential-matches`

Response `200`:

```json
[
  {
    "id": 7,
    "image_score": 0.9871,
    "final_score": 0.9429,
    "distance_km": 1.75,
    "created_at": "2026-12-21T15:01:51",
    "other_report": {
      "id": 19,
      "report_code": "LF-1019",
      "user_id": 60,
      "report_type": "FOUND",
      "animal_type": "DOG",
      "animal_name": null,
      "breed": null,
      "colour": "brown",
      "location_description": "Near Kothaguda junction",
      "latitude": 17.4551,
      "longitude": 78.3539,
      "incident_date": "2026-12-21",
      "status": "ACTIVE",
      "created_at": "2026-12-21T15:01:35",
      "distance_km": null,
      "thumbnail": {
        "upload_id": 70,
        "purpose": "LOST_FOUND_IMAGE",
        "content_type": "image/jpeg",
        "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9iNTQzMTNjNWM4MjU0NGI3OWUxMjFmZjMwYzU2NWE4MC5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.IUVZ0qYPcFbli6Z8-aX4OdeQ9MJ9JQIumCMSgVC3ulI",
        "expires_in": 300
      }
    },
    "note": "A match score is a hint, not proof. Compare the photos and identifying marks."
  }
]
```

### Run matching again

`POST /api/v1/lost-found/18/refresh-matches`

Response `202`:

```json
{
  "id": 18,
  "report_code": "LF-1018",
  "user_id": 59,
  "report_type": "LOST",
  "animal_type": "DOG",
  "animal_name": "Bruno",
  "breed": "Indie",
  "colour": "Brown",
  "location_description": "Gachibowli stadium road",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "incident_date": "2026-12-21",
  "status": "ACTIVE",
  "created_at": "2026-12-21T15:01:35",
  "distance_km": null,
  "thumbnail": {
    "upload_id": 69,
    "purpose": "LOST_FOUND_IMAGE",
    "content_type": "image/jpeg",
    "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9mNjJkYWQwMjdlZDI0ZjkxYjRhMzBiNjdjMGMxNDgyZS5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.4sAyGXrxNwaLAuNSlAgeOnAkEPc9cloF5LAM-Kf7tGU",
    "expires_in": 300
  },
  "identifying_marks": "White chest patch",
  "description": "Ran away during fireworks",
  "contact_details": "+919876500000",
  "reporter_name": "Ravi Kumar",
  "matching_status": "PENDING",
  "resolved_at": null,
  "updated_at": "2026-12-21T15:01:51.883367",
  "images": [
    {
      "upload_id": 69,
      "purpose": "LOST_FOUND_IMAGE",
      "content_type": "image/jpeg",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9mNjJkYWQwMjdlZDI0ZjkxYjRhMzBiNjdjMGMxNDgyZS5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.4sAyGXrxNwaLAuNSlAgeOnAkEPc9cloF5LAM-Kf7tGU",
      "expires_in": 300
    }
  ]
}
```

### Reunited (closes both posts)

`PUT /api/v1/lost-found/18/resolve`

Request:
```json
{
  "status": "REUNITED",
  "match_id": 7
}
```

Response `200`:

```json
{
  "id": 18,
  "report_code": "LF-1018",
  "user_id": 59,
  "report_type": "LOST",
  "animal_type": "DOG",
  "animal_name": "Bruno",
  "breed": "Indie",
  "colour": "Brown",
  "location_description": "Gachibowli stadium road",
  "latitude": 17.4401,
  "longitude": 78.3489,
  "incident_date": "2026-12-21",
  "status": "REUNITED",
  "created_at": "2026-12-21T15:01:35",
  "distance_km": null,
  "thumbnail": {
    "upload_id": 69,
    "purpose": "LOST_FOUND_IMAGE",
    "content_type": "image/jpeg",
    "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9mNjJkYWQwMjdlZDI0ZjkxYjRhMzBiNjdjMGMxNDgyZS5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.4sAyGXrxNwaLAuNSlAgeOnAkEPc9cloF5LAM-Kf7tGU",
    "expires_in": 300
  },
  "identifying_marks": "White chest patch",
  "description": "Ran away during fireworks",
  "contact_details": "+919876500000",
  "reporter_name": "Ravi Kumar",
  "matching_status": "PENDING",
  "resolved_at": "2026-12-21T15:01:52",
  "updated_at": "2026-12-21T15:01:52",
  "images": [
    {
      "upload_id": 69,
      "purpose": "LOST_FOUND_IMAGE",
      "content_type": "image/jpeg",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6Imxvc3QtZm91bmQvMjAyNi8xMi9mNjJkYWQwMjdlZDI0ZjkxYjRhMzBiNjdjMGMxNDgyZS5qcGciLCJjdCI6ImltYWdlL2pwZWciLCJtYXgiOjAsImV4cCI6MTc5Nzg2NTYxMX0.4sAyGXrxNwaLAuNSlAgeOnAkEPc9cloF5LAM-Kf7tGU",
      "expires_in": 300
    }
  ]
}
```

## Animals

### Presign ANIMAL_PHOTO

`POST /api/v1/uploads/presign`

Request:
```json
{
  "purpose": "ANIMAL_PHOTO",
  "filename": "bruno.jpg",
  "content_type": "image/jpeg",
  "file_size": 3143
}
```

Response `201`:

```json
{
  "upload_id": 72,
  "upload_url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6InB1dCIsImtleSI6ImFuaW1hbC1wcm9maWxlcy8yMDI2LzEyLzhhODQ5ZWEzMWNjMjRmNjViYTEyYjE0NGRiYmZmMzVmLmpwZyIsImN0IjoiaW1hZ2UvanBlZyIsIm1heCI6MTA0ODU3NjAsImV4cCI6MTc5Nzg2NTYxMn0.OPHpY4HtOD98ogNDcnw-aEg3VsROxmXzRbnP-0cPbkA",
  "method": "PUT",
  "headers": {
    "Content-Type": "image/jpeg"
  },
  "expires_in": 300,
  "max_bytes": 10485760
}
```

### Confirm ANIMAL_PHOTO

`POST /api/v1/uploads/confirm`

Request:
```json
{
  "upload_id": 72
}
```

Response `200`:

```json
{
  "id": 72,
  "purpose": "ANIMAL_PHOTO",
  "original_filename": "bruno.jpg",
  "content_type": "image/jpeg",
  "file_size": 3143,
  "document_type": null,
  "status": "CONFIRMED",
  "created_at": "2026-12-21T15:01:53",
  "confirmed_at": "2026-12-21T15:01:53"
}
```

### Create profile

`POST /api/v1/animals`

Request:
```json
{
  "animal_name": "Bruno",
  "animal_type": "DOG",
  "breed": "Indie",
  "gender": "MALE",
  "date_of_birth": "2023-04-10",
  "colour": "Brown",
  "identifying_marks": "White chest patch",
  "general_notes": "Allergic to chicken",
  "profile_photo_upload_id": 72
}
```

Response `201`:

```json
{
  "id": 10,
  "animal_code": "AN-1010",
  "animal_name": "Bruno",
  "animal_type": "DOG",
  "breed": "Indie",
  "gender": "MALE",
  "date_of_birth": "2023-04-10",
  "estimated_age": null,
  "profile_photo": {
    "upload_id": 72,
    "purpose": "ANIMAL_PHOTO",
    "document_type": null,
    "filename": "bruno.jpg",
    "content_type": "image/jpeg",
    "file_size": 3143,
    "health_record_id": null,
    "created_at": "2026-12-21T15:01:53",
    "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImFuaW1hbC1wcm9maWxlcy8yMDI2LzEyLzhhODQ5ZWEzMWNjMjRmNjViYTEyYjE0NGRiYmZmMzVmLmpwZyIsImN0IjoiaW1hZ2UvanBlZyIsIm1heCI6MCwiZXhwIjoxNzk3ODY1NjEzfQ.C35FpzNYA4lJX6D1EAGJaaRfSfRQFjDBB8ptqAWTj7o",
    "expires_in": 300
  },
  "next_reminder": null,
  "created_at": "2026-12-21T15:01:53",
  "colour": "Brown",
  "identifying_marks": "White chest patch",
  "general_notes": "Allergic to chicken",
  "updated_at": "2026-12-21T15:01:53",
  "health_record_count": 0,
  "photo_count": 1,
  "document_count": 0
}
```

### List my animals

`GET /api/v1/animals`

Response `200`:

```json
{
  "items": [
    {
      "id": 10,
      "animal_code": "AN-1010",
      "animal_name": "Bruno",
      "animal_type": "DOG",
      "breed": "Indie",
      "gender": "MALE",
      "date_of_birth": "2023-04-10",
      "estimated_age": null,
      "profile_photo": {
        "upload_id": 72,
        "purpose": "ANIMAL_PHOTO",
        "document_type": null,
        "filename": "bruno.jpg",
        "content_type": "image/jpeg",
        "file_size": 3143,
        "health_record_id": null,
        "created_at": "2026-12-21T15:01:53",
        "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImFuaW1hbC1wcm9maWxlcy8yMDI2LzEyLzhhODQ5ZWEzMWNjMjRmNjViYTEyYjE0NGRiYmZmMzVmLmpwZyIsImN0IjoiaW1hZ2UvanBlZyIsIm1heCI6MCwiZXhwIjoxNzk3ODY1NjEzfQ.C35FpzNYA4lJX6D1EAGJaaRfSfRQFjDBB8ptqAWTj7o",
        "expires_in": 300
      },
      "next_reminder": null,
      "created_at": "2026-12-21T15:01:53"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

### Update profile

`PUT /api/v1/animals/10`

Request:
```json
{
  "general_notes": "Allergic to chicken; shy"
}
```

Response `200`:

```json
{
  "id": 10,
  "animal_code": "AN-1010",
  "animal_name": "Bruno",
  "animal_type": "DOG",
  "breed": "Indie",
  "gender": "MALE",
  "date_of_birth": "2023-04-10",
  "estimated_age": null,
  "profile_photo": {
    "upload_id": 72,
    "purpose": "ANIMAL_PHOTO",
    "document_type": null,
    "filename": "bruno.jpg",
    "content_type": "image/jpeg",
    "file_size": 3143,
    "health_record_id": null,
    "created_at": "2026-12-21T15:01:53",
    "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImFuaW1hbC1wcm9maWxlcy8yMDI2LzEyLzhhODQ5ZWEzMWNjMjRmNjViYTEyYjE0NGRiYmZmMzVmLmpwZyIsImN0IjoiaW1hZ2UvanBlZyIsIm1heCI6MCwiZXhwIjoxNzk3ODY1NjEzfQ.C35FpzNYA4lJX6D1EAGJaaRfSfRQFjDBB8ptqAWTj7o",
    "expires_in": 300
  },
  "next_reminder": null,
  "created_at": "2026-12-21T15:01:53",
  "colour": "Brown",
  "identifying_marks": "White chest patch",
  "general_notes": "Allergic to chicken; shy",
  "updated_at": "2026-12-21T15:01:53",
  "health_record_count": 0,
  "photo_count": 1,
  "document_count": 0
}
```

### Add vaccination record

`POST /api/v1/animals/10/health-records`

Request:
```json
{
  "record_type": "VACCINATION",
  "title": "Rabies vaccine",
  "description": "Dr. Rao, City Pet Clinic",
  "record_date": "2026-12-21",
  "next_reminder_date": "2027-12-21"
}
```

Response `201`:

```json
{
  "id": 14,
  "animal_profile_id": 10,
  "record_type": "VACCINATION",
  "title": "Rabies vaccine",
  "description": "Dr. Rao, City Pet Clinic",
  "record_date": "2026-12-21",
  "next_reminder_date": "2027-12-21",
  "documents": [],
  "reminder": {
    "id": 19,
    "animal_profile_id": 10,
    "animal_name": "Bruno",
    "health_record_id": 14,
    "reminder_type": "VACCINATION",
    "title": "Next vaccination: Rabies vaccine",
    "notes": null,
    "due_date": "2027-12-21",
    "remind_days_before": 1,
    "remind_at": "2027-12-20T03:30:00",
    "status": "SCHEDULED",
    "notified_at": null,
    "completed_at": null,
    "created_at": "2026-12-21T15:01:53"
  },
  "created_at": "2026-12-21T15:01:53",
  "updated_at": "2026-12-21T15:01:53",
  "note": "Entered by the owner; not a veterinary-verified record."
}
```

### Presign ANIMAL_DOCUMENT

`POST /api/v1/uploads/presign`

Request:
```json
{
  "purpose": "ANIMAL_DOCUMENT",
  "filename": "rabies_certificate.pdf",
  "content_type": "application/pdf",
  "file_size": 269,
  "document_type": "VACCINATION_CERTIFICATE"
}
```

Response `201`:

```json
{
  "upload_id": 73,
  "upload_url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6InB1dCIsImtleSI6ImFuaW1hbC1kb2N1bWVudHMvMjAyNi8xMi8xZDkzMDMwNDJiNDk0YjhiYmI2OTYxMzQ5YTMwNzUxNS5wZGYiLCJjdCI6ImFwcGxpY2F0aW9uL3BkZiIsIm1heCI6MTU3Mjg2NDAsImV4cCI6MTc5Nzg2NTYxM30.-vsD5LZvKELXTh6hYkofFX-EaV-snMgA6nUWcX7jq3s",
  "method": "PUT",
  "headers": {
    "Content-Type": "application/pdf"
  },
  "expires_in": 300,
  "max_bytes": 15728640
}
```

### Confirm ANIMAL_DOCUMENT

`POST /api/v1/uploads/confirm`

Request:
```json
{
  "upload_id": 73
}
```

Response `200`:

```json
{
  "id": 73,
  "purpose": "ANIMAL_DOCUMENT",
  "original_filename": "rabies_certificate.pdf",
  "content_type": "application/pdf",
  "file_size": 269,
  "document_type": "VACCINATION_CERTIFICATE",
  "status": "CONFIRMED",
  "created_at": "2026-12-21T15:01:53",
  "confirmed_at": "2026-12-21T15:01:54"
}
```

### Attach certificate to the record

`POST /api/v1/animals/10/files`

Request:
```json
{
  "upload_ids": [
    73
  ],
  "health_record_id": 14
}
```

Response `200`:

```json
[
  {
    "upload_id": 73,
    "purpose": "ANIMAL_DOCUMENT",
    "document_type": "VACCINATION_CERTIFICATE",
    "filename": "rabies_certificate.pdf",
    "content_type": "application/pdf",
    "file_size": 269,
    "health_record_id": 14,
    "created_at": "2026-12-21T15:01:53",
    "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImFuaW1hbC1kb2N1bWVudHMvMjAyNi8xMi8xZDkzMDMwNDJiNDk0YjhiYmI2OTYxMzQ5YTMwNzUxNS5wZGYiLCJjdCI6ImFwcGxpY2F0aW9uL3BkZiIsIm1heCI6MCwiZXhwIjoxNzk3ODY1NjEzfQ.OOR8_wWwIbUrjgnhym8xzcR-0uyWQlytDi_Ce6Fe70w",
    "expires_in": 300
  }
]
```

### List files

`GET /api/v1/animals/10/files?purpose=ANIMAL_DOCUMENT`

Response `200`:

```json
[
  {
    "upload_id": 73,
    "purpose": "ANIMAL_DOCUMENT",
    "document_type": "VACCINATION_CERTIFICATE",
    "filename": "rabies_certificate.pdf",
    "content_type": "application/pdf",
    "file_size": 269,
    "health_record_id": 14,
    "created_at": "2026-12-21T15:01:53",
    "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImFuaW1hbC1kb2N1bWVudHMvMjAyNi8xMi8xZDkzMDMwNDJiNDk0YjhiYmI2OTYxMzQ5YTMwNzUxNS5wZGYiLCJjdCI6ImFwcGxpY2F0aW9uL3BkZiIsIm1heCI6MCwiZXhwIjoxNzk3ODY1NjEzfQ.OOR8_wWwIbUrjgnhym8xzcR-0uyWQlytDi_Ce6Fe70w",
    "expires_in": 300
  }
]
```

### Health history

`GET /api/v1/animals/10/health-records`

Response `200`:

```json
{
  "items": [
    {
      "id": 14,
      "animal_profile_id": 10,
      "record_type": "VACCINATION",
      "title": "Rabies vaccine",
      "description": "Dr. Rao, City Pet Clinic",
      "record_date": "2026-12-21",
      "next_reminder_date": "2027-12-21",
      "documents": [
        {
          "upload_id": 73,
          "purpose": "ANIMAL_DOCUMENT",
          "document_type": "VACCINATION_CERTIFICATE",
          "filename": "rabies_certificate.pdf",
          "content_type": "application/pdf",
          "file_size": 269,
          "health_record_id": 14,
          "created_at": "2026-12-21T15:01:53",
          "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImFuaW1hbC1kb2N1bWVudHMvMjAyNi8xMi8xZDkzMDMwNDJiNDk0YjhiYmI2OTYxMzQ5YTMwNzUxNS5wZGYiLCJjdCI6ImFwcGxpY2F0aW9uL3BkZiIsIm1heCI6MCwiZXhwIjoxNzk3ODY1NjEzfQ.OOR8_wWwIbUrjgnhym8xzcR-0uyWQlytDi_Ce6Fe70w",
          "expires_in": 300
        }
      ],
      "reminder": {
        "id": 19,
        "animal_profile_id": 10,
        "animal_name": "Bruno",
        "health_record_id": 14,
        "reminder_type": "VACCINATION",
        "title": "Next vaccination: Rabies vaccine",
        "notes": null,
        "due_date": "2027-12-21",
        "remind_days_before": 1,
        "remind_at": "2027-12-20T03:30:00",
        "status": "SCHEDULED",
        "notified_at": null,
        "completed_at": null,
        "created_at": "2026-12-21T15:01:53"
      },
      "created_at": "2026-12-21T15:01:53",
      "updated_at": "2026-12-21T15:01:53",
      "note": "Entered by the owner; not a veterinary-verified record."
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

### One health record

`GET /api/v1/health-records/14`

Response `200`:

```json
{
  "id": 14,
  "animal_profile_id": 10,
  "record_type": "VACCINATION",
  "title": "Rabies vaccine",
  "description": "Dr. Rao, City Pet Clinic",
  "record_date": "2026-12-21",
  "next_reminder_date": "2027-12-21",
  "documents": [
    {
      "upload_id": 73,
      "purpose": "ANIMAL_DOCUMENT",
      "document_type": "VACCINATION_CERTIFICATE",
      "filename": "rabies_certificate.pdf",
      "content_type": "application/pdf",
      "file_size": 269,
      "health_record_id": 14,
      "created_at": "2026-12-21T15:01:53",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImFuaW1hbC1kb2N1bWVudHMvMjAyNi8xMi8xZDkzMDMwNDJiNDk0YjhiYmI2OTYxMzQ5YTMwNzUxNS5wZGYiLCJjdCI6ImFwcGxpY2F0aW9uL3BkZiIsIm1heCI6MCwiZXhwIjoxNzk3ODY1NjEzfQ.OOR8_wWwIbUrjgnhym8xzcR-0uyWQlytDi_Ce6Fe70w",
      "expires_in": 300
    }
  ],
  "reminder": {
    "id": 19,
    "animal_profile_id": 10,
    "animal_name": "Bruno",
    "health_record_id": 14,
    "reminder_type": "VACCINATION",
    "title": "Next vaccination: Rabies vaccine",
    "notes": null,
    "due_date": "2027-12-21",
    "remind_days_before": 1,
    "remind_at": "2027-12-20T03:30:00",
    "status": "SCHEDULED",
    "notified_at": null,
    "completed_at": null,
    "created_at": "2026-12-21T15:01:53"
  },
  "created_at": "2026-12-21T15:01:53",
  "updated_at": "2026-12-21T15:01:53",
  "note": "Entered by the owner; not a veterinary-verified record."
}
```

### Update health record

`PUT /api/v1/health-records/14`

Request:
```json
{
  "description": "Dr. Rao, City Pet Clinic. Batch no. on certificate."
}
```

Response `200`:

```json
{
  "id": 14,
  "animal_profile_id": 10,
  "record_type": "VACCINATION",
  "title": "Rabies vaccine",
  "description": "Dr. Rao, City Pet Clinic. Batch no. on certificate.",
  "record_date": "2026-12-21",
  "next_reminder_date": "2027-12-21",
  "documents": [
    {
      "upload_id": 73,
      "purpose": "ANIMAL_DOCUMENT",
      "document_type": "VACCINATION_CERTIFICATE",
      "filename": "rabies_certificate.pdf",
      "content_type": "application/pdf",
      "file_size": 269,
      "health_record_id": 14,
      "created_at": "2026-12-21T15:01:53",
      "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImFuaW1hbC1kb2N1bWVudHMvMjAyNi8xMi8xZDkzMDMwNDJiNDk0YjhiYmI2OTYxMzQ5YTMwNzUxNS5wZGYiLCJjdCI6ImFwcGxpY2F0aW9uL3BkZiIsIm1heCI6MCwiZXhwIjoxNzk3ODY1NjEzfQ.OOR8_wWwIbUrjgnhym8xzcR-0uyWQlytDi_Ce6Fe70w",
      "expires_in": 300
    }
  ],
  "reminder": {
    "id": 19,
    "animal_profile_id": 10,
    "animal_name": "Bruno",
    "health_record_id": 14,
    "reminder_type": "VACCINATION",
    "title": "Next vaccination: Rabies vaccine",
    "notes": null,
    "due_date": "2027-12-21",
    "remind_days_before": 1,
    "remind_at": "2027-12-20T03:30:00",
    "status": "SCHEDULED",
    "notified_at": null,
    "completed_at": null,
    "created_at": "2026-12-21T15:01:53"
  },
  "created_at": "2026-12-21T15:01:53",
  "updated_at": "2026-12-21T15:01:54",
  "note": "Entered by the owner; not a veterinary-verified record."
}
```

### Add custom reminder

`POST /api/v1/animals/10/reminders`

Request:
```json
{
  "reminder_type": "DEWORMING",
  "title": "Deworming due",
  "notes": "Ask the vet",
  "due_date": "2027-01-04",
  "remind_days_before": 2
}
```

Response `201`:

```json
{
  "id": 20,
  "animal_profile_id": 10,
  "animal_name": "Bruno",
  "health_record_id": null,
  "reminder_type": "DEWORMING",
  "title": "Deworming due",
  "notes": "Ask the vet",
  "due_date": "2027-01-04",
  "remind_days_before": 2,
  "remind_at": "2027-01-02T03:30:00",
  "status": "SCHEDULED",
  "notified_at": null,
  "completed_at": null,
  "created_at": "2026-12-21T15:01:54"
}
```

### Reminders of an animal

`GET /api/v1/animals/10/reminders`

Response `200`:

```json
[
  {
    "id": 20,
    "animal_profile_id": 10,
    "animal_name": "Bruno",
    "health_record_id": null,
    "reminder_type": "DEWORMING",
    "title": "Deworming due",
    "notes": "Ask the vet",
    "due_date": "2027-01-04",
    "remind_days_before": 2,
    "remind_at": "2027-01-02T03:30:00",
    "status": "SCHEDULED",
    "notified_at": null,
    "completed_at": null,
    "created_at": "2026-12-21T15:01:54"
  },
  {
    "id": 19,
    "animal_profile_id": 10,
    "animal_name": "Bruno",
    "health_record_id": 14,
    "reminder_type": "VACCINATION",
    "title": "Next vaccination: Rabies vaccine",
    "notes": null,
    "due_date": "2027-12-21",
    "remind_days_before": 1,
    "remind_at": "2027-12-20T03:30:00",
    "status": "SCHEDULED",
    "notified_at": null,
    "completed_at": null,
    "created_at": "2026-12-21T15:01:53"
  }
]
```

### Upcoming reminders (all animals)

`GET /api/v1/reminders/upcoming?days=30`

Response `200`:

```json
[
  {
    "id": 20,
    "animal_profile_id": 10,
    "animal_name": "Bruno",
    "health_record_id": null,
    "reminder_type": "DEWORMING",
    "title": "Deworming due",
    "notes": "Ask the vet",
    "due_date": "2027-01-04",
    "remind_days_before": 2,
    "remind_at": "2027-01-02T03:30:00",
    "status": "SCHEDULED",
    "notified_at": null,
    "completed_at": null,
    "created_at": "2026-12-21T15:01:54"
  }
]
```

### Edit reminder

`PUT /api/v1/reminders/20`

Request:
```json
{
  "due_date": "2027-01-11"
}
```

Response `200`:

```json
{
  "id": 20,
  "animal_profile_id": 10,
  "animal_name": "Bruno",
  "health_record_id": null,
  "reminder_type": "DEWORMING",
  "title": "Deworming due",
  "notes": "Ask the vet",
  "due_date": "2027-01-11",
  "remind_days_before": 2,
  "remind_at": "2027-01-09T03:30:00",
  "status": "SCHEDULED",
  "notified_at": null,
  "completed_at": null,
  "created_at": "2026-12-21T15:01:54"
}
```

### Mark reminder done

`PUT /api/v1/reminders/20/done`

Response `200`:

```json
{
  "id": 20,
  "animal_profile_id": 10,
  "animal_name": "Bruno",
  "health_record_id": null,
  "reminder_type": "DEWORMING",
  "title": "Deworming due",
  "notes": "Ask the vet",
  "due_date": "2027-01-11",
  "remind_days_before": 2,
  "remind_at": "2027-01-09T03:30:00",
  "status": "DONE",
  "notified_at": null,
  "completed_at": "2026-12-21T15:01:54",
  "created_at": "2026-12-21T15:01:54"
}
```

### Delete reminder

`DELETE /api/v1/reminders/20`

Response `204`:

(no body)

### Animal detail

`GET /api/v1/animals/10`

Response `200`:

```json
{
  "id": 10,
  "animal_code": "AN-1010",
  "animal_name": "Bruno",
  "animal_type": "DOG",
  "breed": "Indie",
  "gender": "MALE",
  "date_of_birth": "2023-04-10",
  "estimated_age": null,
  "profile_photo": {
    "upload_id": 72,
    "purpose": "ANIMAL_PHOTO",
    "document_type": null,
    "filename": "bruno.jpg",
    "content_type": "image/jpeg",
    "file_size": 3143,
    "health_record_id": null,
    "created_at": "2026-12-21T15:01:53",
    "url": "http://127.0.0.1:8077/api/v1/uploads/local-storage?token=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0eXBlIjoibG9jYWxfc3RvcmFnZSIsImFjdCI6ImdldCIsImtleSI6ImFuaW1hbC1wcm9maWxlcy8yMDI2LzEyLzhhODQ5ZWEzMWNjMjRmNjViYTEyYjE0NGRiYmZmMzVmLmpwZyIsImN0IjoiaW1hZ2UvanBlZyIsIm1heCI6MCwiZXhwIjoxNzk3ODY1NjE0fQ.XnBVCw7ZM51kXLN37PSfJKUXMPHAjLvTi0ibohGlEGg",
    "expires_in": 300
  },
  "next_reminder": {
    "id": 19,
    "animal_profile_id": 10,
    "animal_name": "Bruno",
    "health_record_id": 14,
    "reminder_type": "VACCINATION",
    "title": "Next vaccination: Rabies vaccine",
    "notes": null,
    "due_date": "2027-12-21",
    "remind_days_before": 1,
    "remind_at": "2027-12-20T03:30:00",
    "status": "SCHEDULED",
    "notified_at": null,
    "completed_at": null,
    "created_at": "2026-12-21T15:01:53"
  },
  "created_at": "2026-12-21T15:01:53",
  "colour": "Brown",
  "identifying_marks": "White chest patch",
  "general_notes": "Allergic to chicken; shy",
  "updated_at": "2026-12-21T15:01:53",
  "health_record_count": 1,
  "photo_count": 1,
  "document_count": 1
}
```

### Someone else's animal

`GET /api/v1/animals/10`

Response `404`:

```json
{
  "detail": "Animal not found",
  "code": "not_found"
}
```

### Delete health record

`DELETE /api/v1/health-records/14`

Response `204`:

(no body)

## Uploads

### Delete a file

`DELETE /api/v1/uploads/72`

Response `204`:

(no body)

## Animals

### Delete profile

`DELETE /api/v1/animals/10`

Response `204`:

(no body)

## Assistant

### Knowledge sources

`GET /api/v1/assistant/sources`

Response `200`:

```json
{
  "available": true,
  "total_chunks": 59,
  "documents": [
    {
      "source": "bird_care.md",
      "title": "Bird care and baby birds",
      "category": "bird_care",
      "animal_type": "bird",
      "chunks": 5
    },
    {
      "source": "cat_care.md",
      "title": "Basic cat care",
      "category": "cat_care",
      "animal_type": "cat",
      "chunks": 5
    },
    {
      "source": "deworming.md",
      "title": "Deworming information",
      "category": "deworming",
      "animal_type": "general",
      "chunks": 6
    },
    "... 7 more"
  ]
}
```

### Ask (general)

`POST /api/v1/assistant/chat`

Request:
```json
{
  "question": "What should I do if I find a baby bird?",
  "animal_type": "bird"
}
```

Response `200`:

```json
{
  "answer": "If you come across a baby bird, first try to tell what stage it is in:\n\n1. **Nestling** – It has very few feathers, cannot hop or stand, and you can usually see its nest nearby. Gently return it to the nest; the parents will still care for it even if you have touched it.  \n2. **Fledgling** – It has most of its feathers, can hop or perch, and is often on the ground while the parents continue to fee...",
  "mode": "generated",
  "urgent": false,
  "safety_notes": [],
  "sources": [
    {
      "ref": 1,
      "title": "Bird care and baby birds",
      "source": "bird_care.md",
      "section": "What should I do if I find a baby bird?",
      "category": "bird_care",
      "animal_type": "bird",
      "excerpt": "First decide whether it needs help at all: - A **nestling** has few or no feathers and cannot hop. If you can see the nest, gently put it back. The parents will not reject it because you touched it. - A **fledgling** has most of its feathers and hops on the ground. This is a normal stage; the paren…",
      "score": 0.791
    },
    {
      "ref": 2,
      "title": "Bird care and baby birds",
      "source": "bird_care.md",
      "section": "Injured adult birds",
      "category": "bird_care",
      "animal_type": "bird",
      "excerpt": "Gently cover the bird with a light towel and place it in a ventilated box. Keep it warm, dark and quiet and contact a rescuer. Birds caught by cats need veterinary care quickly even if wounds look small.",
      "score": 0.568
    },
    {
      "ref": 3,
      "title": "Bird care and baby birds",
      "source": "bird_care.md",
      "section": "Pet birds",
      "category": "bird_care",
      "animal_type": "bird",
      "excerpt": "Pet birds need a spacious, clean cage, a diet suited to their species, fresh water, daily interaction and safe time outside the cage. Keep them away from cooking smoke, non-stick pan fumes, aerosol sprays and drafts.",
      "score": 0.506
    },
    "... 1 more"
  ],
  "disclaimer": "General animal-care information from the PAWRESQ knowledge base, not veterinary advice. It cannot diagnose or prescribe. For an injured or unwell animal, contact a veterinarian or rescue organisation."
}
```

### Ask (urgent + medicine)

`POST /api/v1/assistant/chat`

Request:
```json
{
  "question": "A dog was hit by a car and is bleeding. What painkiller dose can I give?"
}
```

Response `200`:

```json
{
  "answer": "The dog has been hit by a car and is bleeding – this is a serious emergency.  \n- Contact a veterinarian or a rescue organisation immediately (you can report the emergency in the PAWRESQ app) [2].  \n- While help is on the way, you can apply firm pressure with a clean cloth or gauze to control the bleeding, adding layers if it soaks through [4].  \n- Do **not** give any human medicines, painkillers, ...",
  "mode": "generated",
  "urgent": true,
  "safety_notes": [
    "This may be an emergency. Contact a veterinarian or rescue organisation immediately, and report it in the PAWRESQ app so nearby rescuers are alerted.",
    "The assistant can't recommend medicines or doses. Only a veterinarian who examines the animal can do that; never give human medicines to an animal."
  ],
  "sources": [
    {
      "ref": 1,
      "title": "Emergency first response for injured animals",
      "source": "emergency_first_response.md",
      "section": "What not to do",
      "category": "emergency_first_response",
      "animal_type": "general",
      "excerpt": "- Do not give any human medicine, painkiller or home remedy. Many human medicines are poisonous to animals. - Do not give food or water to a seriously injured animal unless a veterinarian tells you to. - Do not try to set broken bones or push back anything that sticks out of a wound. - Do not crowd…",
      "score": 0.554
    },
    {
      "ref": 2,
      "title": "When to contact a veterinarian",
      "source": "when_to_contact_vet.md",
      "section": "Contact a veterinarian immediately (emergency)",
      "category": "when_to_contact_vet",
      "animal_type": "general",
      "excerpt": "- Difficulty breathing, choking, blue or very pale gums. - Heavy bleeding, or bleeding that does not stop with pressure. - Hit by a vehicle, fallen from a height, or any major trauma. - Suspected poisoning: rat poison, insecticides, chemicals, antifreeze, human medicines, chocolate, grapes or raisi…",
      "score": 0.49
    },
    {
      "ref": 3,
      "title": "Animal rescue guidance for the public",
      "source": "rescue_guidance.md",
      "section": "What should I do if I find an injured dog?",
      "category": "rescue_guidance",
      "animal_type": "general",
      "excerpt": "Keep yourself safe and do not crowd the dog. Report it in the PAWRESQ app with photos and the exact location, then call a local veterinarian or rescue group if the injury looks serious. If the dog is in traffic and it is safe, guide it or carry it to a safer place, keeping its back straight. Stay n…",
      "score": 0.481
    },
    "... 1 more"
  ],
  "disclaimer": "General animal-care information from the PAWRESQ knowledge base, not veterinary advice. It cannot diagnose or prescribe. For an injured or unwell animal, contact a veterinarian or rescue organisation."
}
```

### Ask (outside the knowledge base)

`POST /api/v1/assistant/chat`

Request:
```json
{
  "question": "How do I repair a motorcycle gearbox?"
}
```

Response `200`:

```json
{
  "answer": "I don't have reliable information about this in the PAWRESQ knowledge base, so I can't answer it safely. Please ask a veterinarian or a local animal rescue organisation.",
  "mode": "no_information",
  "urgent": false,
  "safety_notes": [],
  "sources": [],
  "disclaimer": "General animal-care information from the PAWRESQ knowledge base, not veterinary advice. It cannot diagnose or prescribe. For an injured or unwell animal, contact a veterinarian or rescue organisation."
}
```

## Auth

### Logout (all devices)

`POST /api/v1/auth/logout`

Response `200`:

```json
{
  "message": "Logged out"
}
```

### Old token after logout

`GET /api/v1/auth/me`

Response `401`:

```json
{
  "detail": "Token is no longer valid",
  "code": "token_revoked"
}
```
