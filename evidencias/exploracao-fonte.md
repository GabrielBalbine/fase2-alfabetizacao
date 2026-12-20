# Exploração da fonte para a Silver e a qualidade

Fonte: `basedosdados.br_inep_avaliacao_alfabetizacao`  
Execução: 20/12/2026 17:22 UTC  
Gerado por `src/exploracao/explorar_fonte.py`. Só leitura: nada é gravado no BigQuery.

## 1. Esquema confirmado na fonte

**alunos**: `ano` (INT64), `id_municipio` (STRING), `id_escola` (STRING), `id_aluno` (STRING), `caderno` (STRING), `serie` (STRING), `rede` (STRING), `presenca` (STRING), `preenchimento_caderno` (STRING), `alfabetizado` (STRING), `proficiencia` (FLOAT64), `peso_aluno` (FLOAT64)

**municipio**: `ano` (INT64), `id_municipio` (STRING), `serie` (STRING), `rede` (STRING), `taxa_alfabetizacao` (FLOAT64), `media_portugues` (FLOAT64), `proporcao_aluno_nivel_0` (FLOAT64), `proporcao_aluno_nivel_1` (FLOAT64), `proporcao_aluno_nivel_2` (FLOAT64), `proporcao_aluno_nivel_3` (FLOAT64), `proporcao_aluno_nivel_4` (FLOAT64), `proporcao_aluno_nivel_5` (FLOAT64), `proporcao_aluno_nivel_6` (FLOAT64), `proporcao_aluno_nivel_7` (FLOAT64), `proporcao_aluno_nivel_8` (FLOAT64)

**uf**: `ano` (INT64), `sigla_uf` (STRING), `serie` (STRING), `rede` (STRING), `taxa_alfabetizacao` (FLOAT64), `media_portugues` (FLOAT64), `proporcao_aluno_nivel_0` (FLOAT64), `proporcao_aluno_nivel_1` (FLOAT64), `proporcao_aluno_nivel_2` (FLOAT64), `proporcao_aluno_nivel_3` (FLOAT64), `proporcao_aluno_nivel_4` (FLOAT64), `proporcao_aluno_nivel_5` (FLOAT64), `proporcao_aluno_nivel_6` (FLOAT64), `proporcao_aluno_nivel_7` (FLOAT64), `proporcao_aluno_nivel_8` (FLOAT64)

**meta_alfabetizacao_brasil**: `ano` (INT64), `rede` (STRING), `taxa_alfabetizacao` (FLOAT64), `meta_alfabetizacao_2024` (FLOAT64), `meta_alfabetizacao_2025` (FLOAT64), `meta_alfabetizacao_2026` (FLOAT64), `meta_alfabetizacao_2027` (FLOAT64), `meta_alfabetizacao_2028` (FLOAT64), `meta_alfabetizacao_2029` (FLOAT64), `meta_alfabetizacao_2030` (FLOAT64), `percentual_participacao` (FLOAT64)

**meta_alfabetizacao_uf**: `ano` (INT64), `sigla_uf` (STRING), `rede` (STRING), `taxa_alfabetizacao` (FLOAT64), `meta_alfabetizacao_2024` (FLOAT64), `meta_alfabetizacao_2025` (FLOAT64), `meta_alfabetizacao_2026` (FLOAT64), `meta_alfabetizacao_2027` (FLOAT64), `meta_alfabetizacao_2028` (FLOAT64), `meta_alfabetizacao_2029` (FLOAT64), `meta_alfabetizacao_2030` (FLOAT64), `percentual_participacao` (FLOAT64)

**meta_alfabetizacao_municipio**: `ano` (INT64), `id_municipio` (STRING), `rede` (STRING), `taxa_alfabetizacao` (FLOAT64), `meta_alfabetizacao_2024` (FLOAT64), `meta_alfabetizacao_2025` (FLOAT64), `meta_alfabetizacao_2026` (FLOAT64), `meta_alfabetizacao_2027` (FLOAT64), `meta_alfabetizacao_2028` (FLOAT64), `meta_alfabetizacao_2029` (FLOAT64), `meta_alfabetizacao_2030` (FLOAT64), `nivel_alfabetizacao` (INT64), `percentual_participacao` (FLOAT64)

**dicionario**: `id_tabela` (STRING), `nome_coluna` (STRING), `chave` (STRING), `cobertura_temporal` (STRING), `valor` (STRING)

## 2. Dicionário completo

