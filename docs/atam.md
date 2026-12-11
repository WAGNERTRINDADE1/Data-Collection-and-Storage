# ATAM — Atributos de qualidade do pipeline POR (groupId 24587)

Análise de trade-offs de arquitetura para o pipeline de coleta, raw, silver, gold e dashboard da coleção POR, ME03: Perfect Order.

**Estado:** rascunho para revisão do aluno (gate de `AGENTS.md`). Atualizado na T-49 com os números do `rebuild` real da extensão da turma (`docs/evidencias/turma_rebuild_1.txt`).

**Convenção:** cada afirmação cita o arquivo de origem (RF, RNF, ADR, OBJ ou seção). O que não vem dos documentos do projeto está marcado como **(hipótese)**. A única observação operacional usada é a do item 2 do pedido, chamada aqui de **observação O-1**:

> Execuções agendadas para 21h UTC rodaram entre 05h e 07h UTC do dia seguinte.

**Fontes:** `AGENTS.md`, `docs/00_persona.md`, `docs/01_objetivos_negocio.md`, `docs/enunciado.md`, `specs/spec.md`, `specs/spec_gold.md`, `specs/plan.md`, `specs/plan_gold.md`, `docs/adr/001` a `010`, `specs/spec_turma.md`, `docs/evidencias/turma_rebuild_1.txt`, `docs/evidencias/turma_rebuild_1_chaves.txt` e `README.md` (seção "Lacunas e limites"). Os números da turma vêm só desses dois arquivos de evidência e do que o aluno informou em 2026-12-11; cada um está identificado onde aparece.

Não há credenciais nem endereços de servidor neste documento.

## 1. Contexto e direcionadores

- **Persona:** Marina Costa consulta os preços uma vez por dia, quer separar o efeito da carta do efeito do câmbio e não espera previsão nem recomendação (`docs/00_persona.md`).
- **Objetivos:** OBJ-01 (altas, baixas e decomposição), OBJ-02 (selados contra avulsas), OBJ-04 (concentração por raridade) estão na entrega da POR. OBJ-03, OBJ-04 por coleção e OBJ-05 entram pela extensão da turma, com as perguntas 3, 4 por coleção e 5 (`specs/spec_turma.md`). A carteira continua fora (`specs/spec_turma.md`, "Fora de escopo").
- **Série curta:** o enunciado fala em cerca de sete semanas de dados. Uma coleta perdida é uma lacuna definitiva: não se interpola nem se inventa preço (RF-05, `AGENTS.md`).
- **Restrições duras:** raw imutável, salvo a correção de PTAX vazia (RF-04, RF-13); preço ausente é nulo, nunca zero; silver segue o contrato comum da turma (RNF-01); segredos só no `.env` e em Secrets (RNF-02); gravação só sob `group_id=24587`, leitura dos demais permitida (RNF-03).

## 2. Árvore de utilidade

Prioridade: **A** alta, **M** média, **B** baixa. As prioridades são julgamento deste rascunho **(hipótese)** e devem ser confirmadas pelo aluno. O critério usado foi: perda irrecuperável do dado, ou resposta errada a uma das perguntas, sobe a prioridade.

| Atributo de qualidade | Refinamento | Cenário | Prioridade |
|---|---|---|---|
| Continuidade da série | Execução diária agendada | C1: o agendador atrasa ou descarta a execução | A |
| Continuidade da série | Falha transitória da fonte | C3: o TCGCSV responde 503 | A |
| Integridade do raw | Repetição de coleta | C4: segunda coleta no mesmo dia tenta sobrescrever | A |
| Integridade do raw | Correção controlada | C2: a PTAX do dia vem vazia (RF-13) | A |
| Conformidade da silver com o contrato | Validação de registros | C5: registro com tipo inválido vai para a quarentena | A |
| Rastreabilidade do preço até o arquivo bruto | Origem de cada valor exibido | C6: a colecionadora questiona um valor em reais | M |
| Correção da conversão cambial | Dia sem PTAX (fim de semana, feriado) | C7: preço de sábado ou feriado | A |
| Segurança dos segredos | Versionamento e logs | C8: credencial aparece em arquivo ou log | A |
| Reprodutibilidade com um comando | Reconstrução das camadas | C9: reconstruir silver e gold só a partir do raw | M |
| Dependência dos colegas | Silvers das outras coleções | C10: um colega para de coletar | M |

