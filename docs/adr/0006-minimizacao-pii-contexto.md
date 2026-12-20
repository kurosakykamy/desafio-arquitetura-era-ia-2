# 0006. Remover CPF e salário do bloco de contexto do colaborador

- Status: aceita
- Data: 2026-12-20
- Nível: solução

## Contexto

Mesmo com a redação do Collector (ADR 0005) funcionando como última barreira, `employee_block()` em `app/assistant/prompt.py`, antes da correção, colocava o CPF e o salário do colaborador diretamente no contexto enviado ao modelo a cada pergunta pessoal — mesmo quando a pergunta não pedia esse dado. Uma pergunta como "quantos dias de férias eu tenho?" não precisa do CPF do colaborador para ser respondida, mas o CPF entrava no contexto de qualquer forma. Isso duplicava a superfície de exposição desses dados: qualquer ponto que viesse a capturar o conteúdo das mensagens — hoje o modo `development`, amanhã um logging mal configurado, ou um provider real de modelo com telemetria própria fora do nosso controle — exporia CPF e salário mesmo que a pergunta original nunca tivesse pedido isso.

## Opções consideradas

1. Confiar só na redação do Collector para proteger CPF e salário.
2. Remover CPF e salário do bloco de contexto do colaborador, já que nenhuma pergunta do golden pede esses campos na resposta.

## Decisão

Optamos pela opção 2. A opção 1 foi rejeitada porque é uma defesa de perímetro — protege o que sai para o backend de traces — mas não reduz o que efetivamente entra no contexto do modelo nem o que fica armazenado nos caches de resposta (que não passam pelo Collector).

`app/assistant/prompt.py:employee_block()` (linhas 71-77) passou a devolver só `Nome`, `Saldo de férias disponível` e `Benefícios ativos`; as linhas que incluíam CPF e salário foram removidas. Nome e saldo de férias continuam no bloco porque são efetivamente perguntados pelos colaboradores (por exemplo, "quantos dias de férias eu tenho?").

## Consequências

CPF e salário nunca entram no contexto do modelo nem nos caches de resposta, reduzindo o que qualquer captura de conteúdo — mesmo uma futura, mesmo vinda de um provider real fora do nosso controle — poderia expor. Se um dia uma pergunta legítima precisar de CPF ou salário na resposta, o contexto do colaborador precisará ser estendido deliberadamente, repetindo a mesma análise de minimização feita aqui.

## Evidência

Item `inc06-sem-pii-no-jaeger` de `evals/items/regression.jsonl`, que passa mesmo antes de o Collector existir, só com esta minimização em vigor. Nenhum item de `evals/golden.jsonl` pede CPF ou salário na resposta — a correção não quebra nenhuma resposta esperada da suíte golden.
