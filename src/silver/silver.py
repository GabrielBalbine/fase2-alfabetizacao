"""Camada Silver: Bronze -> tabelas tratadas, traduzidas e integradas.

Fluxo: constrói as tabelas em staging (silver.stg_*), roda as regras de qualidade e só
publica (copia para silver.*) se nenhuma regra bloqueante falhar. Se falhar, as tabelas
publicadas continuam como estavam e o processo termina com erro.

Uso:
    python src/silver/silver.py                   # execução normal
    python src/silver/silver.py --simular-falha   # injeta uma linha duplicada para demonstrar o bloqueio
    python src/silver/silver.py --dry-run         # só confere o SQL e estima os bytes, sem gravar nada

Em caso de falha (regra bloqueante ou erro), envia alerta pelo webhook do .env (src/comum/alerta.py).
"""
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum e src/qualidade

from google.cloud import bigquery  # noqa: E402
from comum.config import (  # noqa: E402
    ANOS_META, DATASET_SILVER, LOCAL, PREFIXO_STAGING, PROJETO, TABELAS,
    bronze, client, ingestoes_validas, nova_metrica, registrar_metrica, ultima_ingestao,
)
from comum.alerta import enviar_alerta  # noqa: E402
from qualidade.validar import validar  # noqa: E402

SIMULAR_FALHA = "--simular-falha" in sys.argv
DRY_RUN = "--dry-run" in sys.argv

# Código IBGE da UF = 2 primeiros dígitos do código do município (tabela oficial do IBGE)
UF_IBGE = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
    "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
    "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR",
    "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF",
}

# Texto da rede nas metas -> código das tabelas de indicador. Medido nos dados, não suposto:
# a taxa de referência das metas é igual à do indicador da rede 3 em 5.352 de 5.352 municípios
# e à da rede 5 em 25 de 25 UFs (2024). Evidência: evidencias/silver-correspondencia-rede.md
REDE_METAS = {"Municipal": "3", "Pública": "5"}

PROPORCOES = ", ".join(f"b.proporcao_aluno_nivel_{i}" for i in range(9))


def versao_mais_recente(tabela: str, chave: list) -> str:
    """Versão mais recente de cada registro, só de ingestões que a Bronze registrou com SUCESSO.

    Não basta pegar a última ingestão inteira: a fonte pode apagar linhas (a tabela uf perdeu
    2023 e 2024 em dez/2026). Registros que sumiram da fonte continuam, com
    _presente_na_ultima_ingestao = FALSE.
    """
    particao = ", ".join(f"b.{c}" for c in chave)
    return f"""
        SELECT b.* EXCEPT (_source_table),
               b._ingestion_id = ({ultima_ingestao(tabela)}) AS _presente_na_ultima_ingestao
        FROM {bronze(tabela)} b
        WHERE b._ingestion_id IN ({ingestoes_validas(tabela)})
        QUALIFY ROW_NUMBER() OVER (PARTITION BY {particao} ORDER BY b._ingestion_ts DESC) = 1
    """


def cte_dicionario() -> str:
    base = versao_mais_recente("dicionario", ["id_tabela", "nome_coluna", "chave", "cobertura_temporal"])
    return f"""dic AS (
        SELECT id_tabela, nome_coluna, chave,
               ARRAY_AGG(valor ORDER BY cobertura_temporal DESC LIMIT 1)[OFFSET(0)] AS valor
        FROM ({base})
        GROUP BY id_tabela, nome_coluna, chave
    )"""


def cte_uf_ibge() -> str:
    linhas = ", ".join(f"STRUCT('{c}' AS codigo_uf, '{s}' AS sigla_uf)" for c, s in UF_IBGE.items())
    return f"uf_ibge AS (SELECT * FROM UNNEST([{linhas}]))"


def traduzir(id_tabela: str, coluna: str) -> tuple:
    """JOIN no dicionário: código sem correspondência vira 'desconhecido'; nulo continua nulo."""
    a = f"d_{coluna}"
    join = (f"LEFT JOIN dic {a} ON {a}.id_tabela = '{id_tabela}' "
            f"AND {a}.nome_coluna = '{coluna}' AND {a}.chave = b.{coluna}")
    descricao = (f"CASE WHEN b.{coluna} IS NULL THEN NULL "
                 f"ELSE IFNULL({a}.valor, 'desconhecido') END AS {coluna}_descricao")
    return join, descricao


def linhagem(run_id: str) -> str:
    return f"""'oficial' AS origem_dado,
               b._ingestion_id AS _bronze_ingestion_id,
               b._ingestion_ts AS _bronze_ingestion_ts,
               b._presente_na_ultima_ingestao,
               '{run_id}' AS _silver_run_id,
               CURRENT_TIMESTAMP() AS _silver_ts"""


