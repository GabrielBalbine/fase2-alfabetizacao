# FinOps: estimativa de custo com quantidades medidas

Gerado por `src/monitoramento/finops.py` em 20/12/2026 15:15 (horário de Brasília), no projeto do grupo no sandbox do BigQuery.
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
| Ingestão da fonte para a Bronze | `b09591c2` | 7 | 259,0 | 259,0 (1) |
| Construção da Silver (staging) | `7583c239` | 6 | 430,2 | 576,0 |
| Regras de qualidade | `7583c239` | 60 | 918,3 | 1.561,0 |
| Publicação da Silver (cópia) | `7583c239` | 6 | 0,0 | 0,0 |
| **Total por execução completa** | | | | **2.396,0** |

(1) Sem acesso aos metadados dos jobs de outro integrante: vale o que a métrica registrou como processado.

- As regras de qualidade faturam 1.561,0 MiB para 918,3 MiB processados: são
  60 consultas, e muitas leem menos que o mínimo de 10 MB por consulta e por tabela.
- A publicação da Silver é uma cópia de tabela: 0 bytes processados.
- Verificação de saúde de hora em hora: 1 consulta pequena por vez, cobrada pelo mínimo. São 720
  por mês, cerca de 7,0 GiB.

## Armazenamento medido

| Dataset | Tamanho lógico (GiB) | Observação |
|---|---|---|
| bronze | 0,613 | Cada ingestão acrescenta uma cópia inteira da fonte: cerca de 0,613 GiB por ingestão |
| silver | 1,848 | Inclui o staging (`stg_*`), 0,924 GiB, que duplica as tabelas publicadas |

## Custo mensal projetado em produção (mesmo desenho, projeto com faturamento)

| Cenário | Execuções por mês | Consulta (GiB por mês) | Custo de consulta | Armazenamento no 12º mês (GiB) | Custo de armazenamento no 12º mês | Total no 12º mês |
|---|---|---|---|---|---|---|
| Execução diária (desenho atual) | 30 | 77,2 | US$ 0,00 (sem faixa gratuita: US$ 0,47) | 223,2 | US$ 4,90 (sem faixa gratuita: US$ 5,13) | US$ 4,90 |
| Ingestão só quando a fonte muda (até 1 vez por mês) | 1 | 9,4 | US$ 0,00 (sem faixa gratuita: US$ 0,06) | 9,8 | US$ 0,00 (sem faixa gratuita: US$ 0,23) | US$ 0,00 |

Leitura:
- O processamento é pequeno: mesmo com execução diária, fica em 77,2 GiB por mês, dentro
  do 1 TiB gratuito. Sem a faixa gratuita, seriam US$ 0,47 por mês.
- O que cresce é o armazenamento da Bronze, porque cada ingestão acrescenta a fonte inteira. Com execução
  diária, o armazenamento chega a 223,2 GiB em 12 meses. O indicador é anual, e a última
  modificação das tabelas da fonte foi em 14/01, 24/03 e 07/12/2026: ingerir só quando a fonte muda mantém o armazenamento
  perto de 9,8 GiB, sem perder nenhuma versão. A verificação de saúde já detecta essa mudança
  pelos metadados da fonte, sem custo.
- Esses valores não incluem o streaming nem o Gold, que ainda não existem no repositório.

## Sandbox: o limite que importa para o grupo

No sandbox, o armazenamento tem limite de 10 GiB para toda a vida do projeto, e apagar dados
não devolve a cota (https://cloud.google.com/bigquery/docs/sandbox).

- Armazenado hoje: 2,46 GiB.
- Estimativa conservadora do que já foi gravado, supondo que toda gravação conta: 3,38 GiB
  (2 construções de staging e 1 publicação da Silver, além da Bronze).
- Cada execução completa da Silver grava cerca de 1,85 GiB (staging + publicação).
- A Bronze tem 3.867.999 linhas de `alunos`; a fonte, já com 2025, tem 6.090.791. A reingestão da Bronze e a
  próxima Silver vão gravar mais que isso. Por isso, os testes de reprodutibilidade usam dry run, que não grava nada.

## Boas práticas aplicadas

- `alunos` (a maior tabela) é particionada por ano e agrupada por `sigla_uf` e `id_municipio` na Silver.
- A publicação da Silver é uma cópia de tabela (0 bytes processados), não uma nova consulta.
- Dry run antes de executar: `silver.py --dry-run` e `explorar_fonte.py --dry-run` estimam os bytes sem custo.
- A exploração da fonte tem trava de bytes por consulta (`maximum_bytes_billed`).
- A fonte e o projeto ficam na mesma localização (US): não há transferência entre regiões.
- O monitoramento lê metadados (gratuitos) e faz uma única consulta por verificação.
- O armazenamento é colunar (nativo do BigQuery), então cada consulta lê só as colunas que usa.

## Recomendações ainda não aplicadas

- Ingerir na Bronze só quando a fonte mudar (decisão do grupo, porque muda a ingestão).
- Juntar as regras de qualidade de uma mesma tabela em menos consultas, para reduzir o efeito do mínimo de 10 MB.
- Particionar a Bronze pela data de ingestão: as partições antigas, sem alteração há 90 dias, passam a ser
  cobradas como longo prazo (US$ 0,0160 em vez de US$ 0,0230 por GiB por mês).
- Em produção, dar expiração curta às tabelas `stg_*`. No sandbox isso não ajuda, porque apagar não devolve a cota.
