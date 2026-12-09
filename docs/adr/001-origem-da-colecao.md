# ADR-001: Origem dos metadados da coleção

- **Status:** Aceito
- **Requisitos atendidos:** RF-06, RF-10, RNF-01

## Contexto

A tabela `colecao` precisa fornecer `group_id`, nome, sigla, data de lançamento e responsável conforme o contrato silver. A silver deve ser reconstruível a partir do raw com um único comando. O TCGCSV oferece um endpoint público de grupos/coleções, mas o conjunto de chaves raw documentado para a coleta ainda não inclui essa resposta.

## Decisão

**Decisão:** Persistir a resposta original do endpoint de grupos do TCGCSV em `raw/tcgplayer/group_id=24587/data=AAAA-MM-DD/groups.json` e derivar dela os metadados de POR usados na silver. Registrar o responsável como metadado de configuração do projeto, pois esse dado é definido pela turma, não pela fonte.

## Alternativas

- **Alternativas:** Manter todos os metadados de `colecao` em configuração versionada. Rejeitada como fonte principal porque a reconstrução dependeria de dados fora do raw e poderia divergir da resposta da fonte.
- Não coletar nem persistir `groups.json`. Rejeitada porque não deixa a silver integralmente reconstruível a partir das respostas brutas das fontes.

## Consequências

A coleta TCGCSV inclui a resposta de grupos, sem reserialização, e a grava no raw como os demais objetos imutáveis. A transformação seleciona o grupo `24587` e mapeia nome, sigla e data de lançamento para o contrato silver; o campo `responsavel` vem da configuração versionada sem segredos. A inclusão da chave de grupos no inventário raw deve ser refletida na implementação e nos testes de coleta.
