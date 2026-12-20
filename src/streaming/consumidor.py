"""Consumidor em micro-lotes: fila -> validação -> deduplicação -> eventos_bronze -> Gold -> ponteiro.

Uso:
    python src/streaming/consumidor.py                   # consome até esvaziar a fila (no máximo --max-lotes)
    python src/streaming/consumidor.py --max-lotes 1     # um micro-lote
    python src/streaming/consumidor.py --dry-run         # classifica o próximo lote sem gravar nada
    python src/streaming/consumidor.py --simular-falha   # falha controlada, para demonstrar o alerta

O ponteiro só avança no fim. Se o processo cair antes, o mesmo lote é recebido de novo: as mensagens
já gravadas são reconhecidas pela sequência e não entram outra vez, então o resultado não muda.
"""
import argparse
import sys
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum e src/gold

import numpy as np  # noqa: E402
from google.api_core.exceptions import NotFound  # noqa: E402
from google.cloud import bigquery  # noqa: E402
from comum.alerta import enviar_alerta  # noqa: E402
from comum.config import nova_metrica, registrar_metrica  # noqa: E402
from comum.config_streaming_gold import (  # noqa: E402
    CACHE_REFERENCIAS, DATASET_STREAMING, INTERVALO_S, TAMANHO_LOTE, TEMPO_LIMITE_S, TOLERANCIA_FUTURO_S, streaming,
)
from gold.eventos_simulados import atualizar_eventos_simulados  # noqa: E402
from streaming import tabelas  # noqa: E402
from streaming.eventos import ORIGEM, EventoInvalido, latencia_ms, ler_json, validar  # noqa: E402
from streaming.fila import FilaBigQuery  # noqa: E402
from streaming.referencias import carregar  # noqa: E402


def acumular(fila, maximo: int, tempo_limite_s: float, espera_s: float = 2.0) -> list:
    """Espera juntar `maximo` mensagens ou o tempo limite, o que vier primeiro."""
    fim = time.monotonic() + tempo_limite_s
    while True:
        mensagens = fila.receber(maximo)
        restante = fim - time.monotonic()
        if len(mensagens) >= maximo or restante <= 0:
            return mensagens
        time.sleep(min(espera_s, restante))


def identificar(payload: str) -> dict:
    """Para a quarentena: event_id e tipo, quando der para ler."""
    try:
        e = ler_json(payload)
    except EventoInvalido:
        return {}
    return {c: e[c] for c in ("event_id", "tipo_evento") if isinstance(e.get(c), str)}


def classificar(mensagens: list, refs, ingested_at: datetime, lote_id: str, ja_validos) -> list:
    """Uma linha de eventos_bronze por mensagem, com status valido, invalido ou duplicado.

    ja_validos(event_ids) devolve {event_id: menor sequência já gravada como válida}. Comparar a
    sequência distingue uma duplicata (outra mensagem) do reprocessamento da mesma mensagem.
    """
    linhas = []
    for m in mensagens:
        linha = {"sequencia": m.sequencia, "payload": m.payload, "origem": ORIGEM,
                 "ingested_at": ingested_at.isoformat(), "motivo": None, "latencia_ms": None,
                 "_ingestion_id": lote_id, "_ingestion_ts": datetime.now(timezone.utc).isoformat(),
                 "_source_table": f"{DATASET_STREAMING}.fila_eventos"}
        try:
            e = validar(m.payload, refs, ingested_at, TOLERANCIA_FUTURO_S)
            linha.update(e, status="valido", produced_at=e["produced_at"].isoformat(),
                         latencia_ms=latencia_ms(e["produced_at"], ingested_at))
        except EventoInvalido as motivo:
            linha.update(identificar(m.payload), status="invalido", motivo=str(motivo))
        linhas.append(linha)

    primeira = dict(ja_validos([x["event_id"] for x in linhas if x["status"] == "valido"]))
    for x in linhas:
        if x["status"] == "valido" and primeira.setdefault(x["event_id"], x["sequencia"]) < x["sequencia"]:
            x.update(status="duplicado", motivo="event_id_repetido")
    return linhas


def ja_validos_bigquery(event_ids: list) -> dict:
    if not event_ids:
        return {}
    linhas = tabelas.consultar(
        f"SELECT event_id, MIN(sequencia) AS sequencia FROM {streaming('eventos_bronze')} "
        f"WHERE status = 'valido' AND event_id IN UNNEST(@ids) GROUP BY event_id",
        [bigquery.ArrayQueryParameter("ids", "STRING", event_ids)])
    return {r.event_id: r.sequencia for r in linhas}


def gravar_bronze(linhas: list) -> str | None:
    """Acrescenta só o que ainda não foi gravado. Devolve o job_id, ou None se não havia nada novo."""
    menor, maior = linhas[0]["sequencia"], linhas[-1]["sequencia"]
    gravadas = {r.sequencia for r in tabelas.consultar(
        f"SELECT sequencia FROM {streaming('eventos_bronze')} WHERE sequencia BETWEEN {menor} AND {maior}")}
    novas = [x for x in linhas if x["sequencia"] not in gravadas]
    return tabelas.acrescentar("eventos_bronze", novas) if novas else None


def percentil(valores: list, p: float) -> float | None:
    return round(float(np.percentile(valores, p)), 1) if valores else None