| id_tabela | nome_coluna | chave | cobertura_temporal | valor |
|---|---|---|---|---|
| alunos | alfabetizado | 0 | (1) | Não |
| alunos | alfabetizado | 1 | (1) | Sim |
| alunos | preenchimento_caderno | 0 | (1) | Prova não preenchida |
| alunos | preenchimento_caderno | 1 | (1) | Prova preenchida |
| alunos | presenca | 0 | (1) | Ausente |
| alunos | presenca | 1 | (1) | Presente |
| alunos | rede | 1 | (1) | Federal |
| alunos | rede | 2 | (1) | Estadual |
| alunos | rede | 3 | (1) | Municipal |
| alunos | rede | 4 | (1) | Privada |
| alunos | serie | 2 | (1) | 2° ano do Ensino Fundamental |
| municipio | rede | 0 | (1) | Total (Federal, Estadual, Municipal e Privada) |
| municipio | rede | 1 | (1) | Federal |
| municipio | rede | 2 | (1) | Estadual |
| municipio | rede | 3 | (1) | Municipal |
| municipio | rede | 4 | (1) | Privada |
| municipio | rede | 5 | (1) | Pública (Estadual e Municipal) |
| municipio | rede | 6 | (1) | Pública (Federal, Estadual e Municipal) |
| municipio | serie | 2 | (1) | 2° ano do Ensino Fundamental |
| uf | rede | 0 | (1) | Total (Federal, Estadual, Municipal e Privada) |
| uf | rede | 1 | (1) | Federal |
| uf | rede | 2 | (1) | Estadual |
| uf | rede | 3 | (1) | Municipal |
| uf | rede | 4 | (1) | Privada |
| uf | rede | 5 | (1) | Pública (Estadual e Municipal) |
| uf | rede | 6 | (1) | Pública (Federal, Estadual e Municipal) |
| uf | serie | 2 | (1) | 2° ano do Ensino Fundamental |

## 3. Perfil das colunas (nulos, distintos, faixas e formatos)

### alunos
Linhas: 6.090.791
| coluna | tipo | nulos | % nulos | distintos | mín | máx | fora de 0 a 100 | formato inválido |
|---|---|---|---|---|---|---|---|---|
| ano | INT64 | 0 | 0,00% | 3 | 2023 | 2025 |  |  |
| id_municipio | STRING | 628 | 0,01% | 5567 |  |  |  | 0 |
| id_escola | STRING | 628 | 0,01% | 43.644 |  |  |  |  |
| id_aluno | STRING | 0 | 0,00% | 2.945.780 |  |  |  |  |
| caderno | STRING | 0 | 0,00% | 22 |  |  |  |  |
| serie | STRING | 0 | 0,00% | 1 |  |  |  |  |
| rede | STRING | 628 | 0,01% | 3 |  |  |  |  |
| presenca | STRING | 0 | 0,00% | 2 |  |  |  |  |
| preenchimento_caderno | STRING | 0 | 0,00% | 2 |  |  |  |  |
| alfabetizado | STRING | 0 | 0,00% | 2 |  |  |  |  |
| proficiencia | FLOAT64 | 769.525 | 12,63% | 3.053.858 | 572,3559 | 904,3820 |  |  |
| peso_aluno | FLOAT64 | 769.525 | 12,63% | 71.190 | 0,0952 | 142,5454 |  |  |

### municipio
Linhas: 36.411
| coluna | tipo | nulos | % nulos | distintos | mín | máx | fora de 0 a 100 | formato inválido |
|---|---|---|---|---|---|---|---|---|
| ano | INT64 | 0 | 0,00% | 3 | 2023 | 2025 |  |  |
| id_municipio | STRING | 0 | 0,00% | 5567 |  |  |  | 0 |
| serie | STRING | 0 | 0,00% | 1 |  |  |  |  |
| rede | STRING | 0 | 0,00% | 4 |  |  |  |  |
| taxa_alfabetizacao | FLOAT64 | 0 | 0,00% | 6837 | 2,1200 | 100,0000 | 0 |  |
| media_portugues | FLOAT64 | 0 | 0,00% | 20.063 | 673,2983 | 871,2643 |  |  |
| proporcao_aluno_nivel_0 | FLOAT64 | 11.547 | 31,71% | 1323 | 0,0000 | 50,0000 | 0 |  |
| proporcao_aluno_nivel_1 | FLOAT64 | 11.547 | 31,71% | 1495 | 0,0000 | 50,0000 | 0 |  |
| proporcao_aluno_nivel_2 | FLOAT64 | 11.547 | 31,71% | 2110 | 0,0000 | 55,5600 | 0 |  |
| proporcao_aluno_nivel_3 | FLOAT64 | 11.547 | 31,71% | 2542 | 0,0000 | 59,7300 | 0 |  |
| proporcao_aluno_nivel_4 | FLOAT64 | 11.547 | 31,71% | 3247 | 0,0000 | 66,6700 | 0 |  |
| proporcao_aluno_nivel_5 | FLOAT64 | 11.547 | 31,71% | 3731 | 0,0000 | 81,8200 | 0 |  |
| proporcao_aluno_nivel_6 | FLOAT64 | 11.547 | 31,71% | 3814 | 0,0000 | 68,7500 | 0 |  |
| proporcao_aluno_nivel_7 | FLOAT64 | 11.547 | 31,71% | 2922 | 0,0000 | 92,5900 | 0 |  |
| proporcao_aluno_nivel_8 | FLOAT64 | 11.547 | 31,71% | 1964 | 0,0000 | 97,2800 | 0 |  |

