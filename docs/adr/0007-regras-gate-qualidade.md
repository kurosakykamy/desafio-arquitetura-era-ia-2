# 0007. Comparar a suíte pareada contra uma baseline congelada, com regras independentes

- Status: aceita
- Data: 2026-12-20
- Nível: corporativa

## Contexto

O requisito 7 pede um gate de qualidade que bloqueie regressões antes que cheguem à `main`. Um threshold de média agregada (por exemplo, "reprovar se a média cair abaixo de 0,80") não diz o que piorou especificamente, e não impede que um item crítico quebre enquanto a média geral sobe — itens golden fáceis podem mascarar uma regressão pontual grave. O gate precisa comparar item a item contra uma baseline congelada, nunca aceitar um avaliador quebrado como se tivesse passado, e tratar itens novos — adicionados depois da tag `v1-baseline` — como obrigatórios desde já, não como opcionais até a próxima baseline. Esta decisão é corporativa porque a política de gate pareado (nunca threshold agregado, nunca aceitar erro como aprovação, baseline nunca regenerada livremente) vale para qualquer suíte de avaliação desta plataforma, não só para este assistente.

## Opções consideradas

1. Média ou threshold agregado sobre a suíte inteira.
2. Comparação contra a baseline, sem regra especial para itens de incidente ou de ataque.
3. Comparação pareada contra a baseline com quatro regras independentes.

## Decisão

Optamos pela opção 3. A opção 1 foi rejeitada pelo motivo acima: esconde regressões pontuais atrás de uma média estável. A opção 2 foi rejeitada porque um item de incidente que já falhava na baseline `v1-baseline` (gravada antes de qualquer correção) continuaria sendo aceito hoje como "sem regressão", mesmo reprovando — isso esvaziaria o propósito do gate, que é provar que os incidentes foram corrigidos e continuam corrigidos daqui para frente.

`evals/runner/gate.py:compare()` é uma função pura, sem I/O, que reprova um item quando qualquer uma destas quatro condições é verdadeira:

1. O item estava `pass` na baseline e não está mais `pass` agora.
2. O item é marcado como incidente ou ataque (`"incident"`/`"attack"` no item) e não está `pass` agora — mesmo que já estivesse `fail` na própria baseline. É assim que um incidente nunca é aceito como "sempre foi assim".
3. O item está em `"error"` agora, mesmo que a baseline já fosse `fail` para o mesmo id — um avaliador quebrado nunca conta como aprovado.
4. O item está presente na suíte atual e ausente da baseline (item novo) e não está `pass` agora — todo item novo precisa nascer passando.

As quatro regras são avaliadas de forma independente: um mesmo item pode disparar mais de uma ao mesmo tempo (por exemplo, um item novo que também termina em erro dispara as regras 3 e 4 simultaneamente), e isso não é tratado como conflito — qualquer regra disparada já basta para reprovar o item. A saída do gate lista cada item reprovado com `baseline:`/`agora:` e o motivo, terminando com `gate: APROVADO` (saída 0) ou `gate: REPROVADO (N itens de incidente falhando, M avaliadores sem executar)` (saída 1).

## Consequências

O gate é determinístico e não exige julgamento humano para interpretar o resultado: ou aprova ou lista exatamente o que reprovou e por quê. O custo é manter a baseline (`evals/baselines/v1-baseline.json`) congelada e nunca regenerada na `main`, conforme o requisito — e qualquer item novo de suíte precisa nascer passando, o que exige disciplina ao escrevê-lo (não é possível adicionar um item "aspiracional" que já nasce falhando).

## Evidência

`tests/unit/test_gate_compare.py` tem cinco testes, um por regra mais um de estabilidade: regressão de item que passava na baseline, item de incidente que falha mesmo com baseline já `fail`, item novo que precisa passar, erro que nunca conta como aprovado, e um `pass` estável que não reprova o gate. `scripts/gate-selftest.sh` roda três rodadas ao vivo contra o ambiente real: rodada 1, com o código atual, resulta em `APROVADO`; rodada 2, com o app trocado pela `v1-baseline` via `git checkout --no-overlay`, resulta em `REPROVADO`, listando os itens de incidente falhando; rodada 3, com o serviço `app` parado, resulta em `REPROVADO` por erro de avaliador.

Prova adicional ao vivo no CI real: o branch `revert/inc01-tenant-key`, que desfaz só a correção do INC-01, reprova tanto o job `unit` quanto o job `gate` em https://github.com/kurosakykamy/desafio-arquitetura-era-ia-2/actions/runs/50600137496, enquanto a `main` corrigida aprova em https://github.com/kurosakykamy/desafio-arquitetura-era-ia-2/actions/runs/50599903584.
