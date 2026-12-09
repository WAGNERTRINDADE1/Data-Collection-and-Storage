# ADR-002 — Política de repetição da coleta

**Status:** aceita

## Contexto

Falhas transitórias de rede e respostas HTTP com erro podem interromper uma
requisição da coleta. A retomada deve preservar o raw imutável e continuar
tentando as outras chaves da data.

## Decisão

Cada busca de fonte e gravação no raw terá até três tentativas no total. Entre
elas, haverá esperas de 2 e 4 segundos, respectivamente. Esses intervalos são
hipóteses iniciais e podem ser revistos com evidência operacional.

O timeout HTTP será de 30 segundos, também como hipótese. Conflitos de conteúdo
em uma chave raw existente não serão repetidos nem sobrescritos: serão
registrados como aviso e a coleta seguirá para as demais chaves.

## Alternativas

- Uma única tentativa, com falha imediata: não permite recuperação de
  interrupções transitórias.
- Repetir indefinidamente: pode impedir que a coleta termine e reporte as
  demais fontes.

## Requisitos relacionados

RF-01, RF-03, RF-04, RF-05 e RF-12.
