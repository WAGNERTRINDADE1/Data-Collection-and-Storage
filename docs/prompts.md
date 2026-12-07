# Prompts

# Histórico de prompts CREATE

## 1. Persona
Prompt enviado: (cole o prompt acima, ou o que você realmente enviou, se alterou)
Resultado: docs/00_persona.md
Ajustes pedidos depois: (o que você mandou corrigir, ou "nenhum")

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

**Nota:** As entradas 3–13 abaixo resumem o histórico disponível; não são
transcrições literais dos prompts.

## 3. Especificação (spec)
Prompt enviado: Transformar os objetivos de negócio em requisitos funcionais
e não funcionais verificáveis para coleta, raw, silver, reconstrução e
automação.
Resultado: `specs/spec.md`
Ajustes pedidos depois: incluir RF-09 a RF-12 e RNF-03; definir contratos,
caminhos e critérios observáveis sem alterar o escopo do projeto.

## 4. Plano
Prompt enviado: Descrever tecnologias já escolhidas, estrutura proposta,
fluxo diário, decisões a registrar e ordem de entrega a partir da spec.
Resultado: `specs/plan.md`
Ajustes pedidos depois: agendamento às 21:00 UTC e chave `groups.json`
particionada por `group_id=24587`.

## 5. Tarefas
Prompt enviado: Dividir o plano em tarefas T-01 a T-11, cada uma com
requisitos atendidos, arquivos, critério de pronto e convenção de commit.
Resultado: `specs/tasks.md`
Ajustes pedidos depois: manter a sequência de etapas e revisar cada gate antes
de avançar para código.

## 6. T-06: ADR da origem da coleção e correção da chave do groups.json
Prompt enviado: Decidir se os metadados da coleção vêm de `groups.json` no raw
ou de configuração, registrando contexto, alternativas e consequências.
Resultado: `specs/adr/001-origem-da-colecao.md`
Ajustes pedidos depois: corrigir a chave para
`raw/tcgplayer/group_id=24587/data=AAAA-MM-DD/groups.json` e alinhar RF-01,
RF-03, T-01 e os passos diários do plano.

## 7. T-03: gravador do raw
Prompt enviado: Implementar primeiro os testes e depois a escrita imutável
das respostas em bytes, com validação do prefixo da coleção e cliente S3
simulado.
Resultado: `src/tcg_pipeline/raw.py`, `tests/unit/test_raw.py` e
`requirements.txt`
Ajustes pedidos depois: não sobrescrever nem apagar objetos existentes;
comparar conteúdo por hash e rejeitar outros `group_id`.

## 8. T-01: cliente TCGCSV
Prompt enviado: Implementar primeiro os testes e depois o cliente para
`groups`, `products` e `prices` da coleção, preservando bytes e respeitando
identificação, timeout, pausa e limite diário.
Resultado: `src/tcg_pipeline/clients/tcgcsv.py`,
`tests/unit/test_tcgcsv.py`
Ajustes pedidos depois: preservar o corpo original, manter testes sem rede e
sem credenciais reais e não incluir dados sensíveis nos exemplos.

## 9. T-02: clientes PTAX e CDI
Prompt enviado: Implementar primeiro os testes e depois os clientes do Banco
Central, preservando a resposta PTAX completa e consultando a janela CDI.
Resultado: `src/tcg_pipeline/clients/bcb.py`, `tests/unit/test_bcb.py`
Ajustes pedidos depois: preservar bytes originais, aceitar resposta PTAX sem
boletins e usar timeout e erros HTTP com status explícito.

## 10. T-04: orquestração e repetição
Prompt enviado: Implementar primeiro os testes e depois o comando de coleta,
com retomada segura, modo dry-run, configuração S3 e continuação após falhas.
Resultado: `src/tcg_pipeline/cli.py`,
`tests/unit/test_collection.py`,
`specs/adr/002-politica-de-repeticao.md`
Ajustes pedidos depois: três tentativas no total, com esperas de 2 e 4
segundos; a janela CDI cobre os dez dias anteriores até a data da coleta.

## 11. T-05: workflow no GitHub Actions
Prompt enviado: Criar workflow diário e manual, instalar dependências e
mapear Secrets somente no passo de coleta, com permissões mínimas e execução
serializada.
Resultado: `.github/workflows/coleta.yml`,
`tests/integration/test_workflow.py`
Ajustes pedidos depois: cron `0 21 * * *`, Python fixado em 3.12,
`PYTHONPATH=src` e sem impressão de variáveis ou uso de `set -x`.

## 12. RF-13 e ADR-003: correção de PTAX vazia
Prompt enviado: Autorizar correção apenas da chave PTAX da coleção 24587
quando o raw existente tem `"value": []` e uma nova resposta da mesma data
contém boletins, registrando os hashes antigo e novo.
Resultado: `specs/spec.md`, `specs/plan.md`, `specs/tasks.md`,
`specs/adr/003-correcao-de-ptax-vazia.md`, `AGENTS.md`
Ajustes pedidos depois: nenhuma outra chave raw pode ser substituída; alinhar
o `AGENTS.md` com essa exceção estrita.

## 13. T-12: comando fix-ptax
Prompt enviado: Implementar primeiro os testes e depois
`python -m tcg_pipeline.cli fix-ptax --date AAAA-MM-DD`, sem rede nos testes,
com correção limitada à chave definida em RF-13 e sem commit.
Resultado: `src/tcg_pipeline/cli.py`, `src/tcg_pipeline/raw.py`,
`tests/unit/test_raw.py`
Ajustes pedidos depois: somente substituir quando o objeto atual está vazio
e a nova resposta contém boletins; registrar hashes e preservar todos os
demais objetos raw.

