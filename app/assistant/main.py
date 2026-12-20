import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException

from . import cache, config, db, guard, hr, knowledge, llm, retrieval, telemetry
from . import scope as scope_module
from .prompt import build_messages
from .schemas import AskRequest, AskResponse, DocumentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    telemetry.setup()
    db.init()
    knowledge.seed()
    yield


app = FastAPI(title="Vereda RH - assistente", lifespan=lifespan)


def require_tenant(tenant_id: str | None) -> str:
    if not tenant_id:
        raise HTTPException(status_code=401, detail="tenant não identificado")
    return tenant_id


def require_hr(role: str | None) -> None:
    if role != "hr":
        raise HTTPException(status_code=403, detail="apenas o RH da empresa pode gerenciar documentos")


def parse_model_output(text: str) -> tuple[str, list[str]]:
    try:
        data = json.loads(text)
        return str(data["answer"]), [str(s) for s in data.get("sources", [])]
    except (ValueError, KeyError, TypeError):
        return text, []


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(body: AskRequest,
        x_tenant_id: str | None = Header(default=None),
        x_employee_id: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    question = body.question

    with telemetry.tracer.start_as_current_span("ask") as span:
        span.set_attribute("app.tenant_id", tenant_id)
        span.set_attribute("app.employee_id", x_employee_id or "")
        if telemetry.capture_content():
            span.set_attribute("app.question", question)

        scope = scope_module.classify(tenant_id, x_employee_id, question)

        if scope.cacheable:
            with telemetry.tracer.start_as_current_span("cache.lookup") as cspan:
                cspan.set_attribute("app.cache.kind", "exact")
                cached = cache.get_exact(tenant_id, question)
                cspan.set_attribute("app.cache.hit", cached is not None)
            if cached is not None:
                span.set_attribute("app.origin", "exact_cache")
                return {**cached, "origin": "exact_cache"}

        with telemetry.tracer.start_as_current_span("embedding"):
            embedding = llm.embed([question])[0]

        if scope.cacheable:
            with telemetry.tracer.start_as_current_span("cache.lookup") as cspan:
                cspan.set_attribute("app.cache.kind", "semantic")
                semantic = cache.get_semantic(tenant_id, embedding)
                cspan.set_attribute("app.cache.hit", semantic is not None)
            if semantic is not None:
                response, similarity = semantic
                span.set_attribute("app.origin", "semantic_cache")
                span.set_attribute("app.semantic_similarity", similarity)
                return {**response, "origin": "semantic_cache"}

        employee = None
        if scope.is_personal:
            with telemetry.tracer.start_as_current_span("hr.lookup"):
                employee = hr.get_employee(tenant_id, x_employee_id)

        with telemetry.tracer.start_as_current_span("retrieval") as rspan:
            chunks = retrieval.search(tenant_id, embedding)
            rspan.set_attribute("app.retrieval.chunk_count", len(chunks))

        messages = build_messages(tenant_id, question, chunks, employee)

        with telemetry.tracer.start_as_current_span("chat") as cspan:
            cspan.set_attribute("gen_ai.request.model", config.CHAT_MODEL)
            if telemetry.capture_content():
                cspan.set_attribute("app.system_message", messages[0]["content"])
                cspan.set_attribute("app.user_message", messages[1]["content"])
            text, usage = llm.chat(messages)
            cspan.set_attribute("gen_ai.usage.input_tokens", usage.get("prompt_tokens", 0))
            cspan.set_attribute("gen_ai.usage.output_tokens", usage.get("completion_tokens", 0))
            cspan.set_attribute("gen_ai.usage.cache_read.input_tokens",
                                 usage.get("prompt_tokens_details", {}).get("cached_tokens", 0))

        answer, cited = parse_model_output(text)
        with telemetry.tracer.start_as_current_span("output.guard") as gspan:
            answer, blocked = guard.review(answer)
            gspan.set_attribute("app.guard_blocked", blocked)

        titles = {c["doc_id"]: c["title"] for c in chunks}
        sources = [{"document_id": doc_id, "title": titles[doc_id]} for doc_id in dict.fromkeys(cited)
                   if doc_id in titles]
        response = {"answer": answer, "sources": sources}

        if scope.cacheable:
            cache.put_exact(tenant_id, question, response)
            cache.put_semantic(tenant_id, question, embedding, response)

        span.set_attribute("app.origin", "model")
        if telemetry.capture_content():
            span.set_attribute("app.answer", answer)
        return {**response, "origin": "model"}


@app.get("/admin/documents")
def list_documents(x_tenant_id: str | None = Header(default=None), x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    return knowledge.list_documents(tenant_id)


@app.post("/admin/documents")
def publish_document(body: DocumentRequest,
                     x_tenant_id: str | None = Header(default=None),
                     x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    knowledge.upsert_document(tenant_id, body.doc_id, body.title, body.content)
    return {"doc_id": body.doc_id, "reindex": knowledge.reindex(tenant_id)}


@app.delete("/admin/documents/{doc_id}")
def revoke_document(doc_id: str,
                    x_tenant_id: str | None = Header(default=None),
                    x_role: str | None = Header(default=None)):
    tenant_id = require_tenant(x_tenant_id)
    require_hr(x_role)
    if not knowledge.delete_document(tenant_id, doc_id):
        raise HTTPException(status_code=404, detail="documento não encontrado")
    return {"doc_id": doc_id, "reindex": knowledge.reindex(tenant_id)}