### uf
Linhas: 80
| coluna | tipo | nulos | % nulos | distintos | mín | máx | fora de 0 a 100 | formato inválido |
|---|---|---|---|---|---|---|---|---|
| ano | INT64 | 0 | 0,00% | 1 | 2025 | 2025 |  |  |
| sigla_uf | STRING | 0 | 0,00% | 27 |  |  |  | 0 |
| serie | STRING | 0 | 0,00% | 1 |  |  |  |  |
| rede | STRING | 0 | 0,00% | 4 |  |  |  |  |
| taxa_alfabetizacao | FLOAT64 | 0 | 0,00% | 76 | 39,2400 | 84,0900 | 0 |  |
| media_portugues | FLOAT64 | 0 | 0,00% | 76 | 723,4964 | 792,8154 |  |  |
| proporcao_aluno_nivel_0 | FLOAT64 | 0 | 0,00% | 67 | 0,0000 | 10,1000 | 0 |  |
| proporcao_aluno_nivel_1 | FLOAT64 | 0 | 0,00% | 68 | 0,0000 | 14,3100 | 0 |  |
| proporcao_aluno_nivel_2 | FLOAT64 | 0 | 0,00% | 71 | 2,2700 | 14,9700 | 0 |  |
| proporcao_aluno_nivel_3 | FLOAT64 | 0 | 0,00% | 71 | 4,1400 | 23,4100 | 0 |  |
| proporcao_aluno_nivel_4 | FLOAT64 | 0 | 0,00% | 68 | 4,5900 | 26,6100 | 0 |  |
| proporcao_aluno_nivel_5 | FLOAT64 | 0 | 0,00% | 72 | 7,7100 | 33,6200 | 0 |  |
| proporcao_aluno_nivel_6 | FLOAT64 | 0 | 0,00% | 74 | 7,4800 | 34,1700 | 0 |  |
| proporcao_aluno_nivel_7 | FLOAT64 | 0 | 0,00% | 69 | 0,2400 | 27,6400 | 0 |  |
| proporcao_aluno_nivel_8 | FLOAT64 | 0 | 0,00% | 64 | 0,0000 | 28,5400 | 0 |  |

### meta_alfabetizacao_brasil
Linhas: 3
| coluna | tipo | nulos | % nulos | distintos | mín | máx | fora de 0 a 100 | formato inválido |
|---|---|---|---|---|---|---|---|---|
| ano | INT64 | 0 | 0,00% | 3 | 2023 | 2025 |  |  |
| rede | STRING | 0 | 0,00% | 1 |  |  |  |  |
| taxa_alfabetizacao | FLOAT64 | 0 | 0,00% | 3 | 55,9000 | 66,0000 | 0 |  |
| meta_alfabetizacao_2024 | FLOAT64 | 0 | 0,00% | 2 | 59,9000 | 60,0000 | 0 |  |
| meta_alfabetizacao_2025 | FLOAT64 | 0 | 0,00% | 2 | 63,7700 | 64,0000 | 0 |  |
| meta_alfabetizacao_2026 | FLOAT64 | 0 | 0,00% | 2 | 67,0000 | 67,4700 | 0 |  |
| meta_alfabetizacao_2027 | FLOAT64 | 0 | 0,00% | 2 | 70,9700 | 71,0000 | 0 |  |
| meta_alfabetizacao_2028 | FLOAT64 | 0 | 0,00% | 2 | 74,0000 | 74,2300 | 0 |  |
| meta_alfabetizacao_2029 | FLOAT64 | 0 | 0,00% | 2 | 77,0000 | 77,2400 | 0 |  |
| meta_alfabetizacao_2030 | FLOAT64 | 0 | 0,00% | 1 | 80,0000 | 80,0000 | 0 |  |
| percentual_participacao | FLOAT64 | 0 | 0,00% | 3 | 86,0000 | 88,0000 | 0 |  |

