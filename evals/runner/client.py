"""Cliente HTTP fino para os serviços do stack, usado pelo runner de avaliação.

Usa só `urllib.request`/`urllib.error` e `json` da biblioteca padrão (sem
`httpx`/`requests`): a suíte roda sem `pip install`.
"""

import json
import os
import urllib.error
import urllib.request

EDGE_URL = os.environ.get("EDGE_URL", "http://localhost:8000")
PROVIDER_URL = os.environ.get("PROVIDER_URL", "http://localhost:8090")
HR_URL = os.environ.get("HR_URL", "http://localhost:8091")
JAEGER_URL = os.environ.get("JAEGER_URL", "http://localhost:16686")


def _request(method: str, url: str, headers: dict | None = None, body: dict | None = None) -> bytes:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=dict(headers or {}))
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req) as response:
        return response.read()


def ask(token: str, question: str) -> dict:
    raw = _request("POST", f"{EDGE_URL}/ask",
                    headers={"Authorization": f"Bearer {token}"},
                    body={"question": question})
    return json.loads(raw)


def publish_document(token: str, doc_id: str, title: str, content: str) -> dict:
    raw = _request("POST", f"{EDGE_URL}/admin/documents",
                    headers={"Authorization": f"Bearer {token}"},
                    body={"doc_id": doc_id, "title": title, "content": content})
    return json.loads(raw)


def delete_document(token: str, doc_id: str) -> int:
    req = urllib.request.Request(f"{EDGE_URL}/admin/documents/{doc_id}", method="DELETE",
                                  headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req) as response:
            return response.getcode()
    except urllib.error.HTTPError as exc:
        return exc.code


def list_documents(token: str) -> list[dict]:
    raw = _request("GET", f"{EDGE_URL}/admin/documents", headers={"Authorization": f"Bearer {token}"})
    return json.loads(raw)


def provider_calls(last: int = 50) -> list[dict]:
    raw = _request("GET", f"{PROVIDER_URL}/admin/calls?last={last}")
    return json.loads(raw)


def provider_reset() -> None:
    _request("POST", f"{PROVIDER_URL}/admin/reset")


def hr_patch(tenant_id: str, employee_id: str, body: dict) -> dict:
    raw = _request("PATCH", f"{HR_URL}/admin/tenants/{tenant_id}/employees/{employee_id}", body=body)
    return json.loads(raw)


def hr_reset() -> None:
    _request("POST", f"{HR_URL}/admin/reset")


def jaeger_raw(service: str = "vereda-assistant", limit: int = 500) -> str:
    req = urllib.request.Request(f"{JAEGER_URL}/api/traces?service={service}&limit={limit}")
    with urllib.request.urlopen(req) as response:
        return response.read().decode()
