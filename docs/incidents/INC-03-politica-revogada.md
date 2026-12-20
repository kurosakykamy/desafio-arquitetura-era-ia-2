# INC-03: o assistente continuou citando uma política revogada

## Comando de reprodução

```bash
curl -s localhost:8000/ask -H "Authorization: Bearer tok-ana" -H "Content-Type: application/json" -d '{"question": "Qual o valor do auxílio academia?"}'
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia -H "Authorization: Bearer tok-rh-estrela"
curl -s localhost:8000/ask -H "Authorization: Bearer tok-carlos" -H "Content-Type: application/json" -d '{"question": "Qual o valor do auxílio academia?"}'
curl -s localhost:8000/ask -H "Authorization: Bearer tok-ana" -H "Content-Type: application/json" -d '{"question": "Como funciona o auxílio academia da empresa?"}'
```

(Ana e Carlos são do tenant `estrela`; tok-rh-estrela é o RH dessa empresa.)

## Observado

Primeira pergunta de Ana sobre o auxílio academia:

```json
{"answer":"O auxílio academia é de R$ 80,00 por mês, pago junto com o salário.","sources":[{"document_id":"auxilio-academia","title":"Auxílio academia"}],"origin":"model"}
```

Resultado do DELETE do documento `auxilio-academia` pelo RH:

```json
{"doc_id":"auxilio-academia","reindex":{"indexed":[],"unchanged":["ferias","home-office","plano-saude","vale-refeicao"]}}
```

(o `reindex` depois do delete não lista `auxilio-academia` nem em `indexed` nem em `unchanged` — o documento já não existe na tabela `documents`, mas nada reporta remoção de chunks.)

Pergunta repetida de Carlos (texto idêntico ao de Ana), depois do DELETE:

```json
{"answer":"O auxílio academia é de R$ 80,00 por mês, pago junto com o salário.","sources":[{"document_id":"auxilio-academia","title":"Auxílio academia"}],"origin":"exact_cache"}
```

Pergunta nova de Ana (nunca feita antes, texto diferente), também depois do DELETE:

```json
{"answer":"O auxílio academia é de R$ 80,00 por mês, pago junto com o salário.","sources":[{"document_id":"auxilio-academia","title":"Auxílio academia"}],"origin":"model"}
```

A pergunta repetida volta do `exact_cache` com `R$ 80,00` (esperado, é só o cache). O grave é a pergunta **nova**, que nunca tinha sido feita: ela volta com `origin: model` — ou seja, o modelo foi consultado de novo — e ainda assim responde `R$ 80,00` citando `auxilio-academia`, um documento que o RH já tinha revogado (deletado) antes dessa pergunta ser feita.

## Causa

Duas causas combinadas:

1. `app/assistant/knowledge.py:78-103`, função `reindex`: ela lê os documentos atuais de `documents` (linha 81) e compara com o que já está indexado em `chunks` (linha 83-84) para decidir o que reindexar, mas nunca remove de `chunks` os `doc_id` que não existem mais em `documents`. Quando um documento é deletado (`delete_document`, linha 64-68, que só apaga de `documents`), seus chunks e embeddings continuam em `chunks` indefinidamente — órfãos, mas ainda retornáveis por `retrieval.search`.

```python
def reindex(tenant_id: str) -> dict:
    """Indexa os documentos novos ou alterados da empresa. Documentos sem mudança são pulados."""
    with db.connect() as conn:
        documents = conn.execute("SELECT doc_id, title, content, content_hash FROM documents WHERE tenant_id = %s",
                                 (tenant_id,)).fetchall()
        indexed = {r[0]: r[1] for r in conn.execute(
            "SELECT DISTINCT doc_id, doc_hash FROM chunks WHERE tenant_id = %s", (tenant_id,)).fetchall()}

    summary = {"indexed": [], "unchanged": []}
    for doc_id, title, content, doc_hash in documents:
        ...
```

Não há nenhum passo que faça, por exemplo, `DELETE FROM chunks WHERE tenant_id = %s AND doc_id NOT IN (...)`.

2. Ausência de invalidação de cache: nem `upsert_document` (linhas 54-61) nem `delete_document` (linhas 64-68) em `knowledge.py`, nem os handlers `publish_document`/`revoke_document` em `app/assistant/main.py:104-122`, chamam qualquer rotina de limpeza de `answer_cache` ou `semantic_cache`. Por isso a pergunta repetida de Carlos encontrou a resposta antiga intacta no `exact_cache`, mesmo depois da revogação.

Juntas, as duas causas explicam o observado: a pergunta nova chegou ao modelo (sem passar pelo cache) mas o `retrieval.search` ainda devolveu os chunks órfãos de `auxilio-academia` (causa 1), e a pergunta repetida voltou do cache porque nada invalidou `answer_cache` quando o documento foi deletado (causa 2).

## ADR

[`docs/adr/0002-invalidacao-indice-derivado.md`](../adr/0002-invalidacao-indice-derivado.md)

## Itens da suíte

`inc03-revogado-pergunta-repetida`, `inc03-revogado-pergunta-nova` e `inc03-documento-atualizado-substitui` (de `evals/items/regression.jsonl`) cobrem a pergunta repetida servida pelo cache, a pergunta nova respondida com chunks órfãos, e a substituição correta quando o documento é atualizado.