## 3. Cenários

Cada cenário tem seis partes. "Medida" só traz números que estão nos documentos; o resto vai marcado como hipótese.

### C1 — O agendador atrasa ou descarta a execução diária

- **Fonte:** GitHub Actions, que dispara o workflow `coleta-diaria`.
- **Estímulo:** a execução agendada para 21h UTC atrasa ou não ocorre. Fato observado (O-1): as execuções rodaram entre 05h e 07h UTC do dia seguinte.
- **Artefato:** workflow agendado (cron `0 21 * * *`), partição `data=` do raw e chaves de preço e PTAX (RF-03, RF-12).
- **Ambiente:** operação normal, com a série em curso e as fontes disponíveis.
- **Resposta:**
  - A chave leva a data de coleta em UTC e a partição não é deslocada nem rebatizada (RNF-04, `spec_gold.md`).
  - Uma execução de 05h–07h UTC do dia X+1 grava `data=X+1`, com os preços da atualização de 20h UTC de X. Cada data traz, portanto, o preço do dia anterior (observação O-1 combinada com RNF-04 e README, "Lacunas e limites").
  - Se a execução é descartada, o dia fica como lacuna: sem interpolação e sem valor inventado (RF-05).
  - O workflow permite execução manual (README) e serializa execuções do mesmo grupo (`plan.md`).
- **Medida:**
  - Nenhuma linha de preço inventada para o dia perdido (RF-05).
  - A partição `data=` é sempre a data UTC da execução.
  - Número máximo de lacunas aceitáveis: **(hipótese)**, o projeto não o define.

### C2 — A PTAX do dia vem vazia

- **Fonte:** API PTAX do Banco Central.
- **Estímulo:** a coleta ocorre antes da publicação do boletim de fechamento. A resposta tem `"value": []` e o raw recebe `cotacao.json` sem boletins (ADR-003).
- **Artefato:** `raw/bcb_ptax/group_id=24587/data=<data>/cotacao.json`, comando `fix-ptax`, `cambio_diario` e conversão em reais.
- **Ambiente:** o raw do dia já existe; uma nova consulta da mesma data pode trazer boletins.
- **Resposta:**
  - O `fix-ptax` substitui só essa chave, e só se o objeto existente tem `"value": []` e a nova resposta tem ao menos um boletim cujo `tipoBoletim` começa com `"Fechamento"` (RF-13, ADR-003, ADR-005).
  - Respostas só com abertura e intermediários não autorizam a correção.
  - O log registra os hashes SHA-256 antigo e novo.
  - Nenhuma outra chave raw pode ser substituída.
  - A silver normaliza o rótulo para `"Fechamento"` (ADR-005).
- **Medida:**
  - Os hashes antigo e novo aparecem no log.
  - Zero substituições em chaves diferentes da prevista.
  - Depois do rebuild, o dia afetado usa a PTAX do próprio dia em `data_ptax` (RF-15). Antes da correção, o ASOF usa o fechamento anterior mais recente (RF-15, decorrência).

### C3 — O TCGCSV responde 503

- **Fonte:** TCGCSV.
- **Estímulo:** a requisição de produtos, preços ou grupos devolve erro HTTP 503.
- **Artefato:** clientes das fontes, política de repetição (ADR-002) e gravador do raw.
- **Ambiente:** coleta diária em curso, com as demais fontes disponíveis.
- **Resposta:**
  - Cada busca e cada gravação têm até três tentativas no total, com esperas de 2 s e 4 s, e timeout de 30 s (ADR-002; esses valores são hipóteses iniciais no próprio ADR).
  - Se a falha persiste, as outras chaves da data continuam sendo tentadas (ADR-002).
  - A retomada grava apenas chaves ausentes, sem sobrescrever (RF-04, `plan.md`).
