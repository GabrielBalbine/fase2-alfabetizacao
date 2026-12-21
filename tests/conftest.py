"""Testes sem nuvem: o cliente do BigQuery é trocado por um DuckDB em memória.

O SQL de produção é traduzido pelo sqlglot e executado de verdade, então os testes cobrem o
próprio SQL, e não uma cópia da regra em Python.
"""
import os
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import dotenv
import duckdb
import pandas as pd
import pytest
import sqlglot
from google.api_core.exceptions import NotFound
from google.cloud import bigquery

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
PROJETO = "projeto-teste"
TIPOS = {"INTEGER": "BIGINT", "FLOAT": "DOUBLE", "STRING": "VARCHAR", "TIMESTAMP": "TIMESTAMPTZ"}


class JobLocal:
    def __init__(self, linhas=()):
        self.job_id, self.total_bytes_processed, self.linhas = f"local-{uuid.uuid4()}", 0, linhas

    def result(self):
        return self.linhas

    def to_dataframe(self, **k):
        return pd.DataFrame([vars(x) for x in self.linhas])


class ClienteLocal:
    def __init__(self):
        self.con = duckdb.connect()
        self.con.execute("SET TimeZone='UTC'")
        self.con.execute(f"ATTACH ':memory:' AS \"{PROJETO}\"")

    def query(self, sql, job_config=None):
        for p in (job_config.query_parameters if job_config else []):
            valores = ", ".join(f"'{v}'" for v in p.values)
            sql = sql.replace(f"UNNEST(@{p.name})", f"({valores})")
        traduzido = sqlglot.transpile(sql, read="bigquery", write="duckdb")[0]
        if job_config is not None and job_config.dry_run:
            traduzido = f"EXPLAIN {traduzido}"
        try:
            cur = self.con.execute(traduzido)
        except duckdb.CatalogException as e:
            raise NotFound(str(e))
        nomes = [c[0] for c in cur.description]
        return JobLocal([SimpleNamespace(**dict(zip(nomes, x))) for x in cur.fetchall()])

    def nome(self, destino):
        return '"' + str(destino).replace(".", '"."') + '"'

    def create_dataset(self, dataset, exists_ok=False):
        self.con.execute(f"CREATE SCHEMA IF NOT EXISTS {self.nome(f'{dataset.project}.{dataset.dataset_id}')}")

    def create_table(self, tabela, exists_ok=False):
        colunas = ", ".join(f'"{c.name}" {TIPOS[c.field_type]}' for c in tabela.schema)
        self.con.execute(f"CREATE TABLE IF NOT EXISTS {self.nome(tabela)} ({colunas})")

    def load_table_from_json(self, linhas, destino, job_config):
        assert job_config.write_disposition == bigquery.WriteDisposition.WRITE_APPEND
        self.create_table(bigquery.Table(destino, schema=job_config.schema))
        campos = [c.name for c in job_config.schema]
        assert all(set(x) <= set(campos) for x in linhas), "coluna fora do esquema"
        self.con.executemany(f"INSERT INTO {self.nome(destino)} VALUES ({', '.join('?' * len(campos))})",
                             [[x.get(c) for c in campos] for x in linhas])
        return JobLocal()

    def get_table(self, nome):
        n = self.con.execute(f"SELECT COUNT(*) FROM {self.nome(nome)}").fetchone()[0]
        return SimpleNamespace(num_rows=n, num_bytes=0)


# Os testes não leem o .env nem criam cliente real: nada aqui pode chegar ao projeto do grupo
os.environ["GCP_PROJECT_ID"] = PROJETO
for variavel in [v for v in os.environ if v.endswith("_DATASET") or v.startswith(("ALERTA_", "STREAMING_", "GOLD_"))]:
    del os.environ[variavel]
dotenv.load_dotenv = lambda *a, **k: False
bigquery.Client = lambda **k: ClienteLocal()


