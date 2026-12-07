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