- **Medida:**
  - No máximo três tentativas por requisição (ADR-002).
  - Intervalo mínimo de 100 ms entre chamadas e no máximo 10.000 requisições por dia (RF-02).
  - Prazo para uma nova tentativa depois de esgotar as três: **(hipótese)**, o projeto não define; depende de execução manual ou da próxima execução agendada.

### C4 — Uma segunda coleta no mesmo dia tenta sobrescrever o raw

- **Fonte:** operador (execução manual) ou nova execução do workflow.
- **Estímulo:** a coleta é repetida na mesma data, e a resposta da fonte pode diferir da já gravada.
- **Artefato:** gravador do raw e chaves `raw/<fonte>/group_id=24587/data=D/...`.
- **Ambiente:** os objetos de D já existem.
- **Resposta:**
  - Cada chave é verificada antes de gravar. Se existe, não é sobrescrita nem apagada (RF-04).
  - O hash ou ETag é comparado e o objeto existente permanece. O conflito de conteúdo vira aviso no log e a coleta segue para as demais chaves (ADR-002, `plan.md`).
  - Só chaves ausentes são gravadas (`plan.md`).
- **Medida:**
  - Hashes e ETags iguais antes e depois, e um objeto por chave (RF-04).
  - Exceção única: RF-13.
  - Quando a resposta repetida difere, vale a primeira gravação do dia. Isso implica que uma coleta manual feita antes da execução agendada na mesma data UTC "ganha" **(hipótese, decorrência de RF-04)**.

### C5 — Um registro com tipo inválido chega à silver e vai para a quarentena

- **Fonte:** resposta bruta de uma fonte, já no raw.
- **Estímulo:** um registro viola o modelo Pydantic, por exemplo um campo numérico com texto ou um tipo incompatível com o contrato.
- **Artefato:** transformação silver, modelos Pydantic e prefixo `quarentena/` (RF-09, RF-06 a RF-08).
- **Ambiente:** reconstrução da silver a partir do raw.
- **Resposta:**
  - O registro inválido é enviado a `quarentena/` com o motivo.
  - A contagem é registrada no log da execução (RF-09).
  - Os registros válidos seguem para a silver com nomes e tipos do contrato (RNF-01).
  - Preço ausente fica nulo, nunca zero (RF-05, RF-07).
- **Medida:**
  - O registro e o motivo são localizáveis em `quarentena/`.
  - A contagem aparece no log (RF-09).
  - Nenhum campo do contrato muda de nome ou tipo (RNF-01).
  - Limite de rejeição que interrompe a execução: **(hipótese)**, o projeto não define.

### C6 — A colecionadora questiona um valor em reais

- **Fonte:** colecionadora (persona).
- **Estímulo:** ela quer saber de onde veio o preço de uma carta em reais.
- **Artefato:** `chave_raw` em `preco_diario` e em `fato_preco_diario`, `cotacao_aplicada` e `data_ptax` (RF-07, RF-14, RNF-04).
- **Ambiente:** gold reconstruída e dashboard em uso.
- **Resposta:**
  - O preço leva `chave_raw`, a cotação aplicada e a data do boletim PTAX.
  - O valor em reais pode ser refeito à mão (enunciado, "Conversão para reais").
- **Medida:**
  - Todo preço da gold aponta para uma chave raw existente e guarda cotação e data PTAX (RNF-04).
  - Teste de rastreabilidade (`-k rastreabilidade`, `spec_gold.md`).

### C7 — Preço de sábado, domingo ou feriado

- **Fonte:** calendário (dia sem boletim PTAX).
- **Estímulo:** o TCGplayer publica preço todos os dias e a PTAX só em dia útil.
- **Artefato:** conversão ASOF em `fato_preco_diario` (RF-15, ADR-007).
- **Ambiente:** gold em reconstrução, com `cambio_diario` na silver.
- **Resposta:**
  - O preço de D usa a última PTAX de fechamento com data menor ou igual a D, pela `cotacao_venda` (ADR-007, enunciado).
  - Nunca se usa cotação posterior.
  - Sem PTAX anterior, o valor em reais é nulo (RF-15).
  - Preço nulo em USD gera BRL nulo (RF-15).
  - `cotacao_aplicada` e `data_ptax` são gravadas (RF-14).
