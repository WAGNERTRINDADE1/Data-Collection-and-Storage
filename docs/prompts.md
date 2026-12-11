# Histórico de prompts CREATE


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

## 4. Ajuste da spec (RF-09 a RF-12)

Prompt enviado (resumo): ajustar specs/spec.md sem mudar IDs: RF-09 (quarentena
com motivo e contagem no log), RF-10 (silver e gold reconstruíveis com um
comando), RF-11 (caminhos das tabelas da silver), RF-12 (coleta uma vez por dia
depois das 20h UTC, com repetição e espera crescente), RNF-03 (escrita só no
prefixo group_id=24587); no RF-01, o CDI é consultado numa janela de dias;
nos RF-03 e RF-04, trocar "a inspeção confirma" por verificações com comando.
Resultado: specs/spec.md atualizado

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

## 46. Decisão de escopo: perguntas 3, 4 por coleção e 5

Contexto: o enunciado exige as cinco perguntas, e o projeto só cobria 1, 2 e 4
da coleção POR. O desafio da carteira (gold_turma/carteira) foi decidido como
extra e ficou fora. Antes de escrever a spec foram rodados, no PowerShell e só
em leitura, dois scripts que listam o lake: raw por group_id (datas e
arquivos), silver por group_id (tabelas, datas e schema de preco_diario) e o
conteúdo de gold_turma/. Resultado: 13 coleções com silver no contrato comum,
série da POR a mais curta (a partir de 07/12), 4 coleções com silver parada
antes da janela.

## 47. Spec da turma (CREATE)

