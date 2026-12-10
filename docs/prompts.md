# Histórico de prompts CREATE

> RASCUNHO para revisão do aluno. Este arquivo foi montado a partir da conversa
> com o Claude (chat). Só o aluno sabe o que realmente enviou ao agente: confira
> cada etapa, corrija onde o texto enviado foi diferente e apague as linhas
> "Conferir:" e os marcadores [CONFIRMAR] quando terminar.

## Como este histórico foi produzido

- Os prompts foram redigidos com apoio do Claude (chat) e colados no agente de
  código. Até a etapa 37 o agente foi o GitHub Copilot no Codespace (os commits
  dele trazem o trailer Co-authored-by: Copilot). A partir da etapa 38 foi o
  Claude Code no VS Code local, porque os créditos do Copilot acabaram.
  [CONFIRMAR: etapa exata da troca]
- Os prompts CREATE longos estão transcritos. Os prompts de implementação
  seguem o "Modelo de implementação" abaixo, trocando T-xx e acrescentando os
  ajustes listados em cada etapa. Os pedidos curtos de ajuste estão resumidos e
  marcados como "resumo".
- Para achar o commit de cada tarefa: git log --oneline --grep "T-03".
- Correções posteriores aparecem como etapas próprias, porque foram prompts
  separados.

## Modelo de implementação (usado nas etapas de código)

```
[C] Personagem
Você é um engenheiro de dados que implementa uma tarefa por vez, seguindo a
spec. Você não altera spec nem plano e não implementa outras tarefas.

[R] Pedido
Implemente a tarefa T-xx de specs/tasks.md, escrevendo primeiro o teste e
depois o código, e rode o critério "Pronto quando" da tarefa.

[E] Exemplos
Mensagem de commit esperada: tipo(T-xx): descrição [RF-yy]

[A] Ajustes
- (ajustes específicos de cada etapa, listados abaixo)
- Não apague nem renomeie arquivos existentes.
- Não faça commit.

[T] Tipo de saída
Apenas os arquivos da tarefa e o resultado do pytest.

[E] Extras
Leia AGENTS.md, specs/spec.md, specs/plan.md e specs/tasks.md antes de
começar. Se faltar informação, pergunte. Pare ao final.
```

## 0. Regras do agente (AGENTS.md)

Prompt enviado: nenhum prompt CREATE. O AGENTS.md foi escrito a partir de um
texto redigido no chat com o Claude e commitado pelo aluno.
Resultado: AGENTS.md
Conferir: se foi assim que aconteceu.

## 1. Persona

Prompt enviado:
```
[C] Personagem
Você é um analista de produto de dados. Nesta etapa você descreve a pessoa
que vai usar o sistema; você não escreve requisitos, não escolhe tecnologia
e não escreve código.

[R] Pedido
Escreva docs/00_persona.md com a persona do projeto "Cartas Pokémon como
ativo de coleção": um colecionador brasileiro que compra cartas avulsas e
produtos selados do Pokémon TCG para guardar e quer saber onde o dinheiro
dele rende mais. A coleção de estudo é BLK, SV: Black Bolt (groupId 24325).

O documento precisa responder:
1. Quem é a persona (perfil, contexto, nome fictício).
2. Que decisão ela toma e quanto dinheiro está em jogo.
3. Com que frequência consulta preços.
4. O que a impede hoje de decidir com dado.
5. Que perguntas ela quer responder (as cinco do projeto, em linguagem dela).
6. O que ela NÃO espera do sistema.

[E] Exemplos
Formato esperado de um item da seção 4 (o que impede hoje):
- "Vê só o preço de hoje no marketplace; sem histórico, não sabe se uma
  carta está subindo ou caindo." (origem: hipótese)

[A] Ajustes
- Todo número ou fato sem fonte é marcado como "(hipótese)".
- Preços chegam em dólar e a persona mede o patrimônio em reais: a persona
  precisa entender se o ganho veio da carta ou do câmbio.
- A persona consulta preços uma vez por dia.
- Não prometa previsão de preço nem recomendação de compra: o sistema só
  mostra evidência do que aconteceu no período.
- Não cite nenhuma credencial, chave ou endereço de servidor.

[T] Tipo de saída
Somente docs/00_persona.md, em Markdown, até uma página.

[E] Extras
Leia AGENTS.md antes de escrever. Se faltar informação para algum item,
pergunte antes de inventar. Pare ao final.
```
Resultado: docs/00_persona.md
Ajustes pedidos depois: [CONFIRMAR]
Troca de coleção: a coleção foi trocada de BLK (24325) para POR, ME03: Perfect
Order (24587) por substituição de texto nos arquivos (sed), porque a BLK já
estava em uso. Os prompts desta etapa foram enviados com a BLK.