### meta_alfabetizacao_uf
Linhas: 81
| coluna | tipo | nulos | % nulos | distintos | mín | máx | fora de 0 a 100 | formato inválido |
|---|---|---|---|---|---|---|---|---|
| ano | INT64 | 0 | 0,00% | 3 | 2023 | 2025 |  |  |
| sigla_uf | STRING | 0 | 0,00% | 27 |  |  |  | 0 |
| rede | STRING | 0 | 0,00% | 1 |  |  |  |  |
| taxa_alfabetizacao | FLOAT64 | 4 | 4,94% | 69 | 31,3000 | 85,3100 | 0 |  |
| meta_alfabetizacao_2024 | FLOAT64 | 9 | 11,11% | 42 | 38,0000 | 80,0000 | 0 |  |
| meta_alfabetizacao_2025 | FLOAT64 | 3 | 3,70% | 44 | 45,9000 | 80,0000 | 0 |  |
| meta_alfabetizacao_2026 | FLOAT64 | 2 | 2,47% | 39 | 53,6000 | 80,0000 | 0 |  |
| meta_alfabetizacao_2027 | FLOAT64 | 2 | 2,47% | 38 | 61,0000 | 80,0000 | 0 |  |
| meta_alfabetizacao_2028 | FLOAT64 | 2 | 2,47% | 32 | 68,0000 | 80,0000 | 0 |  |
| meta_alfabetizacao_2029 | FLOAT64 | 2 | 2,47% | 25 | 74,6000 | 80,0000 | 0 |  |
| meta_alfabetizacao_2030 | FLOAT64 | 2 | 2,47% | 1 | 80,0000 | 80,0000 | 0 |  |
| percentual_participacao | FLOAT64 | 4 | 4,94% | 62 | 70,0500 | 98,1300 | 0 |  |

### meta_alfabetizacao_municipio
Linhas: 10.704
| coluna | tipo | nulos | % nulos | distintos | mín | máx | fora de 0 a 100 | formato inválido |
|---|---|---|---|---|---|---|---|---|
| ano | INT64 | 0 | 0,00% | 2 | 2023 | 2024 |  |  |
| id_municipio | STRING | 0 | 0,00% | 5352 |  |  |  | 0 |
| rede | STRING | 0 | 0,00% | 1 |  |  |  |  |
| taxa_alfabetizacao | FLOAT64 | 120 | 1,12% | 3876 | 4,4000 | 100,0000 | 0 |  |
| meta_alfabetizacao_2024 | FLOAT64 | 240 | 2,24% | 2745 | 7,9400 | 80,0000 | 0 |  |
| meta_alfabetizacao_2025 | FLOAT64 | 0 | 0,00% | 2501 | 14,0500 | 80,0000 | 0 |  |
| meta_alfabetizacao_2026 | FLOAT64 | 0 | 0,00% | 2284 | 23,6500 | 80,0000 | 0 |  |
| meta_alfabetizacao_2027 | FLOAT64 | 0 | 0,00% | 1889 | 37,0000 | 80,0000 | 0 |  |
| meta_alfabetizacao_2028 | FLOAT64 | 0 | 0,00% | 1387 | 52,6800 | 80,0000 | 0 |  |
| meta_alfabetizacao_2029 | FLOAT64 | 0 | 0,00% | 755 | 67,8500 | 80,0000 | 0 |  |
| meta_alfabetizacao_2030 | FLOAT64 | 0 | 0,00% | 1 | 80,0000 | 80,0000 | 0 |  |
| nivel_alfabetizacao | INT64 | 120 | 1,12% | 6 | 0 | 5 |  |  |
| percentual_participacao | FLOAT64 | 120 | 1,12% | 2153 | 70,0000 | 100,0000 | 0 |  |

### dicionario
Linhas: 27
| coluna | tipo | nulos | % nulos | distintos | mín | máx | fora de 0 a 100 | formato inválido |
|---|---|---|---|---|---|---|---|---|
| id_tabela | STRING | 0 | 0,00% | 3 |  |  |  |  |
| nome_coluna | STRING | 0 | 0,00% | 5 |  |  |  |  |
| chave | STRING | 0 | 0,00% | 7 |  |  |  |  |
| cobertura_temporal | STRING | 0 | 0,00% | 1 |  |  |  |  |
| valor | STRING | 0 | 0,00% | 14 |  |  |  |  |

