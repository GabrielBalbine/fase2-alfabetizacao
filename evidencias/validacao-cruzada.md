# Validação cruzada: microdado x indicador oficial

Gerado por `src/qualidade/validacao_cruzada.py` em 20/12/2026 21:42 (horário de Brasília). Job `a131e06f-4e00-4ca4-9c8f-df0fed48b687`, 148 MiB processados.

Taxa recalculada = soma do `peso_aluno` dos alfabetizados / soma do `peso_aluno` de quem preencheu a prova (ausente não entra no denominador). As diferenças são absolutas, em pontos percentuais (pp).

| Nível | Ano | Rede | Taxas oficiais | Comparadas | Diferença média | Diferença máxima | Iguais (até 0,01 pp) | Até 1 pp |
|---|---|---|---|---|---|---|---|---|
| uf | 2023 | 2 | 22 | 21 | 0,093 | 1,493 | 85,7% | 95,2% |
| uf | 2023 | 3 | 24 | 23 | 0,028 | 0,321 | 87,0% | 100,0% |
| uf | 2023 | 5 | 24 | 23 | 0,030 | 0,315 | 82,6% | 100,0% |
| uf | 2024 | 0 | 1 | 1 | 0,001 | 0,001 | 100,0% | 100,0% |
| uf | 2024 | 2 | 24 | 24 | 0,037 | 0,696 | 79,2% | 100,0% |
| uf | 2024 | 3 | 25 | 25 | 0,009 | 0,081 | 84,0% | 100,0% |
| uf | 2024 | 5 | 25 | 25 | 0,008 | 0,086 | 84,0% | 100,0% |
| municipio | 2023 | 2 | 1149 | 1054 | 0,061 | 26,597 | 86,5% | 99,2% |
| municipio | 2023 | 3 | 5448 | 4821 | 0,043 | 36,061 | 83,6% | 99,5% |
| municipio | 2023 | 5 | 4950 | 4871 | 0,054 | 36,061 | 78,6% | 99,3% |
| municipio | 2024 | 0 | 398 | 398 | 0,005 | 0,521 | 99,0% | 100,0% |
| municipio | 2024 | 2 | 1086 | 1085 | 0,084 | 22,950 | 63,9% | 99,3% |
| municipio | 2024 | 3 | 5448 | 5448 | 0,019 | 9,271 | 71,2% | 99,7% |
| municipio | 2024 | 5 | 5516 | 5516 | 0,019 | 14,498 | 71,2% | 99,8% |

Publicadas e não comparadas: a fonte traz a taxa, mas não traz aluno avaliado daquele território no microdado.

## Maiores diferenças

| Nível | Território | Ano | Rede | Alunos avaliados | Oficial (%) | Recalculada (%) | Diferença (pp) |
|---|---|---|---|---|---|---|---|
| municipio | 2305100 | 2023 | 3 | 71 | 91,67 | 55,61 | 36,06 |
| municipio | 2305100 | 2023 | 5 | 71 | 91,67 | 55,61 | 36,06 |
| municipio | 5105622 | 2023 | 2 | 171 | 19,85 | 46,45 | 26,60 |
| municipio | 5103908 | 2024 | 2 | 29 | 59,62 | 36,67 | 22,95 |
| municipio | 5107040 | 2024 | 2 | 23 | 33,91 | 56,52 | 22,61 |
| municipio | 3162450 | 2023 | 5 | 75 | 64,64 | 45,92 | 18,72 |
| municipio | 2506905 | 2024 | 2 | 12 | 50,57 | 33,33 | 17,24 |
| municipio | 1304005 | 2023 | 5 | 121 | 40,10 | 57,12 | 17,02 |
| municipio | 1304005 | 2023 | 3 | 106 | 35,75 | 52,54 | 16,79 |
| municipio | 2304905 | 2023 | 3 | 118 | 99,15 | 83,11 | 16,04 |