## 2. Objetivos de negócio

Prompt enviado:
```
[C] Personagem
Você é um analista de negócios de dados. Nesta etapa você transforma a
persona em objetivos de negócio; você não escreve requisitos técnicos, não
escolhe tecnologia e não escreve código.

[R] Pedido
Escreva docs/01_objetivos_negocio.md com os objetivos de negócio do projeto
"Cartas Pokémon como ativo de coleção", a partir de docs/00_persona.md.
Crie um objetivo para cada uma das cinco perguntas da persona, com ID
(OBJ-01 a OBJ-05). Cada objetivo tem: a decisão que ele apoia, a evidência
que o sistema precisa mostrar e um critério de sucesso que se possa
verificar olhando o resultado.

[E] Exemplos
Formato esperado de um objetivo:
- OBJ-01: Mostrar, para cada carta, quanto da variação em reais veio do
  preço em dólar e quanto veio do câmbio no período acompanhado.
  Decisão apoiada: ... Evidência: ... Critério de sucesso: ...

[A] Ajustes
- Preserve o vocabulário e as cinco perguntas da persona; não crie perguntas
  novas.
- Todo número ou fato sem fonte é marcado como "(hipótese)".
- Os valores são sempre em reais, com os valores em dólar disponíveis para
  consulta.
- Sem previsão de preço e sem recomendação de compra ou venda.
- Nada de tecnologia, ferramentas ou nomes de tabelas.
- Nenhuma credencial, chave ou endereço de servidor.

[T] Tipo de saída
Somente docs/01_objetivos_negocio.md, em Markdown, até uma página e meia.

[E] Extras
Leia AGENTS.md e docs/00_persona.md antes de escrever. Se faltar informação,
pergunte antes de inventar. Pare ao final.
```
Resultado: docs/01_objetivos_negocio.md
Ajustes pedidos depois: nenhum

## 3. Especificação (spec)

Passo manual anterior: o aluno criou docs/enunciado.md copiando da página do
projeto só as seções técnicas (fontes de dados, árvore de chaves do lake,
regras do bruto e contrato da silver), sem usuário, senha nem endereço do
servidor.

Prompt enviado:
```
[C] Personagem
Você é um engenheiro de requisitos de dados. Nesta etapa você escreve
requisitos; não escreve código nem escolhe tecnologia.

[R] Pedido
Escreva specs/spec.md com os requisitos funcionais (RF-01, RF-02...) e não
funcionais (RNF-01...) do pipeline de coleta, armazenamento bruto e camada
silver da coleção POR (groupId 24587). Cada requisito tem: ID, descrição,
origem (OBJ-xx ou docs/enunciado.md) e um critério Dado/Quando/Então que se
possa verificar por um comando ou inspeção.

[E] Exemplos
- RF-01: A coleta diária grava a resposta original de cada fonte, sem
  alteração, na camada bruta, com chave particionada por coleção e data.
  Origem: docs/enunciado.md. Dado que a coleta rodou no dia D, Quando eu
  listar a chave do dia D, Então existe um objeto por fonte.

[A] Ajustes
- Não invente números: use só os de docs/enunciado.md ou marque "(hipótese)".
- Cobrir: fontes (preços, PTAX, CDI), regras de coleta educada (identificação,
  pausa entre chamadas, repetição), gravação sem sobrescrever, tratamento de
  dia sem coleta (lacuna, nunca dado inventado), contrato da silver e
  proibição de segredos no repositório.
- Cada RF deve apontar para pelo menos um OBJ-xx quando fizer sentido.
- Não cite nenhuma credencial, chave ou endereço de servidor.

[T] Tipo de saída
Somente specs/spec.md, em Markdown, até duas páginas.

[E] Extras
Leia AGENTS.md, docs/00_persona.md, docs/01_objetivos_negocio.md e
docs/enunciado.md antes de escrever. Se faltar informação, pergunte antes de
inventar. Pare ao final.
```
Resultado: specs/spec.md (RF-01 a RF-08, RNF-01 e RNF-02)
Conferir: se o texto enviado dizia POR/24587 (troca feita pelo aluno).

