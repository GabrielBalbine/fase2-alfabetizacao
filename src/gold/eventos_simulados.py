"""gold.eventos_simulados: último evento válido por chave. É o ponto em que o streaming chega ao Gold.

Fica numa tabela própria, separada das oficiais: cada micro-lote reescreve só esta tabela pequena,
e o dado simulado não tem como sobrescrever o oficial. A união acontece nas views, com a coluna origem.
"""
from google.cloud import bigquery

from comum.config import LOCAL, PROJETO, client
from comum.config_streaming_gold import DATASET_GOLD, gold, streaming

SELECT_VAZIO = """SELECT CAST(NULL AS STRING) AS medida, CAST(NULL AS STRING) AS nivel,
    CAST(NULL AS STRING) AS id_territorio, CAST(NULL AS STRING) AS sigla_uf, CAST(NULL AS INT64) AS ano,
    CAST(NULL AS STRING) AS serie, CAST(NULL AS STRING) AS rede, CAST(NULL AS FLOAT64) AS valor,
    CAST(NULL AS STRING) AS tipo_evento, CAST(NULL AS STRING) AS event_id,
    CAST(NULL AS TIMESTAMP) AS produced_at, CAST(NULL AS TIMESTAMP) AS ingested_at,
    CAST(NULL AS STRING) AS origem
    FROM UNNEST([1]) AS n WHERE n = 0"""


def sql_eventos_simulados() -> str:
    return f"""
        WITH validos AS (
            SELECT IF(tipo_evento = 'atualizacao_meta', 'meta', 'resultado') AS medida,
                   IF(id_municipio IS NULL, 'uf', 'municipio') AS nivel,
                   COALESCE(id_municipio, sigla_uf) AS id_territorio,
                   sigla_uf, ano, serie, rede, valor, tipo_evento, event_id, produced_at, ingested_at,
                   origem, sequencia
            FROM {streaming('eventos_bronze')}
            WHERE status = 'valido'
        ),
        ordenados AS (
            SELECT *, ROW_NUMBER() OVER (
                PARTITION BY medida, nivel, id_territorio, ano, serie, rede
                ORDER BY produced_at DESC, sequencia DESC) AS posicao
            FROM validos
        )
        SELECT * EXCEPT (sequencia, posicao) FROM ordenados WHERE posicao = 1
    """


def criar_dataset():
    dataset = bigquery.Dataset(f"{PROJETO}.{DATASET_GOLD}")
    dataset.location = LOCAL
    client.create_dataset(dataset, exists_ok=True)


def atualizar_eventos_simulados(dry_run: bool = False) -> bigquery.QueryJob:
    """Reconstrói a tabela a partir de eventos_bronze: rodar de novo dá o mesmo resultado."""
    if dry_run:
        return client.query(sql_eventos_simulados(),
                            job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False))
    criar_dataset()
    job = client.query(f"CREATE OR REPLACE TABLE {gold('eventos_simulados')} AS {sql_eventos_simulados()}")
    job.result()
    return job
