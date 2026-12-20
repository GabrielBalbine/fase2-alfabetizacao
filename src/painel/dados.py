"""Leitura dos dados do painel: do BigQuery (só tabelas pequenas) ou do retrato em CSV (sem internet).

O modo demonstração não importa nada do Google Cloud: funciona sem credencial e sem rede.
"""
import os
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
RETRATO = RAIZ / os.environ.get("PAINEL_RETRATO_DIR", "dados/retrato")
LIMITE_BYTES = 200 * 2**20  # trava por consulta: o BigQuery recusa a que cobraria mais que isso
RESUMO = "consultas"        # arquivo do retrato com os bytes de cada consulta e a data da exportação
DATAS = ["inicio", "fim", "processado_em", "produced_at", "ingested_at"]
CODIGOS = ["id_territorio", "rede", "serie"]  # no CSV parecem número, mas são texto

NOMES = ["metricas", "lotes", "eventos", "quarentena", "indicadores", "metas"]


def _sql(nome: str) -> str:
    from comum.config import TABELA_METRICAS, bronze
    from comum.config_streaming_gold import gold, streaming
    return {
        "metricas": f"SELECT run_id, etapa, tabela, inicio, fim, linhas_entrada, linhas_saida, status, erro "
                    f"FROM {bronze(TABELA_METRICAS)} ORDER BY fim DESC LIMIT 1000",
        "lotes": f"SELECT lote_id, processado_em, recebidos, validos, invalidos, duplicados, latencia_p50_ms, "
                 f"latencia_p95_ms, latencia_max_ms, latencia_gold_p50_ms, referencias_origem "
                 f"FROM {streaming('metricas_lote')} ORDER BY processado_em",
        "eventos": f"SELECT produced_at, ingested_at, tipo_evento, nivel, id_territorio, sigla_uf, ano, rede, valor, "
                   f"origem, event_id FROM {gold('eventos_simulados')} ORDER BY ingested_at DESC, produced_at DESC LIMIT 20",
        "quarentena": f"SELECT ingested_at, motivo, tipo_evento, event_id, payload "
                      f"FROM {streaming('quarentena')} ORDER BY ingested_at DESC, sequencia DESC LIMIT 500",
        "indicadores": f"SELECT origem, nivel, id_territorio, sigla_uf, ano, rede, taxa_alfabetizacao, "
                       f"taxa_ponderada, alunos_avaliados, ano_anterior, variacao_pp FROM {gold('vw_indicadores')}",
        "metas": f"SELECT origem, nivel, id_territorio, sigla_uf, ano, rede, resultado, tipo_resultado, meta, "
                 f"ano_referencia_meta, distancia_pp, situacao, origem_resultado, origem_meta "
                 f"FROM {gold('vw_meta_vs_resultado')}",
    }[nome]


def ler_bigquery(nome: str) -> tuple:
    """(dados, bytes processados). Tabela que ainda não existe vira tabela vazia."""
    from google.api_core.exceptions import NotFound
    from google.cloud import bigquery
    from comum.config import client
    try:
        job = client.query(_sql(nome), job_config=bigquery.QueryJobConfig(maximum_bytes_billed=LIMITE_BYTES))
        dados = job.to_dataframe(create_bqstorage_client=False)
    except NotFound:
        return pd.DataFrame(), 0
    return dados, job.total_bytes_processed or 0


def ler_retrato(nome: str) -> tuple:
    arquivo = RETRATO / f"{nome}.csv"
    if not arquivo.exists():
        return pd.DataFrame(), 0
    dados = pd.read_csv(arquivo, dtype={c: str for c in CODIGOS})
    for c in set(DATAS) & set(dados.columns):
        dados[c] = pd.to_datetime(dados[c], utc=True, format="ISO8601")
    resumo = pd.read_csv(RETRATO / f"{RESUMO}.csv").set_index("consulta")
    return dados, int(resumo["bytes"].get(nome, 0))


def data_do_retrato() -> str | None:
    arquivo = RETRATO / f"{RESUMO}.csv"
    return str(pd.read_csv(arquivo)["exportado_em"].iloc[0]) if arquivo.exists() else None


def resumo_capa(ind: pd.DataFrame, metas: pd.DataFrame, lotes: pd.DataFrame) -> dict:
    """Números da capa, iguais no painel e no site: Brasil, UFs e municípios diante da meta, e o streaming."""
    oficial = metas[metas["origem"] == "oficial"]
    ano = int(oficial.loc[oficial["meta"].notna(), "ano"].max())
    do_ano = oficial[oficial["ano"].astype(int) == ano]
    brasil = do_ano[(do_ano["nivel"] == "brasil") & (do_ano["rede"] == "5")]
    ufs = do_ano[(do_ano["nivel"] == "uf") & (do_ano["rede"] == "5")]
    muns = do_ano[(do_ano["nivel"] == "municipio") & (do_ano["rede"] == "3")]
    com_meta = ufs[ufs["meta"].notna()]
    m_meta = muns[muns["meta"].notna() & muns["resultado"].notna()]
    b = brasil.iloc[0] if not brasil.empty else None
    return {
        "ano": ano,
        "brasil": None if b is None else {c: float(b[c]) for c in ("resultado", "meta", "distancia_pp")},
        "ufs": {"atingiu": int((com_meta["situacao"] == "atingiu").sum()), "com_meta": len(com_meta),
                "sem_meta": len(ufs) - len(com_meta)},
        "municipios": {"atingiu": int((m_meta["situacao"] == "atingiu").sum()), "com_meta": len(m_meta)},
        "streaming": None if lotes.empty else {c: int(lotes[c].sum())
                                              for c in ("recebidos", "validos", "invalidos", "duplicados")},
    }


def saude(metricas: pd.DataFrame, etapas: list, fuso: str) -> dict:
    """Última execução de cada etapa e o histórico, como linhas prontas para tabela (painel e site)."""
    from comum.execucoes import execucoes, ultima
    limpas = metricas.astype(object).where(metricas.notna(), None)
    rodadas = execucoes(list(limpas.itertuples(index=False)))
    linhas = metricas.groupby(["run_id", "etapa"])[["linhas_entrada", "linhas_saida"]].sum()

    def descrever(r):
        entrada, saida = linhas.loc[(r.run_id, r.etapa)]
        return {"Etapa": r.etapa, "Status": "✅ SUCESSO" if r.status == "SUCESSO" else "❌ FALHA",
                "Término": pd.Timestamp(r.fim).tz_convert(fuso).strftime("%d/%m/%Y %H:%M:%S"),
                "Duração (s)": round(r.duracao_s, 1), "Linhas lidas": int(entrada), "Linhas gravadas": int(saida),
                "Erro": r.erro or "", "Execução": r.run_id[:8]}

    return {"ultimas": [descrever(u) for e in etapas if (u := ultima(rodadas, e))],
            "historico": [descrever(r) for r in reversed(rodadas)],
            "faltam": [e for e in etapas if not ultima(rodadas, e)]}
