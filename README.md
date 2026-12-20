# Pipeline Híbrido para Análise da Alfabetização no Brasil

Tech Challenge - Fase 2 - FIAP / PosTech (AI Scientist)

Pipeline de dados (batch + streaming) em nuvem, na Arquitetura Medalhão (Bronze, Silver e Gold), sobre os dados públicos do indicador de alfabetização do INEP.

## Equipe:
- Gabriel Balbine de Andrades 
- Gerferson André Silva Costa 
- Giulliano Alves Souza Machado 

> **Status em 20/12/2026:** ingestão batch, camada Bronze, camada Silver, qualidade de dados, monitoramento e FinOps implementados e executados no BigQuery. As demais etapas estão listadas como pendentes no [checklist](#checklist-de-pendências). Este README só descreve como implementado o que existe no repositório.

## Sumário
1. [Contexto do desafio](#contexto-do-desafio)
2. [Fonte de dados](#fonte-de-dados)
3. [Arquitetura prevista](#arquitetura-prevista)
4. [O que já foi feito](#o-que-já-foi-feito)
5. [Ingestão batch e camada Bronze](#ingestão-batch-e-camada-bronze)
6. [Camada Silver](#camada-silver)
7. [Qualidade de dados](#qualidade-de-dados)
8. [Monitoramento](#monitoramento)
9. [FinOps](#finops)
10. [Decisões arquiteturais](#decisões-arquiteturais)
11. [Aplicação em IA](#aplicação-em-ia)
12. [Como executar](#como-executar)
13. [Checklist de pendências](#checklist-de-pendências)
14. [Limitações conhecidas](#limitações-conhecidas)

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

**Implementado até agora:** fonte (batch) -> Bronze -> Silver (staging -> regras de qualidade -> publicação), no BigQuery, com métricas de todas essas etapas, alerta de falha e verificação de saúde. As demais etapas ainda não existem no repositório.

**Diagrama da arquitetura:** pendente. Será incluído quando refletir o que foi implementado.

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

## Monitoramento

### Métricas de todas as etapas
Bronze, Silver e Qualidade gravam na mesma `bronze.metricas_execucao`, no mesmo formato, com as etapas `bronze`, `silver_staging`, `qualidade` e `silver`. As etapas de streaming e Gold devem gravar na mesma tabela.

### Alerta de falha
Código em `src/comum/alerta.py`. Quando uma regra bloqueante falha ou a Silver termina com erro, o pipeline envia uma mensagem para o webhook configurado em `ALERTA_WEBHOOK_URL` no `.env` (Discord, Slack, Google Chat e Teams aceitam webhooks). Exemplo de mensagem: "a Silver NÃO foi publicada (run ...). Regras bloqueantes com falha: ...". O endereço do webhook fica só no `.env`, nunca no código. Sem webhook configurado, o alerta aparece no terminal e o fluxo segue igual. Se o webhook estiver fora do ar, o pipeline não quebra por causa disso.

`python src/monitoramento/testar_alerta.py` testa o alerta com um webhook falso local, sem canal real e sem gravar nada no BigQuery: a mensagem chegou em poucos milissegundos, e com uma regra bloqueante falhando a Silver não publicou e disparou o alerta. Log: `evidencias/monitoramento-teste-alerta.txt`.

### Verificação de saúde
`python src/monitoramento/saude.py` lê a tabela de métricas e os metadados da fonte e acusa:
1. etapa cuja última execução falhou;
2. fonte modificada depois da última ingestão da Bronze (Bronze desatualizada);
3. Bronze com ingestão mais nova que a última publicação da Silver (Silver desatualizada);
4. tabela que expira em menos de 15 dias (no sandbox, as tabelas expiram 60 dias após a criação).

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

O atraso dos dados é bem maior que o tempo de execução: a fonte mudou em 07/12/2026 e, em 20/12/2026, a Bronze ainda era de 22/11/2026. Hoje é isso que limita o frescor da Silver, e é o que a verificação de saúde passa a acusar.

### Em produção, quem descobre que o pipeline quebrou, e em quanto tempo?
- **Falha na Silver ou na qualidade:** o alerta sai assim que a regra falha, no fim da execução (cerca de 2 minutos depois do início), e chega ao canal do grupo em segundos. Nada é publicado.
- **Falha em outra etapa, execução que não aconteceu ou fonte nova não ingerida:** a verificação de saúde, agendada de hora em hora, acusa em até 1 hora e envia o alerta para o mesmo canal.
- **Quem recebe:** o canal do grupo configurado no webhook. O dono da etapa que falhou (Bronze, Silver ou Gold) faz a correção.
- **Hoje, no sandbox:** não há agendador. A verificação e o pipeline rodam quando alguém executa os scripts, então a detecção depende disso. Em produção, o agendamento poderia ser feito com Cloud Scheduler e Cloud Run Jobs, ou com um orquestrador (diferencial ainda não implementado).

## FinOps

Código em `src/monitoramento/finops.py`, que lê as métricas, os metadados dos jobs e o tamanho das tabelas e gera `evidencias/finops-estimativa.md`. Preços da página oficial do BigQuery, consultados em 20/12/2026 (região US).

### Quantidades medidas e custo projetado
| Serviço | Unidade | Quantidade medida | Preço unitário | Custo mensal projetado (execução diária) |
|---|---|---|---|---|
| Consulta sob demanda | TiB processado | 2,34 GiB faturados por execução completa, mais 7,0 GiB por mês da verificação de saúde de hora em hora | US$ 6,25 (1 TiB grátis por mês) | US$ 0,00 com a faixa gratuita (77,2 GiB por mês); US$ 0,47 sem ela |
| Armazenamento lógico ativo | GiB por mês | Bronze 0,613 GiB, que cresce 0,613 GiB a cada ingestão; Silver 1,848 GiB, com o staging | US$ 0,0230 (10 GiB grátis por mês) | US$ 4,90 no 12º mês (223,2 GiB) |
| Carga em lote | - | métricas e resultados de qualidade | sem custo | US$ 0,00 |
| Cópia de tabela (publicação da Silver) | - | 0 bytes processados | - | US$ 0,00 |

- O ambiente é o **sandbox** do BigQuery, sem faturamento: o custo real até aqui foi zero. A tabela acima projeta o mesmo desenho num projeto com faturamento.
- O processamento é pequeno. O que cresce é o armazenamento da Bronze, porque cada ingestão acrescenta uma cópia inteira da fonte. Como o indicador é anual e a fonte muda poucas vezes por ano, ingerir só quando a fonte mudar mantém o armazenamento perto de 9,8 GiB em 12 meses, dentro da faixa gratuita. A verificação de saúde já detecta a mudança pelos metadados da fonte.
- As 60 regras de qualidade faturam 1.561 MiB para 918 MiB processados, por causa do mínimo de 10 MB por consulta e por tabela. Juntar regras da mesma tabela em menos consultas reduziria isso.
- A estimativa não inclui streaming nem Gold, que ainda não existem no repositório.

### Limite de armazenamento do sandbox
No sandbox, o armazenamento tem limite de **10 GiB para toda a vida do projeto**, e apagar dados não devolve a cota ([documentação](https://cloud.google.com/bigquery/docs/sandbox)). Hoje há 2,46 GiB armazenados. Numa estimativa conservadora, que supõe que toda gravação conta, já foram usados cerca de 3,38 GiB. Cada execução completa da Silver grava cerca de 1,85 GiB, e a reingestão com 2025 vai gravar mais. Por isso, os testes de reprodutibilidade usam dry run, que não grava nada.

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
O indicador é anual, e a fonte foi modificada poucas vezes em 2026. Por isso a ingestão dos dados oficiais é em lote, e a recomendação é rodar quando a fonte muda, e não num intervalo fixo. A comparação com o streaming (latência, frequência e garantias) entra junto com a parte de streaming.

## Aplicação em IA

As camadas Silver e Gold servem de base para três usos. As análises abaixo mostram associações nos dados, não relações de causa e efeito.

- **Predição (Fase 3).** Um modelo pode estimar a chance de um município atingir a meta do ano seguinte, com variáveis dos anos anteriores: taxa de alfabetização, distribuição dos alunos por nível de proficiência, participação na avaliação e rede de ensino. Para evitar vazamento de alvo, as variáveis só podem usar dados anteriores ao ano previsto, e a separação entre treino e teste deve ser por ano. A Silver tem hoje 2023 e 2024 (2025 depende da nova ingestão da Bronze), então o histórico ainda é curto para um modelo temporal robusto.
- **Desigualdade educacional.** Comparar UFs, municípios e redes com agregações ponderadas pelo número de alunos (a média simples entre municípios não é o indicador nacional) e olhar a distribuição por nível de proficiência, não só a taxa de alfabetizados.
- **Políticas públicas.** Identificar municípios distantes da trajetória da meta e acompanhar a evolução ano a ano, para apoiar a priorização de ações. O dado indica onde olhar, não explica por que o resultado está abaixo.

## Como executar

Pré-requisitos: Python 3.13 (versão testada), [Google Cloud CLI](https://cloud.google.com/sdk/docs/install) e acesso ao projeto no BigQuery.

1. Clonar o repositório, criar e ativar um ambiente virtual: `python -m venv .venv` e depois `.venv\Scripts\Activate.ps1` (Windows) ou `source .venv/bin/activate` (Linux e macOS).
2. Instalar as dependências: `pip install -r requirements.txt`.
3. Copiar `.env.example` para `.env` e preencher `GCP_PROJECT_ID`, `BQ_LOCATION`, `BRONZE_DATASET` e `SILVER_DATASET`. `ALERTA_WEBHOOK_URL` é opcional: com ele, os alertas vão para o canal do grupo.
4. Autenticar: `gcloud auth application-default login`.
5. Criar o dataset `bronze` no BigQuery, na mesma localização da fonte (US).
6. Rodar: `python src/ingestao/ingestao_bronze.py` (todas as tabelas) ou, por exemplo, `python src/ingestao/ingestao_bronze.py uf dicionario` (só algumas).
7. (Opcional) Explorar a fonte: `python src/exploracao/explorar_fonte.py --dry-run` estima os bytes sem executar; sem o `--dry-run`, executa e gera `evidencias/exploracao-fonte.md`.
8. Rodar a Silver: `python src/silver/silver.py`. O script cria o dataset `silver` se ele não existir, constrói o staging, valida e publica. Para só conferir o SQL e estimar os bytes, sem gravar nada: `python src/silver/silver.py --dry-run`.
9. Validar sem reconstruir: `python src/qualidade/validar.py` (staging) ou `python src/qualidade/validar.py --final` (tabelas publicadas).
10. Demonstrar a falha: `python src/silver/silver.py --simular-falha`.
11. Verificar a saúde do pipeline: `python src/monitoramento/saude.py`. Testar o alerta sem canal real: `python src/monitoramento/testar_alerta.py`.
12. Gerar a estimativa de custo: `python src/monitoramento/finops.py`.

No sandbox, cada execução completa da Silver grava cerca de 1,85 GiB do limite vitalício de 10 GiB (ver [FinOps](#finops)). Para conferir sem gravar, use o `--dry-run`.

**Teste em clone limpo (20/12/2026):** clone novo, ambiente virtual novo e dependências instaladas do zero. Os passos 1 a 4 e 7 a 12 terminaram como esperado. Para não gastar o limite de armazenamento do sandbox, a Silver rodou em dry run, e a falha foi demonstrada pelo `testar_alerta.py`, sem o `--simular-falha`. A ingestão da Bronze (passos 5 e 6) não foi repetida, porque grava no projeto compartilhado. O teste mostrou que faltava ativar o ambiente virtual no passo 1, e isso foi corrigido. Log: `evidencias/reprodutibilidade-clone-limpo.txt`.

## Checklist de pendências

Marque `[x]` quando o item estiver pronto **e** descrito neste README. Itens marcados como (diferencial) não são obrigatórios, mas elevam a entrega.

### Decisões de arquitetura
- [ ] Confirmar o acesso à fonte direto pelo BigQuery como decisão do grupo
- [ ] Decidir o projeto de nuvem definitivo e se o ambiente segue no sandbox ou passa a ter faturamento
- [ ] Definir o formato único da tabela de métricas de execução
- [ ] Fechar o esquema do Gold (contrato entre as camadas)
- [ ] Diagrama da arquitetura refletindo o que foi implementado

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
- [ ] Mecanismo de mensageria ou recepção de eventos (pode ser simulado)
- [ ] Processamento incremental (micro-lotes ou contínuo)
- [ ] Tratamento de evento inválido e duplicado
- [ ] Latência medida de fato (carimbo de produção diferente do de ingestão)
- [ ] Coluna que identifica a origem (oficial vs simulado)
- [ ] Diferença de latência, frequência e garantias em relação ao batch, explicada no README
- [ ] Evento chegando até a camada analítica

### Gold
- [ ] Indicadores por município e UF
- [ ] Meta vs resultado com terceiro estado "sem meta" (ausência de meta é diferente de não atingir)
- [ ] Comparar resultado e meta apenas no mesmo recorte de rede e série
- [ ] Agregações ponderadas por alunos (média simples entre municípios não é o indicador nacional)
- [ ] Evolução temporal do indicador
- [ ] Dataset para a Fase 3, sem vazamento de alvo
- [ ] Validação cruzada: recalcular a taxa a partir de `alunos` (peso amostral, denominador = alunos avaliados) e comparar com o indicador oficial (diferencial)

### Monitoramento
- [ ] Métricas persistidas de todas as etapas (duração, linhas de entrada e saída, status): feito para Bronze, Silver e Qualidade; faltam streaming e Gold
- [x] Alerta de falha (e-mail, webhook ou política de nuvem)
- [x] Latência do pipeline medida
- [x] README responde: em produção, quem descobre que o pipeline quebrou, e em quanto tempo?

### FinOps
- [x] Tabela de estimativa (serviço, unidade, quantidade medida, preço unitário, custo mensal projetado): falta incluir streaming e Gold quando existirem
- [x] Se o ambiente for sandbox, informar isso e projetar o custo do mesmo desenho em produção
- [x] Boas práticas aplicadas e descritas (seleção de colunas, partição, formato colunar)

### Cloud, reprodutibilidade e repositório
- [x] Bronze executada na nuvem com evidências
- [ ] Demais etapas executadas na nuvem, com evidências
- [x] Teste do passo a passo em um clone limpo (Silver em dry run e sem repetir a ingestão da Bronze, para poupar o limite do sandbox)
- [ ] Orquestração com dependência, retentativa e agendamento (diferencial)
- [ ] Infraestrutura como código (diferencial)
- [ ] Testes automatizados das funções de transformação (diferencial)
- [x] Investigação documentada de uma anomalia nos dados (diferencial): `evidencias/anomalias-fonte.md`

### Documentação e entrega
- [ ] Seção de tecnologias e decisões arquiteturais (batch vs streaming, data lake vs warehouse, custo vs performance): falta a comparação com o streaming
- [x] Seção de monitoramento e FinOps
- [x] Seção de aplicação em IA (predição, desigualdade educacional, políticas públicas)
- [ ] Limitações conhecidas consolidadas
- [ ] Vídeo executivo de até 5 minutos, com link neste README

## Limitações conhecidas

- No sandbox do BigQuery, as tabelas expiram 60 dias após a criação e não há DML nem streaming. As evidências de execução ficam no repositório (`evidencias/`) por esse motivo.
- Cada execução copia a tabela inteira (sem ingestão incremental), então o armazenamento cresce a cada execução.
- As colunas de rastreabilidade aumentam o tamanho da Bronze: a tabela `alunos` ocupa cerca de 621 MiB, contra 256 MiB na fonte.
- A Bronze só confere a contagem de linhas entre fonte e destino. As validações de qualidade ficam na camada Silver.
- A fonte tem valores nulos (por exemplo, colunas de proporção na tabela `uf`), que a Bronze preserva de propósito.
- A Bronze atual é de 22/11/2026 e não tem os dados de 2025, publicados depois na fonte. Para a Silver incluir 2025, a ingestão precisa rodar de novo.
- No sandbox, a Bronze expira em 21/01/2027 e a Silver em 18/02/2027.
- A Silver é reconstruída inteira a cada execução, sem processamento incremental. No volume atual a construção processa cerca de 430 MiB.
- Os limiares dos JOINs foram definidos com os dados de 20/12/2026 e devem ser revistos se a fonte mudar.
- A validação cruzada do microdado contra o indicador oficial (diferencial) ainda não foi feita.
- O sandbox tem limite de 10 GiB de armazenamento para toda a vida do projeto, e apagar dados não devolve a cota. Cada execução completa da Silver grava cerca de 1,85 GiB.
- Não há agendador no sandbox: o pipeline e a verificação de saúde rodam quando alguém executa os scripts. O alerta só chega ao grupo se `ALERTA_WEBHOOK_URL` estiver configurado.
- A estimativa de FinOps usa os preços de 20/12/2026 e ainda não inclui streaming nem Gold.
- Esta lista será ampliada conforme as demais etapas forem implementadas.