## 4. Ajuste da spec (RF-09 a RF-12)

Prompt enviado (resumo): ajustar specs/spec.md sem mudar IDs: RF-09 (quarentena
com motivo e contagem no log), RF-10 (silver e gold reconstruíveis com um
comando), RF-11 (caminhos das tabelas da silver), RF-12 (coleta uma vez por dia
depois das 20h UTC, com repetição e espera crescente), RNF-03 (escrita só no
prefixo group_id=24587); no RF-01, o CDI é consultado numa janela de dias;
nos RF-03 e RF-04, trocar "a inspeção confirma" por verificações com comando.
Resultado: specs/spec.md atualizado
Conferir: texto real enviado.

## 5. Plano técnico

Prompt enviado:
```
[C] Personagem
Você é um arquiteto de dados. Nesta etapa você escolhe tecnologias e define
a estrutura do projeto; você não escreve código de implementação.

[R] Pedido
Escreva specs/plan.md com o plano técnico para implementar os requisitos de
specs/spec.md (coleta, raw e silver) da coleção POR (groupId 24587):
1. Tecnologias e bibliotecas, com uma linha de justificativa cada (Python no
   .venv já existente, boto3 para o lake S3, requests, Pydantic, geração de
   Parquet, pytest).
2. Estrutura de pastas do repositório (código em src/, testes em tests/).
3. Fluxo da coleta diária, passo a passo, e como ela evita sobrescrever o raw.
4. Como o job roda todo dia depois das 20h UTC (GitHub Actions) e como as
   credenciais chegam a ele sem entrar no repositório.
5. Decisões que merecem ADR, com título (por exemplo: guardar ou não o
   groups.json no raw para preencher a tabela colecao).
6. Ordem de entrega: primeiro o coletor que grava o raw, depois a silver.

[E] Exemplos
Formato de uma decisão: "Biblioteca X. Motivo: ... Alternativa descartada: ...".

[A] Ajustes
- Cada decisão aponta para os RF e RNF que atende.
- Não invente números: use só specs/spec.md e docs/enunciado.md.
- Plano enxuto: o prazo do projeto é curto; priorize o que a spec exige.
- Nenhuma credencial, chave ou endereço de servidor.

[T] Tipo de saída
Somente specs/plan.md, em Markdown, até duas páginas.

[E] Extras
Leia AGENTS.md, specs/spec.md e docs/enunciado.md antes de escrever. Se
faltar informação, pergunte antes de inventar. Pare ao final.
```
Resultado: specs/plan.md

## 6. Tarefas

Prompt enviado:
```
[C] Personagem
Você é um gerente técnico de projeto de dados. Nesta etapa você quebra o
plano em tarefas; você não escreve código.

[R] Pedido
Escreva specs/tasks.md com tarefas pequenas, numeradas T-01, T-02..., a
partir de specs/plan.md e specs/spec.md. Cada tarefa tem: ID, descrição de
uma frase, RF ou RNF que atende, arquivo(s) que cria ou altera e um critério
de pronto verificável por comando.

[E] Exemplos
- T-03: Gravar um objeto no raw recusando sobrescrita. Atende: RF-04.
  Arquivos: src/raw_writer.py, tests/test_raw_writer.py.
  Pronto quando: pytest tests/test_raw_writer.py passa e a segunda gravação
  na mesma chave não altera o objeto.

[A] Ajustes
- Ordem: as tarefas do coletor e do raw vêm primeiro (RF-01 a RF-05, RF-12),
  depois a silver (RF-06 a RF-09), depois reconstrução (RF-10) e testes.
- Uma tarefa por commit; use o formato "tipo(T-xx): descrição [RF-yy]".
- Inclua uma tarefa para configurar o agendamento e os secrets do job.
- Não invente números nem tecnologia fora de specs/plan.md.

[T] Tipo de saída
Somente specs/tasks.md, em Markdown, até duas páginas.

[E] Extras
Leia AGENTS.md, specs/spec.md e specs/plan.md antes de escrever. Pare ao
final.
```
Resultado: specs/tasks.md (T-01 a T-11)

