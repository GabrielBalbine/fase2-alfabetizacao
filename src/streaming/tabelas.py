"""Tabelas do dataset streaming e o acesso a elas: só load jobs em append, DDL e leitura."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum

from google.cloud import bigquery  # noqa: E402
from comum.config import LOCAL, PROJETO, client  # noqa: E402
from comum.config_streaming_gold import DATASET_STREAMING, id_tabela, streaming  # noqa: E402


def _schema(texto: str) -> list:
    return [bigquery.SchemaField(*c.split(":")) for c in texto.split()]


TABELAS = {
    "fila_eventos": _schema("sequencia:INTEGER payload:STRING publicado_em:TIMESTAMP"),
    "controle_consumo": _schema("ponteiro:INTEGER lote_id:STRING confirmado_em:TIMESTAMP"),
    "eventos_bronze": _schema(
        "sequencia:INTEGER payload:STRING event_id:STRING tipo_evento:STRING id_municipio:STRING "
        "sigla_uf:STRING ano:INTEGER rede:STRING serie:STRING valor:FLOAT produced_at:TIMESTAMP "
        "ingested_at:TIMESTAMP latencia_ms:FLOAT origem:STRING status:STRING motivo:STRING "
        "_ingestion_id:STRING _ingestion_ts:TIMESTAMP _source_table:STRING"),
    "metricas_lote": _schema(
        "lote_id:STRING processado_em:TIMESTAMP recebidos:INTEGER validos:INTEGER invalidos:INTEGER "
        "duplicados:INTEGER latencia_p50_ms:FLOAT latencia_p95_ms:FLOAT latencia_max_ms:FLOAT "
        "latencia_gold_p50_ms:FLOAT referencias_origem:STRING job_id_bronze:STRING job_id_gold:STRING"),
}
PONTEIRO = f"(SELECT IFNULL(MAX(ponteiro), 0) FROM {streaming('controle_consumo')})"
# A quarentena é uma view: classificação e quarentena saem da mesma gravação e nunca divergem
SQL_QUARENTENA = (f"CREATE OR REPLACE VIEW {streaming('quarentena')} AS "
                  f"SELECT sequencia, event_id, tipo_evento, motivo, payload, ingested_at, origem, _ingestion_id "
                  f"FROM {streaming('eventos_bronze')} WHERE status = 'invalido'")


def preparar():
    """Cria o dataset e as tabelas que faltarem. Não altera o que já existe."""
    dataset = bigquery.Dataset(f"{PROJETO}.{DATASET_STREAMING}")
    dataset.location = LOCAL
    client.create_dataset(dataset, exists_ok=True)
    for nome, schema in TABELAS.items():
        client.create_table(bigquery.Table(id_tabela(DATASET_STREAMING, nome), schema=schema), exists_ok=True)
    client.query(SQL_QUARENTENA).result()


def consultar(sql: str, parametros: list | None = None) -> list:
    cfg = bigquery.QueryJobConfig(query_parameters=parametros or [])
    return list(client.query(sql, job_config=cfg).result())


def valor(sql: str):
    return consultar(sql)[0].valor


def acrescentar(tabela: str, linhas: list) -> str:
    """Load job em append (o sandbox não tem streaming insert). Devolve o job_id."""
    cfg = bigquery.LoadJobConfig(schema=TABELAS[tabela], write_disposition=bigquery.WriteDisposition.WRITE_APPEND)
    job = client.load_table_from_json(linhas, id_tabela(DATASET_STREAMING, tabela), job_config=cfg)
    job.result()
    return job.job_id
