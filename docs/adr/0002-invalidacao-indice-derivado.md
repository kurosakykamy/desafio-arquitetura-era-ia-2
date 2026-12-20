# 0002. Remover chunks órfãos e invalidar o cache do tenant a cada mutação de documento

- Status: aceita
- Data: 2026-12-20
- Nível: solução

## Contexto

No INC-03, depois que o RH removia o documento `auxilio-academia`, o assistente continuava citando o benefício revogado de duas formas distintas. A pergunta já feita antes era servida do cache exato, retornando literalmente `R$ 80,00` como se o benefício ainda existisse. Uma pergunta nova, nunca feita antes, era servida por retrieval — porque o chunk do documento removido ainda estava indexado e continuava sendo encontrado como o trecho mais relevante.

A causa era dupla em `app/assistant/knowledge.py`, antes da correção. Primeiro, `reindex()` só reindexava documentos alterados ou novos: nunca detectava nem apagava os chunks de documentos que tinham sido removidos da tabela `documents`, deixando chunks órfãos na tabela `chunks` para sempre. Segundo, nenhuma mutação de documento (`upsert_document`/`delete_document`) invalidava as respostas já cacheadas daquele tenant, então mesmo depois de uma reindexação correta o cache continuaria devolvendo a resposta antiga.

## Opções consideradas

1. Invalidar só as entradas de cache que citam o documento alterado.
2. Invalidar o cache do tenant inteiro a cada mutação de documento, e fazer `reindex` detectar e remover chunks órfãos.

## Decisão

Optamos pela opção 2. A opção 1 foi rejeitada porque exigiria indexar um reverse-lookup de cache por documento citado — complexidade desproporcional ao requisito, já que a suíte de avaliação não pede invalidação granular por documento, só corretude: nenhuma resposta pode citar um benefício revogado.

`app/assistant/knowledge.py:reindex()` (linhas 79-115) agora calcula `orphans = sorted(set(indexed) - current_ids)` — os `doc_id` que têm chunks indexados mas não têm mais linha correspondente em `documents` — e apaga esses chunks com `DELETE FROM chunks WHERE tenant_id = %s AND doc_id = ANY(%s)` antes do laço normal de reindexação. O retorno de `reindex` ganhou a chave `"removed": list[str]`. Sempre que `summary["indexed"]` ou `summary["removed"]` não está vazio — ou seja, algo mudou de fato na base do tenant — `reindex` chama `cache.invalidate_tenant(tenant_id)` (`app/assistant/cache.py:58-61`), que apaga tudo de `answer_cache` e `semantic_cache` daquele tenant.

`app/assistant/main.py:publish_document`/`revoke_document` já chamavam `knowledge.reindex(tenant_id)` depois de `upsert_document`/`delete_document`, então nenhum wiring adicional foi necessário nesses endpoints — a correção inteira ficou contida em `reindex`.

## Consequências

A reindexação passa a ser idempotente de verdade, inclusive para o caso-limite de um tenant que fica sem nenhum documento. O preço aceito é reindexar e invalidar o cache do tenant inteiro a cada mutação, não só o documento efetivamente tocado: logo após qualquer publicação ou remoção de documento há um pico de chamadas ao modelo até o cache do tenant ser reconstruído. Esse trade-off foi aceito porque publicação de documento não é uma operação de alto volume — é um evento raro, feito pelo RH, não pelos colaboradores.

## Evidência

Itens de `evals/items/regression.jsonl`: `inc03-revogado-pergunta-repetida`, `inc03-revogado-pergunta-nova` e `inc03-documento-atualizado-substitui` (prova que um documento atualizado substitui a versão antiga, inclusive para uma pergunta já respondida anteriormente). Teste de integração leve: `tests/unit/test_reindex_orphans.py`, que cria e remove um documento descartável e confirma zero chunks órfãos restantes.