- **Medida:**
  - `data_ptax` menor ou igual à data do preço em 100% das linhas.
  - A decomposição de exemplo (10%, 5%, 0,5%, total 15,5%) é reproduzida (RF-16).
  - Teste de unidade com a semana de 09/10 a 13/10, que cobre fim de semana e feriado (enunciado, "Conversão para reais").

### C8 — Credencial aparece em arquivo ou log

- **Fonte:** desenvolvedor (aluno ou assistente de código).
- **Estímulo:** tentativa de colocar uma chave em código, README, docs, logs, testes ou prompts, ou de commitar o `.env`.
- **Artefato:** `.env` (ignorado pelo Git), `.env.example` sem valores, GitHub Secrets, logs do workflow (RNF-02, `AGENTS.md`).
- **Ambiente:** desenvolvimento local e automação.
- **Resposta:**
  - Credenciais ficam só no `.env` local e em Secrets, mapeados para variáveis de ambiente só durante o job (`plan.md`).
  - O dashboard não recebe credenciais (`plan_gold.md`).
  - Se um segredo aparecer em arquivo, parar e avisar antes de commitar (`AGENTS.md`).
- **Medida:**
  - A busca automatizada por segredos em arquivos versionados não encontra nada (RNF-02).
  - Se essa busca roda hoje no repositório: **(hipótese)**, não verificado.

### C9 — Reconstruir silver e gold só a partir do raw

- **Fonte:** aluno ou avaliador.
- **Estímulo:** executar `python -m tcg_pipeline.cli rebuild --responsavel "<valor>"` com o raw disponível.
- **Artefato:** comando `rebuild`, silver nos caminhos do RF-11 e gold em `gold/group_id=24587/` (RF-10, RF-21).
- **Ambiente:** raw imutável presente; tabelas gold anteriores ausentes ou desatualizadas.
- **Resposta:**
  - Reconstrói a silver e a gold sem depender de tabelas gold anteriores.
  - Grava as seis tabelas gold em Parquet no lake e deriva o `gold.duckdb` local (RF-21, ADR-008).
- **Medida:**
  - `SHOW TABLES` no `gold.duckdb` lista `dim_acabamento`, `dim_colecao`, `dim_data`, `dim_produto`, `fato_cambio_diario` e `fato_preco_diario` (RF-21).
  - Cada tabela silver está no caminho do RF-11.
  - Tempo de reconstrução aceitável: **(hipótese)**, não definido.

### C10 — Um colega para de coletar

- **Fonte:** outro aluno da turma.
- **Estímulo:** a coleta da coleção dele é interrompida, deixando lacunas ou um fim de série antecipado na silver dele.
- **Artefato:** silvers das demais coleções, `turma.duckdb` e as perguntas 3, 4 por coleção e 5 (`specs/spec_turma.md`, ADR-009, ADR-010).
- **Ambiente:** a fase da turma do `rebuild` lista `silver/preco_diario/` no bucket, lê só as partições `data=` dentro da janela e só em modo leitura (RF-22, RF-24, RNF-06).
- **Resposta:**
  - A janela começa na primeira data da POR e vai até a maior data do universo; a coleção com menos de 2 datas na janela é excluída, com motivo, sem derrubar o `rebuild` (RF-23, ADR-009).
  - A exclusão aparece no dashboard como "excluída: motivo" (RF-32).
  - Se a listagem do bucket falhar por inteiro, o `rebuild` termina com código 3 e preserva a silver e a gold próprias e o `turma.duckdb` anterior (RF-25, RF-24).