## 4. Soma das proporções por nível (esperado: perto de 100)

**municipio** (9 colunas de proporção)

| linhas_completas | soma_min | soma_max | linhas_com_soma_fora_de_100 |
|---|---|---|---|
| 24.864 | 99,9800 | 100,0200 | 0 |

**uf** (9 colunas de proporção)

| linhas_completas | soma_min | soma_max | linhas_com_soma_fora_de_100 |
|---|---|---|---|
| 80 | 99,9800 | 100,0200 | 0 |

## 5. Duplicidade das chaves candidatas

| tabela | chave candidata | chaves repetidas | linhas envolvidas |
|---|---|---|---|
| alunos | id_aluno | 2.053.370 | 5.198.381 |
| alunos | ano, id_aluno | 0 | 0 |
| municipio | ano, id_municipio, serie, rede | 0 | 0 |
| uf | ano, sigla_uf, serie, rede | 0 | 0 |
| meta_alfabetizacao_brasil | ano, rede | 0 | 0 |
| meta_alfabetizacao_uf | ano, sigla_uf, rede | 0 | 0 |
| meta_alfabetizacao_municipio | ano, id_municipio, rede | 0 | 0 |
| dicionario | id_tabela, nome_coluna, chave, cobertura_temporal | 0 | 0 |

## 6. Valores das colunas categóricas, conferidos contra o dicionário

**alunos.ano**

| código | linhas | % linhas |
|---|---|---|
| 2023 | 1.747.439 | 28,69% |
| 2024 | 2.120.560 | 34,82% |
| 2025 | 2.222.792 | 36,49% |

**alunos.serie**

| código | linhas | % linhas | no dicionário | significado |
|---|---|---|---|---|
| 2 | 6.090.791 | 100,00% | sim | 2° ano do Ensino Fundamental |

**alunos.rede**

| código | linhas | % linhas | no dicionário | significado |
|---|---|---|---|---|
| (nulo) | 628 | 0,01% |  |  |
| 2 | 711.521 | 11,68% | sim | Estadual |
| 3 | 5.378.617 | 88,31% | sim | Municipal |
| 4 | 25 | 0,00% | sim | Privada |

No dicionário, mas sem linhas na tabela: 1

**alunos.presenca**

| código | linhas | % linhas | no dicionário | significado |
|---|---|---|---|---|
| 0 | 765.024 | 12,56% | sim | Ausente |
| 1 | 5.325.767 | 87,44% | sim | Presente |

**alunos.preenchimento_caderno**

| código | linhas | % linhas | no dicionário | significado |
|---|---|---|---|---|
| 0 | 769.525 | 12,63% | sim | Prova não preenchida |
| 1 | 5.321.266 | 87,37% | sim | Prova preenchida |

**alunos.alfabetizado**

| código | linhas | % linhas | no dicionário | significado |
|---|---|---|---|---|
| 0 | 2.803.207 | 46,02% | sim | Não |
| 1 | 3.287.584 | 53,98% | sim | Sim |

**alunos.caderno**

| código | linhas | % linhas |
|---|---|---|
| 1 | 427.635 | 7,02% |
| 10 | 277.319 | 4,55% |
| 11 | 276.976 | 4,55% |
| 12 | 276.471 | 4,54% |
| 13 | 277.015 | 4,55% |
| 14 | 277.161 | 4,55% |
| 15 | 284.407 | 4,67% |
| 16 | 275.809 | 4,53% |
| 17 | 274.183 | 4,50% |
| 18 | 275.108 | 4,52% |
| 19 | 273.412 | 4,49% |
| 2 | 297.670 | 4,89% |
| 20 | 274.233 | 4,50% |
| 21 | 273.919 | 4,50% |
| 3 | 297.287 | 4,88% |
| 4 | 297.487 | 4,88% |
| 43 | 18 | 0,00% |
| 5 | 296.930 | 4,88% |
| 6 | 297.197 | 4,88% |
| 7 | 297.175 | 4,88% |
| 8 | 286.881 | 4,71% |
| 9 | 276.498 | 4,54% |

**municipio.ano**

| código | linhas | % linhas |
|---|---|---|
| 2023 | 11.547 | 31,71% |
| 2024 | 12.448 | 34,19% |
| 2025 | 12.416 | 34,10% |

**municipio.serie**

| código | linhas | % linhas | no dicionário | significado |
|---|---|---|---|---|
| 2 | 36.411 | 100,00% | sim | 2° ano do Ensino Fundamental |

**municipio.rede**

