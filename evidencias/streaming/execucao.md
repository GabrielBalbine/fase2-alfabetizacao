# Evidências do streaming

Gerado por `src/monitoramento/evidencias_streaming_gold.py` em 20/12/2026 20:24:25 UTC, com dados lidos do BigQuery.

## Micro-lotes: contagens, latências e job_id

| lote_id | processado_em | recebidos | validos | invalidos | duplicados | latencia_p50_ms | latencia_p95_ms | latencia_max_ms | latencia_gold_p50_ms | referencias_origem | job_id_bronze | job_id_gold |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bf64098c-17e0-4b12-b3b5-ae62674b380a | 20/12/2026 20:23:43 UTC | 16 | 12 | 2 | 2 | 35119.4 | 39968.1 | 40049.2 | 42233.8 | silver | eba12bca-8022-4702-a547-a29a10bf9f97 | 695ba4b6-fb85-4475-8d2d-316ac022e352 |
| d3a081f7-bfba-4824-a492-f034244a696b | 20/12/2026 20:23:15 UTC | 30 | 22 | 4 | 4 | 19033.0 | 25579.7 | 25858.7 | 26203.9 | silver | 19589284-7890-4710-9d6a-3ba954a1aa26 | a09d5ea6-dc19-4f07-b644-4622fd253d72 |
| dac97755-c538-4f4e-9878-a9a67fac3d02 | 20/12/2026 20:22:56 UTC | 30 | 23 | 3 | 4 | 12955.9 | 19360.8 | 19467.7 | 20963.2 | silver | 8d631af6-5423-4a57-800a-33af266981ad | 81923801-6fef-4bb2-97b1-3354369825e9 |
| 5b59ca0a-4f62-4d14-9ecd-8e7278ebb823 | 20/12/2026 20:22:36 UTC | 30 | 16 | 6 | 8 | 17302.8 | 25139.1 | 25455.2 | 24298.8 | silver | 1221edac-3b6e-4fa7-b432-a79b4fb41df4 | 6fa6da44-627f-4927-9835-dfe855305231 |
| cd679b53-57f8-4903-baff-7634c0e2e202 | 20/12/2026 20:22:17 UTC | 14 | 13 | 0 | 1 | 12073.3 | 13639.9 | 13807.8 | 20501.0 | silver | 495e5a81-85dd-4abf-bd42-e091048fec2b | eba9c88d-e13a-46de-a1b1-f8eb7ad004b3 |
| cc4ad5e7-5897-4b4a-8cef-c4456388fccc | 20/12/2026 20:20:48 UTC | 20 | 11 | 7 | 2 | 72011.5 | 73991.3 | 74100.1 | 80770.1 | silver | 8472ecf9-337f-4eb4-b35d-9d863c6ff317 | b3949c43-dcc9-4282-a984-11e0a69752fb |
| b94097e8-fc67-479d-9f75-0fe2f9a48d27 | 20/12/2026 20:20:24 UTC | 30 | 19 | 6 | 5 | 57709.5 | 65602.4 | 65785.6 | 65130.2 | silver | 58729728-c7d5-4c41-b7a1-ee62dc0d8c58 | 31c229ff-d085-42a5-bb0c-b85fde386526 |
| c15dedd6-5889-4179-a10b-a7f897e07a21 | 20/12/2026 20:19:59 UTC | 30 | 24 | 4 | 2 | 48932.7 | 53144.1 | 53272.6 | 56704.7 | silver | 9f521438-732c-4de9-9788-2cb92f4937ae | d3d089b5-cb4f-43cb-ab00-ae46f48dd944 |

## Eventos por status

| status | eventos | ids_distintos |
|---|---|---|
| duplicado | 28 | 22 |
| invalido | 32 | 29 |
| valido | 140 | 140 |

## Quarentena por motivo

| motivo | eventos |
|---|---|
| rede_fora_do_dicionario | 7 |
| serie_fora_do_dicionario | 6 |
| produced_at_no_futuro | 4 |
| json_malformado | 3 |
| valor_fora_de_0_a_100 | 3 |
| valor_nulo | 3 |
| campo_faltando:valor | 2 |
| municipio_inexistente | 2 |
| campo_faltando:ano | 1 |
| campo_faltando:produced_at | 1 |

## Amostra da quarentena