- **Medida (`rebuild` real de 2026-12-11, `docs/evidencias/turma_rebuild_1.txt`):**
  - Universo de 13 coleções, das quais 9 incluídas (a POR e 8 coleções dos colegas) e 4 excluídas, todas por "menos de 2 datas na janela": TWM (23473), SSP (23651), DRI (24269) e MEG (24380).
  - O `rebuild` terminou com código de saída 0 e imprimiu o bloco "Turma gravada:" com as 3 chaves e a lista das 4 exclusões. Nenhuma coleção foi excluída por schema ou por moeda.
  - Fase da turma: 2,12 s, com 29 partições lidas.
  - Janela de 07 a 10/12/2026, segundo o aluno; a evidência mostra a silver da POR com `data=2026-12-07` a `data=2026-12-10`.
  - Três chaves gravadas em `gold/group_id=24587/turma/` (`docs/evidencias/turma_rebuild_1_chaves.txt`, 2026-12-11 03:50:41Z).
  - Há uma única medição do tempo; não há série de medições.

## 4. Riscos, pontos de sensibilidade e trade-offs

Cada item cita o ADR ou o RF de origem.

| ID | Tipo | Item | Origem |
|---|---|---|---|
| R1 | Risco | O agendador atrasa ou descarta execuções | RF-12, RNF-04, O-1 |
| R2 | Trade-off | Chave rotulada pela data de execução em UTC, com preço de D-1 | RNF-04, RF-12, O-1 |
| R3 | Trade-off | Exceção do raw imutável na correção da PTAX | ADR-003, ADR-005, RF-13, RF-04 |
| R4 | Trade-off | Gold derivada em DuckDB local contra leitura direta do lake | ADR-008, RF-14, RF-21 |
| R5 | Ponto de sensibilidade | Parâmetros da política de repetição são hipóteses | ADR-002, RF-12 |
| R6 | Ponto de sensibilidade | Classificação `carta` ou `selado` é hipótese | ADR-004, RF-06 |
| R7 | Ponto de sensibilidade | Acabamento fixado em D0 e nulos que zeram o agregado | ADR-006, RF-18, RF-19 |
| R8 | Trade-off | Conversão pela `cotacao_venda` | ADR-007, RF-15, RF-16 |
| R9 | Risco | Dependência das silvers dos colegas | ADR-008, ADR-009, ADR-010, RF-22, RF-23, RF-24, OBJ-03, OBJ-05 |
| R10 | Risco | Credencial compartilhada da turma | RNF-02, RNF-03, `AGENTS.md` |
| R11 | Ponto de sensibilidade | Perguntas da turma: janela curta, silver não auditada, rótulo D-1 e PTAX pendente | RF-15, RF-23, RF-24, RF-30, RF-32, ADR-009, ADR-010 |

### R1 — O agendador atrasa ou descarta execuções (RF-12, RNF-04, O-1)

- **Mitigado:**
  - A lacuna é preservada, sem interpolação (RF-05).
  - Execução manual disponível (README).
  - Execuções do mesmo grupo são serializadas (`plan.md`).
  - A repetição de coleta é segura, porque não duplica nem sobrescreve (RF-04).
- **Aberto:**
  - Uma execução perdida não é recuperável, porque o preço de um dia não coletado não existe no raw (RF-05).
  - O horário de execução observado (05h–07h UTC do dia seguinte, O-1) diverge do horário especificado (21h UTC, RF-12 e `plan.md`). A causa do atraso: **(hipótese)**, não investigada neste documento.
  - Alerta quando uma execução não ocorre: **(hipótese)**, não existe nos documentos.
  - Uso do arquivo histórico do TCGCSV para preencher dias perdidos: citado só como extensão opcional no enunciado ("Ir além"). **(hipótese)**, não adotado.

### R2 — Chave rotulada pela data de execução em UTC, com preço de D-1 (RNF-04, RF-12, O-1)

- **Trade-off:** manter a partição como a data de coleta preserva a imutabilidade e a rastreabilidade (RNF-04 proíbe deslocar ou rebatizar). Em contrapartida, a data na chave não é a data de mercado do preço.
- **Mitigado:**
  - A regra está documentada e o dashboard informa que cada data traz o preço da atualização do dia anterior (README e "Limites do dado").
  - A conversão cambial usa a PTAX da própria data da chave (RF-15).