Prompt enviado:
```
## C: Contexto

Você continua no projeto `Data-Collection-and-Storage` (pipeline diário da coleção POR, group_id 24587).
Leia antes de escrever qualquer coisa: `AGENTS.md`, `specs/spec.md`, `specs/spec_gold.md`, `specs/plan_gold.md`,
`docs/enunciado.md`, `docs/adr/001..008`, `docs/rastreabilidade.md`.

Situação: o pipeline entrega as perguntas 1, 2 e 4 (só da coleção POR). Faltam as perguntas 3 e 5, e a 4 por coleção.
O enunciado diz que as cinco perguntas são obrigatórias. O desafio da carteira (`gold_turma/carteira`) é EXTRA e
fica FORA desta extensão: declare isso na spec.

Fatos do lake (já verificados, somente leitura):
- Layout: `silver/{colecao|produto|preco_diario|cambio_diario|cdi_diario}/group_id=<id>/...`, contrato comum da turma.
- 13 coleções têm silver com as cinco tabelas e o contrato mínimo de `preco_diario` (11 colunas, mesmos nomes e tipos
  da nossa silver; `product_id` e `group_id` int32, `data` date32). Algumas têm colunas extras (ex.: `cadastro_retroativo`,
  `direct_low_price`): ignorar, selecionar só as colunas do contrato.
- Datas em `preco_diario` por group_id: 23237=11, 23381=5, 23473=2, 23651=32, 23821=37, 24073=7, 24269=29, 24325=21,
  24380=7, 24448=4, 24541=20, 24587=3 (a nossa, 07/12 a 09/12 até agora), 24688=13. Séries irregulares, com lacunas.
- A coleção 23473 termina em 03/12, antes do início da nossa série.
- Nem todo raw casa com a silver (a 24448 tem silver sem raw). Vale a silver: "só conta o que tem de arquivo lá".
- Nomes das coleções (para `dim_colecao_turma`), tabela fixa de referência: 23381 TEF, 23473 TWM, 23529 SFA, 23537 SCR,
  23651 SSP, 23821 PRE, 24073 JTG, 24269 DRI, 24325 BLK, 24326 WHT, 24380 MEG, 24448 PFL, 24541 ASC, 24587 POR,
  24655 CRI, 24688 PBL, 24722 30C. O group_id 23237 não está nessa lista: use o nome de `silver/colecao` se existir,
  senão apenas o id. Registre.

## R: Papel

Você é o arquiteto de dados deste projeto e escreve a ESPECIFICAÇÃO (não o código). Siga o mesmo estilo e a mesma
numeração das specs existentes: continue de RF-22 e RNF-06, cada requisito com critério de aceitação verificável.

## E: Exemplo de resultado esperado

Crie `specs/spec_turma.md` com: Objetivo, Escopo e Fora de escopo, Glossário, Requisitos funcionais (RF-22…),
Requisitos não funcionais (RNF-06…), Critérios de aceitação por pergunta, Riscos, Perguntas em aberto.
Crie `docs/adr/009-universo-e-janela-da-turma.md` e `docs/adr/010-leitura-da-silver-dos-pares.md`
(mesmo formato dos ADRs 001 a 008: contexto, decisão, consequências, alternativas).
Atualize `docs/rastreabilidade.md` somente adicionando as linhas novas com status "planejado".

## A: Ação, o que a spec deve decidir

1. Universo da turma = coleções que têm `silver/preco_diario` no bucket na data do `rebuild`.
   Sem lista fixa de coleções além da tabela de nomes. (ADR-009)
2. Janela comum: começa na primeira data da nossa série (07/12/2026) e vai até a última data disponível.
   Em cada coleção, "primeiro dia" = primeira data dentro da janela e "último dia" = última data dentro da janela.
   Coleção sem pelo menos 2 datas na janela é excluída e listada no dashboard como "excluída: motivo". (ADR-009)
3. Leitura da silver dos pares em modo somente leitura. Proibido gravar, apagar ou sobrescrever qualquer chave fora
   dos prefixos da coleção 24587. Colunas extras ignoradas. Coleção com schema fora do contrato é excluída e
   registrada, sem derrubar o rebuild. (ADR-010)
4. O `rebuild` lê a silver da turma do S3 e materializa tabelas novas em `gold.duckdb` (por exemplo
   `fato_preco_turma`, `dim_colecao_turma`) e em Parquet em `gold/group_id=24587/`. O dashboard continua lendo só o
   DuckDB local, sem S3.
5. Conversão para reais: a mesma regra do ADR-007 (ASOF com cotacao_venda), usando o câmbio da nossa silver para todas
   as coleções (a PTAX é uma só para todos). Reutilizar a decomposição existente onde fizer sentido.
6. Só cartas entram nas perguntas 3, 4 e 5 (tipo_produto = carta, ADR-004), exceto onde o enunciado disser o contrário:
   releia o enunciado e transcreva a regra exata de cada pergunta.
7. Pergunta 3: valor da coleção no dia em reais (soma do market_price_brl de um exemplar de cada carta), em índice
   base 100 por coleção, mais a PTAX em base 100 no mesmo gráfico; destacar a coleção do aluno (POR).
   Definir o tratamento de carta sem preço num dia (a spec deve decidir e justificar; nada inventado na silver).
8. Pergunta 4 por coleção: participação de cada raridade no valor total no último dia e número de cartas que somam
   80% do valor. Barras empilhadas a 100% por coleção, com a contagem ao lado.
9. Pergunta 5: cartas com market_price acima de US$ 5 no primeiro dia da janela; retorno no período contra volatilidade
   (desvio-padrão dos retornos diários); só entra carta com pelo menos 3 observações na janela. Dispersão risco
   x retorno, cor por coleção, imagem ao passar o cursor. O dashboard deve avisar que a série é curta.
10. Aviso de limites do dado no dashboard: janela, coleções excluídas, séries curtas, silver dos colegas não auditada.
11. Segurança: nenhuma credencial em arquivo versionado nem em log; testes não acessam o S3 real (usar fixtures
    sintéticas de 2 ou 3 coleções e o MinIO via Testcontainers como já existe, com skip sem Docker).
12. A extensão não pode alterar o comportamento nem as saídas das perguntas 1, 2 e 4 da coleção POR.
    Critério de aceitação: os 106 testes atuais continuam passando.

## T: Tom e formato

Português, direto, sem enfeite. Cada RF com ID, descrição em uma frase, critério de aceitação testável.
Marque como "[PERGUNTA EM ABERTO]" tudo que você não conseguir decidir sozinho, em vez de assumir.

## E: Extras, restrições

- Não escreva código nesta etapa. Só `specs/spec_turma.md`, `docs/adr/009-*.md`, `docs/adr/010-*.md` e a matriz.
- Não rode `collect`, não grave nada no lake. Se precisar olhar o lake, só leitura, sem imprimir credenciais.
- Um commit por artefato, formato `tipo(T-xx): descrição [RF-yy]`; para esta etapa use `docs(spec): …`.
- Ao final, liste em até 10 linhas: o que decidiu, o que ficou em aberto e o que depende de mim.
- Em seguida PARE. Não gere plano nem tarefas até eu revisar.
```
Resultado: specs/spec_turma.md (RF-22 a RF-32, RNF-06 a RNF-10),
docs/adr/009 e 010, linhas novas em docs/rastreabilidade.md.

