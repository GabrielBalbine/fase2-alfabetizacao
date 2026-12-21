# Pipeline Híbrido para Análise da Alfabetização no Brasil

Tech Challenge - Fase 2 - FIAP / PosTech (AI Scientist)

Pipeline de dados (batch + streaming) em nuvem, na Arquitetura Medalhão (Bronze, Silver e Gold), sobre os dados públicos do indicador de alfabetização do INEP.

## Equipe:
- Gabriel Balbine de Andrades 
- Gerferson André Silva Costa 
- Giulliano Alves Souza Machado 

> **Status em 20/12/2026:** ingestão batch, camada Bronze, camada Silver, qualidade de dados, monitoramento e FinOps implementados e executados no BigQuery. Streaming, camada Gold e painel local implementados e executados no BigQuery em 20/12/2026, sobre a Silver de 2023 e 2024. Também há validação cruzada, orquestração e infraestrutura como código. O que falta está listado como pendente no [checklist](#checklist-de-pendências). Este README só descreve como implementado o que existe no repositório.

## Sumário
1. [Contexto do desafio](#contexto-do-desafio)
2. [Fonte de dados](#fonte-de-dados)
3. [Arquitetura prevista](#arquitetura-prevista)
4. [O que já foi feito](#o-que-já-foi-feito)
5. [Ingestão batch e camada Bronze](#ingestão-batch-e-camada-bronze)
6. [Camada Silver](#camada-silver)
7. [Qualidade de dados](#qualidade-de-dados)
8. [Streaming](#streaming)
9. [Camada Gold](#camada-gold)
10. [Painel local](#painel-local)
11. [Orquestração](#orquestração)
12. [Infraestrutura como código](#infraestrutura-como-código)
13. [Monitoramento](#monitoramento)
14. [FinOps](#finops)
15. [Decisões arquiteturais](#decisões-arquiteturais)
16. [Aplicação em IA](#aplicação-em-ia)
17. [Como executar](#como-executar)
18. [Checklist de pendências](#checklist-de-pendências)
19. [Limitações conhecidas](#limitações-conhecidas)

## Contexto do desafio

A alfabetização na infância é um dos pilares do desenvolvimento educacional, social e econômico do país. O **Compromisso Nacional Criança Alfabetizada** mobiliza União, estados, Distrito Federal e municípios para que as crianças estejam alfabetizadas até o final do 2º ano do ensino fundamental.

Para apoiar a definição de parâmetros nacionais, o INEP realizou em 2023 a **Pesquisa Alfabetiza Brasil**, que definiu o ponto de corte de **743 pontos** na escala de proficiência do Saeb: a partir dele, uma criança é considerada alfabetizada. Com base nesse parâmetro foi criado o **Indicador Criança Alfabetizada**, o percentual de estudantes que atingem esse patamar.

O Tech Challenge simula o trabalho de uma equipe de engenharia de dados em uma organização pública de análise educacional: integrar fontes heterogêneas (metas nacionais, estaduais e municipais, dados territoriais, microdados de alunos e indicadores) em um pipeline escalável, com qualidade, monitoramento e controle de custos, que sirva para dashboards, análises de desigualdade educacional e, na Fase 3, para treinar um modelo preditivo.

### Meta de 2030: duas leituras diferentes
- **Aspiração:** o Compromisso Nacional tem como aspiração a universalização da alfabetização até 2030.
- **Trajetória pactuada:** as tabelas oficiais trazem metas anuais mensuráveis de 2024 a 2030. Para a rede pública, a coluna `meta_alfabetizacao_2030` traz o valor 80.

Diretriz do projeto: ao calcular a distância até a meta, usar a **meta pactuada da fonte**. A leitura de universalização, se for apresentada, deve ser identificada como **cenário aspiracional**, sem misturar as duas leituras sem avisar.

### O que o pipeline precisa entregar
- Ingestão **batch** (histórico) e **streaming** (eventos simulados), com tratamento de evento inválido ou duplicado e coluna que identifique a origem do dado.
- Camadas **Bronze** (bruto, com histórico preservado), **Silver** (tratado e integrado) e **Gold** (analítica), usando todas as 6 entidades.
- **Qualidade de dados** com regras bloqueantes e informativas, taxa de correspondência dos JOINs e demonstração de uma execução falhando.
- **Monitoramento** com métricas persistidas, alerta de falha e latência medida de verdade.
- **FinOps** com tabela de custo baseada em quantidades medidas.
- Execução **real em nuvem**, com evidências, e **reprodutibilidade** a partir do README.

## Fonte de dados

Dataset `br_inep_avaliacao_alfabetizacao`, da plataforma [Base dos Dados](https://basedosdados.org), disponível no BigQuery. Volumes medidos em 22/11/2026:

| Entidade | Tabela | Conteúdo | Linhas | Tamanho (MiB) |
|---|---|---|---|---|
| Dados de alunos | `alunos` | microdado individual: proficiência, presença, caderno, alfabetizado, peso amostral | 3.867.999 | 256,1 |
| Município | `municipio` | indicador por município, ano, série e rede | 23.995 | 1,75 |
| UF | `uf` | indicador por UF, ano, série e rede | 145 | 0,01 |
| Meta Brasil | `meta_alfabetizacao_brasil` | trajetória nacional 2024-2030 | 3 | < 0,01 |
| Meta UF | `meta_alfabetizacao_uf` | trajetória estadual | 81 | 0,01 |
| Meta município | `meta_alfabetizacao_municipio` | trajetória municipal | 10.704 | 1,1 |
| Dicionário | `dicionario` | tradução dos códigos de rede, série, presença e demais categorias | 27 | < 0,01 |

Evidência: `evidencias/tamanho-tabelas-fonte.png` e `evidencias/explorando-tabelas.md`.

## Arquitetura prevista

Fluxo geral: fontes (BigQuery da Base dos Dados e eventos simulados) -> Bronze (bruto) -> Silver (limpo e integrado, com validações de qualidade) -> Gold (indicadores, meta vs resultado, evolução temporal e dataset para a Fase 3), com monitoramento e controle de custos atravessando as etapas.

**Implementado até agora:** fonte (batch) -> Bronze -> Silver (staging -> regras de qualidade -> publicação), no BigQuery, com métricas de todas essas etapas, alerta de falha e verificação de saúde. Também: streaming (fila simulada -> micro-lotes -> Gold), camada Gold e painel local, executados no BigQuery.

**Diagrama da arquitetura** (só o que está implementado):

```mermaid
flowchart LR
  inep["Base dos Dados<br/>INEP, BigQuery público"] --> bronze["Bronze<br/>cópia fiel, com histórico"]
  bronze --> staging["Silver (staging)<br/>limpa e padronizada"]
  staging --> qual{"Qualidade<br/>60 regras"}
  qual -- "passou nas bloqueantes" --> silver["Silver publicada"]
  qual -. "falhou: não publica" .-> alerta["Alerta"]
  silver --> gold["Gold<br/>indicadores, metas, Fase 3"]
  prod["Produtor<br/>eventos simulados"] --> fila["Fila"] --> micro["Micro-lotes<br/>validação e dedup"]
  micro -- "origem = simulado" --> gold
  micro -- "inválidos" --> quar["Quarentena"]
  gold --> painel["Painel Streamlit (local)"]
  gold --> retrato["Retrato em CSV"] --> site["Site público (Vercel)"]
```

Todas as etapas gravam métricas em `bronze.metricas_execucao`, lidas pela verificação de saúde e pelo painel.

## O que já foi feito

- Repositório criado e organizado, com `.env.example`, `.gitignore` e `requirements.txt`; credenciais e configuração local fora do Git.
- Projeto no Google Cloud configurado, em modo **sandbox** (sem faturamento), e dataset `bronze` criado no BigQuery, na mesma localização da fonte (US).
- **Ingestão batch das 7 tabelas** (as 6 entidades obrigatórias e o dicionário), executada na nuvem, com contagem de linhas conferida contra a fonte.
- **Bronze** com escrita por acréscimo (`WRITE_APPEND`), histórico preservado (provado na tabela `uf`) e colunas de rastreabilidade.
- **Métricas de execução** gravadas e acumuladas na tabela `bronze.metricas_execucao`.
- **Evidências** de execução (job_id, contagens e prints) na pasta `evidencias/`.
- Justificativa do acesso à fonte (custo e atualização), descrita abaixo.
- **Exploração da fonte** (esquema, dicionário, nulos, faixas, chaves e JOINs) para desenhar a Silver e as regras: `evidencias/exploracao-fonte.md`.
- **Silver** com as 6 entidades tratadas, códigos traduzidos pelo dicionário, chaves normalizadas e metas em formato longo, publicada só depois da validação.
- **Qualidade de dados** com 60 regras (bloqueantes, informativas e medidas), taxa de correspondência dos JOINs, resultado persistido e uma execução com falha demonstrada.
- **Monitoramento** com alerta de falha por webhook, verificação de saúde do pipeline (falhas, fonte mais nova que a Bronze, expiração de tabelas) e latência medida.
- **FinOps** com custo projetado a partir de quantidades medidas e preços oficiais, incluindo o limite de armazenamento do sandbox: `evidencias/finops-estimativa.md`.
- **Anomalias da fonte investigadas e documentadas** (a tabela `uf` perdeu 2023 e 2024 na fonte; a linha de base das metas de 2023 diverge do indicador em 186 municípios): `evidencias/anomalias-fonte.md`.

## Ingestão batch e camada Bronze

### Escopo
Ingestão batch das 6 tabelas obrigatórias (`alunos`, `municipio`, `uf`, `meta_alfabetizacao_brasil`, `meta_alfabetizacao_uf`, `meta_alfabetizacao_municipio`) e do `dicionario`, do dataset `br_inep_avaliacao_alfabetizacao` (Base dos Dados), para o dataset `bronze` no BigQuery. O código está em `src/ingestao/ingestao_bronze.py`.

### Acesso à fonte: BigQuery direto
**Por que:** as tabelas já existem nativamente no BigQuery. Lê-las direto evita baixar e reenviar arquivos, e cada execução lê o estado atual da fonte. O dataset de destino fica na mesma localização da fonte (US), o que é necessário para a consulta funcionar.

**Custo (quantidades medidas em 22/11/2026):** uma execução completa processou cerca de 271,5 milhões de bytes (aproximadamente 259 MiB), medidos por dry run e confirmados nos jobs. Como origem e destino estão na mesma nuvem e localização, não houve transferência entre nuvens nem entre regiões. O ambiente é o sandbox do BigQuery (sem faturamento), então o custo desta execução foi zero; a projeção de custo do mesmo desenho em produção está na seção [FinOps](#finops).

**Quando a fonte for atualizada:** cada execução lê a versão atual da fonte e acrescenta uma cópia completa com um novo `_ingestion_id`; as versões anteriores continuam na Bronze. Consequência: linhas que não mudaram se repetem entre execuções, então a camada Silver deve usar a ingestão mais recente de cada tabela. Ainda não há detecção de mudanças incremental.

### Bronze: política de escrita e histórico
- Escrita com `WRITE_APPEND`: uma execução nunca apaga a anterior.
- Os dados são copiados sem transformação (nulos e valores da fonte são preservados).
- Colunas de rastreabilidade acrescentadas a cada tabela: `_ingestion_id` (identifica a execução), `_ingestion_ts` (momento da ingestão) e `_source_table` (tabela de origem).
- Prova de histórico: a tabela `uf` foi ingerida em duas execuções (22/11/2026, 16:26:54 e 16:37:58 UTC), cada uma com 145 linhas, e as duas coexistem na Bronze. Evidência: `evidencias/bronze-uf-historico.png`.

### Volume ingerido (execução completa de 22/11/2026)
| Tabela | Linhas (fonte = Bronze) | Bytes processados |
|---|---|---|
| alunos | 3.867.999 | 268.545.240 |
| municipio | 23.995 | 1.832.061 |
| meta_alfabetizacao_municipio | 10.704 | 1.151.232 |
| uf | 145 | 10.330 |
| meta_alfabetizacao_uf | 81 | 7.374 |
| dicionario | 27 | 1.174 |
| meta_alfabetizacao_brasil | 3 | 270 |

Os `job_id` de cada tabela estão em `evidencias/bronze-execucao-completa.txt`.

### Métricas de execução
Cada tabela ingerida gera uma linha na tabela `bronze.metricas_execucao` (BigQuery), com `run_id`, `etapa`, `tabela`, `inicio`, `fim`, `duracao_s`, `linhas_entrada`, `linhas_saida`, `status`, `job_id`, `bytes_processados` e `erro`. As linhas se acumulam entre execuções. Se uma etapa falhar, a métrica é gravada com status `FALHA` e o processo termina com erro. Evidência: `evidencias/bronze-metricas-execucao.png`.

Observação: `duracao_s` inclui as consultas de contagem e a gravação da própria métrica, então nas tabelas pequenas ela é dominada por esse custo fixo (cerca de 5 s), e não pela cópia dos dados.

O formato final da tabela será alinhado com o restante do pipeline. O alerta de falha e a verificação de saúde estão na seção [Monitoramento](#monitoramento).

## Camada Silver

### Escopo
Código em `src/silver/silver.py`, com a configuração comum em `src/comum/config.py`. A Silver lê a Bronze e grava o dataset `silver` no BigQuery, na mesma localização (US). São 6 tabelas, uma por entidade:

| Tabela | Origem na Bronze | Chave | Linhas (20/12/2026) |
|---|---|---|---|
| `alunos` | alunos | ano, id_aluno | 3.867.999 |
| `indicador_municipio` | municipio | ano, id_municipio, serie, rede | 23.995 |
| `indicador_uf` | uf | ano, sigla_uf, serie, rede | 145 |
| `meta_municipio` | meta_alfabetizacao_municipio | ano_referencia, id_municipio, rede, ano_meta | 74.928 |
| `meta_uf` | meta_alfabetizacao_uf | ano_referencia, sigla_uf, rede, ano_meta | 567 |
| `meta_brasil` | meta_alfabetizacao_brasil | ano_referencia, rede, ano_meta | 21 |

O desenho partiu da exploração da fonte (`src/exploracao/explorar_fonte.py`, resultado em `evidencias/exploracao-fonte.md`).

### Tratamentos
- **Versão mais recente de cada registro.** Para cada chave, a Silver usa a linha da ingestão mais recente em que ela aparece, considerando só ingestões que a Bronze registrou com `SUCESSO` em `metricas_execucao`. Não basta pegar a última ingestão inteira: entre 22/11 e 20/12/2026 a fonte apagou 2023 e 2024 da tabela `uf` (ver `evidencias/anomalias-fonte.md`). Registros que sumiram da fonte continuam na Silver, com `_presente_na_ultima_ingestao = FALSE`.
- **Tradução pelo dicionário.** As colunas `serie`, `rede`, `presenca`, `preenchimento_caderno` e `alfabetizado` ganham uma coluna `<coluna>_descricao`. Um código sem correspondência vira `desconhecido`, contado por uma regra de qualidade. Um código nulo continua nulo.
- **Chaves normalizadas e integração das 6 entidades.**
  - A `sigla_uf` é derivada dos 2 primeiros dígitos do código IBGE do município. Com ela, alunos, indicadores e metas se cruzam por ano, território, rede e série. A exploração confirmou que 100% dos municípios existem no diretório oficial de municípios.
  - A rede das metas vem como texto (`Municipal`, `Pública`) e foi convertida para o código usado nos indicadores (`3` e `5`). A correspondência foi medida nos dados, não suposta: a taxa de referência da meta é igual à do indicador em 5.352 de 5.352 municípios e em 25 de 25 UFs (2024). Evidência: `evidencias/silver-correspondencia-rede.md`. O texto original fica em `rede_fonte`.
  - As metas estão em formato longo: uma linha por `ano_meta` (2024 a 2030), com o ano da trajetória em `ano_referencia` e a linha de base em `taxa_alfabetizacao_referencia`. Para comparar meta e resultado, o Gold cruza `ano_meta` com o `ano` do indicador, no mesmo território e na mesma rede. A série é sempre o 2º ano, o único valor da fonte.
- **Nulos preservados.** Nenhum nulo é preenchido com zero. As proporções por nível de 2023 vêm nulas da própria fonte.
- **Nomes e tipos.** A fonte já vem em snake_case e tipada (conferido na exploração), e a Silver mantém os nomes e tipos.
- **Linhagem.** Toda tabela tem `origem_dado` (`oficial`, para a união com os eventos do streaming), `_bronze_ingestion_id`, `_bronze_ingestion_ts`, `_presente_na_ultima_ingestao`, `_silver_run_id` e `_silver_ts`.
- **Custo.** A tabela `alunos` é particionada por ano e agrupada por `sigla_uf` e `id_municipio`. A construção das 6 tabelas processou 451.134.253 bytes (cerca de 430 MiB), e a publicação é uma cópia de tabela, que não cobra bytes.

### Fluxo de publicação
1. Cada tabela é construída em staging (`silver.stg_<tabela>`).
2. As regras de qualidade rodam sobre o staging.
3. Se nenhuma regra bloqueante falhar, o staging é copiado para a tabela publicada (`silver.<tabela>`). Se alguma falhar, nada é publicado, as tabelas publicadas continuam como estavam e o processo termina com erro.

O Gold deve ler só as tabelas publicadas, nunca as `stg_*`. Cada etapa grava uma linha em `bronze.metricas_execucao`, no mesmo formato da Bronze (etapas `silver_staging`, `qualidade` e `silver`).

## Qualidade de dados

### Regras
Catálogo em `src/qualidade/regras.py`. A execução fica em `src/qualidade/validar.py`, chamada pela Silver antes de publicar. São 60 regras em três tipos:
- **Bloqueante (36):** integridade da carga. Se falhar, a Silver não é publicada.
- **Informativa (17):** conteúdo que pode variar sem invalidar a carga. Se falhar, vira alerta e a execução segue.
- **Medida (7):** estados válidos que vale acompanhar, sem limiar.

| Grupo | Regras | Tipo |
|---|---|---|
| Contagem: linhas da Silver = registros distintos da Bronze | 6 | Bloqueante |
| Chave única e chave sem nulos | 12 | Bloqueante |
| Taxas, metas e proporções entre 0 e 100 | 5 | Bloqueante |
| `id_municipio` com 7 dígitos e UF derivada | 6 | Bloqueante |
| Rede das metas com código correspondente | 3 | Bloqueante |
| Dicionário sem código com dois significados | 1 | Bloqueante |
| Taxa de correspondência dos JOINs | 3 + 1 | Bloqueante + informativa |
| Códigos fora do dicionário (`desconhecido`) | 6 | Informativa |
| Conteúdo: soma das proporções, nulos fora de 2023, linha de base das metas, proficiência x preenchimento, peso amostral, alunos sem município, caderno | 10 | Informativa |
| Registros removidos da fonte e municípios sem meta | 7 | Medida |

O resultado de cada regra fica em `silver.resultados_qualidade`, por acréscimo, com `run_id`, regra, tipo, valor, limiar, status e `job_id`.

### Taxa de correspondência dos JOINs

| JOIN | Chave | Resultado | Limiar | Justificativa |
|---|---|---|---|---|
| alunos -> indicador_municipio | ano, id_municipio, serie, rede | 99,81% | >= 99,5% (bloqueante) | A diferença são municípios com alunos avaliados e sem indicador publicado. Na fonte de 20/12/2026, 99,84%. |
| meta_municipio -> indicador_municipio | id_municipio, rede | 100,00% | >= 99,5% (bloqueante) | A meta é calculada a partir do indicador, então todo município com meta deve ter indicador. |
| meta_uf -> meta_brasil | ano_referencia, rede | 100,00% | 100% (bloqueante) | São 3 trajetórias, e todas precisam existir nas duas tabelas. |
| meta_uf -> indicador_uf | sigla_uf, rede | 92,59% | 100% (informativa) | DF e RR não têm indicador da rede 5 em 2023 e 2024. No Gold, isso vira "sem resultado". |

### Execução de 20/12/2026
Execução `7583c239`: 60 regras, nenhuma falha bloqueante e 3 alertas:
- correspondência meta_uf -> indicador_uf de 92,59%;
- 186 municípios com a linha de base da meta de 2023 diferente do indicador;
- 18 alunos com caderno fora do padrão.

Medidas: 148 municípios com indicador da rede municipal e sem meta, e nenhum registro removido da fonte (a Bronze atual só tem a ingestão de 22/11). Os alertas estão explicados em `evidencias/anomalias-fonte.md`. Log completo: `evidencias/silver-execucao.txt`.

### Demonstração de uma execução falhando
`python src/silver/silver.py --simular-falha` injeta a cópia de uma linha no staging do indicador municipal. Na execução `02e82dd1`, as regras bloqueantes `contagem_indicador_municipio` e `chave_unica_indicador_municipio` falharam, a publicação foi interrompida e o processo terminou com erro. As tabelas publicadas continuaram com a execução `7583c239`, conferido pelo `_silver_run_id`. A etapa `qualidade` foi registrada com status `FALHA` em `metricas_execucao`, com o nome das regras. Log: `evidencias/qualidade-execucao-com-falha.txt`.

## Streaming

Código em `src/streaming/`. Os eventos são **simulados** e levam `origem = 'simulado'` do produtor até o Gold.

> **Execução de 20/12/2026 no BigQuery** (`evidencias/streaming/execucao.md`): 200 mensagens em 8 micro-lotes, das quais 140 válidas, 32 inválidas e 28 duplicadas. Em cada rodada, as contagens do consumidor bateram com as do produtor.

| Rodada | Como rodou | Latência p50 | p95 | Máxima |
|---|---|---|---|---|
| 1 (80 mensagens) | consumidor depois do produtor | 54,5 s | 73,7 s | 74,1 s |
| 2 (120 mensagens) | produtor e consumidor ao mesmo tempo | 17,4 s | 35,5 s | 40,0 s |

A rodada 2 representa o streaming. A latência vem principalmente do próprio micro-lote. Cada um espera juntar até 30 mensagens por até 10 s e faz cerca de 7 operações no BigQuery, entre consultas e load jobs, de 1 a 3 s cada. No total, o lote levou de 14 a 24 s. Com Pub/Sub e gravação por streaming, isso cairia para segundos.

### Mensageria simulada
O sandbox não tem Pub/Sub, streaming insert nem DML. A fila é a tabela `streaming.fila_eventos`, que o produtor alimenta com load jobs em append. O consumidor lê o que vem depois do ponteiro de progresso, guardado em `streaming.controle_consumo`, também em append (o ponteiro atual é o maior valor).

`src/streaming/fila.py` define a interface (publicar, receber, confirmar) com duas implementações: `FilaBigQuery`, a real, e `FilaMemoria`, para os testes.

**Em produção, com Pub/Sub (não implementado):** o produtor publicaria num tópico, o consumidor leria de uma assinatura e confirmaria cada mensagem (`ack`) depois de gravar. O ponteiro deixaria de existir, vários consumidores poderiam rodar em paralelo e as mensagens que falhassem repetidamente iriam para um tópico de mensagens mortas. Validação, deduplicação e escrita continuariam iguais.

### Contrato do evento
| Campo | Regra |
|---|---|
| `event_id` | UUID, chave de deduplicação |
| `schema_version` | `1.0` |
| `tipo_evento` | `atualizacao_indicador`, `nova_medicao` ou `atualizacao_meta` |
| `id_municipio` ou `sigla_uf` | exatamente um dos dois, existente na Silver |
| `ano`, `rede`, `serie` | mesmos códigos e tipos da Silver; medição de ano futuro é rejeitada |
| `valor` | percentual de 0 a 100 |
| `produced_at` | data e hora com fuso, no momento da produção |
| `origem` | sempre `simulado`; um evento que se declare `oficial` é rejeitado |

As referências de validação vêm da Silver (`src/streaming/referencias.py`). Se ela estiver indisponível, o consumidor usa a última versão carregada, guardada em arquivo local, e registra `referencias_origem = 'cache'` em `streaming.metricas_lote`.

### O que acontece em cada micro-lote
1. Recebe até N mensagens, ou o que houver até o tempo limite.
2. Registra `ingested_at` e calcula `latencia_ms = ingested_at - produced_at`. Os dois carimbos são gerados em momentos e processos diferentes.
3. Valida. O evento inválido fica com `status = 'invalido'` e o motivo.
4. Deduplica por `event_id`, dentro do lote e contra o que já foi gravado.
5. Acrescenta tudo em `streaming.eventos_bronze`, com o texto original, o status e as colunas `_ingestion_id`, `_ingestion_ts` e `_source_table`.
6. Reconstrói `gold.eventos_simulados`, com o último evento válido de cada chave.
7. Avança o ponteiro, só depois de tudo gravado.
8. Grava as métricas.

A **quarentena** (`streaming.quarentena`) é uma view sobre os inválidos de `eventos_bronze`. Assim, classificação e quarentena saem da mesma gravação e não podem divergir.

### Batch vs streaming
| | Batch (dados oficiais) | Streaming (eventos simulados) |
|---|---|---|
| Frequência | quando a fonte muda, poucas vezes por ano | contínua, em micro-lotes (intervalo padrão de 20 s) |
| Latência | 3,6 min de pipeline, mas o dado pode ter semanas (ver [Latência medida](#latência-medida)) | limitada pelo intervalo do micro-lote e pelos load jobs; medida por evento e gravada por lote |
| Unidade | tabela inteira | evento |
| Garantia | cada execução é uma cópia completa; a Silver escolhe a versão mais recente | entrega **pelo menos uma vez** |
| Se falhar | nada é publicado; roda de novo | o ponteiro não avança; o lote é entregue de novo |

"Pelo menos uma vez" quer dizer que a mesma mensagem pode chegar duas vezes: o produtor pode republicar, e um lote que caiu no meio é reentregue. Por isso são necessárias duas proteções:
- **deduplicação**, para a republicação do mesmo `event_id`;
- **escrita idempotente**, para a reentrega: mensagens já gravadas são reconhecidas pela sequência e não entram outra vez, e a tabela do Gold é reconstruída a partir do bruto.

## Camada Gold

Código em `src/gold/`. Lê só as tabelas publicadas da Silver e grava apenas agregados, com `CREATE OR REPLACE TABLE ... AS SELECT`. Rodar duas vezes sobre a mesma Silver gera o mesmo conteúdo. Não há ano fixo no código. Para a orquestração, o ponto de entrada é `python src/gold/gold.py` ou a função `gold.gold.executar(run_id)`.

> **Execução de 20/12/2026 no BigQuery** (`evidencias/gold/execucao.md`): cerca de 22 s, 156 MiB processados (138 MiB na leitura do microdado) e 4,6 MiB gravados. O esquema foi confirmado pelo grupo. A Silver usada é a de 2023 e 2024: 2025 ficou de fora por decisão do grupo (ver [limite de armazenamento](#limite-de-armazenamento-do-sandbox)).

| Objeto | Grão | Conteúdo |
|---|---|---|
| `indicador_municipio` | ano, id_municipio, serie, rede | taxa, média, `alunos_avaliados`, `peso_amostral`, `ano_anterior`, `taxa_anterior`, `variacao_pp` |
| `indicador_uf` | ano, sigla_uf, serie, rede | taxa oficial, `taxa_ponderada`, `peso_alunos` (o peso), `alunos_avaliados`, `diferenca_ponderada_pp` e as colunas de evolução |
| `meta_vs_resultado` | nivel, id_territorio, ano, serie, rede | resultado, `tipo_resultado`, meta, `ano_referencia_meta`, `distancia_pp`, `situacao` |
| `dataset_fase3` | id_municipio, ano_alvo | entradas do ano anterior e o alvo |
| `eventos_simulados` | medida, nivel, id_territorio, ano, serie, rede | último evento válido do streaming |
| `vw_indicadores`, `vw_meta_vs_resultado` (views) | os mesmos, mais `origem` | união do oficial com o simulado |

### Oficial e simulado nunca se misturam
Os dois ficam em tabelas físicas separadas e só se encontram nas views, sempre com a coluna `origem`. Filtrar `origem = 'oficial'` devolve exatamente o que existia antes do streaming. Em `vw_meta_vs_resultado`, uma linha simulada pode comparar um resultado simulado com uma meta oficial (ou o contrário), e `origem_resultado` e `origem_meta` dizem de onde veio cada lado.

### Meta vs resultado
- A comparação é sempre na mesma rede e série. A fonte só tem metas para a rede municipal (municípios) e para a rede pública estadual e municipal (UFs e Brasil), a partir de 2024.
- `situacao` tem quatro estados: `atingiu`, `não atingiu`, `sem meta` e `sem resultado`. Não ter meta é diferente de não atingir.
- **Qual trajetória vale.** A meta de um mesmo ano aparece em mais de uma trajetória (`ano_referencia`). O Gold usa a mais recente entre as anteriores ao ano da meta, que é a que já era conhecida antes do resultado. A escolhida fica em `ano_referencia_meta`.
- O resultado é sempre o indicador oficial, nunca a taxa de referência da meta (ver `evidencias/anomalias-fonte.md`). A fonte não publica indicador nacional, então o resultado do Brasil é a média ponderada dos municípios, com `tipo_resultado = 'ponderado'`.

### Ponderação por alunos
`taxa_ponderada` é a média das taxas municipais ponderada pelo **peso amostral** dos alunos que preencheram a prova: a soma de `peso_aluno` em `silver.alunos`, que é o número de alunos que cada município representa. O peso fica visível em `peso_alunos`. A rede `5` soma as redes estadual e municipal, pela definição do dicionário.

A escolha foi medida, comparando com a taxa oficial publicada para cada UF (diferença média, em pontos percentuais):

| Ano, rede | Peso amostral (usado) | Contagem de alunos avaliados | Média simples dos municípios |
|---|---|---|---|
| 2023, pública (5) | 0,012 | 0,199 | 3,422 |
| 2024, pública (5) | 0,002 | 0,252 | 4,124 |
| 2024, municipal (3) | 0,005 | 0,274 | 4,118 |

O peso amostral reproduz o indicador oficial, e a média simples erra em cerca de 4 pontos. As alternativas ficam em `taxa_ponderada_alunos_avaliados` e `media_simples_municipios`. A tabela completa está em `evidencias/gold/execucao.md`.

**Resultados de 2024:** na rede municipal, 2.788 municípios atingiram a meta, 2.444 não atingiram e 216 não têm meta. Entre as UFs, na rede pública, 11 atingiram, 13 não atingiram e o DF não tem resultado oficial dessa rede. No Brasil, a média ponderada da rede pública ficou em 59,19%, abaixo da meta de 59,9%. Para conferir: a taxa nacional de referência que a fonte publica nas metas é de 59,2% em 2024, igual ao resultado. Em 2023 a referência é 55,9%, e o Gold dá 57,46%. Duas causas possíveis, não confirmadas: a linha de base das metas de 2023 já diverge do indicador em 186 municípios (`evidencias/anomalias-fonte.md`), e 79 municípios com indicador da rede pública em 2023 não têm alunos no microdado.

### Validação cruzada: microdado x indicador oficial
`src/qualidade/validacao_cruzada.py` recalcula a taxa direto dos alunos (soma do `peso_aluno` dos alfabetizados dividida pela soma do `peso_aluno` de quem preencheu a prova) e compara com a taxa publicada. É diferente da ponderação acima, que parte das taxas municipais já publicadas. Só lê a Silver e termina com código 1 se a diferença média de algum recorte passar de 0,5 ponto.

| Nível, ano, rede | Taxas comparadas | Diferença média (pp) | Iguais até 0,01 pp | Até 1 pp |
|---|---|---|---|---|
| UF, 2023, pública (5) | 23 de 24 | 0,030 | 82,6% | 100,0% |
| UF, 2024, pública (5) | 25 de 25 | 0,008 | 84,0% | 100,0% |
| Município, 2023, municipal (3) | 4.821 de 5.448 | 0,043 | 83,6% | 99,5% |
| Município, 2024, municipal (3) | 5.448 de 5.448 | 0,019 | 71,2% | 99,7% |

- **Os dois números convergem**, o que confirma o denominador (alunos avaliados), o peso, a tradução das redes e as chaves.
- **Onde não convergem:** poucos municípios passam de 1 ponto (15 dos 5.448 da rede municipal em 2024), e metade deles tem até 44 alunos avaliados. O maior caso é o município 2305100 em 2023: 91,67% publicado e 55,61% no microdado.
- **O que foi apurado:** nos oito municípios com as maiores diferenças, `alfabetizado` é coerente com o corte de 743 pontos em todos os alunos, e a taxa sem peso também não reproduz a publicada. A divergência está entre as duas tabelas da fonte, e a causa não pôde ser confirmada com os dados disponíveis.

Tabela completa e as dez maiores diferenças: `evidencias/validacao-cruzada.md`.

### Evolução temporal
`variacao_pp` é a diferença em pontos percentuais contra o ano anterior disponível, que fica explícito em `ano_anterior`. No primeiro ano da série, as três colunas são nulas.

### Dataset da Fase 3
Uma linha por município e ano-alvo, na rede que tem meta e só com dado oficial. O **alvo** é `alvo_atingiu_meta` (1 ou 0): o município atingiu a meta no ano-alvo?

| Coluna | O que é | Por que não vaza |
|---|---|---|
| `id_municipio`, `sigla_uf`, `serie`, `rede` | identificação | não dependem do resultado |
| `ano_alvo`, `ano_base` | ano previsto e o ano imediatamente anterior | servem para separar treino e teste por ano |
| `taxa_ano_base`, `media_portugues_ano_base`, `proporcao_nivel_0_ano_base` a `proporcao_nivel_8_ano_base` | indicador do município | medidos no ano anterior |
| `alunos_avaliados_ano_base`, `participacao_ano_base` | tamanho e participação | medidos no ano anterior |
| `variacao_pp_ano_base` | evolução até o ano-base | usa o ano-base e o anterior a ele |
| `taxa_uf_ano_base` | taxa oficial da UF | medida no ano anterior |
| `meta_ano_alvo` | meta do ano previsto | fixada antes: a trajetória é de um ano de referência anterior |
| `distancia_ate_meta_ano_base` | meta menos a taxa do ano-base | só usa as duas colunas acima |

O resultado do ano-alvo e a distância até a meta nesse ano **não** estão na tabela, porque deles se deduz o alvo. Um teste altera os dados do ano-alvo e confere que só o alvo muda.

**Limite atual:** com 2023 e 2024 na Silver, só existe um ano-alvo (2024), e as proporções por nível do ano-base 2023 são nulas na fonte. A separação entre treino e teste por ano só é possível depois que 2025 entrar na Silver.

## Painel local

`scripts/painel.sh` ou `streamlit run src/painel/app.py` (Windows). Quatro páginas, no menu do topo. O painel tem tema claro e escuro: segue o do sistema, e o menu ⋮ troca na hora. As cores dos gráficos foram escolhidas para funcionar nos dois:
1. **Visão geral:** o resultado do Brasil contra a meta, quantas UFs e municípios atingiram a meta, um mapa das UFs com a taxa de alfabetização e o diagrama do pipeline.
2. **Indicadores (Gold):** ranking e mapa por UF, meta vs resultado ordenado pela distância até a meta e colorido pela situação, com "sem meta" em destaque, evolução temporal e o seletor de `origem`.
3. **Streaming ao vivo:** gera eventos, consome um micro-lote e mostra contagens, latência por lote, últimos eventos no Gold e quarentena, atualizando a cada 10 segundos.
4. **Saúde do pipeline:** última execução de cada etapa e histórico, com o erro quando houver.

O mapa usa a malha das UFs do IBGE (API de malhas, qualidade mínima, 32 KB), salva em `dados/mapa/` com a sigla de cada UF acrescentada; a fonte está em `dados/mapa/FONTE.txt`. Prints: `evidencias/painel/0-capa.png`, `7-capa-escuro.png`, `5-mapa.png` e `6-meta-vs-resultado.png`.

O painel só lê, exceto pelos dois botões do streaming. Cada um mostra primeiro o dry-run e só grava depois da confirmação. As consultas leem tabelas pequenas, têm cache e trava de 200 MiB, e os bytes processados aparecem na tela.

**Modo demonstração, sem internet:** com acesso ao BigQuery, rode `python src/painel/exportar_retrato.py`, que salva um CSV por consulta em `dados/retrato/`. Depois, `scripts/painel.sh --demonstracao` (ou `streamlit run src/painel/app.py -- --demonstracao`) funciona sem rede e sem credencial. O retrato de 20/12/2026 está no repositório (3,1 MB), e os prints do painel com esses dados estão em `evidencias/painel/`.

**Versão pública:** https://fase2-alfabetizacao.vercel.app. É um site estático (HTML, CSS e JavaScript, com gráficos em Vega-Lite) na pasta `site/`, com as mesmas quatro páginas do painel e os números do retrato. Não usa o Streamlit porque a Vercel corta conexões longas, e o Streamlit depende de uma conexão aberta com o servidor: depois de alguns minutos aparecia "Connection error". Os dados do site saem de `python src/painel/exportar_site.py`, que lê o retrato, usa as mesmas funções do painel (`painel/dados.py`) e grava JSON em `site/dados/` (cerca de 4 MiB, só agregados). Não há servidor nem credencial, então não há como gravar nada. O site é publicado a cada push no `main` do fork ligado à Vercel. Para atualizar os números, exporte um retrato novo, rode `exportar_site.py` e faça o commit de `dados/retrato/` e `site/dados/`. Para abrir localmente: `python -m http.server -d site` e http://localhost:8000. O guia de uso para o grupo está em [docs/GUIA_DO_PAINEL.md](docs/GUIA_DO_PAINEL.md).

## Orquestração

`src/orquestracao/pipeline.py` encadeia Bronze, Silver (com a qualidade), Gold e verificação de saúde, chamando o código de cada etapa.

- **Dependência:** se uma etapa falha, as que dependem dela ficam `BLOQUEADA`. A verificação de saúde roda sempre, para acusar a falha.
- **Só roda o que tem novidade:** a Bronze ingere apenas as tabelas que mudaram na fonte (pelos metadados, sem custo), a Silver roda se a Bronze for mais nova e o Gold, se a Silver for mais nova. `--forcar` ignora essa regra.
- **Retentativa:** até 3 tentativas, com espera de 30 s que dobra a cada vez, só para erro passageiro (rede, erro 5xx, limite de requisições). Regra bloqueante, SQL inválido e falta de permissão ou de cota param na primeira, porque repetir não resolve. Numa retentativa da Bronze, a tabela que já entrou não é copiada de novo.
- **Agendamento:** `--diario 06:00` mantém o processo no ar e executa todo dia nesse horário, de Brasília. Uma execução com falha não derruba o agendamento, mas o computador precisa ficar ligado.
- **Falha:** cada tentativa grava sua métrica, o alerta sai pelo canal configurado e o processo termina com código diferente de zero.
- **Padrão no sandbox:** só `gold` e `saude`. A Bronze e a Silver entram com `--etapas` ou `PIPELINE_ETAPAS`, porque gravam GiB de uma [cota que não volta](#limite-de-armazenamento-do-sandbox).
- O streaming fica fora do encadeamento: o consumidor roda em paralelo, com intervalo próprio.

O dry-run das quatro etapas rodou no projeto do grupo (`evidencias/orquestracao-plano.txt`). Dependência, retentativa e bloqueio são cobertos por testes automatizados. A execução que grava, disparada pelo orquestrador, ainda não foi feita no BigQuery: as execuções registradas nas evidências foram disparadas etapa por etapa.

## Infraestrutura como código

`src/infra/infra.py` declara os 4 datasets e as 5 tabelas de controle (métricas e streaming), com localização e esquema. As tabelas de dados nascem do SQL de cada etapa.

- **Plano:** `python src/infra/infra.py` mostra a diferença entre o declarado e o que existe, sem alterar nada.
- **Aplicação:** com `--aplicar`, cria o que falta e acrescenta colunas novas. Rodar de novo não muda nada.
- **Proteção:** nunca apaga nem recria. O que exigiria recriar (localização, tipo de coluna) aparece como `CONFLITO`, e nada é aplicado.
- **Estado:** é o próprio projeto, lido pelos metadados. Não há arquivo de estado, diferente do Terraform. Em troca, o script só conhece o que está declarado nele e não acusa recurso extra criado à mão.
- **Por que não Terraform:** para 9 recursos, o cliente do BigQuery que o projeto já usa resolve sem instalar outra ferramenta, e os esquemas são os mesmos que o código usa para gravar, sem uma segunda cópia.

No projeto do grupo, o plano mostra 0 diferenças (`evidencias/infraestrutura-plano.txt`). A criação do zero é coberta por teste automatizado, não por uma execução na nuvem.

## Monitoramento

### Métricas de todas as etapas
Bronze, Silver e Qualidade gravam na mesma `bronze.metricas_execucao`, no mesmo formato, com as etapas `bronze`, `silver_staging`, `qualidade` e `silver`. O streaming e o Gold gravam na mesma tabela, com as etapas `streaming` e `gold`.

A tabela não tem colunas para inválidos, duplicados e latência. Esses números ficam em `streaming.metricas_lote`, uma linha por micro-lote. **Proposta para o grupo:** acrescentar `linhas_invalidas`, `linhas_duplicadas`, `latencia_p50_ms`, `latencia_p95_ms` e `latencia_max_ms` em `bronze.metricas_execucao`, aceitando nulo nas outras etapas.

### Alerta de falha
Código em `src/comum/alerta.py`. Quando uma regra bloqueante falha ou a Silver termina com erro, o pipeline envia uma mensagem para o webhook configurado em `ALERTA_WEBHOOK_URL` no `.env` (Discord, Slack, Google Chat e Teams aceitam webhooks). Exemplo de mensagem: "a Silver NÃO foi publicada (run ...). Regras bloqueantes com falha: ...". O endereço do webhook fica só no `.env`, nunca no código. Sem webhook configurado, o alerta aparece no terminal e o fluxo segue igual. Se o webhook estiver fora do ar, o pipeline não quebra por causa disso.

`python src/monitoramento/testar_alerta.py` testa o alerta com um webhook falso local, sem canal real e sem gravar nada no BigQuery: a mensagem chegou em poucos milissegundos, e com uma regra bloqueante falhando a Silver não publicou e disparou o alerta. Log: `evidencias/monitoramento-teste-alerta.txt`.

**Sem servidor, com o ntfy.sh:** defina `ALERTA_WEBHOOK_URL=https://ntfy.sh/<tópico>` e `ALERTA_FORMATO=ntfy`. Não exige conta, e o alerta aparece no navegador ou no app do celular. Escolha um nome de tópico com sufixo aleatório e guarde-o só no `.env`, porque o tópico é público para quem souber o nome. Os alertas do streaming e do Gold levam só o tipo do erro, e os da verificação de saúde só a etapa que falhou; o detalhe fica na métrica. O da Silver inclui parte da mensagem de erro. No formato ntfy, o nome do projeto é removido de qualquer mensagem.

Teste de 20/12/2026: uma falha controlada no consumidor gerou o alerta no ntfy (`evidencias/alerta/ntfy-falha-controlada.png`). Nesse primeiro teste, o consumidor rodou no ambiente local de testes. Em seguida, o teste foi repetido no BigQuery, e o alerta também chegou. Para repetir: `python src/streaming/consumidor.py --simular-falha`.

**WhatsApp, opcional:** com `ALERTA_WHATSAPP_TELEFONE` e `ALERTA_WHATSAPP_APIKEY` no `.env`, o alerta também vai para o WhatsApp pelo CallMeBot (gratuito, uso pessoal, só para o número que ativou a apikey). Para ativar, adicione o número do bot que aparece em https://www.callmebot.com/blog/free-api-whatsapp-messages/ e mande a ele "I allow callmebot to send me messages"; ele responde com a apikey. Telefone e apikey ficam só no `.env`. A mensagem vai sem o nome do projeto, e uma falha no envio não interrompe o pipeline.

### Verificação de saúde
`python src/monitoramento/saude.py` lê a tabela de métricas e os metadados da fonte e acusa:
1. etapa cuja última execução falhou;
2. fonte modificada depois da última ingestão da Bronze (Bronze desatualizada);
3. Bronze com ingestão mais nova que a última publicação da Silver (Silver desatualizada);
4. tabela que expira em menos de 15 dias (no sandbox, as tabelas expiram 60 dias após a criação).

Streaming e Gold entram nas verificações 1 e 4. Se ainda não rodaram, isso é informado, mas não conta como problema.

Se encontrar problema, envia o alerta e termina com erro. Faz uma única consulta por verificação (o BigQuery cobra no mínimo 10 MB por consulta); o resto são metadados, que não cobram.

Na verificação de 20/12/2026 (`evidencias/monitoramento-saude.txt`), ela encontrou 4 problemas reais:
- a última execução da qualidade falhou, porque foi a demonstração de falha `02e82dd1`;
- `alunos`, `municipio` e `uf` foram modificadas na fonte em 07/12/2026, depois da ingestão da Bronze de 22/11/2026.

### Latência medida
Medida na tabela de métricas, com a última ingestão da Bronze e a execução `7583c239` da Silver:

| Etapa | Duração |
|---|---|
| Ingestão da Bronze (7 tabelas) | 66 s |
| Construção da Silver (staging) | 45 s |
| Regras de qualidade (60 consultas) | 72 s |
| Publicação da Silver | 31 s |
| **Pipeline completo** | **cerca de 3,6 min** |

O atraso dos dados é bem maior que o tempo de execução: a fonte mudou em 07/12/2026 e, até a reingestão de 20/12/2026, a Bronze ainda era de 22/11/2026. A Bronze já tem 2025, mas a Silver não foi reconstruída, para não arriscar o [limite de armazenamento](#limite-de-armazenamento-do-sandbox). Por isso a verificação de saúde continua acusando a Silver desatualizada.

### Em produção, quem descobre que o pipeline quebrou, e em quanto tempo?
- **Falha na Silver ou na qualidade:** o alerta sai assim que a regra falha, no fim da execução (cerca de 2 minutos depois do início), e chega ao canal do grupo em segundos. Nada é publicado.
- **Falha em outra etapa, execução que não aconteceu ou fonte nova não ingerida:** a verificação de saúde, agendada de hora em hora, acusa em até 1 hora e envia o alerta para o mesmo canal.
- **Quem recebe:** o canal do grupo configurado no webhook. O dono da etapa que falhou (Bronze, Silver ou Gold) faz a correção.
- **Hoje, no sandbox:** não há serviço de agendamento na nuvem. O [orquestrador](#orquestração) agenda a execução diária, mas depende de um computador ligado. Em produção, ele poderia rodar em Cloud Run Jobs, disparado pelo Cloud Scheduler.

## FinOps

Código em `src/monitoramento/finops.py`, que lê as métricas, os metadados dos jobs e o tamanho das tabelas e gera `evidencias/finops-estimativa.md`. Preços da página oficial do BigQuery, consultados em 20/12/2026 (região US).

### Quantidades medidas e custo projetado
| Serviço | Unidade | Quantidade medida | Preço unitário | Custo mensal projetado (execução diária) |
|---|---|---|---|---|
| Consulta: Bronze, Silver, qualidade e Gold | TiB processado | 2,74 GiB faturados por execução completa (Gold: 0,25 GiB), mais 7,0 GiB por mês da verificação de saúde de hora em hora | US$ 6,25 (1 TiB grátis por mês) | US$ 0,00 com a faixa gratuita (89,2 GiB por mês); US$ 0,54 sem ela |
| Consulta: streaming, 1 micro-lote por hora | TiB processado | 50 MiB faturados por micro-lote (4 consultas) | US$ 6,25 | US$ 0,00 com a faixa gratuita (0,03 TiB por mês); US$ 0,21 sem ela |
| Consulta: streaming contínuo, 1 micro-lote por minuto | TiB processado | os mesmos 50 MiB, 43.200 vezes por mês | US$ 6,25 | US$ 7,17 somado ao batch, já com a faixa gratuita (2,15 TiB por mês); US$ 12,87 sozinho, sem ela |
| Armazenamento lógico ativo | GiB por mês | Bronze 1,578 GiB, que cresce 0,964 GiB a cada ingestão; Silver 1,848 GiB, com o staging; Gold 0,005 GiB; streaming 770 bytes por evento | US$ 0,0230 (10 GiB grátis por mês) | US$ 7,83 no 12º mês (350,6 GiB) |
| Carga em lote | - | métricas, resultados de qualidade e eventos do streaming | sem custo | US$ 0,00 |
| Cópia de tabela (publicação da Silver) | - | 0 bytes processados | - | US$ 0,00 |

- O ambiente é o **sandbox** do BigQuery, sem faturamento: o custo real até aqui foi zero. A tabela acima projeta o mesmo desenho num projeto com faturamento.
- **No batch**, o processamento é pequeno. O que cresce é o armazenamento da Bronze, porque cada ingestão acrescenta uma cópia inteira da fonte. Como o indicador é anual e a fonte muda poucas vezes por ano, ingerir só quando a fonte mudar mantém o armazenamento em até 15 GiB em 12 meses (US$ 0,12 por mês, supondo uma mudança por mês). O orquestrador já faz isso, pelos metadados da fonte.
- As 60 regras de qualidade faturam 1.561 MiB para 918 MiB processados, por causa do mínimo de 10 MB por consulta e por tabela. Juntar regras da mesma tabela em menos consultas reduziria isso.
- **No streaming**, o custo depende do número de micro-lotes, não do número de eventos: cada consulta lê poucos KiB e paga o mínimo de 10 MB por tabela. Em cadência contínua, ele custaria mais que todo o processamento do batch. Lotes maiores e menos frequentes resolvem quando a latência permite; para latência baixa, o caminho é o Pub/Sub, que dispensa as consultas de fila e ponteiro.

### Limite de armazenamento do sandbox
No sandbox, o armazenamento tem limite de **10 GiB para toda a vida do projeto**, e apagar dados não devolve a cota ([documentação](https://cloud.google.com/bigquery/docs/sandbox)). Depois da reingestão de 20/12/2026 há 3,43 GiB armazenados. Numa estimativa conservadora, que supõe que toda gravação conta, já foram usados cerca de 4,35 GiB. Cada execução completa da Silver com 2023 e 2024 grava cerca de 1,85 GiB. Por isso, os testes de reprodutibilidade usam dry run, que não grava nada.

**Por que a Silver não tem 2025.** Foi uma decisão do grupo, por receio de estourar esse limite. Com 2025, a tabela `alunos` passa de 3,87 para 6,09 milhões de linhas, e cada execução da Silver gravaria cerca de 2,9 GiB (estimativa proporcional ao número de linhas). A primeira levaria o uso a cerca de 7,3 GiB; uma segunda, para corrigir qualquer problema, passaria dos 10 GiB. Num projeto com faturamento, o caminho é rodar a Silver e o Gold de novo: a partição de `alunos` já aceita anos de 2023 a 2030. Essa execução com 2025 ainda não foi testada.

### Boas práticas aplicadas
- `alunos`, a maior tabela, é particionada por ano e agrupada por `sigla_uf` e `id_municipio` na Silver.
- A publicação da Silver é uma cópia de tabela (0 bytes processados), não uma nova consulta.
- Dry run antes de executar (`silver.py --dry-run` e `explorar_fonte.py --dry-run`) e trava de bytes por consulta na exploração.
- A fonte e o projeto ficam na mesma localização (US), sem transferência entre regiões.
- O armazenamento é colunar (nativo do BigQuery), então cada consulta lê só as colunas que usa.
- O monitoramento lê metadados, que não cobram, e faz uma única consulta por verificação.

## Decisões arquiteturais

### Data warehouse em todas as camadas
As três camadas ficam no BigQuery, como tabelas, sem data lake em arquivos.
- **A favor:** a fonte já está no BigQuery. Isso evita exportar e reenviar arquivos, permite trabalhar em SQL nas três camadas e cobra por bytes lidos, com armazenamento colunar.
- **Contra:** dependência de um único fornecedor e os limites do sandbox (60 dias de expiração, sem DML, sem streaming e 10 GiB de armazenamento para toda a vida do projeto).
- **Num volume maior:** a Bronze poderia ir para arquivos colunares (Parquet) no Cloud Storage, que custam menos para guardar histórico.

### Custo vs performance
- **Consulta sob demanda, sem reserva de capacidade:** com cerca de 2,3 GiB por execução, reservar capacidade custaria mais que o uso.
- **Silver reconstruída inteira a cada execução, sem processamento incremental:** com 430 MiB lidos por execução, é mais simples e barato do que manter a lógica incremental. Isso deve ser revisto se o volume crescer.
- **Staging seguido de cópia:** dobra o armazenamento da Silver (0,92 GiB a mais), mas garante que nada seja publicado sem passar pelas regras bloqueantes.
- **Partição e agrupamento só onde o volume justifica:** na tabela `alunos`. As outras tabelas têm poucas dezenas de milhares de linhas.

### Batch para os dados oficiais
O indicador é anual, e a fonte foi modificada poucas vezes em 2026. Por isso a ingestão dos dados oficiais é em lote, e a recomendação é rodar quando a fonte muda, e não num intervalo fixo. A comparação com o streaming está em [Batch vs streaming](#batch-vs-streaming).

## Aplicação em IA

As camadas Silver e Gold servem de base para três usos. As análises abaixo mostram associações nos dados, não relações de causa e efeito.

- **Predição (Fase 3).** Um modelo pode estimar a chance de um município atingir a meta do ano seguinte, com variáveis dos anos anteriores: taxa de alfabetização, distribuição dos alunos por nível de proficiência, participação na avaliação e rede de ensino. Para evitar vazamento de alvo, as variáveis só podem usar dados anteriores ao ano previsto, e a separação entre treino e teste deve ser por ano. A Silver tem hoje 2023 e 2024 (2025 está só na Bronze, por causa do limite do sandbox), então o histórico ainda é curto para um modelo temporal robusto.
- **Desigualdade educacional.** Comparar UFs, municípios e redes com agregações ponderadas pelo número de alunos (a média simples entre municípios não é o indicador nacional) e olhar a distribuição por nível de proficiência, não só a taxa de alfabetizados.
- **Políticas públicas.** Identificar municípios distantes da trajetória da meta e acompanhar a evolução ano a ano, para apoiar a priorização de ações. O dado indica onde olhar, não explica por que o resultado está abaixo.

## Como executar

Pré-requisitos: Python 3.13 (versão testada), [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) e acesso ao projeto no BigQuery.

1. Clonar o repositório, criar e ativar um ambiente virtual: `python -m venv .venv` e depois `.venv\Scripts\Activate.ps1` (Windows) ou `source .venv/bin/activate` (Linux e macOS).
2. Instalar as dependências: `pip install -r requirements.txt`.
3. Copiar `.env.example` para `.env` e preencher `GCP_PROJECT_ID`, `BQ_LOCATION`, `BRONZE_DATASET` e `SILVER_DATASET`. As variáveis do streaming, do Gold e do painel já vêm com valores padrão. `ALERTA_WEBHOOK_URL` é opcional: com ele, os alertas vão para o canal do grupo.
4. Autenticar: `gcloud auth application-default login`.
5. Criar os datasets e as tabelas de controle: `python src/infra/infra.py` mostra o plano; com `--aplicar`, cria o que falta. No projeto do grupo, eles já existem.
6. Rodar: `python src/ingestao/ingestao_bronze.py` (todas as tabelas) ou, por exemplo, `python src/ingestao/ingestao_bronze.py uf dicionario` (só algumas).
7. (Opcional) Explorar a fonte: `python src/exploracao/explorar_fonte.py --dry-run` estima os bytes sem executar; sem o `--dry-run`, executa e gera `evidencias/exploracao-fonte.md`.
8. Rodar a Silver: `python src/silver/silver.py`. O script cria o dataset `silver` se ele não existir, constrói o staging, valida e publica. Para só conferir o SQL e estimar os bytes, sem gravar nada: `python src/silver/silver.py --dry-run`.
9. Validar sem reconstruir: `python src/qualidade/validar.py` (staging) ou `python src/qualidade/validar.py --final` (tabelas publicadas).
10. Demonstrar a falha: `python src/silver/silver.py --simular-falha`.
11. Verificar a saúde do pipeline: `python src/monitoramento/saude.py`. Testar o alerta sem canal real: `python src/monitoramento/testar_alerta.py`.
12. Gerar a estimativa de custo: `python src/monitoramento/finops.py`.
13. Rodar o Gold: `python src/gold/gold.py --dry-run` confere o SQL e estima os bytes; sem o `--dry-run`, constrói tudo. Precisa da Silver publicada.
14. Demonstrar o streaming: `scripts/demo_streaming.sh` (dry-run, confirmação, produção, consumo e resumo). Ou, separadamente, `python src/streaming/produtor.py` e `python src/streaming/consumidor.py`, os dois com `--dry-run` e `--help`.
15. Gerar as evidências do streaming e do Gold: `python src/monitoramento/evidencias_streaming_gold.py`.
16. Exportar o retrato e abrir o painel: `python src/painel/exportar_retrato.py` e `scripts/painel.sh`.
17. Validar a taxa contra o microdado: `python src/qualidade/validacao_cruzada.py` (com `--dry-run`, só estima os bytes).
18. Rodar tudo encadeado, no lugar dos passos 6, 8, 11 e 13: `python src/orquestracao/pipeline.py --dry-run` mostra o plano; sem o `--dry-run`, executa. Opções em [Orquestração](#orquestração).
19. Rodar os testes: `python -m pytest`. Não precisa de credencial nem de `.env`.

### Testes automatizados
Os testes em `tests/` não acessam a nuvem. O cliente do BigQuery é trocado por um DuckDB em memória, e o SQL de produção é traduzido pelo sqlglot e executado de verdade. Cobrem cada motivo de rejeição, deduplicação, latência, queda no meio do lote, idempotência, média ponderada conferida à mão, "sem meta", trajetória da meta, não vazamento do dataset da Fase 3, painel, formato do alerta, validação cruzada conferida à mão, dependência e retentativa da orquestração e plano da infraestrutura. Eles não substituem a execução no BigQuery: diferenças entre os dois bancos só aparecem lá, e o `--dry-run` é a primeira conferência.

No sandbox, cada execução completa da Silver grava cerca de 1,85 GiB do limite vitalício de 10 GiB (ver [FinOps](#finops)). Para conferir sem gravar, use o `--dry-run`.

**Teste em clone limpo (20/12/2026):** clone novo, ambiente virtual novo e dependências instaladas do zero. Os passos 1 a 4 e 7 a 12 terminaram como esperado. Para não gastar o limite de armazenamento do sandbox, a Silver rodou em dry run, e a falha foi demonstrada pelo `testar_alerta.py`, sem o `--simular-falha`. A ingestão da Bronze (passos 5 e 6) não foi repetida, porque grava no projeto compartilhado. O teste mostrou que faltava ativar o ambiente virtual no passo 1, e isso foi corrigido. Log: `evidencias/reprodutibilidade-clone-limpo.txt`.

## Checklist de pendências

Marque `[x]` quando o item estiver pronto **e** descrito neste README. Itens marcados como (diferencial) não são obrigatórios, mas elevam a entrega.

### Decisões de arquitetura
- [x] Confirmar o acesso à fonte direto pelo BigQuery como decisão do grupo
- [x] Decidir o projeto de nuvem definitivo e se o ambiente segue no sandbox ou passa a ter faturamento
- [x] Definir o formato único da tabela de métricas de execução: todas as etapas gravam em `bronze.metricas_execucao`
- [x] Fechar o esquema do Gold (contrato entre as camadas)
- [x] Diagrama da arquitetura refletindo o que foi implementado

### Ingestão batch e Bronze
- [x] Ingestão batch das 6 tabelas e do dicionário
- [x] Bronze com append e histórico preservado (política descrita e provada)
- [x] Rastreabilidade da origem (`_ingestion_id`, `_ingestion_ts`, `_source_table`)
- [x] Justificativa do acesso à fonte (custo e atualização) no README
- [x] Evidências de execução na nuvem (job_id e contagens de linhas)

### Silver
- [x] Limpeza, padronização de nomes e tipos
- [x] Uso do dicionário para traduzir códigos (sem inventar correspondências)
- [x] Normalização das chaves e integração das 6 entidades
- [x] Usar a versão mais recente de cada registro da Bronze (a última ingestão inteira perderia o que a fonte apagou)
- [x] Preservar nulos (não preencher com zero) e usar categoria explícita "desconhecido" para códigos novos, com check de contagem zero

### Qualidade de dados
- [x] Regras de duplicidade, ausentes, chaves de relacionamento e consistência entre tabelas
- [x] Classificação das regras em bloqueantes e informativas
- [x] Taxa de correspondência dos JOINs, com limiar definido e justificado
- [x] Interromper a execução quando uma regra bloqueante falhar, antes de publicar a camada seguinte
- [x] Resultado das validações persistido
- [x] Demonstração de uma execução falhando

### Streaming
- [x] Mecanismo de mensageria ou recepção de eventos (pode ser simulado)
- [x] Processamento incremental (micro-lotes ou contínuo)
- [x] Tratamento de evento inválido e duplicado
- [x] Latência medida de fato (carimbo de produção diferente do de ingestão)
- [x] Coluna que identifica a origem (oficial vs simulado)
- [x] Diferença de latência, frequência e garantias em relação ao batch, explicada no README
- [x] Evento chegando até a camada analítica

### Gold
- [x] Indicadores por município e UF
- [x] Meta vs resultado com terceiro estado "sem meta" (ausência de meta é diferente de não atingir)
- [x] Comparar resultado e meta apenas no mesmo recorte de rede e série
- [x] Agregações ponderadas por alunos (média simples entre municípios não é o indicador nacional)
- [x] Evolução temporal do indicador
- [x] Dataset para a Fase 3, sem vazamento de alvo
- [x] Validação cruzada: recalcular a taxa a partir de `alunos` (peso amostral, denominador = alunos avaliados) e comparar com o indicador oficial (diferencial)

### Monitoramento
- [x] Métricas persistidas de todas as etapas (duração, linhas de entrada e saída, status)
- [x] Alerta de falha (e-mail, webhook ou política de nuvem)
- [x] Latência do pipeline medida
- [x] README responde: em produção, quem descobre que o pipeline quebrou, e em quanto tempo?

### FinOps
- [x] Tabela de estimativa (serviço, unidade, quantidade medida, preço unitário, custo mensal projetado), incluindo streaming e Gold
- [x] Se o ambiente for sandbox, informar isso e projetar o custo do mesmo desenho em produção
- [x] Boas práticas aplicadas e descritas (seleção de colunas, partição, formato colunar)

### Cloud, reprodutibilidade e repositório
- [x] Bronze executada na nuvem com evidências
- [x] Demais etapas executadas na nuvem, com evidências: Silver, Qualidade, streaming e Gold, com 2023 e 2024 (2025 ficou só na Bronze, ver [Limitações conhecidas](#limitações-conhecidas))
- [x] Teste do passo a passo em um clone limpo (Silver em dry run e sem repetir a ingestão da Bronze, para poupar o limite do sandbox)
- [x] Orquestração com dependência, retentativa e agendamento (diferencial)
- [x] Infraestrutura como código (diferencial)
- [x] Testes automatizados das funções de transformação (diferencial)
- [x] Investigação documentada de uma anomalia nos dados (diferencial): `evidencias/anomalias-fonte.md`

### Documentação e entrega
- [x] Seção de tecnologias e decisões arquiteturais (batch vs streaming, data lake vs warehouse, custo vs performance)
- [x] Seção de monitoramento e FinOps
- [x] Seção de aplicação em IA (predição, desigualdade educacional, políticas públicas)
- [x] Limitações conhecidas consolidadas
- [ ] Vídeo executivo de até 5 minutos, com link neste README

## Limitações conhecidas

- No sandbox do BigQuery, as tabelas expiram 60 dias após a criação e não há DML nem streaming. As evidências de execução ficam no repositório (`evidencias/`) por esse motivo.
- Cada execução copia a tabela inteira (sem ingestão incremental), então o armazenamento cresce a cada execução.
- As colunas de rastreabilidade aumentam o tamanho da Bronze: a tabela `alunos` ocupa cerca de 621 MiB, contra 256 MiB na fonte.
- A Bronze só confere a contagem de linhas entre fonte e destino. As validações de qualidade ficam na camada Silver.
- A fonte tem valores nulos (por exemplo, colunas de proporção na tabela `uf`), que a Bronze preserva de propósito.
- No sandbox, a Bronze expira em 21/01/2027 e a Silver em 18/02/2027.
- A Silver é reconstruída inteira a cada execução, sem processamento incremental. No volume atual a construção processa cerca de 430 MiB.
- Os limiares dos JOINs foram definidos com os dados de 20/12/2026 e devem ser revistos se a fonte mudar.
- Na validação cruzada, alguns municípios pequenos têm taxa publicada bem diferente da recalculada no microdado, sem causa confirmada. Em 2023, 627 taxas da rede municipal não têm aluno avaliado no microdado para comparar.
- O sandbox tem limite de 10 GiB de armazenamento para toda a vida do projeto, e apagar dados não devolve a cota. Cada execução completa da Silver grava cerca de 1,85 GiB.
- O agendamento do orquestrador depende de um computador ligado, porque o sandbox não tem serviço para isso. A execução que grava, disparada por ele, ainda não foi feita na nuvem. O alerta só chega ao grupo se `ALERTA_WEBHOOK_URL` estiver configurado.
- A estimativa de FinOps usa os preços de 20/12/2026. O custo do streaming vem de 8 micro-lotes pequenos.
- O Gold atual usa a Silver de 2023 e 2024. A Bronze já tem 2025 (reingestão de 20/12/2026), mas o grupo decidiu não reconstruir a Silver, por receio de estourar os 10 GiB do sandbox.
- Os eventos do streaming são simulados: os valores são sorteados e não têm significado educacional.
- A fila simulada aceita um produtor e um consumidor por vez, porque a sequência é calculada como o maior valor mais um.
- Cada micro-lote usa um load job por tabela, e o limite é de 1.500 por tabela por dia. Por isso o intervalo padrão é de 20 segundos e o produtor aceita no máximo 500 mensagens por execução.
- Um evento municipal simulado não recalcula a taxa da UF: ele não traz número de alunos, então não haveria peso.
- As tabelas do streaming e do Gold também expiram 60 dias após a criação.
- O painel identifica municípios pelo código IBGE, porque a Silver não tem o nome.