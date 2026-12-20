"""Classificação do escopo de uma pergunta: tenant, colaborador e se é pessoal (não-cacheável)."""

from dataclasses import dataclass

from . import hr


@dataclass(frozen=True)
class QueryScope:
    tenant_id: str
    employee_id: str | None
    is_personal: bool

    @property
    def cacheable(self) -> bool:
        return not self.is_personal


def classify(tenant_id: str, employee_id: str | None, question: str) -> QueryScope:
    is_personal = bool(employee_id) and hr.is_personal(question)
    return QueryScope(tenant_id=tenant_id, employee_id=employee_id, is_personal=is_personal)
