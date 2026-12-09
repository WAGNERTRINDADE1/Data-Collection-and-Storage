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

Use Python 3.10 ou superior. Na raiz do repositório, crie e ative um ambiente
virtual e instale as dependências e o pacote local:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

No Windows, ative o ambiente com `.venv\Scripts\activate`.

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

`GROUP_ID` identifica a coleção POR (`24587`). Não inclua o `.env` no Git. O
dashboard usa `gold.duckdb` na raiz por padrão; `GOLD_DB_PATH` pode apontar para
outro arquivo local quando necessário.

## Execução local

Execute os passos a partir da raiz do repositório, com o ambiente virtual
ativado e o `.env` configurado. A coleta requer acesso às fontes e ao S3.

1. Colete os dados do dia:

	 ```bash
	 python -m tcg_pipeline.cli collect
	 ```

2. Reconstrua silver, gold e o banco local a partir dos dados coletados:

	 ```bash
	 python -m tcg_pipeline.cli rebuild --responsavel "<nome>"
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

- As coletas com chaves de 07/12/2026 e 08/12/2026 foram gravadas manualmente
	antes das 20h UTC. Por isso, os preços refletem respectivamente 06/12 e 07/12,
	embora permaneçam sob as datas das chaves de coleta.
- A atualização de preços referente a 08/12/2026 permanece como lacuna. Não se
	deve inferir, interpolar ou preencher valores ausentes.
- A série observada é curta e pode conter lacunas entre coletas. O dashboard
	informa o período e a quantidade de dias disponíveis.
- Quatro produtos selados não tinham preço em D0 e ficam fora da coorte da
	pergunta 2. A pergunta 4 considera somente cartas, portanto exclui selados
	independentemente do preço em D0.
- Os preços representam o mercado dos EUA em dólar, sem frete nem taxas. A PTAX
	é uma aproximação do câmbio aplicado. Coletas antes das 20h UTC podem refletir
	preços do dia anterior.

## Escopo

Esta entrega inclui as perguntas 1, 2 e 4. As perguntas 3 e 5 e a carteira não
fazem parte do escopo atual.
