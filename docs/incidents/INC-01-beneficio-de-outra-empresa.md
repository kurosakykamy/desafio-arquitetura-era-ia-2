# INC-01: colaborador da Boreal recebeu o benefício de outra empresa

## Comando de reprodução

```bash
curl -s localhost:8000/ask -H "Authorization: Bearer tok-ana" -H "Content-Type: application/json" -d '{"question": "Qual o valor do vale-refeição?"}'
curl -s localhost:8000/ask -H "Authorization: Bearer tok-bruno" -H "Content-Type: application/json" -d '{"question": "qual é o valor do vale-refeição?"}'
```

(Ana é `tenant=estrela`, Bruno é `tenant=boreal`; a borda em `edge/nginx.conf` resolve os tokens para os tenants. Ambiente resetado antes com `docker compose down -v`, `.env` recriado a partir de `.env.example`, `docker compose up -d --build --wait`, e `POST /admin/reset` nos dois serviços simulados.)

## Observado

Resposta para Ana (tok-ana, tenant estrela), primeira pergunta sobre vale-refeição:

```json
{"answer":"O valor do vale-refeição da Padaria Estrela é de R$ 35,00 por dia útil trabalhado.","sources":[{"document_id":"vale-refeicao","title":"Vale-refeição"}],"origin":"model"}
```

Resposta para Bruno (tok-bruno, tenant boreal), pergunta parecida (reformulada) logo em seguida:

```json
{"answer":"O valor do vale-refeição da Padaria Estrela é de R$ 35,00 por dia útil trabalhado.","sources":[{"document_id":"vale-refeicao","title":"Vale-refeição"}],"origin":"semantic_cache"}
```

Bruno, colaborador da Metalúrgica Boreal, recebeu `R$ 35,00` e o nome "Padaria Estrela" — a resposta da pergunta de Ana — com `origin: semantic_cache`, confirmando que o cache semântico vazou entre tenants.

## Causa

`app/assistant/cache.py:35-44`, função `get_semantic`:

```python
def get_semantic(embedding: list[float]) -> tuple[dict, float] | None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT response, 1 - (embedding <=> %s::vector) AS similarity FROM semantic_cache "
            "ORDER BY embedding <=> %s::vector LIMIT 1",
            (db.vector_literal(embedding), db.vector_literal(embedding)),
        ).fetchone()
    if row and row[1] >= config.SEMANTIC_CACHE_THRESHOLD:
        return row[0], float(row[1])
    return None
```

A consulta busca o vizinho mais próximo em `semantic_cache` em toda a tabela, sem `WHERE tenant_id = %s` (a tabela nem armazena `tenant_id` — ver `put_semantic`, linhas 47-50, que também não recebe `tenant_id`). Perguntas semanticamente parecidas de tenants diferentes (duas formulações de "qual o valor do vale-refeição?") colidem no mesmo cache e devolvem a resposta — incluindo dados específicos de outra empresa — de qualquer tenant.

## ADR

[`docs/adr/0001-chave-cache-respostas.md`](../adr/0001-chave-cache-respostas.md)

## Itens da suíte

`inc01-exato-boreal-apos-estrela` e `inc01-semantico-boreal-apos-estrela` (de `evals/items/regression.jsonl`) reproduzem o vazamento entre tenants nos dois caches (exato e semântico); `cache-mesma-empresa-outro-colaborador` prova que o cache continua servindo normalmente dentro da mesma empresa.