| sequencia | motivo | payload |
|---|---|---|
| 195 | valor_fora_de_0_a_100 | {"event_id": "f1eaabd4-e4d1-4d65-b254-39005e3a05b4", "schema_version": "1.0", "tipo_evento": "nova_medicao", "id_municipio": "1101468", "ano": 2025, "rede": "3", "serie": "2", "valor": 130.0, "produced_at": "2026-12-20T20:23:01.968573+00:00", "origem": "simulado"} |
| 187 | valor_nulo | {"event_id": "b625fcee-a596-4701-a124-89491c12bc78", "schema_version": "1.0", "tipo_evento": "nova_medicao", "id_municipio": "4317103", "ano": 2025, "rede": "5", "serie": "2", "valor": null, "produced_at": "2026-12-20T20:22:56.653104+00:00", "origem": "simulado"} |
| 182 | produced_at_no_futuro | {"event_id": "a6a9b27a-5625-4ee4-9aa0-a34d015ffcdd", "schema_version": "1.0", "tipo_evento": "atualizacao_indicador", "id_municipio": "1505551", "ano": 2024, "rede": "3", "serie": "2", "valor": 43.62, "produced_at": "2026-12-21T20:22:55.216750+00:00", "origem": "simulado"} |
| 170 | serie_fora_do_dicionario | {"event_id": "4e8012c0-5c0f-4d05-8a18-d71a1fc97da3", "schema_version": "1.0", "tipo_evento": "atualizacao_indicador", "id_municipio": "2904407", "ano": 2024, "rede": "5", "serie": "99", "valor": 93.1, "produced_at": "2026-12-20T20:22:48.895487+00:00", "origem": "simulado"} |
| 166 | valor_nulo | {"event_id": "7159845b-5a18-4bd6-b3ea-c7c1a3d4bebf", "schema_version": "1.0", "tipo_evento": "atualizacao_meta", "id_municipio": "2106326", "ano": 2025, "rede": "3", "serie": "2", "valor": null, "produced_at": "2026-12-20T20:22:44.767771+00:00", "origem": "simulado"} |
| 164 | produced_at_no_futuro | {"event_id": "a14f0cbb-ad70-428e-8838-556229c2ce5e", "schema_version": "1.0", "tipo_evento": "atualizacao_indicador", "id_municipio": "2503704", "ano": 2023, "rede": "3", "serie": "2", "valor": 51.48, "produced_at": "2026-12-21T20:22:44.189002+00:00", "origem": "simulado"} |
| 136 | municipio_inexistente | {"event_id": "28329482-6b3a-4049-aef7-3ca1a25f292c", "schema_version": "1.0", "tipo_evento": "nova_medicao", "id_municipio": "9999999", "ano": 2025, "rede": "3", "serie": "2", "valor": 32.71, "produced_at": "2026-12-20T20:22:30.195637+00:00", "origem": "simulado"} |
| 135 | json_malformado | {"event_id": "82dbb389-2803-4554-9279-655ca2914942", "schema_version": "1.0", "tipo_evento": "nova_medicao", "id_municipio": "351760 |
| 128 | json_malformado | {"event_id": "8a3017f8-fba6-4b3f-ade1-8667dce62973", "schema_version": "1.0", "tipo_evento": "nova_medicao", "id_municipio": "500515 |
| 119 | campo_faltando:ano | {"event_id": "40044d6d-e054-477c-a653-c6616391a331", "schema_version": "1.0", "tipo_evento": "atualizacao_meta", "id_municipio": "4302451", "rede": "2", "serie": "2", "valor": 20.12, "produced_at": "2026-12-20T20:22:17.009664+00:00", "origem": "simulado"} |

## Eventos no Gold

| medida | nivel | origem | chaves |
|---|---|---|---|
| meta | municipio | simulado | 45 |
| resultado | municipio | simulado | 95 |

## Métricas de execução

| inicio | tabela | status | duracao_s | linhas_entrada | linhas_saida | bytes_processados | job_id | erro |
|---|---|---|---|---|---|---|---|---|
| 20/12/2026 20:23:25 UTC | eventos_bronze | SUCESSO | 24.3 | 16 | 12 | 25203 | eba12bca-8022-4702-a547-a29a10bf9f97 | - |
| 20/12/2026 20:23:06 UTC | eventos_bronze | SUCESSO | 14.2 | 30 | 22 | 23180 | 19589284-7890-4710-9d6a-3ba954a1aa26 | - |
| 20/12/2026 20:22:47 UTC | eventos_bronze | SUCESSO | 14.8 | 30 | 23 | 19296 | 8d631af6-5423-4a57-800a-33af266981ad | - |
| 20/12/2026 20:22:28 UTC | eventos_bronze | SUCESSO | 13.6 | 30 | 16 | 15541 | 1221edac-3b6e-4fa7-b432-a79b4fb41df4 | - |
| 20/12/2026 20:21:58 UTC | eventos_bronze | SUCESSO | 25.8 | 14 | 13 | 11796 | 495e5a81-85dd-4abf-bd42-e091048fec2b | - |
| 20/12/2026 20:21:47 UTC | fila_eventos | SUCESSO | 79.2 | 120 | 120 | - | - | - |
| 20/12/2026 20:21:36 UTC | eventos_bronze | FALHA | 0.4 | - | - | - | - | falha controlada (--simular-falha) |
| 20/12/2026 20:20:38 UTC | eventos_bronze | SUCESSO | 16.1 | 20 | 11 | 9945 | 8472ecf9-337f-4eb4-b35d-9d863c6ff317 | - |
| 20/12/2026 20:20:15 UTC | eventos_bronze | SUCESSO | 15.5 | 30 | 19 | 7572 | 58729728-c7d5-4c41-b7a1-ee62dc0d8c58 | - |
| 20/12/2026 20:19:50 UTC | eventos_bronze | SUCESSO | 16.2 | 30 | 24 | 3836 | 9f521438-732c-4de9-9788-2cb92f4937ae | - |
| 20/12/2026 20:18:53 UTC | fila_eventos | SUCESSO | 44.4 | 80 | 80 | - | - | - |

## Tabelas: tamanho e expiração

| tabela | tipo | linhas | bytes | expira em |
|---|---|---|---|---|
| streaming.controle_consumo | TABLE | 8 | 432 | 18/02/2027 20:18:33 UTC |
| streaming.eventos_bronze | TABLE | 200 | 95283 | 18/02/2027 20:18:34 UTC |
| streaming.fila_eventos | TABLE | 200 | 56687 | 18/02/2027 20:18:33 UTC |
| streaming.metricas_lote | TABLE | 8 | 1552 | 18/02/2027 20:18:34 UTC |
| streaming.quarentena | VIEW | 0 | 0 | 18/02/2027 20:21:34 UTC |
