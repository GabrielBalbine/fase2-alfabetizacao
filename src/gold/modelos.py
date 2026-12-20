"""SQL das tabelas e views do Gold.

Cada função recebe `g`, que devolve a referência a outra tabela do Gold. Na execução é o nome da
tabela; no dry-run é a própria subconsulta, porque a tabela ainda pode não existir.

Nenhuma tabela guarda carimbo de execução: rodar duas vezes sobre a mesma Silver gera o mesmo
conteúdo. A execução é rastreada por run_id e job_id em metricas_execucao.
"""
from comum.config import silver
from comum.config_streaming_gold import SERIE_META

# Redes compostas, pela definição do dicionário da fonte: o microdado só tem as redes simples (1 a 4)
REDES_COMPOSTAS = {"0": "1234", "1": "1", "2": "2", "3": "3", "4": "4", "5": "23", "6": "123"}


def cte_pesos() -> str:
    """Alunos por município e rede, contados no microdado. Só conta quem preencheu a prova:
    os ausentes não têm proficiência nem peso amostral, e não entram na taxa oficial."""
    pares = ", ".join(f"STRUCT('{rede}' AS rede, '{simples}' AS rede_aluno)"
                      for rede, partes in REDES_COMPOSTAS.items() for simples in partes)
    return f"""
        redes AS (SELECT * FROM UNNEST([{pares}])),
        alunos_rede AS (
            SELECT ano, id_municipio, sigla_uf, serie, rede AS rede_aluno,
                   COUNT(*) AS alunos, SUM(peso_aluno) AS peso
            FROM {silver('alunos')}
            WHERE preenchimento_caderno = '1' AND id_municipio IS NOT NULL
            GROUP BY ano, id_municipio, sigla_uf, serie, rede
        ),
        pesos AS (
            SELECT a.ano, a.id_municipio, a.sigla_uf, a.serie, r.rede,
                   SUM(a.alunos) AS alunos_avaliados, SUM(a.peso) AS peso_amostral
            FROM alunos_rede a JOIN redes r ON r.rede_aluno = a.rede_aluno
            GROUP BY a.ano, a.id_municipio, a.sigla_uf, a.serie, r.rede
        )"""


def evolucao(territorio: str) -> str:
    """Variação contra o ano anterior disponível, que fica explícito em ano_anterior."""
    janela = f"OVER (PARTITION BY {territorio}, serie, rede ORDER BY ano)"
    return f"""LAG(ano) {janela} AS ano_anterior,
               LAG(taxa_alfabetizacao) {janela} AS taxa_anterior,
               ROUND(taxa_alfabetizacao - LAG(taxa_alfabetizacao) {janela}, 2) AS variacao_pp"""


def sql_indicador_municipio(g) -> str:
    # LEFT JOIN: há municípios com indicador publicado e sem alunos no microdado (peso fica nulo)
    return f"""
        WITH {cte_pesos()},
        base AS (
            SELECT i.origem_dado AS origem, i.ano, i.id_municipio, i.sigla_uf, i.serie, i.rede, i.rede_descricao,
                   i.taxa_alfabetizacao, i.media_portugues, p.alunos_avaliados, p.peso_amostral
            FROM {silver('indicador_municipio')} i
            LEFT JOIN pesos p ON p.ano = i.ano AND p.id_municipio = i.id_municipio
                             AND p.serie = i.serie AND p.rede = i.rede
        )
        SELECT *, {evolucao('id_municipio')} FROM base
    """


def ponderar(chave: str, g) -> str:
    """Taxa de cada chave = média das taxas municipais ponderada pelo peso amostral dos alunos
    (soma de peso_aluno = alunos que cada município representa). Medido em 20/12/2026: reproduz a
    taxa oficial da UF com diferença média de 0,002 a 0,1 ponto, contra 0,2 a 0,5 da contagem simples
    de alunos avaliados, que fica ao lado para comparação (evidencias/gold/execucao.md)."""
    return f"""
            SELECT {chave},
                   ROUND(SUM(IF(taxa_alfabetizacao IS NULL, NULL, peso_amostral)), 1) AS peso_alunos,
                   ROUND(SAFE_DIVIDE(SUM(taxa_alfabetizacao * peso_amostral),
                         SUM(IF(taxa_alfabetizacao IS NULL, NULL, peso_amostral))), 2) AS taxa_ponderada,
                   SUM(IF(taxa_alfabetizacao IS NULL, NULL, alunos_avaliados)) AS alunos_avaliados,
                   ROUND(SAFE_DIVIDE(SUM(taxa_alfabetizacao * alunos_avaliados),
                         SUM(IF(taxa_alfabetizacao IS NULL, NULL, alunos_avaliados))), 2) AS taxa_ponderada_alunos_avaliados,
                   ROUND(AVG(taxa_alfabetizacao), 2) AS media_simples_municipios
            FROM {g('indicador_municipio')}
            GROUP BY {chave}"""