def carregar_silver(con):
    """Silver mínima, com números fáceis de conferir à mão."""
    s = f'"{PROJETO}".silver'
    con.execute(f"CREATE SCHEMA {s}; CREATE SCHEMA \"{PROJETO}\".bronze")
    niveis = ", ".join(f"proporcao_aluno_nivel_{i} DOUBLE" for i in range(9))
    medidas = (f"serie VARCHAR, rede VARCHAR, rede_descricao VARCHAR, taxa_alfabetizacao DOUBLE, "
               f"media_portugues DOUBLE, {niveis}, origem_dado VARCHAR")
    meta = "rede VARCHAR, percentual_participacao DOUBLE, ano_meta BIGINT, meta_alfabetizacao DOUBLE"
    con.execute(f"""
        CREATE TABLE {s}.indicador_municipio (ano BIGINT, id_municipio VARCHAR, sigla_uf VARCHAR, {medidas});
        CREATE TABLE {s}.indicador_uf (ano BIGINT, sigla_uf VARCHAR, {medidas});
        CREATE TABLE {s}.alunos (ano BIGINT, id_municipio VARCHAR, sigla_uf VARCHAR, serie VARCHAR,
                                 rede VARCHAR, preenchimento_caderno VARCHAR, peso_aluno DOUBLE,
                                 alfabetizado VARCHAR);
        CREATE TABLE {s}.meta_municipio (ano_referencia BIGINT, id_municipio VARCHAR, sigla_uf VARCHAR, {meta});
        CREATE TABLE {s}.meta_uf (ano_referencia BIGINT, sigla_uf VARCHAR, {meta});
        CREATE TABLE {s}.meta_brasil (ano_referencia BIGINT, {meta})""")

    nulos = "NULL, " * 9
    # Em São Paulo, o primeiro município tem 3 alunos avaliados na rede 3 e o segundo tem 1
    for ano, mun, uf, rede, taxa in [
            (2023, "3500001", "SP", "3", 70), (2023, "3500002", "SP", "3", 50),
            (2024, "3500001", "SP", "3", 80), (2024, "3500002", "SP", "3", 40),
            (2024, "3500001", "SP", "2", 90), (2024, "3500001", "SP", "5", 82),
            (2025, "3500001", "SP", "3", 75), (2025, "3500002", "SP", "3", 60),
            (2024, "5300001", "DF", "3", 65)]:
        con.execute(f"INSERT INTO {s}.indicador_municipio VALUES "
                    f"({ano}, '{mun}', '{uf}', '2', '{rede}', 'r', {taxa}, 750, {nulos} 'oficial')")
    for ano, uf, rede, taxa in [(2023, "SP", "3", 65), (2024, "SP", "3", 71), (2024, "SP", "5", 82),
                                (2025, "SP", "3", 70)]:
        con.execute(f"INSERT INTO {s}.indicador_uf VALUES "
                    f"({ano}, '{uf}', '2', '{rede}', 'r', {taxa}, 750, {nulos} 'oficial')")
    alunos = ([("3500001", "SP", "3", "1", 1.0, "1")] * 2 + [("3500001", "SP", "3", "1", 1.0, "0")]
              + [("3500002", "SP", "3", "1", 9.0, "1")] + [("3500002", "SP", "3", "0", None, "0")] * 5
              + [("3500001", "SP", "2", "1", 1.0, "1")] * 2)
    for ano in (2023, 2024, 2025):
        con.executemany(f"INSERT INTO {s}.alunos VALUES ({ano}, ?, ?, '2', ?, ?, ?, ?)", alunos)
    # Duas trajetórias trazem a meta de 2025; a de 2024 é a mais recente entre as anteriores a 2025
    for ref, mun, ano_meta, meta_valor in [
            (2023, "3500001", 2024, 80), (2023, "3500001", 2025, 82), (2024, "3500001", 2024, 99),
            (2024, "3500001", 2025, 81), (2023, "3500002", 2024, 55), (2024, "3500002", 2025, None),
            (2024, "3500001", 2030, 80)]:
        con.execute(f"INSERT INTO {s}.meta_municipio VALUES (?, ?, 'SP', '3', 90, ?, ?)",
                    [ref, mun, ano_meta, meta_valor])
    con.execute(f"INSERT INTO {s}.meta_uf VALUES (2023, 'SP', '5', 90, 2024, 80), (2023, 'DF', '5', 90, 2024, 70)")
    con.execute(f"INSERT INTO {s}.meta_brasil VALUES (2023, '5', 90, 2024, 60)")


@pytest.fixture
def nuvem(monkeypatch):
    """BigQuery local com a Silver carregada, ligado em todos os módulos que usam o cliente."""
    import comum.config
    import gold.eventos_simulados
    import gold.gold
    import streaming.consumidor
    import streaming.tabelas
    cliente = ClienteLocal()
    carregar_silver(cliente.con)
    for modulo in (comum.config, gold.eventos_simulados, gold.gold, streaming.tabelas):
        monkeypatch.setattr(modulo, "client", cliente)
    cliente.alertas = []
    for modulo in (gold.gold, streaming.consumidor):
        monkeypatch.setattr(modulo, "enviar_alerta", cliente.alertas.append)
    cliente.linhas = lambda tabela, extra="": cliente.query(f"SELECT * FROM `{PROJETO}.{tabela}` {extra}").result()
    return cliente
