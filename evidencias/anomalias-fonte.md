# Anomalias encontradas na fonte

Investigação feita em 20/12/2026, comparando a fonte (`basedosdados.br_inep_avaliacao_alfabetizacao`) com a Bronze ingerida em 22/11/2026 (ingestão `b09591c2`).

## 1. A fonte mudou entre 22/11 e 20/12 e a tabela `uf` perdeu o histórico

| Tabela | Bronze (22/11/2026) | Fonte (20/12/2026) |
|---|---|---|
| `alunos` | 2023 e 2024: 3.867.999 linhas | 2023, 2024 e 2025: 6.090.791 linhas |
| `municipio` | 2023 e 2024: 23.995 linhas | 2023, 2024 e 2025: 36.411 linhas |
| `uf` | 2023 (70) e 2024 (75): 145 linhas | **só 2025: 80 linhas** |
| `meta_alfabetizacao_municipio` | 10.704 linhas | 10.704 linhas |
| `meta_alfabetizacao_uf` | 81 linhas | 81 linhas |
| `meta_alfabetizacao_brasil` | 3 linhas | 3 linhas |

A Base dos Dados publicou os resultados de 2025. Em `alunos` e `municipio`, 2025 entrou somando aos anos anteriores. Em `uf`, os anos de 2023 e 2024 **deixaram de existir na fonte**.

**Consequências:**
- A Bronze com `WRITE_APPEND` guardou o que a fonte apagou. Sem ela, a série por UF de 2023 e 2024 estaria perdida.
- A Silver não pode usar apenas a última ingestão inteira. Na próxima ingestão, a tabela `uf` traria só 2025. Por isso a Silver pega a **versão mais recente de cada registro**, entre as ingestões com status SUCESSO, e marca com `_presente_na_ultima_ingestao = FALSE` o que sumiu da fonte. A regra `registros_removidos_da_fonte_*` mede quantos são.
- A Bronze atual ainda não tem 2025. Para a Silver e o Gold incluírem 2025, a ingestão precisa rodar de novo.

Evidência: `exploracao-fonte.md` (perfil da fonte em 20/12) e a contagem por ingestão e ano na Bronze:

| Tabela da Bronze | Ingestão | Ano | Linhas |
|---|---|---|---|
| uf | d8b6fb57 (teste, 16:26) | 2023 / 2024 | 70 / 75 |
| uf | 52578136 (teste, 16:37) | 2023 / 2024 | 70 / 75 |
| uf | b09591c2 (completa, 16:45) | 2023 / 2024 | 70 / 75 |
| alunos | b09591c2 | 2023 / 2024 | 1.747.439 / 2.120.560 |
| municipio | b09591c2 | 2023 / 2024 | 11.547 / 12.448 |

## 2. Linha de base das metas municipais de 2023 diverge do indicador

A meta de cada município traz a taxa de referência a partir da qual a trajetória foi calculada. Ela deveria ser igual ao indicador oficial do mesmo ano e rede.

| Ano de referência | Pares meta x indicador | Diferença > 0,05 ponto | Maior diferença | Percentil 99 |
|---|---|---|---|---|
| 2023 | 5.302 | **186 (3,51%)** | **36,07** | 0,05 |
| 2024 | 5.352 | 0 | 0,00 | 0,00 |

Em 2024 as duas fontes batem em 100% dos municípios. Em 2023, 96,49% batem (até 0,05 ponto, compatível com arredondamento), mas 186 municípios têm diferença maior, chegando a 36 pontos. A hipótese mais provável é que as metas de 2023 foram calculadas com uma versão preliminar do indicador, revisada depois. Não há documentação da fonte que confirme isso.

**Tratamento:** a regra informativa `linha_de_base_meta_municipio` registra a contagem a cada execução, sem bloquear. Recomendação para o Gold: para meta versus resultado, usar o indicador oficial (`indicador_municipio`) como resultado e a trajetória de metas como meta, sem usar a taxa de referência da meta como resultado.

## 3. Outros pontos registrados pelas regras informativas

- **Caderno fora do padrão:** 18 alunos com caderno `43`; os demais estão entre 1 e 21. Regra `caderno_fora_do_padrao`.
- **Proporções por nível nulas em 2023:** todas as linhas de 2023 em `municipio` vêm sem as proporções por nível. É limitação da fonte, não erro de carga. Regra `proporcoes_nulas_fora_de_2023_*`.
- **Alunos sem município:** a fonte de 2025 tem 628 alunos sem município, escola e rede. A Bronze atual, de 2023 e 2024, não tem nenhum. Regra `alunos_sem_municipio`.
- **Mesmo aluno em anos diferentes:** `id_aluno` se repete entre anos (2.053.370 identificadores), mas é único dentro de cada ano. A chave da Silver é `(ano, id_aluno)`.