def sql_alunos(run_id: str) -> str:
    t = TABELAS["alunos"]
    trad = [traduzir("alunos", c) for c in ["serie", "rede", "presenca", "preenchimento_caderno", "alfabetizado"]]
    return f"""
        WITH {cte_dicionario()}, {cte_uf_ibge()}
        SELECT b.ano, b.id_municipio, u.sigla_uf, b.id_escola, b.id_aluno, b.caderno,
               b.serie, b.rede, b.presenca, b.preenchimento_caderno, b.alfabetizado,
               {", ".join(d for _, d in trad)},
               b.proficiencia, b.peso_aluno,
               {linhagem(run_id)}
        FROM ({versao_mais_recente(t["bronze"], t["chave_bronze"])}) b
        LEFT JOIN uf_ibge u ON u.codigo_uf = SUBSTR(b.id_municipio, 1, 2)
        {" ".join(j for j, _ in trad)}
    """


def sql_indicador(nome: str, id_tabela: str, run_id: str) -> str:
    """Indicador por município ou por UF (mesmas medidas, muda o recorte territorial)."""
    t = TABELAS[nome]
    trad = [traduzir(id_tabela, c) for c in ["serie", "rede"]]
    if nome == "indicador_municipio":
        territorio = "b.id_municipio, u.sigla_uf"
        join_uf = "LEFT JOIN uf_ibge u ON u.codigo_uf = SUBSTR(b.id_municipio, 1, 2)"
    else:
        territorio, join_uf = "b.sigla_uf", ""
    return f"""
        WITH {cte_dicionario()}, {cte_uf_ibge()}
        SELECT b.ano, {territorio}, b.serie, b.rede,
               {", ".join(d for _, d in trad)},
               b.taxa_alfabetizacao, b.media_portugues, {PROPORCOES},
               {linhagem(run_id)}
        FROM ({versao_mais_recente(t["bronze"], t["chave_bronze"])}) b
        {join_uf}
        {" ".join(j for j, _ in trad)}
    """


def sql_meta(nome: str, id_tabela: str, run_id: str) -> str:
    """Metas em formato longo (uma linha por ano de meta), com a rede no mesmo código dos indicadores."""
    t = TABELAS[nome]
    rede = "CASE b.rede " + " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in REDE_METAS.items()) + " END"
    metas = ", ".join(f"meta_alfabetizacao_{a} AS {a}" for a in ANOS_META)
    join_rede, desc_rede = traduzir(id_tabela, "rede")
    territorio, join_uf, extras = [], "", ["b.percentual_participacao"]
    if nome == "meta_municipio":
        territorio = ["b.id_municipio", "u.sigla_uf"]
        join_uf = "LEFT JOIN uf_ibge u ON u.codigo_uf = SUBSTR(b.id_municipio, 1, 2)"
        extras = ["b.nivel_alfabetizacao"] + extras
    elif nome == "meta_uf":
        territorio = ["b.sigla_uf"]
    colunas = ["b.ano AS ano_referencia"] + territorio + [
        "b.rede", desc_rede, "b.rede_fonte",
        "b.taxa_alfabetizacao AS taxa_alfabetizacao_referencia",
    ] + extras + ["b.ano_meta", "b.meta_alfabetizacao", linhagem(run_id)]
    return f"""
        WITH {cte_dicionario()}, {cte_uf_ibge()},
        base AS (
            SELECT b.* EXCEPT (rede), {rede} AS rede, b.rede AS rede_fonte
            FROM ({versao_mais_recente(t["bronze"], t["chave_bronze"])}) b
        )
        SELECT {", ".join(colunas)}
        FROM base UNPIVOT INCLUDE NULLS (meta_alfabetizacao FOR ano_meta IN ({metas})) b
        {join_uf}
        {join_rede}
    """


CONSTRUTORES = {
    "alunos": sql_alunos,
    "indicador_municipio": lambda r: sql_indicador("indicador_municipio", "municipio", r),
    "indicador_uf": lambda r: sql_indicador("indicador_uf", "uf", r),
    "meta_municipio": lambda r: sql_meta("meta_municipio", "municipio", r),
    "meta_uf": lambda r: sql_meta("meta_uf", "uf", r),
    "meta_brasil": lambda r: sql_meta("meta_brasil", "uf", r),
}


def contar_entrada(nome: str) -> int:
    """Linhas lidas da Bronze (todas as versões das ingestões com SUCESSO)."""
    t = TABELAS[nome]["bronze"]
    q = f"SELECT COUNT(*) AS n FROM {bronze(t)} WHERE _ingestion_id IN ({ingestoes_validas(t)})"
    return list(client.query(q).result())[0].n