| código | linhas | % linhas | no dicionário | significado |
|---|---|---|---|---|
| 0 | 692 | 1,90% | sim | Total (Federal, Estadual, Municipal e Privada) |
| 2 | 3304 | 9,07% | sim | Estadual |
| 3 | 16.396 | 45,03% | sim | Municipal |
| 5 | 16.019 | 43,99% | sim | Pública (Estadual e Municipal) |

No dicionário, mas sem linhas na tabela: 1, 4, 6

**uf.ano**

| código | linhas | % linhas |
|---|---|---|
| 2025 | 80 | 100,00% |

**uf.serie**

| código | linhas | % linhas | no dicionário | significado |
|---|---|---|---|---|
| 2 | 80 | 100,00% | sim | 2° ano do Ensino Fundamental |

**uf.rede**

| código | linhas | % linhas | no dicionário | significado |
|---|---|---|---|---|
| 0 | 1 | 1,25% | sim | Total (Federal, Estadual, Municipal e Privada) |
| 2 | 26 | 32,50% | sim | Estadual |
| 3 | 26 | 32,50% | sim | Municipal |
| 5 | 27 | 33,75% | sim | Pública (Estadual e Municipal) |

No dicionário, mas sem linhas na tabela: 1, 4, 6

**uf.sigla_uf**

| código | linhas | % linhas |
|---|---|---|
| AC | 3 | 3,75% |
| AL | 3 | 3,75% |
| AM | 3 | 3,75% |
| AP | 3 | 3,75% |
| BA | 3 | 3,75% |
| CE | 3 | 3,75% |
| DF | 2 | 2,50% |
| ES | 3 | 3,75% |
| GO | 3 | 3,75% |
| MA | 3 | 3,75% |
| MG | 3 | 3,75% |
| MS | 3 | 3,75% |
| MT | 3 | 3,75% |
| PA | 3 | 3,75% |
| PB | 3 | 3,75% |
| PE | 3 | 3,75% |
| PI | 3 | 3,75% |
| PR | 3 | 3,75% |
| RJ | 3 | 3,75% |
| RN | 3 | 3,75% |
| RO | 3 | 3,75% |
| RR | 3 | 3,75% |
| RS | 3 | 3,75% |
| SC | 4 | 5,00% |
| SE | 3 | 3,75% |
| SP | 3 | 3,75% |
| TO | 2 | 2,50% |

**meta_alfabetizacao_brasil.ano**

| código | linhas | % linhas |
|---|---|---|
| 2023 | 1 | 33,33% |
| 2024 | 1 | 33,33% |
| 2025 | 1 | 33,33% |

**meta_alfabetizacao_brasil.rede**

| código | linhas | % linhas |
|---|---|---|
| Pública | 3 | 100,00% |

**meta_alfabetizacao_uf.ano**

| código | linhas | % linhas |
|---|---|---|
| 2023 | 27 | 33,33% |
| 2024 | 27 | 33,33% |
| 2025 | 27 | 33,33% |

**meta_alfabetizacao_uf.rede**

| código | linhas | % linhas |
|---|---|---|
| Pública | 81 | 100,00% |

**meta_alfabetizacao_uf.sigla_uf**

| código | linhas | % linhas |
|---|---|---|
| AC | 3 | 3,70% |
| AL | 3 | 3,70% |
| AM | 3 | 3,70% |
| AP | 3 | 3,70% |
| BA | 3 | 3,70% |
| CE | 3 | 3,70% |
| DF | 3 | 3,70% |
| ES | 3 | 3,70% |
| GO | 3 | 3,70% |
| MA | 3 | 3,70% |
| MG | 3 | 3,70% |
| MS | 3 | 3,70% |
| MT | 3 | 3,70% |
| PA | 3 | 3,70% |
| PB | 3 | 3,70% |
| PE | 3 | 3,70% |
| PI | 3 | 3,70% |
| PR | 3 | 3,70% |
| RJ | 3 | 3,70% |
| RN | 3 | 3,70% |
| RO | 3 | 3,70% |
| RR | 3 | 3,70% |
| RS | 3 | 3,70% |
| SC | 3 | 3,70% |
| SE | 3 | 3,70% |
| SP | 3 | 3,70% |
| TO | 3 | 3,70% |

**meta_alfabetizacao_municipio.ano**

| código | linhas | % linhas |
|---|---|---|
| 2023 | 5352 | 50,00% |
| 2024 | 5352 | 50,00% |

**meta_alfabetizacao_municipio.rede**

| código | linhas | % linhas |
|---|---|---|
| Municipal | 10.704 | 100,00% |

## 7. Taxa de correspondência dos JOINs (chaves distintas)