- **Aberto:**
  - O RF-12 pede coleta após 20h UTC. As execuções observadas (O-1) ocorrem de madrugada, então a premissa do requisito não vale na prática, e o enunciado, o RF-12 e o horário do cron precisam ser reconciliados com a observação.
  - O preço do dia é comparado com a PTAX do dia da chave (D), embora o preço seja de D-1. Efeito sobre a decomposição carta/câmbio: **(hipótese)**, não quantificado.
  - O README registra que as coletas de 07/12 e 08/12 foram manuais, antes das 20h UTC, e que a atualização referente a 08/12 é lacuna.

### R3 — Exceção do raw imutável na correção da PTAX (ADR-003, ADR-005, RF-13, RF-04)

- **Trade-off:** a imutabilidade total deixaria PTAX vazia no raw para sempre. A exceção completa o dado, ao custo de permitir uma substituição na mesma chave.
- **Ponto de sensibilidade:** a regra depende de reconhecer o fechamento por prefixo (`Fechamento` e `Fechamento PTAX`, ADR-005). Se a fonte mudar o rótulo, a correção deixa de ser autorizada e a silver deixa de reconhecer o fechamento.
- **Mitigado:**
  - Chave única, condição `"value": []`, boletim de fechamento exigido, e hashes antigo e novo no log (ADR-003).
  - O raw conserva a resposta original da fonte, e só a silver normaliza o rótulo (ADR-005).
- **Aberto:**
  - O conteúdo antigo da chave deixa de existir no raw, e só o hash fica no log. Guardar o objeto antigo (versionamento do bucket): **(hipótese)**, não previsto.
  - Até a correção e o novo rebuild, a gold converte esse dia com o fechamento anterior (RF-15). Detecção automática de PTAX vazia: **(hipótese)**, não prevista.
  - A correção é manual (`fix-ptax`).

### R4 — Gold derivada em DuckDB local contra leitura direta do lake (ADR-008, RF-14, RF-21)

- **Trade-off:** o enunciado prevê o DuckDB lendo o Parquet no lake pela extensão `httpfs`. A implementação lê a silver com boto3 e PyArrow, grava as seis tabelas em Parquet em `gold/group_id=24587/` e deriva um `gold.duckdb` local, que o dashboard lê só para leitura (ADR-008, "Desvio em relação ao enunciado").
  - Ganho: o dashboard não recebe credenciais do lake (`plan_gold.md`) e a reconstrução é um comando só.
  - Custo: o dashboard depende de rodar o rebuild antes.
- **Mitigado:**
  - Os Parquets no lake são a fonte, e o `gold.duckdb` é derivado deles (RF-14, `plan_gold.md`).
  - O banco local abre em modo somente leitura.
  - O dashboard mostra mensagem orientando o rebuild quando o banco não existe (`plan_gold.md`).
- **Aberto:**
  - Um `gold.duckdb` desatualizado mostra dado antigo sem aviso. Verificação de defasagem: **(hipótese)**, não prevista.
  - O arquivo local não é compartilhável pela turma.
  - O desvio em relação ao enunciado (`httpfs`) está registrado, mas depende de aceitação do professor **(hipótese)**.

### R5 — Parâmetros da política de repetição são hipóteses (ADR-002, RF-12)

- **Sensibilidade:** três tentativas, esperas de 2 e 4 s e timeout de 30 s foram fixados como hipóteses iniciais (ADR-002). Um 503 mais longo que 6 s esgota as tentativas.
- **Mitigado:** falha de uma chave não interrompe as demais; a retomada não sobrescreve (ADR-002, RF-04).
- **Aberto:** os valores não foram validados com evidência operacional (o ADR prevê essa revisão), e não há reexecução automática depois das três tentativas **(hipótese)**.

### R6 — Classificação `carta` ou `selado` é hipótese (ADR-004, RF-06)

- **Sensibilidade:** `selado` só quando faltam `Rarity` e `Number`. No raw de 07/12 isso deu 132 cartas e 24 selados (ADR-004). A regra alimenta o OBJ-02 (selados contra avulsas) e o OBJ-04, que exclui selados.
- **Mitigado:** a regra evita classificar Code Cards e promocionais como selados (ADR-004).
- **Aberto:** o status do ADR-004 continua "Hipótese". Há dados sem `Rarity` (24 produtos) que ficam fora dos cálculos por raridade (`spec_gold.md`), e outras coleções ou novos tipos de produto podem invalidar a regra.

