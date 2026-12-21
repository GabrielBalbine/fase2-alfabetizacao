# FinOps: estimativa de custo com quantidades medidas

Gerado por `src/monitoramento/finops.py` em 20/12/2026 21:43 (horário de Brasília), no projeto do grupo no sandbox do BigQuery.
As quantidades vêm da tabela de métricas, dos metadados dos jobs e do tamanho das tabelas. Os preços são os da
página oficial (https://cloud.google.com/bigquery/pricing), consultada em 20/12/2026, região US.

## Preços usados

| Serviço | Unidade | Preço unitário | Faixa gratuita |
|---|---|---|---|
| Consulta sob demanda | TiB processado | US$ 6,25 | 1 TiB por mês |
| Armazenamento lógico ativo | GiB por mês | US$ 0,0230 | 10 GiB por mês |
| Armazenamento lógico de longo prazo (90 dias sem alteração) | GiB por mês | US$ 0,0160 | (mesma faixa) |
| Carga em lote | - | sem custo (pool compartilhado) | - |

A página publica o armazenamento por GiB-hora; a conversão usa 730 horas por mês, a mesma do exemplo da
página (1 TiB por um mês = US$ 23,552). Cada consulta paga no mínimo 10 MB, e cada tabela
referenciada também.

## Processamento medido por execução

| Etapa | Execução | Jobs | Processado (MiB) | Faturado (MiB) |
|---|---|---|---|---|
| Ingestão da fonte para a Bronze | `9586fedc` | 7 | 408,0 | 408,0 (1) |
| Construção da Silver (staging) | `7583c239` | 6 | 430,2 | 576,0 (2) |
| Regras de qualidade | `7583c239` | 60 | 918,3 | 1.561,0 (2) |
| Publicação da Silver (cópia) | `7583c239` | 6 | 0,0 | 0,0 |
| Construção do Gold | `68cf4973` | 4 | 148,7 | 258,0 |
| **Total por execução completa** | | | | **2.803,0** |

(1) Sem acesso aos metadados dos jobs de outro integrante: vale o que a métrica registrou como processado.

(2) Medido pelo dono dos jobs, nesta mesma execução, em 20/12/2026.

- As regras de qualidade faturam 1.561,0 MiB para 918,3 MiB processados: são
  60 consultas, e muitas leem menos que o mínimo de 10 MB por consulta e por tabela.
- A publicação da Silver é uma cópia de tabela: 0 bytes processados.
- O Gold grava 4,6 MiB por execução, substituindo a anterior.
- Verificação de saúde de hora em hora: 1 consulta pequena por vez, cobrada pelo mínimo. São 720
  por mês, cerca de 7,0 GiB.

## Streaming medido

- 8 micro-lotes, 200 eventos. Um micro-lote faz 4 consultas e fatura 50 MiB:
  - leitura da fila e do ponteiro: 20 MiB
  - deduplicação: 10 MiB
  - proteção contra regravação: 10 MiB
  - atualização dos eventos no Gold: 10 MiB
- Cada consulta lê poucos KiB, mas paga o mínimo de 10 MB por tabela. O custo depende do número de
  micro-lotes, não do número de eventos.
- As cargas em lote (eventos, ponteiro e métricas) não têm custo.

| Cadência | Micro-lotes por mês | Consulta (TiB por mês) | Custo sem faixa gratuita |
|---|---|---|---|
| 1 micro-lote por hora | 720 | 0,034 | US$ 0,21 |
| 1 micro-lote por minuto (contínuo) | 43.200 | 2,060 | US$ 12,87 |

## Armazenamento medido

| Dataset | Tamanho lógico (GiB) | Observação |
|---|---|---|
| bronze | 1,578 | Cada ingestão acrescenta uma cópia inteira da fonte: cerca de 0,964 GiB por ingestão |
| silver | 1,848 | Inclui o staging (`stg_*`), 0,924 GiB, que duplica as tabelas publicadas |
| gold | 0,005 | Só agregados; substituído a cada execução |
| streaming | 0,0001 | 770 bytes por evento, somando fila e eventos |

## Custo mensal projetado em produção (mesmo desenho, projeto com faturamento)

| Cenário | Execuções por mês | Consulta (GiB por mês) | Custo de consulta | Armazenamento no 12º mês (GiB) | Custo de armazenamento no 12º mês | Total no 12º mês |
|---|---|---|---|---|---|---|
| Execução diária (desenho atual) | 30 | 89,2 | US$ 0,00 (sem faixa gratuita: US$ 0,54) | 350,6 | US$ 7,83 (sem faixa gratuita: US$ 8,06) | US$ 7,83 |
| Ingestão só quando a fonte muda (até 1 vez por mês) | 1 | 9,8 | US$ 0,00 (sem faixa gratuita: US$ 0,06) | 15,0 | US$ 0,12 (sem faixa gratuita: US$ 0,35) | US$ 0,12 |

Leitura:
- O processamento é pequeno: mesmo com execução diária, fica em 89,2 GiB por mês, dentro
  do 1 TiB gratuito. Sem a faixa gratuita, seriam US$ 0,54 por mês.
- O que cresce é o armazenamento da Bronze, porque cada ingestão acrescenta a fonte inteira. Com execução
  diária, o armazenamento chega a 350,6 GiB em 12 meses. O indicador é anual, e a última
  modificação das tabelas da fonte foi em 14/01, 24/03 e 07/12/2026: ingerir só quando a fonte muda mantém o armazenamento
  perto de 15,0 GiB, sem perder nenhuma versão. A verificação de saúde já detecta essa mudança
  pelos metadados da fonte, sem custo.
- Os cenários acima incluem o Gold e não incluem as consultas do streaming, porque dependem da cadência:
  - 1 micro-lote por hora: o total de consultas da execução diária vai a 0,12 TiB por mês, US$ 0,00 (sem faixa gratuita: US$ 0,76).
  - 1 micro-lote por minuto (contínuo): o total de consultas da execução diária vai a 2,15 TiB por mês, US$ 7,17 (sem faixa gratuita: US$ 13,42).

## Sandbox: o limite que importa para o grupo

No sandbox, o armazenamento tem limite de 10 GiB para toda a vida do projeto, e apagar dados
não devolve a cota (https://cloud.google.com/bigquery/docs/sandbox).

- Armazenado hoje: 3,43 GiB.
- Estimativa conservadora do que já foi gravado, supondo que toda gravação conta: 4,36 GiB
  (2 construções de staging e 1 publicação da Silver, 2 do Gold, além da Bronze e do streaming).
- Cada execução completa da Silver grava cerca de 1,85 GiB (staging + publicação).
- A Silver tem 3.867.999 linhas de `alunos`, de 2023 e 2024. Com 2025 seriam 6.090.791, e cada execução gravaria
  cerca de 2,9 GiB: a segunda passaria do limite. Por isso o grupo deixou 2025 só na Bronze.

## Boas práticas aplicadas

- `alunos` (a maior tabela) é particionada por ano e agrupada por `sigla_uf` e `id_municipio` na Silver.
- A publicação da Silver é uma cópia de tabela (0 bytes processados), não uma nova consulta.
- Dry run antes de executar: `silver.py --dry-run` e `explorar_fonte.py --dry-run` estimam os bytes sem custo.
- A exploração da fonte tem trava de bytes por consulta (`maximum_bytes_billed`).
- A fonte e o projeto ficam na mesma localização (US): não há transferência entre regiões.
- O monitoramento lê metadados (gratuitos) e faz uma única consulta por verificação.
- O armazenamento é colunar (nativo do BigQuery), então cada consulta lê só as colunas que usa.
- A orquestração (`src/orquestracao/pipeline.py`) só ingere na Bronze as tabelas que mudaram na fonte.

## Recomendações ainda não aplicadas

- No streaming contínuo, guardar o ponteiro e os `event_id` recentes fora do BigQuery (ou usar Pub/Sub), para
  não pagar o mínimo por consulta a cada micro-lote.
- Juntar as regras de qualidade de uma mesma tabela em menos consultas, para reduzir o efeito do mínimo de 10 MB.
- Particionar a Bronze pela data de ingestão: as partições antigas, sem alteração há 90 dias, passam a ser
  cobradas como longo prazo (US$ 0,0160 em vez de US$ 0,0230 por GiB por mês).
- Em produção, dar expiração curta às tabelas `stg_*`. No sandbox isso não ajuda, porque apagar não devolve a cota.
