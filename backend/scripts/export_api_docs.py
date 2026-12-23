"""Export the API description for the frontend / app team into docs/api/:

    openapi.json                    the full OpenAPI 3 schema (import into Postman, Insomnia, code generators)
    PAWRESQ.postman_collection.json every endpoint, grouped like /docs, with sample bodies; Login saves the token
    API_EXAMPLES.md                 real requests and responses recorded by scripts.api_walkthrough
    enums.json                      every allowed value of every enum

Usage (from backend/):  python -m scripts.export_api_docs
Run scripts.api_walkthrough first to refresh docs/api/examples.json.
"""
import enum
import json
import re
import sys
from pathlib import Path

import app.models as models
from app.main import app

OUT = Path(__file__).resolve().parents[2] / "docs" / "api"


def _templates(spec: dict) -> list[tuple[str, str, re.Pattern]]:
    out = []
    for path, ops in spec["paths"].items():
        pattern = re.compile("^" + re.sub(r"\{[^}]+\}", r"[^/]+", path) + "$")
        for method in ops:
            out.append((method.upper(), path, pattern))
    return out


def _example_index(spec: dict, examples: list[dict]) -> dict[tuple[str, str], dict]:
    """First successful recorded example for each (METHOD, template path)."""
    templates = _templates(spec)
    index: dict[tuple[str, str], dict] = {}
    for ex in examples:
        for method, path, pattern in templates:
            if method == ex["method"] and pattern.match(ex["path"]):
                if (method, path) not in index and 200 <= ex["status"] < 300:
                    index[(method, path)] = ex
                break
    return index


def postman(spec: dict, examples: dict) -> dict:
    folders: dict[str, list] = {}
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            ex = examples.get((method.upper(), path))
            url_path = re.sub(r"\{([^}]+)\}", r":\1", path).lstrip("/")
            variables = [{"key": p, "value": "1"} for p in re.findall(r"\{([^}]+)\}", path)]
            query = [{"key": q["name"], "value": str((ex or {}).get("query", {}) and (ex["query"] or {}).get(q["name"], "")
                                                      or ""), "disabled": q["name"] not in ((ex or {}).get("query") or {})}
                     for q in op.get("parameters", []) if q["in"] == "query"]
            request = {
                "method": method.upper(),
                "header": [],
                "url": {"raw": "{{baseUrl}}/" + url_path, "host": ["{{baseUrl}}"], "path": url_path.split("/"),
                        "variable": variables, "query": query},
                "description": (op.get("description") or op.get("summary") or "").strip(),
            }
            if not op.get("security"):
                request["auth"] = {"type": "noauth"}
            if ex and ex.get("request") is not None:
                request["header"].append({"key": "Content-Type", "value": "application/json"})
                request["body"] = {"mode": "raw", "raw": json.dumps(ex["request"], indent=2),
                                   "options": {"raw": {"language": "json"}}}
            item = {"name": op.get("summary") or f"{method.upper()} {path}", "request": request}
            if path.endswith("/auth/login") or path.endswith("/auth/register") or path.endswith("/auth/refresh"):
                item["event"] = [{"listen": "test", "script": {"type": "text/javascript", "exec": [
                    "if (pm.response.code < 300) {",
                    "  const body = pm.response.json();",
                    "  pm.collectionVariables.set('token', body.access_token);",
                    "  pm.collectionVariables.set('refreshToken', body.refresh_token);",
                    "}"]}}]
            folders.setdefault((op.get("tags") or ["Other"])[0], []).append(item)
    return {
        "info": {
            "name": "PAWRESQ API",
            "description": "Run 'Auth / Login' first: it stores the access token used by every other request. "
                           "Set baseUrl to your backend (default http://127.0.0.1:8000). Path variables default to 1.",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "auth": {"type": "bearer", "bearer": [{"key": "token", "value": "{{token}}", "type": "string"}]},
        "variable": [{"key": "baseUrl", "value": "http://127.0.0.1:8000"}, {"key": "token", "value": ""},
                     {"key": "refreshToken", "value": ""}],
        "item": [{"name": name, "item": items} for name, items in folders.items()],
    }


def examples_markdown(examples: list[dict]) -> str:
    lines = ["# PAWRESQ API: recorded examples", "",
             "Real requests and responses recorded by `python -m scripts.api_walkthrough` against a running "
             "server (MySQL, local storage). IDs, dates and links will differ on your machine. Long lists are "
             "cut to 3 items. Every request except register/login/refresh/health sends "
             "`Authorization: Bearer <access_token>`.", ""]
    group = None
    for ex in examples:
        if ex["group"] != group:
            group = ex["group"]
            lines += [f"## {group.replace('_', ' ').title()}", ""]
        q = ("?" + "&".join(f"{k}={v}" for k, v in ex["query"].items())) if ex.get("query") else ""
        lines += [f"### {ex['name'][0].upper() + ex['name'][1:]}", "", f"`{ex['method']} {ex['path']}{q}`", ""]
        if ex.get("request") is not None:
            lines += ["Request:", "```json", json.dumps(ex["request"], indent=2, ensure_ascii=False), "```", ""]
        lines += [f"Response `{ex['status']}`:", ""]
        if ex.get("response") is None:
            lines += ["(no body)", ""]
        else:
            lines += ["```json", json.dumps(ex["response"], indent=2, ensure_ascii=False), "```", ""]
    return "\n".join(lines)


def all_enums() -> dict[str, list[str]]:
    found = {}
    for name in dir(models):
        obj = getattr(models, name)
        if isinstance(obj, type) and issubclass(obj, enum.Enum) and obj is not enum.Enum:
            found[name] = [m.value for m in obj]
    return dict(sorted(found.items()))


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    spec = app.openapi()
    (OUT / "openapi.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
    ex_file = OUT / "examples.json"
    examples = json.loads(ex_file.read_text(encoding="utf-8"))["examples"] if ex_file.exists() else []
    (OUT / "PAWRESQ.postman_collection.json").write_text(
        json.dumps(postman(spec, _example_index(spec, examples)), indent=2), encoding="utf-8")
    if examples:
        (OUT / "API_EXAMPLES.md").write_text(examples_markdown(examples), encoding="utf-8")
    (OUT / "enums.json").write_text(json.dumps(all_enums(), indent=2), encoding="utf-8")
    ops = sum(len(v) for v in spec["paths"].values())
    print(f"Wrote {OUT}: openapi.json ({ops} operations), Postman collection, "
          f"{'API_EXAMPLES.md (' + str(len(examples)) + ' examples), ' if examples else ''}enums.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