## 7. T-06: ADR da origem da coleção e correção da chave do groups.json

Prompt enviado: modelo de implementação com T-06.
Resultado: ADR-001 (origem da coleção). Primeira versão gravava o groups.json em
raw/tcgplayer/groups/data=.../, fora do prefixo da coleção.
Ajuste (resumo): corrigir a chave para
raw/tcgplayer/group_id=24587/data=AAAA-MM-DD/groups.json no ADR, incluir
groups.json no RF-01 e no RF-03 da spec, na T-01 e nos passos 2 e 4 do plano,
sem mudar IDs.

## 8. T-03: gravador do raw

Modelo de implementação com T-03. Ajustes específicos:
- guardar o corpo original em bytes, sem json.loads nem json.dumps;
- antes de gravar, verificar se a chave existe; se existir, não sobrescrever nem
  apagar e comparar ETag ou hash com o conteúdo novo;
- gravar só em chaves com group_id=24587 e recusar qualquer outro prefixo;
- testes sem rede e sem credenciais reais (cliente S3 simulado);
- criar requirements.txt com boto3, requests, pydantic, pyarrow,
  python-dotenv e pytest.
Extras: ler também specs/adr/001-origem-da-colecao.md.

## 9. T-01: cliente TCGCSV

Modelo de implementação com T-01. Ajustes específicos:
- endpoints groups, products e prices do TCGCSV para groupId=24587 (categoria 3);
- User-Agent próprio, pausa de pelo menos 100 ms entre chamadas e timeout;
- devolver response.content em bytes; erro HTTP levanta exceção só com o status;
- contagem de requisições do dia para respeitar o limite da spec;
- testes com requests simulado, sem rede.

## 10. T-02: clientes PTAX e CDI

Modelo de implementação com T-02. Ajustes específicos:
- PTAX: CotacaoMoedaDia para USD, data no formato MM-DD-AAAA, resposta completa
  com todos os boletins;
- CDI: série 12 do SGS numa janela de dias (DD/MM/AAAA);
- dia sem boletim devolve os bytes mesmo assim, sem erro;
- bytes originais, timeout, erro HTTP só com o status; testes sem rede.

## 11. T-04: orquestração e repetição

Modelo de implementação com T-04. Ajustes específicos:
- comando python -m tcg_pipeline.cli collect [--date AAAA-MM-DD] [--dry-run];
- carregar o .env com python-dotenv por caminho explícito;
- buscar groups, products e prices, a PTAX da data e o CDI dos 10 dias até a
  data; gravar cada resposta em bytes com put_raw_immutable;
- repetição com espera crescente (3 tentativas; hipótese registrada no
  ADR-002); conflito do raw vira aviso e a coleta continua; falha de uma fonte
  não impede as outras, mas o comando termina com código diferente de zero;
- --dry-run imprime só chaves e tamanhos; logs sem credenciais.
[CONFIRMAR: esperas realmente usadas, conforme o ADR-002]

## 12. T-05: workflow no GitHub Actions

Modelo de implementação com T-05. Ajustes específicos:
- gatilhos: cron "0 21 * * *" (UTC) e workflow_dispatch;
- Python 3.12 fixado, pip install -r requirements.txt, PYTHONPATH=src;
- os cinco S3_* vêm de secrets do repositório com os mesmos nomes, só no passo
  da coleta; concurrency sem cancelar; permissions contents: read;
- nada de credencial em arquivo, sem set -x.

## 13. RF-13 e ADR-003: correção de PTAX vazia

Prompt enviado (resumo): estender spec e plano, sem mudar IDs: RF-13 permite
corrigir só raw/bcb_ptax/group_id=24587/data=<data>/cotacao.json quando o
objeto existente tem "value" vazio e a nova resposta tem boletins, registrando
os hashes antigo e novo no log; ADR-003 com o motivo (coleta antes do boletim) e
a base na regra do projeto; T-12 em tasks.md. O AGENTS.md foi alinhado com a
exceção estrita.

## 14. T-12: comando fix-ptax