def sql_indicador_uf(g) -> str:
    # FULL JOIN: DF e RR não têm taxa oficial da rede 5 em alguns anos, mas podem ter a ponderada
    return f"""
        WITH ponderada AS ({ponderar('sigla_uf, ano, serie, rede', g)}),
        base AS (
            SELECT 'oficial' AS origem,
                   COALESCE(i.ano, p.ano) AS ano, COALESCE(i.sigla_uf, p.sigla_uf) AS sigla_uf,
                   COALESCE(i.serie, p.serie) AS serie, COALESCE(i.rede, p.rede) AS rede,
                   i.rede_descricao, i.taxa_alfabetizacao, i.media_portugues,
                   p.taxa_ponderada, p.peso_alunos, p.alunos_avaliados, p.taxa_ponderada_alunos_avaliados, p.media_simples_municipios,
                   ROUND(p.taxa_ponderada - i.taxa_alfabetizacao, 2) AS diferenca_ponderada_pp
            FROM {silver('indicador_uf')} i
            FULL JOIN ponderada p ON p.ano = i.ano AND p.sigla_uf = i.sigla_uf
                                 AND p.serie = i.serie AND p.rede = i.rede
        )
        SELECT *, {evolucao('sigla_uf')} FROM base
    """


def sql_metas_vigentes() -> str:
    """Uma meta por território, rede e ano. A mesma meta aparece em mais de uma trajetória
    (ano_referencia); vale a mais recente entre as anteriores ao ano da meta, ou seja, a que já
    era conhecida antes do resultado. Sem isso, o JOIN duplicaria linhas."""
    return f"""
        SELECT nivel, id_territorio, sigla_uf, '{SERIE_META}' AS serie, rede, ano, ano_referencia_meta, meta
        FROM (
            SELECT *, ROW_NUMBER() OVER (
                PARTITION BY nivel, id_territorio, rede, ano ORDER BY ano_referencia_meta DESC) AS posicao
            FROM (
                SELECT 'municipio' AS nivel, id_municipio AS id_territorio, sigla_uf, rede,
                       CAST(ano_meta AS INT64) AS ano, ano_referencia AS ano_referencia_meta,
                       meta_alfabetizacao AS meta FROM {silver('meta_municipio')}
                UNION ALL
                SELECT 'uf', sigla_uf, sigla_uf, rede, CAST(ano_meta AS INT64), ano_referencia,
                       meta_alfabetizacao FROM {silver('meta_uf')}
                UNION ALL
                SELECT 'brasil', 'BR', CAST(NULL AS STRING), rede, CAST(ano_meta AS INT64), ano_referencia,
                       meta_alfabetizacao FROM {silver('meta_brasil')}
            ) AS trajetorias
            WHERE meta IS NOT NULL AND ano_referencia_meta < ano
        ) AS ordenadas
        WHERE posicao = 1"""


# Ausência de meta ou de resultado é um estado próprio, nunca "não atingiu", nulo ou zero
COMPARACAO = """ROUND(resultado - meta, 2) AS distancia_pp,
               CASE WHEN resultado IS NULL THEN 'sem resultado'
                    WHEN meta IS NULL THEN 'sem meta'
                    WHEN ROUND(resultado, 2) >= ROUND(meta, 2) THEN 'atingiu'
                    ELSE 'não atingiu' END AS situacao"""