## 48. Ajustes da spec da turma

Prompt enviado (resumo literal dos itens):
```
Ajustes adicionais na spec_turma (aplicar no mesmo commit das decisões):
- Escopo, RF-25, RF-31, RNF-07 e RNF-10: trocar "gold.duckdb" pelo par gold.duckdb (existente, intocado)
  + turma.duckdb (novo, as três tabelas da turma). A contagem de seis tabelas do RF-21 vale só para o gold.duckdb.
- Pergunta em aberto 8: aceita a sigla MEW e o nome da silver/colecao para o group_id 23237.
- RF-30: o filtro de US$ 5 usa o preço do acabamento fixado no RF-27, em D0 da própria coleção.
- RF-32: avisar que a PTAX tem base 100 no primeiro dia da janela, e que coleções que começam depois
  têm a base 100 numa data posterior.
```
Resultado: commit b76dfa5 (spec_turma.md e ADR-010).

## 49. Plano da turma

Prompt enviado:
```
Leia specs/spec_turma.md (já com as decisões fechadas), docs/adr/009 e 010 e specs/plan_gold.md.
Crie specs/plan_turma.md com:
- arquitetura (diagrama mermaid em texto simples, renderiza no GitHub), com os dois arquivos
  gold.duckdb (intocado) e turma.duckdb (novo) e o fluxo silver dos pares -> turma.duckdb -> dashboard;
- módulos novos e contratos: leitor de silver dos pares (somente leitura, poda por data=), construtor das
  tabelas da turma, queries das perguntas 3, 4 e 5, páginas do dashboard, opção --somente-propria no rebuild;
- esquema das tabelas novas;
- estratégia de testes: fixtures sintéticas de 2 a 3 coleções, coleção excluída, schema inválido,
  moeda diferente de USD, falha total do bucket, e teste de que nada é escrito fora de group_id=24587;
- riscos e ordem de entrega com marcos, pensando em terminar a implementação até sexta à noite.
Atualize só as linhas da turma em docs/rastreabilidade.md (continuam "planejado").
Commit: docs(plan): plano da turma [RF-22..32]. Não escreva código nem tarefas. Em seguida PARE
e liste em até 10 linhas o que ficou em aberto.
```
Resultado: specs/plan_turma.md.
As decisões do aluno (coorte mínima de 10, desvio amostral, Code Card, falha total com código 3) foram enviadas aqui

## 50. Tarefas da turma (CREATE)

