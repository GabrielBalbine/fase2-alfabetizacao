"""Configuração e utilitários comuns às etapas Silver e Qualidade."""
import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from google.cloud import bigquery

load_dotenv(override=True)  # o .env do repositório sempre tem prioridade

PROJETO = os.environ["GCP_PROJECT_ID"]
LOCAL = os.environ.get("BQ_LOCATION", "US")
DATASET_BRONZE = os.environ.get("BRONZE_DATASET", "bronze")
DATASET_SILVER = os.environ.get("SILVER_DATASET", "silver")
TABELA_METRICAS = "metricas_execucao"  # a mesma da Bronze: as métricas de todas as etapas ficam juntas
PREFIXO_STAGING = "stg_"
ANOS_META = range(2024, 2031)  # colunas meta_alfabetizacao_2024 ... meta_alfabetizacao_2030

# Tabelas da Silver: de qual tabela da Bronze vêm, a chave na Bronze e a chave na Silver
TABELAS = {
    "alunos": {
        "bronze": "alunos",
        "chave_bronze": ["ano", "id_aluno"],
        "chave": ["ano", "id_aluno"],
    },
    "indicador_municipio": {
        "bronze": "municipio",
        "chave_bronze": ["ano", "id_municipio", "serie", "rede"],
        "chave": ["ano", "id_municipio", "serie", "rede"],
    },
    "indicador_uf": {
        "bronze": "uf",
        "chave_bronze": ["ano", "sigla_uf", "serie", "rede"],
        "chave": ["ano", "sigla_uf", "serie", "rede"],
    },
    "meta_municipio": {
        "bronze": "meta_alfabetizacao_municipio",
        "chave_bronze": ["ano", "id_municipio", "rede"],
        "chave": ["ano_referencia", "id_municipio", "rede", "ano_meta"],
    },
    "meta_uf": {
        "bronze": "meta_alfabetizacao_uf",
        "chave_bronze": ["ano", "sigla_uf", "rede"],
        "chave": ["ano_referencia", "sigla_uf", "rede", "ano_meta"],
    },
    "meta_brasil": {
        "bronze": "meta_alfabetizacao_brasil",
        "chave_bronze": ["ano", "rede"],
        "chave": ["ano_referencia", "rede", "ano_meta"],
    },
}

# Mesmo formato da bronze.metricas_execucao
SCHEMA_METRICAS = [
    bigquery.SchemaField("run_id", "STRING"),
    bigquery.SchemaField("etapa", "STRING"),
    bigquery.SchemaField("tabela", "STRING"),
    bigquery.SchemaField("inicio", "TIMESTAMP"),
    bigquery.SchemaField("fim", "TIMESTAMP"),
    bigquery.SchemaField("duracao_s", "FLOAT"),
    bigquery.SchemaField("linhas_entrada", "INTEGER"),
    bigquery.SchemaField("linhas_saida", "INTEGER"),
    bigquery.SchemaField("status", "STRING"),
    bigquery.SchemaField("job_id", "STRING"),
    bigquery.SchemaField("bytes_processados", "INTEGER"),
    bigquery.SchemaField("erro", "STRING"),
]

client = bigquery.Client(project=PROJETO, location=LOCAL)


def bronze(tabela: str) -> str:
    return f"`{PROJETO}.{DATASET_BRONZE}.{tabela}`"


def silver(tabela: str, prefixo: str = "") -> str:
    return f"`{PROJETO}.{DATASET_SILVER}.{prefixo}{tabela}`"


def ingestoes_validas(tabela: str) -> str:
    """Subconsulta com os _ingestion_id que a Bronze registrou com SUCESSO para a tabela."""
    return (f"SELECT run_id FROM {bronze(TABELA_METRICAS)} "
            f"WHERE etapa = 'bronze' AND tabela = '{tabela}' AND status = 'SUCESSO'")


def ultima_ingestao(tabela: str) -> str:
    """Subconsulta com o _ingestion_id da ingestão com SUCESSO mais recente da tabela."""
    return f"{ingestoes_validas(tabela)} ORDER BY fim DESC LIMIT 1"


def nova_metrica(run_id: str, etapa: str, tabela: str) -> dict:
    return {
        "run_id": run_id, "etapa": etapa, "tabela": tabela,
        "inicio": datetime.now(timezone.utc).isoformat(), "status": "FALHA",
        "linhas_entrada": None, "linhas_saida": None,
        "job_id": None, "bytes_processados": None, "erro": None,
    }


def registrar_metrica(metrica: dict):
    """Fecha a métrica (fim e duração) e acrescenta na tabela de métricas (nunca sobrescreve)."""
    fim = datetime.now(timezone.utc)
    metrica["fim"] = fim.isoformat()
    metrica["duracao_s"] = (fim - datetime.fromisoformat(metrica["inicio"])).total_seconds()
    destino = f"{PROJETO}.{DATASET_BRONZE}.{TABELA_METRICAS}"
    cfg = bigquery.LoadJobConfig(
        schema=SCHEMA_METRICAS,
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
    )
    client.load_table_from_json([metrica], destino, job_config=cfg).result()