def sql_meta_vs_resultado(g) -> str:
    return f"""
        WITH metas AS ({sql_metas_vigentes()}),
        resultados AS (
            SELECT 'municipio' AS nivel, id_municipio AS id_territorio, sigla_uf, ano, serie, rede,
                   taxa_alfabetizacao AS resultado, 'oficial' AS tipo_resultado
            FROM {g('indicador_municipio')}
            UNION ALL
            SELECT 'uf', sigla_uf, sigla_uf, ano, serie, rede, taxa_alfabetizacao, 'oficial'
            FROM {g('indicador_uf')} WHERE taxa_alfabetizacao IS NOT NULL
            UNION ALL
            -- A fonte não publica indicador nacional: o resultado do Brasil é a média ponderada dos municípios
            SELECT 'brasil', 'BR', CAST(NULL AS STRING), ano, serie, rede, taxa_ponderada, 'ponderado'
            FROM ({ponderar('ano, serie, rede', g)}) AS brasil
        ),
        -- Metas de anos futuros ficam de fora: só entram anos que já têm algum resultado
        metas_avaliaveis AS (SELECT * FROM metas WHERE ano IN (SELECT DISTINCT ano FROM resultados)),
        base AS (
            SELECT 'oficial' AS origem, COALESCE(r.nivel, m.nivel) AS nivel,
                   COALESCE(r.id_territorio, m.id_territorio) AS id_territorio,
                   COALESCE(r.sigla_uf, m.sigla_uf) AS sigla_uf, COALESCE(r.ano, m.ano) AS ano,
                   COALESCE(r.serie, m.serie) AS serie, COALESCE(r.rede, m.rede) AS rede,
                   r.resultado, r.tipo_resultado, m.meta, m.ano_referencia_meta
            FROM resultados r
            FULL JOIN metas_avaliaveis m ON m.nivel = r.nivel AND m.id_territorio = r.id_territorio
                                        AND m.ano = r.ano AND m.serie = r.serie AND m.rede = r.rede
        )
        SELECT *, {COMPARACAO} FROM base
    """


def sql_dataset_fase3(g) -> str:
    """Um município por ano-alvo. Tudo que termina em _ano_base é do ano anterior ao alvo.
    A meta do ano-alvo entra porque foi fixada antes dele. O resultado do ano-alvo não entra."""
    niveis = ", ".join(f"b.proporcao_aluno_nivel_{i} AS proporcao_nivel_{i}_ano_base" for i in range(9))
    return f"""
        SELECT alvo.id_territorio AS id_municipio, alvo.sigla_uf, alvo.ano AS ano_alvo, b.ano AS ano_base,
               b.serie, b.rede,
               b.taxa_alfabetizacao AS taxa_ano_base, b.media_portugues AS media_portugues_ano_base, {niveis},
               gm.alunos_avaliados AS alunos_avaliados_ano_base, gm.variacao_pp AS variacao_pp_ano_base,
               p.percentual_participacao AS participacao_ano_base,
               u.taxa_alfabetizacao AS taxa_uf_ano_base,
               alvo.meta AS meta_ano_alvo,
               ROUND(alvo.meta - b.taxa_alfabetizacao, 2) AS distancia_ate_meta_ano_base,
               IF(alvo.situacao = 'atingiu', 1, 0) AS alvo_atingiu_meta
        FROM {g('meta_vs_resultado')} alvo
        JOIN {silver('indicador_municipio')} b
          ON b.id_municipio = alvo.id_territorio AND b.serie = alvo.serie AND b.rede = alvo.rede
         AND b.ano = alvo.ano - 1
        JOIN {g('indicador_municipio')} gm
          ON gm.id_municipio = b.id_municipio AND gm.serie = b.serie AND gm.rede = b.rede AND gm.ano = b.ano
        LEFT JOIN {silver('indicador_uf')} u
          ON u.sigla_uf = b.sigla_uf AND u.serie = b.serie AND u.rede = b.rede AND u.ano = b.ano
        LEFT JOIN (SELECT DISTINCT id_municipio, rede, ano_referencia, percentual_participacao
                   FROM {silver('meta_municipio')}) p
          ON p.id_municipio = b.id_municipio AND p.rede = b.rede AND p.ano_referencia = b.ano
        WHERE alvo.nivel = 'municipio' AND alvo.origem = 'oficial' AND alvo.situacao IN ('atingiu', 'não atingiu')
    """