Prompt enviado:
```
## C: Contexto

Spec (`specs/spec_turma.md`), ADR-009, ADR-010 e plano (`specs/plan_turma.md`) estão prontos.
Leia também `specs/tasks_gold.md` para copiar o formato das tarefas (T-13 a T-26 já existem; a numeração continua em T-27).

## R: Papel

Gerente técnico. Quebra o plano em tarefas pequenas, na ordem de entrega, cada uma com um commit.

## E: Decisões a aplicar (primeira tarefa, T-27, só documentação)

- Coorte da pergunta 3: no mínimo 10 cartas; abaixo disso a coleção é excluída, com motivo.
- Pergunta 5: desvio-padrão amostral (n−1); `Code Card` não é excluído; filtro de US$ 5 no preço do acabamento fixado em D0.
- Pergunta 4: por coleção, como na tabela do enunciado, com a POR destacada.
- Coluna `cadastro_retroativo` e demais extras: ignoradas, com aviso nos limites do dado.
- Moeda diferente de USD em qualquer linha de uma coleção: coleção excluída, com motivo.
- Rótulo de data: aceitar o de cada coleção, com aviso.
- Falha total do bucket: `rebuild` termina com código 3, mantém a silver e a gold próprias gravadas e o `turma.duckdb` anterior intacto; `--somente-propria` desliga a fase da turma. A fase da turma é ligada por padrão.
- Única mudança em teste existente: acrescentar `--somente-propria` à chamada do teste do `rebuild`
  (`test_rebuild_command_loads_env_builds_silver_then_gold_and_prints_results`). Registrar como exceção ao RNF-07.
- Tempo do `rebuild`: ler só partições `data=` dentro da janela e registrar o tempo medido.
- Remover os [PERGUNTA EM ABERTO] resolvidos na spec e nos ADRs.

## A: Ação

Crie `specs/tasks_turma.md`, no mesmo formato de `specs/tasks_gold.md`, com tarefas T-27 em diante:
- T-27: fechar as decisões acima na spec e nos ADRs (só docs).
- Depois, em ordem: tabela fixa de nomes e descoberta do universo; janela e exclusões; leitura dos pares em
  somente leitura com validação de schema e moeda; construção das três tabelas e conversão ASOF; seleção de
  acabamento por coleção; `rebuild` com a fase da turma, `turma.duckdb`, Parquet em
  `gold/group_id=24587/turma/` e `--somente-propria`; query da pergunta 3; da pergunta 4 por coleção; da
  pergunta 5; página do dashboard com `dashboard/estilo.py`; avisos de limites; teste de que nada é escrito
  fora de `group_id=24587`; teste de regressão (106 testes existentes); README, rastreabilidade (status e evidência) e ATAM com os números reais;
  `docs/prompts.md` com os prompts desta extensão.
- Cada tarefa: ID, título, RF/RNF atendidos, dependências, arquivos a criar ou alterar, testes a escrever
  (nomes), como verificar (comando exato), critério de pronto, mensagem de commit
  `tipo(T-xx): descrição [RF-yy]`, estimativa (P, M ou G) e se pode ser cortada se o prazo apertar.
- Marque o caminho crítico e a lista de cortes em ordem de prioridade (o que sai primeiro).
- Atualize as linhas da turma em `docs/rastreabilidade.md` com o ID da tarefa (status continua "planejado").
- Commit: `docs(tasks): tarefas da turma [RF-22..32]`.

## T: Tom

Português, direto, tarefas pequenas (cada uma cabe em um commit e em um teste vermelho então verde).

## E: Restrições

- Não implemente nada. Não rode `collect`. Não grave no lake. Nenhuma credencial em arquivo, log ou saída.
- Em seguida PARE e liste em até 10 linhas o que ficou em aberto.
```
Resultado: specs/tasks_turma.md (T-27 a T-50).


## 51. T-27: fechar as decisões na spec

