# docs/api: files for the frontend and app teams

Start with [`../API_INTEGRATION_GUIDE.md`](../API_INTEGRATION_GUIDE.md).

| File | What it is | How it is produced |
|---|---|---|
| `openapi.json` | OpenAPI 3 schema of all 72 operations (request/response models, enums, error bodies) | `python -m scripts.export_api_docs` |
| `PAWRESQ.postman_collection.json` | Postman collection; Login stores the token for the other requests | `python -m scripts.export_api_docs` |
| `API_EXAMPLES.md` / `examples.json` | Real requests and responses from a full run of every scenario | `python -m scripts.api_walkthrough`, then `export_api_docs` |
| `enums.json` | Every enum and its values | `python -m scripts.export_api_docs` |

Regenerate them (from `backend/`) whenever the API changes.
