"""Roda as regras de qualidade sobre a Silver, grava o resultado e diz se pode publicar.

Chamado pelo src/silver/silver.py antes de publicar. Também roda sozinho:
    python src/qualidade/validar.py           # valida o staging (silver.stg_*)
    python src/qualidade/validar.py --final   # valida as tabelas publicadas (silver.*)
"""
import operator
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum

from google.cloud import bigquery  # noqa: E402
from comum.config import DATASET_SILVER, PREFIXO_STAGING, PROJETO, client, nova_metrica, registrar_metrica  # noqa: E402
from qualidade.regras import regras  # noqa: E402

TABELA_RESULTADOS = "resultados_qualidade"
SCHEMA_RESULTADOS = [
    bigquery.SchemaField("run_id", "STRING"),
    bigquery.SchemaField("executado_em", "TIMESTAMP"),
    bigquery.SchemaField("alvo", "STRING"),
    bigquery.SchemaField("regra", "STRING"),
    bigquery.SchemaField("tipo", "STRING"),
    bigquery.SchemaField("tabela", "STRING"),
    bigquery.SchemaField("descricao", "STRING"),
    bigquery.SchemaField("valor", "FLOAT"),
    bigquery.SchemaField("operador", "STRING"),
    bigquery.SchemaField("limiar", "FLOAT"),
    bigquery.SchemaField("status", "STRING"),
    bigquery.SchemaField("job_id", "STRING"),
    bigquery.SchemaField("erro", "STRING"),
]
OPERADORES = {"==": operator.eq, ">=": operator.ge, "<=": operator.le}


def avaliar(r: dict, run_id: str, alvo: str) -> dict:
    linha = {k: r[k] for k in ["regra", "tipo", "tabela", "descricao", "operador", "limiar"]}
    linha.update({"run_id": run_id, "executado_em": datetime.now(timezone.utc).isoformat(),
                  "alvo": alvo, "valor": None, "job_id": None, "erro": None})
    try:
        job = client.query(r["sql"])
        valor = list(job.result())[0].valor
        linha["job_id"] = job.job_id
        linha["_bytes"] = job.total_bytes_processed or 0  # só para a métrica; não vai para a tabela de resultados
        linha["valor"] = None if valor is None else float(valor)
        if r["operador"] is None:
            linha["status"] = "MEDIDA"
            return linha
        ok = valor is not None and OPERADORES[r["operador"]](valor, r["limiar"])
    except Exception as e:
        linha["erro"] = str(e)[:500]
        ok = False  # na dúvida, uma regra que não rodou conta como falha
    linha["status"] = "OK" if ok else ("FALHA" if r["tipo"] == "BLOQUEANTE" else "ALERTA")
    return linha


def gravar_resultados(resultados: list):
    """Acrescenta o resultado de cada regra na tabela de resultados (histórico preservado)."""
    destino = f"{PROJETO}.{DATASET_SILVER}.{TABELA_RESULTADOS}"
    cfg = bigquery.LoadJobConfig(
        schema=SCHEMA_RESULTADOS,
        write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
    )
    client.load_table_from_json(resultados, destino, job_config=cfg).result()


def validar(run_id: str, prefixo: str = PREFIXO_STAGING) -> list:
    """Roda todas as regras e devolve a lista das bloqueantes que falharam (vazia = pode publicar)."""
    alvo = f"{DATASET_SILVER}.{prefixo}*"
    metrica = nova_metrica(run_id, "qualidade", alvo)
    resultados = []
    try:
        for r in regras(prefixo):
            linha = avaliar(r, run_id, alvo)
            resultados.append(linha)
            limiar = "" if linha["operador"] is None else f" (esperado {linha['operador']} {linha['limiar']:g})"
            erro = f" ERRO: {linha['erro']}" if linha["erro"] else ""
            print(f"[{linha['status']:<6}] {linha['regra']}: {linha['valor']}{limiar}{erro}")
        metrica["bytes_processados"] = sum(r.pop("_bytes", 0) for r in resultados)  # soma das 60 consultas
        gravar_resultados(resultados)
        falhas = [r["regra"] for r in resultados if r["status"] == "FALHA"]
        alertas = [r["regra"] for r in resultados if r["status"] == "ALERTA"]
        metrica["linhas_entrada"] = len(resultados)
        metrica["linhas_saida"] = len(resultados) - len(falhas)
        metrica["status"] = "FALHA" if falhas else "SUCESSO"
        metrica["erro"] = f"bloqueantes com falha: {', '.join(falhas)}"[:500] if falhas else None
        print(f"Qualidade: {len(resultados)} regras | {len(falhas)} falhas bloqueantes | {len(alertas)} alertas")
        return falhas
    except Exception as e:
        metrica["erro"] = str(e)[:500]
        raise
    finally:
        registrar_metrica(metrica)


if __name__ == "__main__":
    prefixo = "" if "--final" in sys.argv else PREFIXO_STAGING
    if validar(str(uuid.uuid4()), prefixo):
        sys.exit("Há regra bloqueante com falha.")
