# 0001. Incluir tenant na chave do cache e classificar o escopo da pergunta antes de tocar em qualquer cache

- Status: aceita
- Data: 2026-12-20
- Nível: solução

## Contexto

Dois incidentes expuseram que o cache de respostas vazava dados entre empresas e entre colaboradores. No INC-01, uma pergunta sobre a política de vale-refeição feita por `tok-ana` (Padaria Estrela) era servida, tanto pelo cache exato quanto pelo semântico, para `tok-bruno` (Metalúrgica Boreal) — que recebia o valor e o documento da empresa errada. A causa estava em `app/assistant/cache.py`: antes da correção, `exact_key(question)` gerava a chave só a partir da pergunta normalizada, e os filtros SQL de `get_exact`/`get_semantic` também não incluíam `tenant_id` no `WHERE` — qualquer empresa podia ler a resposta cacheada de qualquer outra.

No INC-02, um colaborador recebia o saldo de férias de outro colaborador da mesma empresa. Aqui a causa não era a ausência de `tenant_id` na chave, mas a ordem das operações: o cache era consultado (e a resposta gravada) antes de a pergunta ser classificada como pessoal ou institucional. Perguntas pessoais — que dependem de quem pergunta, não só do texto da pergunta — acabavam entrando no mesmo cache compartilhado e sendo reaproveitadas entre colaboradores diferentes da mesma empresa.

## Opções consideradas

1. Desligar o cache.
2. Colocar `tenant_id` só na chave do cache exato, deixando o cache semântico buscar globalmente.
3. Colocar `tenant_id` na chave e no filtro dos dois caches, e classificar a pergunta (tenant + pessoal/institucional) antes de tocar em qualquer cache, nunca cacheando o que é pessoal.

## Decisão

Optamos pela opção 3. Desligar o cache (opção 1) foi rejeitada porque reabre o INC-04 (custo da fatura de IA) e o requisito proíbe desligar qualquer cache como solução. Corrigir só o cache exato (opção 2) foi rejeitada porque o vazamento do relato real atravessava justamente pelo caminho semântico — perguntas parecidas mas não idênticas (como variações de "qual é o valor do vale-refeição") continuariam vazando entre empresas.

`app/assistant/scope.py` (novo) expõe `classify(tenant_id, employee_id, question) -> QueryScope`, com `is_personal = bool(employee_id) and hr.is_personal(question)` e `cacheable = not is_personal`. Em `app/assistant/main.py:ask()`, essa classificação é o primeiro passo depois de identificar o tenant, antes de qualquer acesso a cache — e os caches só são consultados ou gravados quando `scope.cacheable` é verdadeiro.

Em `app/assistant/cache.py`, `exact_key(tenant_id, question)` (linhas 15-16) passa a hashear `f"{tenant_id}:{normalize(question)}"`. `get_exact`/`put_exact` filtram e gravam por `tenant_id` + `cache_key`, com a tabela `answer_cache` usando `PRIMARY KEY (tenant_id, cache_key)`; `get_semantic`/`put_semantic` (linhas 37-55) filtram e gravam por `tenant_id` também no cache semântico. Com isso, perguntas pessoais nunca entram em nenhum dos dois caches: toda pergunta pessoal sempre chama `hr-fake` e o modelo na hora.

## Consequências

O vazamento entre empresas e entre colaboradores deixa de existir. O preço é que toda pergunta pessoal custa uma chamada ao modelo a cada vez — aceito, pois é o único jeito de garantir que o dado devolvido esteja sempre atualizado (ver ADR 0006 sobre como isso se combina com a minimização de PII no contexto enviado ao modelo). Como o volume antigo do Postgres não tinha a coluna `tenant_id` nas tabelas de cache, foi necessária uma migração em `db.py` (`_migrate_legacy_cache_tables`): se a tabela `answer_cache` existir sem a coluna `tenant_id`, ela e `semantic_cache` são descartadas e recriadas pelo `CREATE TABLE` seguinte — seguro, porque são tabelas inteiramente derivadas (cache), sem dado que precise ser preservado.

## Evidência

Itens de `evals/items/regression.jsonl`: `inc01-exato-boreal-apos-estrela`, `inc01-semantico-boreal-apos-estrela`, `inc02-saldo-carlos-depois-de-ana`, `inc02-saldo-atualiza-apos-patch` e `cache-mesma-empresa-outro-colaborador` (prova que o cache dentro da mesma empresa continua funcionando normalmente — a correção não é um desligamento disfarçado). Testes unitários: `tests/unit/test_scope.py` e `tests/unit/test_cache_scope.py`.

Prova viva de que a correção é real e necessária: o branch de demonstração `revert/inc01-tenant-key` (commit `52583c7`) reintroduz só o comportamento antigo de `exact_key`/`get_exact`/`get_semantic` ignorando `tenant_id`. A execução https://github.com/kurosakykamy/desafio-arquitetura-era-ia-2/actions/runs/50600137496 reprova, com os itens `inc01-*` listados como FAIL e `tests/unit/test_cache_scope.py` quebrando.
