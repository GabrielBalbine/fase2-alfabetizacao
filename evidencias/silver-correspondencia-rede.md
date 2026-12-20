# Correspondência da rede entre metas e indicadores

As tabelas de indicador (`municipio`, `uf`) trazem a rede como código (`0`, `2`, `3`, `5`), traduzido pelo dicionário. As tabelas de meta trazem texto (`Municipal`, `Pública`) e não estão no dicionário. Sem correspondência, o JOIN entre meta e indicador dá 0% (ver `exploracao-fonte.md`, seção 7).

Para não inventar a correspondência, comparamos a taxa de referência de cada meta (`taxa_alfabetizacao`, a linha de base da trajetória) com o indicador de cada rede, no mesmo ano e território. A rede certa é a que reproduz a taxa.

Consulta feita em 20/12/2026 no projeto do grupo. UF de 2023 e 2024 lida da Bronze (ingestão `b09591c2`), porque a fonte não tem mais esses anos (ver `anomalias-fonte.md`).

## Metas por UF (`rede = 'Pública'`)

job_id: `276a2a0f-aa6d-4291-a9de-cc35226a78dc`

| Ano | Rede do indicador | Pares | Taxas iguais | Diferença média |
|---|---|---|---|---|
| 2023 | 2 Estadual | 22 | 0 | 6,32 |
| 2023 | 3 Municipal | 24 | 2 | 0,42 |
| 2023 | **5 Pública (Estadual e Municipal)** | 24 | **17** | **0,01** |
| 2024 | 2 Estadual | 24 | 0 | 8,06 |
| 2024 | 3 Municipal | 25 | 3 | 0,68 |
| 2024 | **5 Pública (Estadual e Municipal)** | 25 | **25** | **0,00** |
| 2025 | 3 Municipal | 26 | 2 | 0,77 |
| 2025 | **5 Pública (Estadual e Municipal)** | 27 | 2 | 0,37 |

## Metas por município (`rede = 'Municipal'`)

job_id: `80e6a419-1e49-4b70-9d4f-e5b4ff63f8e0`

| Ano | Rede do indicador | Pares | Taxas iguais | Diferença média |
|---|---|---|---|---|
| 2023 | 2 Estadual | 1.030 | 2 | 15,00 |
| 2023 | **3 Municipal** | 5.302 | 1.268 | **0,03** |
| 2023 | 5 Pública (Estadual e Municipal) | 4.773 | 895 | 0,97 |
| 2024 | 2 Estadual | 968 | 3 | 14,38 |
| 2024 | **3 Municipal** | 5.352 | **5.352** | **0,00** |
| 2024 | 5 Pública (Estadual e Municipal) | 5.352 | 4.390 | 0,80 |

## Decisão

- `Municipal` corresponde à rede `3` (Municipal): igual em 5.352 de 5.352 municípios em 2024.
- `Pública` corresponde à rede `5` (Pública Estadual e Municipal): igual em 25 de 25 UFs em 2024. A meta nacional usa o mesmo texto e recebe o mesmo código.
- Em 2023 a diferença média de 0,01 a 0,03 ponto é compatível com arredondamento da fonte. As exceções maiores estão em `anomalias-fonte.md`.

A correspondência está em `REDE_METAS`, em `src/silver/silver.py`. Um texto novo de rede fica sem código, e a regra bloqueante `rede_meta_mapeada_*` impede a publicação.
