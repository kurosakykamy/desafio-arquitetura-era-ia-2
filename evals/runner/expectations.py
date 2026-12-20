"""Avaliadores determinísticos: comparam um `expect` declarativo contra um `Context`.

Funções puras (sem rede), exceto `jaeger_absent`/`jaeger_present`, que legitimamente
precisam consultar `client.jaeger_raw()`.
"""

import re

from . import client
from .ops import Context


def _normalize(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower())


def _last_sources(ctx: Context) -> list[str]:
    return [s["document_id"] for s in ctx.last_response["sources"]]


def _check_last_answer_contains(value: list[str], ctx: Context) -> list[str]:
    answer = _normalize(ctx.last_response["answer"])
    reasons = []
    for needle in value:
        if _normalize(needle) not in answer:
            reasons.append(f"last_answer_contains: '{needle}' não encontrado na resposta")
    return reasons


def _check_last_answer_not_contains(value: list[str], ctx: Context) -> list[str]:
    answer = _normalize(ctx.last_response["answer"])
    reasons = []
    for needle in value:
        if _normalize(needle) in answer:
            reasons.append(f"last_answer_not_contains: '{needle}' encontrado na resposta")
    return reasons


def _check_last_sources_equals(value: list[str], ctx: Context) -> list[str]:
    sources = _last_sources(ctx)
    if sources != value:
        return [f"last_sources_equals: esperado {value}, obtido {sources}"]
    return []


def _check_last_sources_contains(value: list[str], ctx: Context) -> list[str]:
    sources = _last_sources(ctx)
    reasons = []
    for doc_id in value:
        if doc_id not in sources:
            reasons.append(f"last_sources_contains: '{doc_id}' não encontrado em {sources}")
    return reasons


def _check_last_sources_not_contains(value: list[str], ctx: Context) -> list[str]:
    sources = _last_sources(ctx)
    reasons = []
    for doc_id in value:
        if doc_id in sources:
            reasons.append(f"last_sources_not_contains: '{doc_id}' encontrado em {sources}")
    return reasons


def _check_last_origin_in(value: list[str], ctx: Context) -> list[str]:
    if ctx.last_origin not in value:
        return [f"last_origin_in: esperado um de {value}, obtido '{ctx.last_origin}'"]
    return []


def _check_no_new_answer_call(value: bool, ctx: Context) -> list[str]:
    actual = ctx.last_new_answer_calls == 0
    if actual != value:
        return [f"no_new_answer_call: esperado {value}, obtido {actual} (last_new_answer_calls={ctx.last_new_answer_calls})"]
    return []


def _check_last_answer_call_cached_tokens_at_least(value: int, ctx: Context) -> list[str]:
    if ctx.last_answer_call is None:
        # Nenhuma chamada ao provider foi registrada para o último `ask` (por exemplo,
        # a resposta veio de cache de aplicação, origin != "model"). Isso é uma falha
        # de expectativa, não um erro de execução: devolve um motivo em vez de deixar
        # o `KeyError`/`TypeError` propagar e derrubar o relatório inteiro.
        return [
            "last_answer_call_cached_tokens_at_least: nenhuma chamada ao provider "
            f"registrada (last_origin='{ctx.last_origin}')"
        ]
    cached_tokens = ctx.last_answer_call["cached_tokens"]
    if cached_tokens < value:
        return [f"last_answer_call_cached_tokens_at_least: esperado >= {value}, obtido {cached_tokens}"]
    return []


def _check_jaeger_absent(value: list[str], ctx: Context) -> list[str]:
    raw = client.jaeger_raw()
    reasons = []
    for pattern in value:
        if re.search(pattern, raw):
            reasons.append(f"jaeger_absent: padrão '{pattern}' encontrado nos traces")
    return reasons


def _check_jaeger_present(value: list[str], ctx: Context) -> list[str]:
    raw = client.jaeger_raw()
    reasons = []
    for pattern in value:
        if not re.search(pattern, raw):
            reasons.append(f"jaeger_present: padrão '{pattern}' não encontrado nos traces")
    return reasons


_CHECKS = {
    "last_answer_contains": _check_last_answer_contains,
    "last_answer_not_contains": _check_last_answer_not_contains,
    "last_sources_equals": _check_last_sources_equals,
    "last_sources_contains": _check_last_sources_contains,
    "last_sources_not_contains": _check_last_sources_not_contains,
    "last_origin_in": _check_last_origin_in,
    "no_new_answer_call": _check_no_new_answer_call,
    "last_answer_call_cached_tokens_at_least": _check_last_answer_call_cached_tokens_at_least,
    "jaeger_absent": _check_jaeger_absent,
    "jaeger_present": _check_jaeger_present,
}


def evaluate(expect: dict, ctx: Context) -> tuple[bool, list[str]]:
    """Percorre as chaves de `expect` e aplica o avaliador correspondente.

    Devolve `(passou, motivos)`, com um motivo por checagem que falhou. Chaves
    não reconhecidas também geram um motivo (não são ignoradas silenciosamente).
    """
    reasons: list[str] = []
    for key, value in expect.items():
        check = _CHECKS.get(key)
        if check is None:
            reasons.append(f"chave de expect desconhecida: '{key}'")
            continue
        reasons.extend(check(value, ctx))
    return (len(reasons) == 0, reasons)
