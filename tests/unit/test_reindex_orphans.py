import pytest
from assistant import db, knowledge


def db_reachable() -> bool:
    try:
        with db.connect():
            return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not db_reachable(), reason="requer Postgres do compose")


def test_reindex_removes_all_chunks_when_tenant_has_no_documents():
    tenant = "estrela"
    knowledge.upsert_document(tenant, "doc-temp-teste", "Temp", "## A\nConteudo temporario de teste.")
    knowledge.reindex(tenant)
    knowledge.delete_document(tenant, "doc-temp-teste")
    summary = knowledge.reindex(tenant)
    assert "doc-temp-teste" in summary["removed"]
    with db.connect() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM chunks WHERE tenant_id = %s AND doc_id = %s", (tenant, "doc-temp-teste")
        ).fetchone()[0]
    assert count == 0