def construir(nome: str, sql: str, run_id: str):
    destino = f"{PROJETO}.{DATASET_SILVER}.{PREFIXO_STAGING}{nome}"
    metrica = nova_metrica(run_id, "silver_staging", nome)
    try:
        metrica["linhas_entrada"] = contar_entrada(nome)
        cfg = bigquery.QueryJobConfig(
            destination=destino,
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        )
        if nome == "alunos":  # FinOps: a maior tabela fica particionada por ano e agrupada por território
            cfg.range_partitioning = bigquery.RangePartitioning(
                field="ano", range_=bigquery.PartitionRange(start=2023, end=2031, interval=1))
            cfg.clustering_fields = ["sigla_uf", "id_municipio"]
        job = client.query(sql, job_config=cfg)
        job.result()
        metrica["linhas_saida"] = client.get_table(destino).num_rows
        metrica["job_id"] = job.job_id
        metrica["bytes_processados"] = job.total_bytes_processed
        metrica["status"] = "SUCESSO"
        print(f"[{nome}] job_id={job.job_id} bytes_processados={job.total_bytes_processed} "
              f"linhas: bronze={metrica['linhas_entrada']} silver={metrica['linhas_saida']}")
    except Exception as e:
        metrica["erro"] = str(e)[:500]
        raise  # o pipeline para aqui
    finally:
        registrar_metrica(metrica)


def promover(nome: str, run_id: str):
    """Copia o staging aprovado para a tabela publicada (cópia de tabela não cobra bytes)."""
    origem = f"{PROJETO}.{DATASET_SILVER}.{PREFIXO_STAGING}{nome}"
    destino = f"{PROJETO}.{DATASET_SILVER}.{nome}"
    metrica = nova_metrica(run_id, "silver", nome)
    try:
        cfg = bigquery.CopyJobConfig(write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE)
        job = client.copy_table(origem, destino, job_config=cfg)
        job.result()
        metrica["linhas_entrada"] = client.get_table(origem).num_rows
        metrica["linhas_saida"] = client.get_table(destino).num_rows
        metrica["job_id"] = job.job_id
        metrica["status"] = "SUCESSO"
        print(f"[{nome}] publicada: {metrica['linhas_saida']} linhas (job_id={job.job_id})")
    except Exception as e:
        metrica["erro"] = str(e)[:500]
        raise
    finally:
        registrar_metrica(metrica)


def executar(run_id: str):
    dataset = bigquery.Dataset(f"{PROJETO}.{DATASET_SILVER}")
    dataset.location = LOCAL
    client.create_dataset(dataset, exists_ok=True)

    for nome, construtor in CONSTRUTORES.items():
        sql = construtor(run_id)
        if SIMULAR_FALHA and nome == "indicador_municipio":
            sql = f"SELECT * FROM ({sql}) UNION ALL (SELECT * FROM ({sql}) LIMIT 1)"
            print(f"[{nome}] SIMULAÇÃO DE FALHA: uma linha duplicada foi injetada no staging")
        construir(nome, sql, run_id)

    falhas = validar(run_id, PREFIXO_STAGING)
    if falhas:
        enviar_alerta(f"Pipeline de alfabetização: a Silver NÃO foi publicada (run {run_id[:8]}). "
                      f"Regras bloqueantes com falha: {', '.join(falhas)}. "
                      f"As tabelas publicadas continuam com a execução anterior.")
        sys.exit("Regra bloqueante falhou: a Silver NÃO foi publicada (as tabelas silver.* continuam como estavam).")

    for nome in CONSTRUTORES:
        promover(nome, run_id)
    print("Silver publicada.")


def estimar():
    """Dry run: o BigQuery valida o SQL e informa os bytes que seriam processados. Não grava nada e não cobra."""
    total = 0
    for nome, construtor in CONSTRUTORES.items():
        cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
        job = client.query(construtor("dry-run"), job_config=cfg)
        total += job.total_bytes_processed
        print(f"[{nome}] SQL válido | estimativa: {job.total_bytes_processed / 2**20:,.1f} MiB")
    print(f"Total estimado da construção: {total / 2**20:,.1f} MiB (nada foi gravado)")


if __name__ == "__main__":
    if DRY_RUN:
        estimar()
        sys.exit(0)
    run_id = str(uuid.uuid4())
    print("run_id:", run_id)
    try:
        executar(run_id)
    except SystemExit:
        raise
    except Exception as e:
        enviar_alerta(f"Pipeline de alfabetização: a Silver falhou com erro (run {run_id[:8]}): "
                      f"{type(e).__name__}: {str(e)[:300]}")
        raise