Prompt enviado:
```
Execute a tarefa T-27 de specs/tasks_turma.md. É só documentação. Aplique as decisões fechadas
(coorte mínima de 10 cartas só exclui da pergunta 3; desvio amostral; Code Card não excluído na pergunta 5;
retroativo ignorado com aviso; moeda diferente de USD exclui a coleção; falha total do bucket com código 3
e --somente-propria; seleção por janela inteira aceita) na spec_turma.md, no ADR-009 e no ADR-010,
troque o status dos ADRs de "Proposto" para "Aceito", troque o exemplo do RF-28 por 10 cartas
(R$ 750,00 e R$ 935,00, índice 124,67, PTAX 110) e remova os [PERGUNTA EM ABERTO] resolvidos.
Commit conforme a tarefa. Pare e mostre o diff resumido.
```
Resultado: commit 01d0585.

## 52. T-28 e T-29 (fixtures; universo e nomes)

Prompt enviado:
```
Execute as tarefas T-28 e T-29 de specs/tasks_turma.md, nessa ordem, um commit por tarefa.
Para cada uma: escreva o teste primeiro e confirme que falha, implemente, rode a verificação indicada
na tarefa e só então faça o commit com a mensagem da tarefa. Não toque em nada fora do escopo delas.
Nada de leitura nem escrita no bucket real: use as fixtures sintéticas. No fim, mostre para cada tarefa
os arquivos alterados, o resultado dos testes novos e o resultado da suíte completa (python -m pytest -q).
Pare e mostre o resultado.
```
Resultado: commits adfb192 e a7e3d48.

## 53. T-30 e T-31 (janela; leitura dos pares)

Prompt enviado: o mesmo da etapa 52, trocando as tarefas e exigindo que o
teste falhe "por um motivo real (não só importação)", com um stub
NotImplementedError antes da implementação.
Resultado: commits bd4f201 e 2c7afc7.

## 54. T-32 e T-33 (tabelas e conversão; seleção de acabamento)

Prompt enviado:
```
Execute as tarefas T-32 e T-33 de specs/tasks_turma.md, nessa ordem, um commit por tarefa.
Para cada uma: deixe um stub com NotImplementedError, escreva o teste primeiro e confirme que falha por
esse motivo, implemente, rode a verificação da tarefa e só então faça o commit com a mensagem da tarefa.
Atenção na conversão (RF-26 / ADR-007): reutilize a função ASOF que já existe na gold da POR em vez de
reescrever a lógica; PTAX de fechamento, cotacao_venda, última data menor ou igual à do preço; preço
nulo em USD gera BRL nulo, nunca zero; sem PTAX anterior, BRL nulo. Guarde cotacao_aplicada e data_ptax.
Atenção na seleção (RF-27 / ADR-006): acabamento fixado em D0 da PRÓPRIA coleção (primeiro dia dela na
janela), maior market_price_usd não nulo e, em empate, o menor acabamento em ordem lexicográfica; nada
posterior a D0 entra nessa escolha. Não toque em nada fora do escopo. Sem bucket real.
Mostre para cada tarefa os arquivos alterados, os testes novos e a suíte completa. Pare e mostre.
```
Resultado: commits 6231ee2 e 9091581.

## 55. T-34 e T-35 (escrita restrita; rebuild com a fase da turma)

Prompt enviado:
```
Execute as tarefas T-34 e T-35 de specs/tasks_turma.md, nessa ordem, um commit por tarefa.
Para cada uma: stub com NotImplementedError, teste primeiro falhando por esse motivo, implementação,
verificação da tarefa, commit com a mensagem da tarefa. Sem bucket real.
Segurança (RNF-06, o ponto mais importante): toda escrita no S3 da extensão passa por UMA função que
recusa, com erro, qualquer chave que não comece com gold/group_id=24587/turma/ — e não existe caminho
de código que chame put/delete/copy fora dela. Escreva um teste que tenta gravar em outro group_id,
em outro prefixo (silver/, raw/, gold_turma/) e que tenta apagar, e confirme que todos são recusados e
que o dublê registra zero chamadas de escrita.
O turma.duckdb deve ser gravado em arquivo temporário e trocado só no final, para que uma falha no meio
mantenha o arquivo anterior intacto (RF da falha total, código 3).
Na T-35 a única mudança em teste existente é acrescentar --somente-propria à chamada do teste do
rebuild, sem mexer em nenhuma asserção; registre isso no commit.
Mostre para cada tarefa os arquivos alterados, os testes novos e a suíte completa. Pare e mostre.
```
Resultado: commits 006fa22 e 8d1cb04.