### R7 — Acabamento fixado em D0 e nulos que zeram o agregado (ADR-006, RF-18, RF-19)

- **Sensibilidade:**
  - O índice dos selados e das cartas, e a participação por raridade, dependem de fixar um acabamento por produto em D0. Produto sem preço em D0 fica fora da coorte (ADR-006).
  - Se um produto da coorte estiver sem preço em um dia posterior, o agregado daquele dia fica nulo (RF-18, RF-19). Uma lacuna em um único produto apaga o ponto do gráfico.
- **Mitigado:** a regra é determinística (menor acabamento em empate), não usa dados futuros e não altera silver nem raw (ADR-006).
- **Aberto:**
  - O ADR-006 está como "Proposta para revisão".
  - O corte de raridades "Double Rare em diante", a categoria de selado e a série da coleção são hipóteses em `spec_gold.md`.
  - O README informa que quatro selados ficaram fora da coorte da pergunta 2 por não terem preço em D0.

### R8 — Conversão pela `cotacao_venda` (ADR-007, RF-15, RF-16)

- **Trade-off:** o exemplo do enunciado multiplica o preço em dólar pela `cotacao_venda`, e quem compra carta compra dólar pela cotação de venda (ADR-007). A carteira, fora desta entrega, usa a venda na compra e a compra na venda (ADR-007).
- **Mitigado:** a cotação aplicada e a data do boletim ficam no fato, e a decomposição reconcilia a variação total (RF-14, RF-16).
- **Aberto:** o uso de `cotacao_venda` consta como proposta em `spec_gold.md`, embora o ADR-007 esteja "Aceito"; a revisão final é do aluno. A PTAX é referência interbancária, então o valor em reais é aproximação (enunciado, "Limites do dado").

### R9 — Dependência das silvers dos colegas (ADR-008, ADR-009, ADR-010, RF-22, RF-23, RF-24, OBJ-03, OBJ-05)

- **Risco:** as perguntas 3, 4 por coleção e 5 dependem da silver de todas as coleções do universo, que o `rebuild` lê em cada execução (ADR-009, ADR-010). O resultado muda a cada `rebuild`, conforme o bucket (ADR-009).
- **Materializado:** no `rebuild` real de 2026-12-11, 4 das 13 coleções do universo (TWM, SSP, DRI e MEG) ficaram fora por terem menos de 2 datas na janela (`docs/evidencias/turma_rebuild_1.txt`). Ficaram 9 incluídas, com a POR.
- **Mitigado:** a regra de janela e de exclusão com motivo está especificada e testada (RF-23); a leitura é só de listagem e `get_object`, e a escrita só sob `gold/group_id=24587/turma/` (RNF-06, ADR-010); a falha total do bucket termina com código 3 e preserva as saídas (RF-25). No rebuild real, a fase da turma levou 2,12 s para 29 partições.
- **Aberto:**
  - O contrato comum garante nomes e tipos, mas não garante cobertura de datas igual entre coleções. Os 4 casos acima são exemplo observado.
  - A silver dos colegas não é auditada (ver R11).
  - O tempo da fase da turma foi medido uma vez. Como ele cresce com mais coleções ou mais datas: **(hipótese)**, não medido.

### R10 — Credencial compartilhada da turma (RNF-02, RNF-03, `AGENTS.md`)

- **Risco:** `AGENTS.md` cita a chave do RustFS da turma, ou seja, uma credencial compartilhada.
- **Mitigado:** segredos só no `.env` ignorado e em Secrets; nada em código, docs, logs ou testes (RNF-02); o dashboard não recebe credenciais (`plan_gold.md`).
- **Aberto:** a restrição de gravar só sob `group_id=24587` consta como regra do projeto (RNF-03, `plan.md`). Se ela é imposta por política do servidor ou só pelo código: **(hipótese)**, não verificado. Rotação da chave compartilhada: **(hipótese)**, fora do controle do projeto.

