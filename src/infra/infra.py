"""Infraestrutura como código: datasets e tabelas de controle do BigQuery declarados aqui e aplicados por comando.

Uso:
    python src/infra/infra.py            # plano: mostra a diferença entre o declarado e o que existe, sem alterar
    python src/infra/infra.py --aplicar  # cria o que falta e acrescenta colunas novas

O estado é o próprio projeto: o plano compara com os metadados do BigQuery, então não há arquivo de estado para
guardar nem para vazar. Nunca apaga nem recria. O que só mudaria recriando (localização, tipo de coluna) aparece
como CONFLITO e termina com código 1. As tabelas de dados (Bronze, Silver e Gold) nascem do SQL de cada etapa.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum

from google.api_core.exceptions import NotFound  # noqa: E402
from google.cloud import bigquery  # noqa: E402
from comum.config import DATASET_BRONZE, DATASET_SILVER, LOCAL, PROJETO, SCHEMA_METRICAS, TABELA_METRICAS, client  # noqa: E402
from comum.config_streaming_gold import DATASET_GOLD, DATASET_STREAMING  # noqa: E402
from streaming import tabelas  # noqa: E402

DATASETS = [DATASET_BRONZE, DATASET_SILVER, DATASET_STREAMING, DATASET_GOLD]
TABELAS = {f"{DATASET_BRONZE}.{TABELA_METRICAS}": SCHEMA_METRICAS,
           **{f"{DATASET_STREAMING}.{nome}": schema for nome, schema in tabelas.TABELAS.items()}}
SINONIMOS = {"INT64": "INTEGER", "FLOAT64": "FLOAT"}


def existente(obter, nome: str):
    try:
        return obter(f"{PROJETO}.{nome}")
    except NotFound:
        return None


def planejar() -> list:
    """Lista de (ação, recurso, detalhe, função que aplica). Conflito não tem função."""
    plano = []
    for nome in DATASETS:
        atual = existente(client.get_dataset, nome)
        if atual is None:
            dataset = bigquery.Dataset(f"{PROJETO}.{nome}")
            dataset.location = LOCAL
            plano.append(("CRIAR", f"dataset {nome}", f"em {LOCAL}", lambda d=dataset: client.create_dataset(d)))
        elif atual.location != LOCAL:
            plano.append(("CONFLITO", f"dataset {nome}", f"está em {atual.location}, declarado em {LOCAL}", None))
    for nome, schema in TABELAS.items():
        atual = existente(client.get_table, nome)
        if atual is None:
            tabela = bigquery.Table(f"{PROJETO}.{nome}", schema=schema)
            plano.append(("CRIAR", f"tabela {nome}", f"{len(schema)} colunas", lambda t=tabela: client.create_table(t)))
            continue
        tipos = {c.name: SINONIMOS.get(c.field_type, c.field_type) for c in atual.schema}
        for c in schema:
            if c.name in tipos and tipos[c.name] != c.field_type:
                plano.append(("CONFLITO", f"tabela {nome}", f"{c.name} é {tipos[c.name]}, declarada {c.field_type}", None))
        novas = [c for c in schema if c.name not in tipos]
        if novas:
            def acrescentar(t=atual, n=novas):
                t.schema = [*t.schema, *n]
                client.update_table(t, ["schema"])
            plano.append(("ALTERAR", f"tabela {nome}", f"acrescentar {', '.join(c.name for c in novas)}", acrescentar))
    return plano


def main() -> int:
    plano = planejar()
    for acao, recurso, detalhe, _ in plano:
        print(f"{acao:<8} {recurso}: {detalhe}")
    print(f"Plano: {len(DATASETS)} datasets e {len(TABELAS)} tabelas declarados, {len(plano)} diferença(s).")
    if any(acao == "CONFLITO" for acao, *_ in plano):
        print("Há conflito: nada foi aplicado. Resolva à mão, porque recriar apagaria dados.")
        return 1
    if "--aplicar" in sys.argv:
        for _, recurso, _, aplicar in plano:
            aplicar()
            print(f"aplicado: {recurso}")
    elif plano:
        print("Nada foi alterado. Para aplicar: python src/infra/infra.py --aplicar")
    return 0


if __name__ == "__main__":
    sys.exit(main())
