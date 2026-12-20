"""Configuração do streaming e do Gold. Complementa comum/config.py, que pertence à Silver."""
import os

from comum.config import PROJETO  # importar primeiro: é quem carrega o .env

DATASET_STREAMING = os.environ.get("STREAMING_DATASET", "streaming")
DATASET_GOLD = os.environ.get("GOLD_DATASET", "gold")

# Streaming
TAMANHO_LOTE = int(os.environ.get("STREAMING_TAMANHO_LOTE", "100"))
TEMPO_LIMITE_S = float(os.environ.get("STREAMING_TEMPO_LIMITE_S", "10"))
INTERVALO_S = float(os.environ.get("STREAMING_INTERVALO_S", "20"))
MAX_EVENTOS = int(os.environ.get("STREAMING_MAX_EVENTOS", "500"))  # trava por execução do produtor
TOLERANCIA_FUTURO_S = float(os.environ.get("STREAMING_TOLERANCIA_FUTURO_S", "5"))  # diferença entre relógios
CACHE_REFERENCIAS = os.environ.get("STREAMING_CACHE_REFERENCIAS", ".cache/referencias.json")

# As tabelas de meta não têm a coluna série: a fonte só avalia o 2º ano (ver seção Silver do README)
SERIE_META = os.environ.get("GOLD_SERIE_META", "2")


def streaming(tabela: str) -> str:
    return f"`{PROJETO}.{DATASET_STREAMING}.{tabela}`"


def gold(tabela: str) -> str:
    return f"`{PROJETO}.{DATASET_GOLD}.{tabela}`"


def id_tabela(dataset: str, tabela: str) -> str:
    return f"{PROJETO}.{dataset}.{tabela}"