### R11 — Perguntas da turma: janela curta, silver não auditada, rótulo D-1 e PTAX pendente (RF-15, RF-23, RF-24, RF-30, RF-32, ADR-009, ADR-010)

- **Ponto de sensibilidade:** o resultado das perguntas 3, 4 por coleção e 5 depende de quatro condições do dado.
- **Janela curta (RF-23, RF-30):**
  - A janela vai de 07 a 10/12/2026 (informada pelo aluno), no máximo 4 datas de calendário. Por construção, uma carta tem no máximo 4 observações e 3 retornos diários na pergunta 5.
  - A pergunta 5 exige 3 observações e 2 retornos diários (RF-30), então uma coleção com só 2 datas na janela não tem cartas nessa pergunta. A volatilidade vem de poucos retornos, e o dashboard avisa isso (RF-32).
  - Quantas cartas e coleções passaram nos filtros no rebuild real: não registrado na evidência.
- **Silver não auditada (RF-24, ADR-010):**
  - O leitor confere só nomes e tipos das colunas do contrato e a moeda `USD`; os preços são usados como foram publicados (RF-24; `specs/spec_turma.md`, "Fora de escopo").
  - No rebuild real não houve exclusão por schema nem por moeda; as 4 exclusões foram por datas (`turma_rebuild_1.txt`).
  - Um preço errado, mas com schema válido, entra nas perguntas sem ser detectado: pela regra do leitor (RF-24). Se ocorreu: não verificado.
- **Rótulo de data D-1 (RF-32, ADR-009):**
  - O rótulo de data de cada coleção é aceito como está (RF-32). Na POR, o preço de `data=D` é o da atualização de D-1 (O-1, R2).
  - Se as demais coleções usam o mesmo rótulo ou outro: **(hipótese)**, não medido. Se diferem, a comparação no mesmo `data=D` mistura preços de dias diferentes.
- **`fix-ptax` pendente do dia (RF-13, RF-15, RF-26):**
  - O aluno informou, em 2026-12-11, que o `fix-ptax` do dia estava pendente; esse estado não está registrado em arquivo de evidência.
  - Enquanto a PTAX do dia está vazia, o ASOF usa o último fechamento anterior (RF-15, C2), para a POR e para todas as coleções da turma, porque a PTAX é uma só (RF-26). Os valores em reais e os índices do último dia usam essa cotação anterior.
  - Depois do `fix-ptax` e de um novo `rebuild`, esses valores passam a usar a PTAX do próprio dia (RF-13, RF-15). O tamanho da diferença: não medido.

## 5. Resumo do que fica aberto

1. O horário real de execução (O-1) diverge do especificado (RF-12). É preciso decidir entre ajustar o cron e a especificação, ou documentar apenas a regra de rotulagem (R1, R2).
2. Não há detecção nem alerta para execução perdida ou PTAX vazia (R1, R3).
3. O `gold.duckdb` pode ficar desatualizado em relação ao lake (R4).
4. Os ADR-002, ADR-004 e ADR-006 e as hipóteses de `spec_gold.md` dependem de revisão do aluno antes de virarem regra (R5, R6, R7).
5. A cobertura de datas das silvers dos colegas é desigual: 4 de 13 coleções ficaram fora da janela no rebuild real (R9).
6. O `fix-ptax` do dia estava pendente em 2026-12-11, segundo o aluno; os valores em reais do último dia usam a PTAX anterior até a correção e um novo `rebuild` (R11).
7. A silver dos colegas não é auditada, e o rótulo de data de cada coleção não foi conferido (R11).

## 6. Hipóteses deste documento

- As prioridades da árvore de utilidade.
- Tudo o que está marcado como **(hipótese)** nos cenários C1 a C10 e nos riscos R1 a R10.
- O que o aluno informou em 2026-12-11 e não está em arquivo de evidência: a janela de 07 a 10/12, a contagem de 9 coleções incluídas e a pendência do `fix-ptax` do dia.
- A leitura de que as execuções de 05h–07h UTC do dia X+1 gravam `data=X+1` com preço da atualização de X. Ela decorre da observação O-1 e de RNF-04, mas a data efetiva das chaves dessas execuções não foi conferida nos objetos.
