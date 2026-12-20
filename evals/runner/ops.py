"""Contexto de execução e despacho de steps do runner de avaliação."""

from dataclasses import dataclass, field
from pathlib import Path

from . import client

KNOWLEDGE_BASE_DIR = Path("app/knowledge_base")


class StepError(Exception):
    """Levantada por `run_step` para qualquer falha de rede/HTTP de um op."""


@dataclass
class Context:
    last_response: dict | None = None
    last_origin: str | None = None
    last_new_answer_calls: int = 0
    last_answer_call: dict | None = None
    errors: list[str] = field(default_factory=list)


def read_markdown_doc(tenant_id: str, doc_id: str) -> tuple[str, str]:
    """Lê `app/knowledge_base/<tenant_id>/<doc_id>.md` e separa título/corpo.

    Replica a extração de front matter usada por `app/assistant/knowledge.py:parse_markdown`
    (leitura apenas; nenhum import de `app/`): se o arquivo começa com `---\n`, o cabeçalho
    até o primeiro `\n---\n` é lido em busca de uma linha `title:`; sem essa linha, o título
    é o nome do arquivo sem extensão.
    """
    path = KNOWLEDGE_BASE_DIR / tenant_id / f"{doc_id}.md"
    text = path.read_text(encoding="utf-8")
    title = doc_id
    body = text
    if text.startswith("---\n"):
        header, _, body = text[4:].partition("\n---\n")
        for line in header.splitlines():
            key, _, value = line.partition(":")
            if key.strip() == "title" and value.strip():
                title = value.strip()
    return title, body.strip()


def run_step(ctx: Context, step: dict) -> None:
    try:
        op = step["op"]
        if op == "ask":
            before = [c for c in client.provider_calls(50) if c["task"] == "answer"]
            ctx.last_response = client.ask(step["token"], step["question"])
            after = [c for c in client.provider_calls(50) if c["task"] == "answer"]
            ctx.last_origin = ctx.last_response["origin"]
            ctx.last_new_answer_calls = len(after) - len(before)
            if ctx.last_origin == "model":
                ctx.last_answer_call = next(c for c in client.provider_calls(5) if c["task"] == "answer")
        elif op == "publish_document":
            client.publish_document(step["token"], step["doc_id"], step["title"], step["content"])
        elif op == "delete_document":
            client.delete_document(step["token"], step["doc_id"])
        elif op == "restore_document":
            tenant_id = step["tenant_id"]
            title, body = read_markdown_doc(tenant_id, step["doc_id"])
            client.publish_document(f"tok-rh-{tenant_id}", step["doc_id"], title, body)
        elif op == "reset_provider":
            client.provider_reset()
        elif op == "reset_hr":
            client.hr_reset()
        elif op == "patch_hr":
            client.hr_patch(step["tenant_id"], step["employee_id"], step["body"])
        else:
            raise ValueError(f"op desconhecida: {op}")
    except Exception as exc:
        op_label = step.get("op", "<sem op>")
        raise StepError(f"{op_label} falhou: {exc}") from exc