Modelo de implementação com T-12. Ajustes específicos: comando
python -m tcg_pipeline.cli fix-ptax --date AAAA-MM-DD; só pode substituir a
chave autorizada pelo RF-13; registrar os hashes; teste sem rede; não alterar
o raw.py além do necessário para a exceção.

## 15. Ajuste: exigir boletim de fechamento (RF-13)

Prompt enviado (resumo): a nova resposta só substitui o objeto vazio se tiver
um boletim de fechamento (tipoBoletim); respostas só com abertura e
intermediários não corrigem nada; o CLI informa o resultado (corrigido, sem
fechamento ainda, objeto não vazio ou ausente) e o log com os hashes aparece em
nível INFO. Teste que falha primeiro. Atualizar spec, ADR-003 e AGENTS.md.

## 16. T-07: modelos Pydantic da silver

Modelo de implementação com T-07. Ajustes específicos: um modelo por tabela
(colecao, produto, preco_diario, cambio_diario, cdi_diario) com nomes e tipos do
contrato em docs/enunciado.md; preço ausente é None, nunca zero; tipo_produto só
"carta" ou "selado"; testes com registros válidos, tipos errados, campos
faltando e preço nulo.
Ajuste (resumo): em Produto, raridade e numero passam a aceitar None (24 dos
156 produtos de 07/12 eram selados sem Rarity); testes com selado sem raridade
e preço inteiro aceito como float.

## 17. T-08: quarentena

Modelo de implementação com T-08. Ajustes específicos: função que valida um
registro com o modelo e envia o inválido a quarentena/<tabela>/group_id=24587/
data=<data>/ com o registro original e o motivo, sem sobrescrever (nome único
por hash) e com a contagem de rejeições por tabela no log; testes com S3
simulado.

## 18. Tipo de produto (ADR-004) e T-09: transformação raw para silver

T-09: modelo de implementação com T-09. Ajustes específicos: produtos a partir
de products.json (Rarity e Number de extendedData, None se ausentes); preços a
partir de prices.json, um registro por produto e acabamento, None se nulos,
moeda USD, fonte tcgcsv, chave_raw; câmbio só do boletim de fechamento; CDI com
valor convertido para float e data DD/MM/AAAA para data; coleção a partir do
groups.json; caminhos de saída conforme docs/enunciado.md; ler só do raw.
Ajuste do tipo de produto (resumo): selado = sem Rarity e sem Number; carta =
qualquer outro caso (inclui Code Cards); teste que falha primeiro; ADR-004 com
a regra como hipótese e os dados reais de 07/12 (156 produtos, 24 sem Rarity,
32 sem Number).

## 19. Boletim "Fechamento PTAX" (ADR-005)

Prompt enviado (resumo): a API do Banco Central devolve tipoBoletim
"Fechamento PTAX"; a silver usa o boletim cujo valor começa com "Fechamento" e
grava boletim "Fechamento" (contrato da turma); ADR-005; atualizar RF-08, RF-13,
ADR-003 e AGENTS.md; salvar a resposta real de 12-07-2026 em tests/fixtures/;
testes que falham primeiro em test_raw.py e test_silver.py; corrigir raw.py e
silver.py sem alterar models.py.

## 20. T-10: comando rebuild

Modelo de implementação com T-10. Ajustes específicos: python -m
tcg_pipeline.cli rebuild --responsavel "<nome>" carrega o .env, chama
build_silver e imprime as chaves gravadas e a contagem de rejeições; teste com
S3 simulado; não alterar silver.py.

## 21. Especificação da gold e do dashboard

Prompt enviado (resumo da estrutura CREATE): engenheiro de requisitos; escrever
specs/spec_gold.md com os requisitos da gold (esquema estrela no DuckDB) e do
dashboard para as perguntas 1, 2 e 4, em reais com chave para dólar, continuando
a numeração a partir do último RF e RNF; cada requisito com ID, descrição,
origem e critério Dado/Quando/Então verificável por comando; perguntas 3 e 5 e
carteira fora; sem inventar números.
Ajustes posteriores (resumo): (a) reconciliar com docs/enunciado.md:
dimensões completas, fato_cambio_diario sem colunas duplicadas, preço em reais
nulo quando o preço em dólar é nulo, definição de D0, raridades de "Double Rare
em diante", regra de um acabamento por carta; (b) gold em Parquet no lake,
dim_data e dim_colecao completas, RF-21 com --responsavel, RNF-05 como escopo
desta entrega, ADR-006; (c) decomposição percentual no RF-16 com exemplo
numérico, RF-17 só cartas, RF-19 só cartas, hipótese para preço nulo no RF-18,
RNF-04 sobre a data da partição.
Resultado: specs/spec_gold.md (RF-14 a RF-21, RNF-04 e RNF-05) e ADR-006.

