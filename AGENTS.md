# AGENTS.md

## Escopo
Pipeline de dados de cartas Pokémon (coleção POR, ME03: Perfect Order, groupId 24587)
como ativo de coleção: coleta diária no TCGCSV, PTAX e CDI do Banco Central,
gravação no data lake da turma (RustFS/S3), silver em Parquet, gold no DuckDB
e dashboard em Streamlit.

## Comandos permitidos
- Ler e escrever arquivos neste repositório.
- Rodar `pytest`, `python`, `pip` dentro do `.venv`.
- Ler o data lake da turma. Gravar apenas no prefixo da coleção 24587.
- `git add`, `git commit` e `git status`. Nunca `git push --force`.

## Política de segredos
- Credenciais (inclusive a chave do RustFS da turma) ficam só no `.env`,
  que está no `.gitignore`.
- Nunca colocar segredo em código, README, docs, logs, testes ou prompts.
- Se um segredo aparecer em algum arquivo, parar e avisar antes de commitar.

## Regras de dados
- Objetos em `raw/` nunca são sobrescritos nem apagados, exceto a correção
  estrita de PTAX vazia definida em RF-13: somente
  `raw/bcb_ptax/group_id=24587/data=<data>/cotacao.json` pode ser substituída
  quando o objeto existente tem `"value": []` e a nova resposta PTAX da mesma
  data contém ao menos um boletim de fechamento (`tipoBoletim` começa com
  `"Fechamento"`). Respostas com somente abertura e intermediários não
  autorizam a correção. Registrar no
  log os hashes antigo e novo; nenhuma outra chave pode ser substituída.
- Nunca inventar ou interpolar dado de um dia sem coleta: o dia fica como lacuna.
- Preço ausente é nulo, nunca zero.
- A silver segue o contrato comum da turma (nomes e tipos das colunas).

## Gates de cada etapa
Persona, objetivos, spec, plan, tasks e só depois código. Cada etapa é
revisada pelo aluno antes de seguir para a próxima.

## Convenção de commits
`tipo(T-xx): descrição [RF-yy]`, uma coisa por commit.
Exemplo: `feat(T-05): gravador do raw recusa sobrescrita [RF-02]`