def sql_vw_indicadores(g) -> str:
    colunas = "ano, serie, rede, taxa_alfabetizacao, alunos_avaliados, ano_anterior, taxa_anterior, variacao_pp"
    return f"""
        SELECT origem, 'municipio' AS nivel, id_municipio AS id_territorio, sigla_uf, {colunas},
               CAST(NULL AS FLOAT64) AS taxa_ponderada
        FROM {g('indicador_municipio')}
        UNION ALL
        SELECT origem, 'uf', sigla_uf, sigla_uf, {colunas}, taxa_ponderada FROM {g('indicador_uf')}
        UNION ALL
        SELECT origem, nivel, id_territorio, sigla_uf, ano, serie, rede, valor,
               CAST(NULL AS INT64), CAST(NULL AS INT64), CAST(NULL AS FLOAT64), CAST(NULL AS FLOAT64),
               CAST(NULL AS FLOAT64)
        FROM {g('eventos_simulados')} WHERE medida = 'resultado'
    """


def sql_vw_meta_vs_resultado(g) -> str:
    """Linha oficial: só dado oficial. Linha simulada: pelo menos um dos lados veio do streaming, e
    origem_resultado e origem_meta dizem qual. O lado que o evento não trouxe é completado com o oficial."""
    chave = "nivel, id_territorio, ano, serie, rede"
    return f"""
        WITH metas AS ({sql_metas_vigentes()}),
        simulados AS (
            SELECT {chave}, MAX(sigla_uf) AS sigla_uf,
                   MAX(IF(medida = 'resultado', valor, NULL)) AS resultado_simulado,
                   MAX(IF(medida = 'meta', valor, NULL)) AS meta_simulada
            FROM {g('eventos_simulados')} GROUP BY {chave}
        ),
        base AS (
            SELECT 'simulado' AS origem, s.nivel, s.id_territorio, s.sigla_uf, s.ano, s.serie, s.rede,
                   COALESCE(s.resultado_simulado, o.resultado) AS resultado,
                   IF(s.resultado_simulado IS NULL, o.tipo_resultado, 'simulado') AS tipo_resultado,
                   COALESCE(s.meta_simulada, m.meta) AS meta,
                   IF(s.meta_simulada IS NULL, m.ano_referencia_meta, NULL) AS ano_referencia_meta,
                   CASE WHEN s.resultado_simulado IS NOT NULL THEN 'simulado'
                        WHEN o.resultado IS NOT NULL THEN 'oficial' END AS origem_resultado,
                   CASE WHEN s.meta_simulada IS NOT NULL THEN 'simulado'
                        WHEN m.meta IS NOT NULL THEN 'oficial' END AS origem_meta
            FROM simulados s
            LEFT JOIN {g('meta_vs_resultado')} o
              ON o.nivel = s.nivel AND o.id_territorio = s.id_territorio AND o.ano = s.ano
             AND o.serie = s.serie AND o.rede = s.rede
            LEFT JOIN metas m
              ON m.nivel = s.nivel AND m.id_territorio = s.id_territorio AND m.ano = s.ano
             AND m.serie = s.serie AND m.rede = s.rede
        )
        SELECT origem, nivel, id_territorio, sigla_uf, ano, serie, rede, resultado, tipo_resultado, meta,
               ano_referencia_meta, distancia_pp, situacao,
               IF(resultado IS NULL, NULL, 'oficial') AS origem_resultado,
               IF(meta IS NULL, NULL, 'oficial') AS origem_meta
        FROM {g('meta_vs_resultado')}
        UNION ALL
        SELECT origem, nivel, id_territorio, sigla_uf, ano, serie, rede, resultado, tipo_resultado, meta,
               ano_referencia_meta, {COMPARACAO}, origem_resultado, origem_meta
        FROM base
    """


# Em ordem de dependência: nome -> (SQL, tabelas da Silver que alimentam)
TABELAS_GOLD = {
    "indicador_municipio": (sql_indicador_municipio, ["indicador_municipio", "alunos"]),
    "indicador_uf": (sql_indicador_uf, ["indicador_uf"]),
    "meta_vs_resultado": (sql_meta_vs_resultado, ["meta_municipio", "meta_uf", "meta_brasil"]),
    "dataset_fase3": (sql_dataset_fase3, ["indicador_municipio"]),
}
VIEWS_GOLD = {"vw_indicadores": sql_vw_indicadores, "vw_meta_vs_resultado": sql_vw_meta_vs_resultado}
