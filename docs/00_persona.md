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