## 22. Plano da gold

Prompt enviado (resumo da estrutura CREATE): arquiteto de dados; escrever
specs/plan_gold.md com dependências novas (duckdb, streamlit), estrutura de
arquivos, fluxo do rebuild estendido, como o dashboard lê os dados e recebe
credenciais, ADRs a registrar e ordem de entrega; plano enxuto até 12/12.
Resultado: specs/plan_gold.md

## 23. Tarefas da gold

Prompt enviado (resumo da estrutura CREATE): gerente técnico; escrever
specs/tasks_gold.md com tarefas a partir de T-13, cada uma com RF/RNF, arquivos
e critério de pronto por comando; uma consulta por pergunta; tarefas para README
e conferência final de segredos; testes sem rede.
Resultado: specs/tasks_gold.md (T-13 a T-24)

## 24. T-13: dependências

Prompt enviado (resumo): acrescentar duckdb, streamlit e plotly ao
requirements.txt sem apagar linhas, instalar e rodar o import de verificação.

## 25. T-14: ADR-007, conversão com cotação de venda

Prompt enviado (resumo): criar o ADR-007 com Decisão, Alternativas e
Consequências, citando RF-15 e RF-16: converter com a cotacao_venda da última
PTAX de fechamento com data menor ou igual à do preço (ASOF), registrando
cotacao_aplicada e data_ptax.

## 26. T-15: tabelas gold e conversão

Modelo de implementação com T-15. Ajustes específicos: seis tabelas com os
grãos da spec; conversão ASOF com cotacao_venda; sem PTAX anterior ou com preço
nulo o valor em reais é nulo; testes com silver sintética (dia útil, sábado,
preço nulo); não alterar silver.py, raw.py, models.py nem quarantine.py.

## 27. Refatoração com ASOF JOIN do DuckDB

Prompt enviado (resumo): refatorar a conversão para usar o ASOF JOIN do DuckDB
com a mesma regra, escrevendo primeiro um teste que compara com a
implementação anterior (dia útil, sábado, feriado, sem PTAX anterior, preço
nulo).

## 28. T-16: Parquet da gold e DuckDB local

Modelo de implementação com T-16. Ajustes específicos: gravar as seis tabelas
em gold/group_id=24587/<tabela>.parquet; derivar o gold.duckdb local desses
Parquets; arquivos temporários removidos com try/finally; S3 simulado.

## 29. T-17: rebuild estendido

Prompt enviado (resumo): estender rebuild para chamar a silver e depois a gold
(persist_gold), imprimindo as chaves gravadas, sem depender de gold anterior;
teste com S3 simulado verificando a ordem.

## 30. T-18: pergunta 1

Modelo de implementação com T-18. Ajustes específicos: src/tcg_pipeline/queries/
pergunta_1.sql carregada por caminho relativo ao módulo; D0 e último dia; só
cartas, sem Code Card, acima de US$ 1 em D0; dez maiores altas e baixas com
decomposição em reais e percentual; teste US$100→110 com PTAX 5,00→5,25 dando
10%, 5% e 0,5%.

## 31. T-19: pergunta 2

Modelo de implementação com T-19. Ajustes específicos: acabamento por carta
fixado em D0 (ADR-006); índice base 100 da média dos selados e da soma das
cartas Double Rare ou superior; cada carta uma vez; preço nulo conforme a
hipótese do RF-18.

## 32. T-20: pergunta 4

Modelo de implementação com T-20. Ajustes específicos: participação por
raridade somando 100%; quantidade mínima de cartas para 80% do valor; só
cartas, sem Code Card; preço nulo fora do total.

## 33. T-21: dashboard