| esquerda | direita | chave | chaves esq. | chaves dir. | em comum | % da esq. encontrada | % da dir. encontrada |
|---|---|---|---|---|---|---|---|
| municipio | meta_alfabetizacao_municipio | id_municipio, rede | 13.028 | 5352 | 0 | 0,00% | 0,00% |
| municipio | meta_alfabetizacao_municipio | ano, id_municipio, rede | 36.411 | 10.704 | 0 | 0,00% | 0,00% |
| uf | meta_alfabetizacao_uf | sigla_uf, rede | 80 | 27 | 0 | 0,00% | 0,00% |
| uf | meta_alfabetizacao_uf | ano, sigla_uf, rede | 80 | 81 | 0 | 0,00% | 0,00% |
| meta_alfabetizacao_uf | meta_alfabetizacao_brasil | ano, rede | 3 | 3 | 3 | 100,00% | 100,00% |
| alunos | municipio | ano, id_municipio, serie, rede | 19.008 | 36.411 | 18.977 | 99,84% | 52,12% |
| municipio | diretório de municípios (auxiliar) | id_municipio | 5567 | 5571 | 5567 | 100,00% | 99,93% |
| meta_alfabetizacao_municipio | diretório de municípios (auxiliar) | id_municipio | 5352 | 5571 | 5352 | 100,00% | 96,07% |

## 8. Consultas executadas e custo

Trava por consulta: 2.147.483.648 bytes.