def processar_lote(fila, refs, maximo: int, tempo_limite_s: float, simular_falha: bool = False) -> dict | None:
    """Processa um micro-lote e devolve o resumo, ou None se a fila estiver vazia."""
    lote_id = str(uuid.uuid4())
    metrica = nova_metrica(lote_id, "streaming", "eventos_bronze")
    try:
        if simular_falha:
            raise RuntimeError("falha controlada (--simular-falha)")
        mensagens = acumular(fila, maximo, tempo_limite_s)
        if not mensagens:
            return None
        ingested_at = datetime.now(timezone.utc)  # carimbo do consumo, diferente do produced_at do produtor
        metrica["linhas_entrada"] = len(mensagens)
        linhas = classificar(mensagens, refs, ingested_at, lote_id, ja_validos_bigquery)
        validos = [x for x in linhas if x["status"] == "valido"]
        job_bronze = gravar_bronze(linhas)
        job_gold = atualizar_eventos_simulados() if validos else None
        no_gold = datetime.now(timezone.utc)
        fila.confirmar(mensagens[-1].sequencia, lote_id)  # só agora, com tudo gravado

        status = Counter(x["status"] for x in linhas)
        latencias = [x["latencia_ms"] for x in validos]
        ate_o_gold = [a + latencia_ms(ingested_at, no_gold) for a in latencias]
        resumo = {
            "lote_id": lote_id, "processado_em": no_gold.isoformat(), "recebidos": len(linhas),
            "validos": status["valido"], "invalidos": status["invalido"], "duplicados": status["duplicado"],
            "latencia_p50_ms": percentil(latencias, 50), "latencia_p95_ms": percentil(latencias, 95),
            "latencia_max_ms": percentil(latencias, 100), "latencia_gold_p50_ms": percentil(ate_o_gold, 50),
            "referencias_origem": refs.origem, "job_id_bronze": job_bronze,
            "job_id_gold": job_gold.job_id if job_gold else None,
        }
        tabelas.acrescentar("metricas_lote", [resumo])
        metrica.update(status="SUCESSO", linhas_saida=len(validos), job_id=job_bronze,
                       bytes_processados=job_gold.total_bytes_processed if job_gold else 0)
    except Exception as e:
        # O alerta sai antes da métrica: se o BigQuery for o problema, o aviso ainda chega.
        # Só o tipo do erro: o canal pode ser público (ntfy). O detalhe fica na métrica.
        enviar_alerta(f"Pipeline de alfabetização: o consumidor do streaming falhou (lote {lote_id[:8]}): "
                      f"{type(e).__name__}. As mensagens não confirmadas continuam na fila.")
        metrica["erro"] = str(e)[:500]
        registrar_metrica(metrica)
        raise
    registrar_metrica(metrica)
    return {**resumo, "latencias": latencias}


def imprimir(titulo: str, r: dict):
    print(f"[{titulo}] recebidos={r['recebidos']} válidos={r['validos']} inválidos={r['invalidos']} "
          f"duplicados={r['duplicados']} | latência p50={r['latencia_p50_ms']} ms p95={r['latencia_p95_ms']} ms "
          f"máx={r['latencia_max_ms']} ms", flush=True)


def dry_run(maximo: int):
    """Lê e classifica o próximo lote, sem gravar nem criar nada."""
    try:
        mensagens = FilaBigQuery().receber(maximo)
    except NotFound:
        print("[dry-run] a fila ainda não existe: rode o produtor primeiro")
        return
    if not mensagens:
        print("[dry-run] fila vazia")
        return
    linhas = classificar(mensagens, carregar(CACHE_REFERENCIAS), datetime.now(timezone.utc), "dry-run",
                         ja_validos_bigquery)
    print(f"[dry-run] {len(linhas)} mensagens: {dict(Counter(x['status'] for x in linhas))}")
    print(f"[dry-run] gravaria cerca de {sum(len(str(x)) for x in linhas) / 1024:,.1f} KiB em eventos_bronze")
    estimativa = atualizar_eventos_simulados(dry_run=True)
    print(f"[dry-run] gold.eventos_simulados: SQL válido, {estimativa.total_bytes_processed} bytes processados")
    print("[dry-run] nada foi gravado")


def main():
    p = argparse.ArgumentParser(description="Consumidor em micro-lotes")
    p.add_argument("--tamanho-lote", type=int, default=TAMANHO_LOTE)
    p.add_argument("--tempo-limite-s", type=float, default=TEMPO_LIMITE_S)
    p.add_argument("--intervalo-s", type=float, default=INTERVALO_S)
    p.add_argument("--max-lotes", type=int, default=20)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--simular-falha", action="store_true")
    a = p.parse_args()
    if a.tamanho_lote < 1 or a.max_lotes < 1:
        p.error("--tamanho-lote e --max-lotes devem ser maiores que zero")
    if a.dry_run:
        dry_run(a.tamanho_lote)
        return

    try:
        tabelas.preparar()
        refs, fila = carregar(CACHE_REFERENCIAS), FilaBigQuery()
    except Exception as e:
        enviar_alerta(f"Pipeline de alfabetização: o consumidor do streaming não iniciou: {type(e).__name__}")
        metrica = nova_metrica(str(uuid.uuid4()), "streaming", "eventos_bronze")
        metrica["erro"] = str(e)[:500]
        registrar_metrica(metrica)
        raise

    resumos = []
    for i in range(a.max_lotes):
        if i:
            time.sleep(a.intervalo_s)
        r = processar_lote(fila, refs, a.tamanho_lote, a.tempo_limite_s, a.simular_falha)
        if r is None:
            print("[consumidor] fila vazia")
            break
        imprimir(f"lote {r['lote_id'][:8]}", r)
        resumos.append(r)
    if resumos:
        todas = [x for r in resumos for x in r["latencias"]]
        total = {c: sum(r[c] for r in resumos) for c in ("recebidos", "validos", "invalidos", "duplicados")}
        imprimir(f"TOTAL de {len(resumos)} lote(s)", {
            **total, "latencia_p50_ms": percentil(todas, 50), "latencia_p95_ms": percentil(todas, 95),
            "latencia_max_ms": percentil(todas, 100)})


if __name__ == "__main__":
    main()