## 56. T-36 e T-37 (falha total do bucket; pergunta 3) e alinhamento do plano

Prompt enviado:
```
Execute as tarefas T-36 e T-37 de specs/tasks_turma.md, nessa ordem, um commit por tarefa.
Para cada uma: stub com NotImplementedError, teste primeiro falhando por esse motivo, implementação,
verificação da tarefa, commit com a mensagem da tarefa. Sem bucket real. Cuidado para o teste não passar
à toa (use match= nas exceções esperadas).
T-37 (pergunta 3): valor diário por coleção = soma de market_price_brl de um exemplar de cada carta da
coorte da pergunta 3 (sem Code Card), índice base 100 no primeiro dia de cada coleção, e PTAX
(cotacao_venda) base 100 no primeiro dia da janela. O exemplo de referência do RF-28 deve bater
exatamente (R$ 750,00 e R$ 935,00; índice 124,67; PTAX 110). Coleções excluídas da pergunta 3
(menos de 10 cartas na coorte) não aparecem na consulta, mas aparecem com o motivo para o dashboard.
Depois, em um terceiro commit só de documentação, corrija em specs/plan_turma.md o prefixo de escrita
para gold/group_id=24587/turma/ (docs(plan): alinhar prefixo de escrita [RNF-06]).
Mostre os arquivos alterados, os testes novos e a suíte completa. Pare e mostre.
```
Resultado: commits 4ce3a0d, 96c8131 e 51cb2a9.

## 57. T-38 e T-39 (pergunta 4 por coleção; pergunta 5)

Prompt enviado:
```
Execute as tarefas T-38 e T-39 de specs/tasks_turma.md, nessa ordem, um commit por tarefa.
Para cada uma: stub com NotImplementedError, teste primeiro falhando por esse motivo (use match= nas
exceções esperadas), implementação, verificação da tarefa, commit com a mensagem da tarefa. Sem bucket real.

T-38 (pergunta 4 por coleção, RF-29):
- NÃO usar a coorte da pergunta 3. Usar as cartas com raridade informada e preço não nulo no ÚLTIMO dia
  da coleção na janela, no acabamento fixado em D0, excluindo Code Card.
- Participação de cada raridade no valor total em BRL (somam 100%) e o menor número de cartas, em ordem
  decrescente de valor, cujo acumulado alcança 80%. Desempate determinístico: valor desc, depois product_id.
- Mostrar também quantas cartas ficaram fora por falta de preço ou de raridade.
- O exemplo do RF-29 (50, 30, 10, 10) deve bater: Rare 50%, Common 50%, 2 cartas para 80%.
- Teste com duas coleções, e com uma coleção em que o último dia tem carta sem preço.

T-39 (pergunta 5, RF-30):
- Code Card NÃO é excluído nesta pergunta (o fragmento de seleção só exclui Code Card na coorte da P3 e
  na P4; confirme isso e escreva um teste que garanta que uma Code Card acima de US$ 5 entra na P5).
- Entram cartas com market_price_usd acima de US$ 5 no D0 da própria coleção, no acabamento fixado em D0,
  com pelo menos 3 observações de preço não nulo na janela.
- Retorno do período = BRL do último dia com preço / BRL do primeiro dia - 1.
- Retornos diários só entre datas consecutivas de calendário com preço nas duas, sem atravessar lacunas;
  exigir pelo menos 2 retornos diários; volatilidade = desvio-padrão AMOSTRAL (n-1), em BRL.
- Disponibilizar também os valores em USD para a opção de consulta em dólar.
- O exemplo do RF-30 deve bater: só a primeira carta entra, retorno 10%, retornos diários 10% e 0%,
  volatilidade 7,07%; as outras duas (US$ 4,00 em D0, e a com 2 observações) ficam de fora.
- Teste de lacuna: uma carta com preço em 07 e 09/12 e sem 08/12 não gera retorno diário que atravesse a lacuna.
Mostre os arquivos alterados, os testes novos e a suíte completa. Pare e mostre.
```
Resultado: commits 19aafac e 9e27672.

