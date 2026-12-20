"""Camada Gold: Silver publicada -> indicadores, meta vs resultado, evolução e dataset da Fase 3.

Uso:
    python src/gold/gold.py --dry-run   # confere o SQL e estima bytes, sem gravar nada
    python src/gold/gold.py             # constrói tudo; para a orquestração, chamar executar(run_id)

Escrita idempotente (CREATE OR REPLACE TABLE ... AS SELECT) sobre tabelas pequenas, só com agregados.
"""
import sys
import uuid
from pathlib import Path

# Troca a pasta do script pela src: senão este gold.py esconde o pacote gold
sys.path[0] = str(Path(__file__).resolve().parents[1])

from google.cloud import bigquery  # noqa: E402
from comum.alerta import enviar_alerta  # noqa: E402
from comum.config import DATASET_SILVER, client, nova_metrica, registrar_metrica  # noqa: E402
from comum.config_streaming_gold import DATASET_GOLD, gold, id_tabela  # noqa: E402
from gold.eventos_simulados import SELECT_VAZIO, criar_dataset  # noqa: E402
from gold.modelos import TABELAS_GOLD, VIEWS_GOLD  # noqa: E402


def construir(nome: str, run_id: str):
    sql, fontes = TABELAS_GOLD[nome]
    metrica = nova_metrica(run_id, "gold", nome)
    try:
        metrica["linhas_entrada"] = sum(client.get_table(id_tabela(DATASET_SILVER, f)).num_rows for f in fontes)
        job = client.query(f"CREATE OR REPLACE TABLE {gold(nome)} AS {sql(gold)}")
        job.result()
        tabela = client.get_table(id_tabela(DATASET_GOLD, nome))
        metrica.update(linhas_saida=tabela.num_rows, job_id=job.job_id, bytes_processados=job.total_bytes_processed,
                       status="SUCESSO")
        print(f"[{nome}] job_id={job.job_id} bytes_processados={job.total_bytes_processed} "
              f"linhas={tabela.num_rows} tamanho={tabela.num_bytes / 2**20:,.2f} MiB")
    except Exception as e:
        metrica["erro"] = str(e)[:500]
        raise  # o pipeline para aqui
    finally:
        registrar_metrica(metrica)


def executar(run_id: str):
    try:
        criar_dataset()
        # As views dependem desta tabela; se o streaming já rodou, ela continua como está
        client.query(f"CREATE TABLE IF NOT EXISTS {gold('eventos_simulados')} AS {SELECT_VAZIO}").result()
        for nome in TABELAS_GOLD:
            construir(nome, run_id)
        for nome, sql in VIEWS_GOLD.items():
            client.query(f"CREATE OR REPLACE VIEW {gold(nome)} AS {sql(gold)}").result()
            print(f"[{nome}] view atualizada")
    except Exception as e:
        # Só o tipo do erro: o canal pode ser público (ntfy). O detalhe fica na métrica.
        enviar_alerta(f"Pipeline de alfabetização: o Gold falhou (run {run_id[:8]}): {type(e).__name__}")
        raise
    print("Gold publicado.")


def estimar():
    """Dry run: as tabelas do Gold entram como subconsulta, porque ainda podem não existir."""
    def embutida(nome):
        return f"({SELECT_VAZIO if nome == 'eventos_simulados' else TABELAS_GOLD[nome][0](embutida)})"

    cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    for nome, sql in {**{n: s for n, (s, _) in TABELAS_GOLD.items()}, **VIEWS_GOLD}.items():
        job = client.query(sql(embutida), job_config=cfg)
        print(f"[{nome}] SQL válido | leitura de até {job.total_bytes_processed / 2**20:,.1f} MiB")
    linhas = client.get_table(id_tabela(DATASET_SILVER, "indicador_municipio")).num_rows
    # Teto: 300 bytes por linha, com cerca de uma linha por indicador municipal em cada uma das 3 tabelas grandes
    print(f"Gravação estimada: menos de {3 * linhas * 300 / 2**20:,.0f} MiB (nada foi gravado)")


if __name__ == "__main__":
    if "--dry-run" in sys.argv:
        estimar()
        sys.exit(0)
    run_id = str(uuid.uuid4())
    print("run_id:", run_id)
    executar(run_id)