Modelo de implementação com T-21. Ajustes específicos: dashboard/app.py só com
interface e funções puras em src/tcg_pipeline/dashboard_data.py; gold.duckdb em
somente leitura; BRL por padrão e seletor USD; rankings com imagem e link,
gráficos Plotly das perguntas 2 e 4; seção "Limites do dado"; perguntas 3 e 5 e
carteira fora.

## 34. Dashboard: período, filtros e origem do dado

Prompt enviado (resumo): mostrar o período e os filtros de cada pergunta e, no
ranking, um expander "Origem do dado" com a chave raw dos preços inicial e
final.

## 35. T-23: README

Prompt enviado (resumo): escrever o README para ir de um clone limpo ao
dashboard: visão geral, instalação, configuração sem valores, comandos na
ordem, agendamento e secrets, lacunas e limites, escopo.

## 36. Tipos da silver conforme o contrato

Prompt enviado (resumo): group_id e product_id passam a int32 (INTEGER no
contrato) nos schemas da silver, com um teste que compara nome e tipo de cada
coluna com o contrato.

## 37. T-25 e T-26: testes com Testcontainers e VCR

Prompt enviado (resumo): primeiro, tarefas T-25 e T-26 em specs/tasks_gold.md;
depois, implementação: teste do gravador do raw contra um MinIO real com
Testcontainers e teste do cliente TCGCSV com VCR e cassette. Ajustes: o teste
do MinIO é pulado se a imagem não puder ser iniciada; as credenciais do
container são geradas em tempo de execução.
Observação: a imagem oficial do MinIO não estava acessível neste ambiente; foi
usada uma imagem alternativa [CONFIRMAR qual].

## 38. Troca de agente

A partir daqui o agente é o Claude Code no VS Code local (créditos do Copilot
esgotados). Foi necessário recriar o ambiente: .env na raiz do projeto e .venv
próprio, porque o pacote estava instalado a partir de outra pasta.
[CONFIRMAR: data e etapa]

## 39. Mover os ADRs para docs/adr

Prompt enviado (resumo): mover specs/adr para docs/adr com git mv e atualizar
as referências nos documentos. Em seguida, corrigir o nome do ADR-007 citado em
specs/tasks_gold.md.

## 40. Enunciado completo e ADR-008

Prompt enviado (resumo): completar docs/enunciado.md com as seções de
lakehouse, conversão para reais, as cinco perguntas, o desafio da carteira e os
limites do dado, sem credenciais; criar o ADR-008 (esquema estrela da gold) e
ajustá-lo para citar as seções do enunciado, registrar o desvio em relação ao
enunciado (silver lida com boto3 e PyArrow, gold em Parquet no lake e
gold.duckdb local lido pelo dashboard) e corrigir a frase sobre a carteira.
Ajuste do ADR-007 (resumo): motivar a escolha da cotacao_venda pelo exemplo do
enunciado e pelo desafio da carteira.

## 41. C4 no plano

Prompt enviado (resumo): acrescentar a specs/plan.md a seção "Arquitetura (C4)"
com dois diagramas Mermaid (contexto e contêineres) usando só componentes que
existem. Acrescentado depois da implementação, na fase de validação.

## 42. Dashboard: ajustes de formatação e gráficos

Prompt enviado (resumo): sinal antes da moeda nos valores negativos,
percentuais com vírgula, chaves raw inteiras, eixo de datas no gráfico da
pergunta 2, barra da pergunta 4 com todas as raridades e somando 100%, e texto
de "Limites do dado" sobre a data da coleta e a defasagem de um dia.

## 43. README: correções

Prompt enviado (resumo): corrigir as lacunas com os horários reais do raw,
explicar a PTAX diária com fix-ptax, usar collect --dry-run, Python 3.12,
mapa da documentação.

## 44. ATAM

Prompt enviado (resumo): escrever docs/atam.md com árvore de utilidade,
cenários de seis partes, riscos, pontos de sensibilidade e trade-offs ligados
a ADRs e RF, incluindo o atraso do agendador do GitHub Actions observado.
Resultado: docs/atam.md

## 45. Matriz de rastreabilidade

Prompt enviado (resumo): gerar docs/rastreabilidade.md com uma linha por RF e
RNF de specs/spec.md e specs/spec_gold.md, sem criar elementos inexistentes,
confirmando os testes com pytest --collect-only.
Resultado: docs/rastreabilidade.md