## 58. T-40 e T-41 (dados e página do dashboard da turma)

Prompt enviado:
```
Execute as tarefas T-40 e T-41 de specs/tasks_turma.md, nessa ordem, um commit por tarefa.
Para cada uma: stub com NotImplementedError, teste primeiro falhando por esse motivo, implementação,
verificação da tarefa, commit com a mensagem da tarefa. Sem bucket real, sem credenciais.
Regras que valem para as duas:
- O dashboard lê SOMENTE gold.duckdb e turma.duckdb, em modo somente leitura, sem variáveis S3_* e
  sem boto3. app.py NÃO muda (a página nova fica em dashboard/pages/turma.py, com o estilo copiado
  em dashboard/estilo.py). As seções 1, 2 e 4 da POR devem continuar iguais.
- Se turma.duckdb não existir, a página mostra um aviso pedindo o rebuild, sem exceção.
- Valores em BRL por padrão, com opção de consulta em USD (pergunta 3 mantém a PTAX em base 100;
  nas perguntas 4 e 5 o USD usa as colunas _usd que as queries já devolvem).
- Pergunta 3: linhas por coleção (índice base 100) e a PTAX, com a POR destacada.
- Pergunta 4: barras empilhadas a 100% por coleção, com a contagem de cartas para 80% ao lado e a
  contagem de cartas fora.
- Pergunta 5: dispersão risco x retorno, cor por coleção, imagem e link da carta (tooltip ou lista abaixo);
  se nenhuma carta atender às regras, mostrar o texto explicativo em vez de gráfico vazio.
- Imagem e link do TCGplayer para as cartas citadas.
- Teste AppTest que abre a página com um turma.duckdb sintético e confere: sem exceção, as três seções
  presentes, POR destacada, cada ponto da pergunta 5 com imagem e link, e a página sem turma.duckdb.
Mostre os arquivos alterados, os testes novos e a suíte completa. Pare e mostre.
```
Resultado: commits ea69358 e e5a1551.

## 59. T-42 e T-43 (avisos de limites; teste de escrita restrita)

Prompt enviado:
```
Execute as tarefas T-42 e T-43 de specs/tasks_turma.md, nessa ordem, um commit por tarefa.
Não execute a T-44. Para cada uma: stub com NotImplementedError, teste primeiro falhando por esse
motivo, implementação, verificação da tarefa, commit com a mensagem da tarefa. Sem bucket real.
T-42 (RF-32): a página mostra um bloco "Limites do dado da turma" com: a janela e as datas por coleção;
as coleções excluídas com o motivo; as coleções fora só da pergunta 3 com o motivo; aviso de série
curta; aviso de que a silver dos colegas não foi auditada; aviso de que o rótulo de data pode diferir
entre coleções (data=D pode ser o preço de D-1); aviso de que colunas extras, como cadastro_retroativo,
são ignoradas; aviso de que a PTAX tem base 100 no primeiro dia da janela e que coleções que começam
depois têm a base 100 numa data posterior. Na pergunta 5, aviso específico de série curta.
Os textos não podem trazer endpoint, chave nem caminho local.
Mostre os arquivos alterados, os testes novos e a suíte completa. Pare e mostre.
```
Resultado: commits d59141e e b13a382.