| consulta | bytes_estimados | bytes_processados | job_id | erro |
|---|---|---|---|---|
| esquema | 10.485.760 | 10.485.760 | 190a154e-45b2-494e-8456-0a3e1096d061 |  |
| dicionario | 1174 | 0 | 3f82f133-9fd3-40e1-96d9-42532e521f09 |  |
| perfil alunos | 423.435.976 | 423.435.976 | 34d4c94a-2a51-4b91-9a1c-a4e2b3cdb587 |  |
| perfil municipio | 3.210.237 | 3.210.237 | 75ebe10f-bb41-49e0-b83a-66faa5df88a6 |  |
| perfil uf | 8480 | 8480 | a31c16e8-3652-4c09-a299-c086d70af8b6 |  |
| perfil meta_alfabetizacao_brasil | 270 | 270 | 96b4f4f4-0d84-4f43-9235-90df1c7f11dc |  |
| perfil meta_alfabetizacao_uf | 7374 | 7374 | e18085e5-0024-42b8-9011-876d010da729 |  |
| perfil meta_alfabetizacao_municipio | 1.151.232 | 1.151.232 | d3ad65f0-0e27-485b-a2c7-75fda9d903fe |  |
| perfil dicionario | 1174 | 1174 | 8b76d31a-fa13-4c57-aceb-c4b4b57d4021 |  |
| soma das proporções municipio | 1.790.208 | 1.790.208 | 8c4ce931-4717-456c-b131-d510561c2561 |  |
| soma das proporções uf | 5760 | 5760 | ba8c0f65-34f0-446b-98c3-c1cf60c11f48 |  |
| duplicidade alunos (id_aluno) | 60.907.910 | 60.907.910 | a0169949-a5dc-4521-a59d-add15a0e53b5 |  |
| duplicidade alunos (ano, id_aluno) | 109.634.238 | 109.634.238 | 5278a17b-aeeb-4e5f-8407-34a6c41b5d59 |  |
| duplicidade municipio (ano, id_municipio, serie, rede) | 837.453 | 837.453 | 44d361c2-7538-4a16-b574-af09902786d6 |  |
| duplicidade uf (ano, sigla_uf, serie, rede) | 1440 | 1440 | a6cf2c6a-d73e-4bbe-9a23-86b55ac8719e |  |
| duplicidade meta_alfabetizacao_brasil (ano, rede) | 54 | 54 | 6fcd283b-aff7-4883-b049-556954592581 |  |
| duplicidade meta_alfabetizacao_uf (ano, sigla_uf, rede) | 1782 | 1782 | 230c13c4-6bf3-45ef-b58f-29becebeec21 |  |
| duplicidade meta_alfabetizacao_municipio (ano, id_municipio, rede) | 299.712 | 299.712 | 5e4e82d4-3f72-403a-9b7a-118731908dcc |  |
| duplicidade dicionario (id_tabela, nome_coluna, chave, cobertura_temporal) | 647 | 647 | 264be761-d0fe-49c8-bf7b-b7bcf6d8314f |  |
| valores alunos.ano | 48.726.328 | 48.726.328 | f02fa3cb-3e21-454c-8fba-cb33fd217fa2 |  |
| valores alunos.serie | 18.272.373 | 18.272.373 | f63a13c3-e8d1-4552-b970-a7fd1247cf77 |  |
| valores alunos.rede | 18.270.489 | 18.270.489 | ae2474c0-faf1-448a-8557-3639958bfb63 |  |
| valores alunos.presenca | 18.272.373 | 18.272.373 | 9dfa9135-5207-4fba-9bec-a5005b172d37 |  |
| valores alunos.preenchimento_caderno | 18.272.373 | 18.272.373 | c30c4de7-d133-4319-a529-aa0dc3f73b12 |  |
| valores alunos.alfabetizado | 18.272.373 | 18.272.373 | e850bb3f-e28b-468d-ad5b-dcc8083b8a7f |  |
| valores alunos.caderno | 21.588.404 | 21.588.404 | 8699e664-0891-41c0-8269-3d6cedd0c6b7 |  |
| valores municipio.ano | 291.288 | 291.288 | 1c6208bf-f86a-404a-9ab9-7b04d512275b |  |
| valores municipio.serie | 109.233 | 109.233 | 6f79082c-3339-4a79-9cd0-e4044bd972c3 |  |
| valores municipio.rede | 109.233 | 109.233 | fe6a06a8-225e-42af-b044-fd4a5d828bb3 |  |
| valores uf.ano | 640 | 640 | 443f1e1e-6adb-45d9-8bb4-b8d6c82695ad |  |
| valores uf.serie | 240 | 240 | fd794802-5e01-413c-bddb-dfbbc7b1d33a |  |
| valores uf.rede | 240 | 240 | 6e0e5ab5-238a-4a7b-96c8-eb8fa0aa9da1 |  |
| valores uf.sigla_uf | 320 | 320 | 02b2b0bb-cd63-45bf-9aa4-cc302165a282 |  |
| valores meta_alfabetizacao_brasil.ano | 24 | 24 | 92c81c7d-a2df-4c22-b757-24f0de11766b |  |
| valores meta_alfabetizacao_brasil.rede | 30 | 30 | 601efa5b-365c-421a-a8c4-34e151ba72fe |  |
| valores meta_alfabetizacao_uf.ano | 648 | 648 | bf2f0ab0-3c22-40f4-b9e2-85341f1ff272 |  |
| valores meta_alfabetizacao_uf.rede | 810 | 810 | 4e9e3caa-c5a9-4694-9925-feda498b93dc |  |
| valores meta_alfabetizacao_uf.sigla_uf | 324 | 324 | dc04ab90-27bc-4588-a699-3b9a0e8c4b3f |  |
| valores meta_alfabetizacao_municipio.ano | 85.632 | 85.632 | 36264409-1a03-4397-ae42-7b89fb375f28 |  |
| valores meta_alfabetizacao_municipio.rede | 117.744 | 117.744 | c39f1832-4424-4fc5-9841-1364c6b4b578 |  |
| join municipio x meta_alfabetizacao_municipio (id_municipio, rede) | 651.012 | 651.012 | 223b28fc-fd01-4b7d-b43e-55417ed54917 |  |
| join municipio x meta_alfabetizacao_municipio (ano, id_municipio, rede) | 1.027.932 | 1.027.932 | e8fc8ec5-7af6-4948-805b-5dbfd1f3c1fc |  |
| join uf x meta_alfabetizacao_uf (sigla_uf, rede) | 1694 | 1694 | 66abc0b4-2dac-440e-b72b-e93a9862df9d |  |
| join uf x meta_alfabetizacao_uf (ano, sigla_uf, rede) | 2982 | 2982 | 52e2debc-6536-420c-9bb7-34a670ba437f |  |
| join meta_alfabetizacao_uf x meta_alfabetizacao_brasil (ano, rede) | 1512 | 1512 | 166cd2ce-3ed1-460a-b1bc-f565849dbec5 |  |
| join alunos x municipio (ano, id_municipio, serie, rede) | 140.918.110 | 140.918.110 | ac318c09-b713-4268-9872-d9d746169f4c |  |
| join municipio x diretório de municípios (auxiliar) (id_municipio) | 377.838 | 377.838 | b3286e1d-6f36-4830-89a8-43b634e1219a |  |
| join meta_alfabetizacao_municipio x diretório de municípios (auxiliar) (id_municipio) | 146.475 | 146.475 | 1ebe9140-8ab0-4e0b-8b69-84d1ef7ab2f3 |  |

Total processado: 917.298.381 bytes (estimado: 917.299.555 bytes).
