# Data Collection and Storage: Cartas Pokémon como ativo de coleção

Coleção escolhida: **POR, ME03: Perfect Order** (`groupId` 24587), lançada em 27/03/2026.

## Visão geral

Este projeto coleta preços e indicadores econômicos para acompanhar a coleção
POR como um ativo de coleção. O pipeline grava os dados brutos no data lake,
constrói tabelas silver e gold em Parquet e deriva o banco local `gold.duckdb`.
O dashboard apresenta:

- **Pergunta 1:** rankings das maiores altas e baixas de cartas, com variação e
	decomposição entre preço da carta, câmbio e efeito cruzado.
- **Pergunta 2:** índices base 100 para selados e cartas Double Rare ou
	superiores.
- **Pergunta 4:** participação do valor por raridade e concentração necessária
	para alcançar 80% do valor.

## Pré-requisitos e instalação

- Python 3.12 (a versão usada pelo workflow agendado).
- Docker é opcional: serve só para o teste de integração com MinIO, que é
	pulado quando o Docker não está disponível.

Na raiz do repositório, crie o ambiente virtual:

```bash
python -m venv .venv
```

Ative o ambiente. No Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

No Linux ou macOS:

```bash
source .venv/bin/activate
```

Com o ambiente ativado, instale as dependências e o pacote local:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

## Configuração local

Crie o arquivo local de configuração a partir do exemplo:

```bash
cp .env.example .env
```

Preencha no `.env` os nomes de variável abaixo com os parâmetros e credenciais
fornecidos pelo professor:

- `S3_ENDPOINT`
- `S3_ACCESS_KEY`
- `S3_SECRET_KEY`
- `S3_REGION`
- `S3_BUCKET`

`GROUP_ID` aparece no `.env.example` apenas como informação: o código não lê
essa variável, e o grupo `24587` é fixo nos módulos. Não inclua o `.env` no Git. O
dashboard usa `gold.duckdb` na raiz por padrão; `GOLD_DB_PATH` pode apontar para
outro arquivo local quando necessário.

## Execução local

Execute os passos a partir da raiz do repositório, com o ambiente virtual
ativado e o `.env` configurado. O `rebuild` requer acesso ao S3.

1. Simule a coleta do dia, sem gravar nada:

	 ```bash
	 python -m tcg_pipeline.cli collect --dry-run
	 ```

	 A coleta real é feita pelo workflow agendado (seção "Coleta agendada"). Se
	 a partição do dia já existe, o gravador não altera nada (RF-04).

2. Reconstrua silver, gold e o banco local a partir dos dados coletados:

	 ```bash
	 python -m tcg_pipeline.cli rebuild --responsavel "Seu Nome Completo"
	 ```

3. Inicie o dashboard:

	 ```bash
	 streamlit run dashboard/app.py
	 ```

4. Execute os testes:

	 ```bash
	 python -m pytest -q
	 ```

## Coleta agendada

O workflow `coleta-diaria` em `.github/workflows/coleta.yml` agenda a coleta
diária às 21h UTC e também permite execução manual pelo GitHub Actions. Configure
os seguintes repository secrets em **Settings → Secrets and variables →
Actions**:

- `S3_ENDPOINT`
- `S3_ACCESS_KEY`
- `S3_SECRET_KEY`
- `S3_REGION`
- `S3_BUCKET`

Cadastre os nomes acima como secrets e use os valores fornecidos pelo professor;
nenhum valor de credencial deve ser armazenado neste README ou no repositório.

## Lacunas e limites

- Horário das coletas, conforme o `LastModified` dos objetos em `raw/` (UTC):
	`data=2026-12-07` foi gravada às 04:45 UTC pela primeira coleta, rodada à
	mão; `data=2026-12-08` às 06:58 UTC e `data=2026-12-09` às 05:18 UTC por
	execuções agendadas do GitHub Actions, atrasadas em relação ao cron das 21h
	UTC. Como rodaram antes da atualização das 20h UTC do TCGCSV, o preço de
	`data=D` é o da atualização de D-1 (hipótese baseada nos horários). Os três
	`prices.json` têm hashes distintos.
- A execução ocorre antes do fechamento da PTAX (cerca de 16h UTC). Por isso a
	`cotacao.json` do dia fica vazia e é corrigida depois das 13h30 de Brasília
	com `python -m tcg_pipeline.cli fix-ptax --date AAAA-MM-DD` (RF-13), seguido
	de `rebuild`.
- A série observada é curta e pode conter lacunas entre coletas. O dashboard
	informa o período e a quantidade de dias disponíveis.
- Quatro produtos selados não tinham preço em D0 e ficam fora da coorte da
	pergunta 2. A pergunta 4 considera somente cartas, portanto exclui selados
	independentemente do preço em D0.
- Os preços representam o mercado dos EUA em dólar, sem frete nem taxas. A PTAX
	é uma aproximação do câmbio aplicado. Coletas antes das 20h UTC podem refletir
	preços do dia anterior.

## Documentação

- Persona: [docs/00_persona.md](docs/00_persona.md)
- Objetivos de negócio: [docs/01_objetivos_negocio.md](docs/01_objetivos_negocio.md)
- Especificações: [specs/spec.md](specs/spec.md) e [specs/spec_gold.md](specs/spec_gold.md)
- Planos: [specs/plan.md](specs/plan.md) e [specs/plan_gold.md](specs/plan_gold.md)
- Tarefas: [specs/tasks.md](specs/tasks.md) e [specs/tasks_gold.md](specs/tasks_gold.md)
- Decisões de arquitetura (ADR-001 a ADR-008): [docs/adr/](docs/adr/)
- Análise de atributos de qualidade (ATAM): [docs/atam.md](docs/atam.md)
- Prompts usados no projeto: [docs/prompts.md](docs/prompts.md)

## Escopo

Esta entrega inclui as perguntas 1, 2 e 4. As perguntas 3 e 5 e a carteira não
fazem parte do escopo atual.