## 60. T-45 (regressão) e comandos da T-46

Prompt enviado:
```
Execute a tarefa T-45 de specs/tasks_turma.md (um commit, teste primeiro quando a tarefa pedir código).
Não execute a T-44 nem a T-46. Sem bucket real.
Depois, sem executar nada: mostre os comandos exatos que eu devo rodar para a T-46 (rebuild real contra o
lake, escrevendo só em gold/group_id=24587/turma/ e no turma.duckdb local), incluindo como ativar o
.venv no PowerShell, o valor de --responsavel, e como conferir depois as chaves gravadas e o
dashboard com `streamlit run`. Não imprima credenciais.
Mostre os arquivos alterados, os testes novos e a suíte completa. Pare e mostre.
```
Resultado: commit da22344. A T-46 (rebuild real) foi executada pelo aluno no
PowerShell, não pelo agente, porque grava no bucket e as credenciais ficam no
.env. Saída: código 0, fase da turma em 2,12 s, 29 partições, 13 coleções,
4 excluídas (TWM, SSP, DRI, MEG). Evidências: docs/evidencias/turma_rebuild_1.txt
e turma_rebuild_1_chaves.txt (commits c1faec1 e 9e22e28).

## 61. Revisão visual do dashboard e correção de paletas

Depois de abrir o dashboard (página turma) e exportar três PDFs, a paleta da
pergunta 4 repetia cores entre raridades.
Prompt enviado:
```
Duas coisas, nesta ordem, um commit para cada.
1) Correção no dashboard da pergunta 4 (turma): as raridades repetem cor na legenda (por exemplo Uncommon e
   Black White Rare; Ultra Rare e ACE SPEC Rare). Use uma paleta com cores distintas para todas as raridades
   que aparecem nos dados, com ordem fixa e estável entre coleções, e legenda completa. Teste primeiro:
   nenhuma cor repetida entre as raridades de um conjunto sintético com 15 raridades. Commit
   fix(T-41): paleta distinta na pergunta 4 [RF-31]. Mantenha a POR em destaque e os rótulos como estão.
2) Execute a tarefa T-47 e a T-48 de specs/tasks_turma.md, um commit por tarefa (não execute a T-44).
Mostre os arquivos alterados, os testes novos e a suíte completa. Pare e mostre.
```
Resultado: commits 897671c, 3a14f14 (README, T-47) e 564149c
(rastreabilidade, T-48).

## 62. Paletas das perguntas 3 e 5, evidência em UTF-8 e ATAM com números reais

Prompt enviado:
```
Três coisas, um commit para cada, nesta ordem. Não execute a T-44.
1) Paleta das perguntas 3 e 5 (turma): hoje repete cor a partir da 11ª coleção. Use cores distintas, em ordem
   fixa por coleção (a mesma coleção tem a mesma cor nas duas perguntas), sem repetir até 20 coleções, e
   mantenha a POR em destaque. Teste primeiro (13 coleções, nenhuma cor repetida).
   Commit fix(T-41): paleta distinta nas perguntas 3 e 5 [RF-31].
2) Regrave docs/evidencias/turma_rebuild_1.txt em UTF-8, só a codificação (sem mudar o conteúdo, e sem
   BOM). Commit docs(T-46): regravar evidência em UTF-8 [RNF-06].
3) Execute a T-49 (ATAM com os números reais do rebuild de hoje: 9 coleções incluídas, 4 excluídas, 2,12 s,
   29 partições, janela 07 a 10/12; sensibilidade à janela curta, à silver não auditada, ao rótulo D-1 e
   ao fix-ptax pendente do dia). Não escreva nada sobre o que ainda não foi medido.
Mostre os arquivos alterados, os testes e a suíte completa. Pare e mostre.
```
Resultado: commits 3992452, e12a36a e e0e1d5e.