# Evidências do Gold

Gerado por `src/monitoramento/evidencias_streaming_gold.py` em 20/12/2026 20:24:31 UTC, com dados lidos do BigQuery.

## Métricas de execução

| inicio | tabela | status | duracao_s | linhas_entrada | linhas_saida | bytes_processados | job_id | erro |
|---|---|---|---|---|---|---|---|---|
| 20/12/2026 20:18:37 UTC | dataset_fase3 | SUCESSO | 2.8 | 23995 | 5232 | 6274908 | 8b7de299-0256-486a-88df-de22e62f889f | - |
| 20/12/2026 20:18:30 UTC | meta_vs_resultado | SUCESSO | 3.2 | 75516 | 24147 | 4042343 | 9a37109c-09e7-46de-932a-93c30d870b03 | - |
| 20/12/2026 20:18:24 UTC | indicador_uf | SUCESSO | 2.6 | 145 | 147 | 1002552 | 881fac61-5bc3-4c96-97ac-80d47f7ed899 | - |
| 20/12/2026 20:18:18 UTC | indicador_municipio | SUCESSO | 3.7 | 3891994 | 23995 | 144631686 | 1b2ff825-7a40-44a0-855e-84dd48ecef51 | - |
| 20/12/2026 20:16:45 UTC | dataset_fase3 | SUCESSO | 3.3 | 23995 | 5232 | 6274908 | 3c53d0b9-e10e-4c39-917c-452165a070f7 | - |
| 20/12/2026 20:16:39 UTC | meta_vs_resultado | SUCESSO | 3.1 | 75516 | 24147 | 4042343 | 3e0eb760-8a16-43e3-baeb-adcc80af06af | - |
| 20/12/2026 20:16:32 UTC | indicador_uf | SUCESSO | 2.9 | 145 | 147 | 1002552 | eff6e3a1-72de-4b33-80a4-e824ed09acf5 | - |
| 20/12/2026 20:16:25 UTC | indicador_municipio | SUCESSO | 3.9 | 3891994 | 23995 | 144631686 | c98846d8-1ccf-48f6-ba06-6faffae97a58 | - |

## Tabelas: tamanho e expiração

| tabela | tipo | linhas | bytes | expira em |
|---|---|---|---|---|
| gold.dataset_fase3 | TABLE | 5232 | 513000 | 18/02/2027 20:18:18 UTC |
| gold.eventos_simulados | TABLE | 140 | 19242 | 18/02/2027 20:23:22 UTC |
| gold.indicador_municipio | TABLE | 23995 | 2397796 | 18/02/2027 20:18:00 UTC |
| gold.indicador_uf | TABLE | 147 | 17553 | 18/02/2027 20:18:05 UTC |
| gold.meta_vs_resultado | TABLE | 24147 | 1918269 | 18/02/2027 20:18:12 UTC |
| gold.vw_indicadores | VIEW | 0 | 0 | 18/02/2027 20:18:24 UTC |
| gold.vw_meta_vs_resultado | VIEW | 0 | 0 | 18/02/2027 20:18:25 UTC |

## Situação das metas (oficial)

| nivel | ano | rede | situacao | territorios |
|---|---|---|---|---|
| brasil | 2023 | 2 | sem meta | 1 |
| brasil | 2023 | 3 | sem meta | 1 |
| brasil | 2023 | 5 | sem meta | 1 |
| brasil | 2024 | 0 | sem meta | 1 |
| brasil | 2024 | 2 | sem meta | 1 |
| brasil | 2024 | 3 | sem meta | 1 |
| brasil | 2024 | 5 | não atingiu | 1 |
| municipio | 2023 | 2 | sem meta | 1149 |
| municipio | 2023 | 3 | sem meta | 5448 |
| municipio | 2023 | 5 | sem meta | 4950 |
| municipio | 2024 | 0 | sem meta | 398 |
| municipio | 2024 | 2 | sem meta | 1086 |
| municipio | 2024 | 3 | atingiu | 2788 |
| municipio | 2024 | 3 | não atingiu | 2444 |
| municipio | 2024 | 3 | sem meta | 216 |
| municipio | 2024 | 5 | sem meta | 5516 |
| uf | 2023 | 2 | sem meta | 22 |
| uf | 2023 | 3 | sem meta | 24 |
| uf | 2023 | 5 | sem meta | 24 |
| uf | 2024 | 0 | sem meta | 1 |
| uf | 2024 | 2 | sem meta | 24 |
| uf | 2024 | 3 | sem meta | 25 |
| uf | 2024 | 5 | atingiu | 11 |
| uf | 2024 | 5 | não atingiu | 13 |
| uf | 2024 | 5 | sem meta | 1 |

## Qual ponderação reproduz melhor a taxa oficial da UF (diferença média absoluta, em pontos)

| ano | rede | ufs | peso_amostral | alunos_avaliados | media_simples |
|---|---|---|---|---|---|
| 2023 | 2 | 21 | 0.11 | 0.514 | 3.686 |
| 2023 | 3 | 23 | 0.017 | 0.202 | 3.395 |
| 2023 | 5 | 23 | 0.012 | 0.199 | 3.422 |
| 2024 | 0 | 1 | 0.07 | 0.07 | 0.53 |
| 2024 | 2 | 24 | 0.025 | 0.262 | 3.02 |
| 2024 | 3 | 25 | 0.005 | 0.274 | 4.118 |
| 2024 | 5 | 25 | 0.002 | 0.252 | 4.124 |

## Dataset da Fase 3

| ano_alvo | municipios | atingiram |
|---|---|---|
| 2024 | 5232 | 2788 |
