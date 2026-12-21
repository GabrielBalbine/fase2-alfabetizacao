"""Orquestração do pipeline batch: Bronze -> Silver (com qualidade) -> Gold -> verificação de saúde.

Uso:
    python src/orquestracao/pipeline.py --dry-run          # mostra o plano e estima os bytes, sem gravar
    python src/orquestracao/pipeline.py                    # roda as etapas de PIPELINE_ETAPAS que têm novidade
    python src/orquestracao/pipeline.py --etapas bronze silver gold saude
    python src/orquestracao/pipeline.py --forcar           # roda mesmo sem novidade
    python src/orquestracao/pipeline.py --diario 06:00     # fica no ar e roda todo dia nesse horário (de Brasília)

Dependência: se uma etapa falha, as que dependem dela não rodam. A saúde roda sempre, para acusar a falha.
Novidade: a Bronze só ingere tabela que mudou na fonte; a Silver só roda com Bronze mais nova; o Gold, com Silver
mais nova. Retentativa: só para erro passageiro (rede, 5xx, limite de requisições). Regra de qualidade reprovada,
SQL inválido ou falta de permissão ou de cota não se resolvem repetindo, então param na primeira.

O padrão é só gold e saude: no sandbox, a Silver com 2025 grava cerca de 2,9 GiB de uma cota que não volta.
"""
import argparse
import os
import sys
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum e as etapas

import requests  # noqa: E402
from google.api_core.exceptions import RetryError, ServerError, TooManyRequests  # noqa: E402
from google.auth.exceptions import TransportError  # noqa: E402
from comum.alerta import enviar_alerta  # noqa: E402
from comum.execucoes import execucoes, ultima  # noqa: E402
from gold import gold  # noqa: E402
from ingestao import ingestao_bronze  # noqa: E402
from monitoramento import saude  # noqa: E402
from silver import silver  # noqa: E402

DEPENDE_DE = {"bronze": [], "silver": ["bronze"], "gold": ["silver"], "saude": []}  # já em ordem de execução
PADRAO = os.environ.get("PIPELINE_ETAPAS", "gold,saude").split(",")
TENTATIVAS = int(os.environ.get("PIPELINE_TENTATIVAS", "3"))
ESPERA_S = float(os.environ.get("PIPELINE_ESPERA_S", "30"))  # dobra a cada nova tentativa
PASSAGEIROS = (ServerError, TooManyRequests, RetryError, TransportError, requests.ConnectionError, requests.Timeout)
BRT = ZoneInfo("America/Sao_Paulo")


def tabelas_desatualizadas() -> list:
    """Tabelas que mudaram na fonte depois da última ingestão com SUCESSO (metadado: não cobra)."""
    ingestoes = saude.ultima_ingestao_por_tabela(saude.ler_metricas())
    return [t for t in ingestao_bronze.TABELAS
            if t not in ingestoes or saude.client.get_table(f"{saude.FONTE}.{t}").modified > ingestoes[t]]


def rodar_bronze(run_id: str, forcar: bool):
    # Recalcula a lista: numa retentativa, o que já entrou não é copiado de novo (a Bronze só acrescenta)
    for tabela in ingestao_bronze.TABELAS if forcar else tabelas_desatualizadas():
        ingestao_bronze.ingerir_com_metricas(tabela, run_id)


def rodar_saude(run_id: str, forcar: bool):
    if saude.main():
        sys.exit("a verificação de saúde encontrou problemas")  # ela mesma já enviou o alerta


RODAR = {"bronze": rodar_bronze, "silver": lambda run_id, forcar: silver.executar(run_id),
         "gold": lambda run_id, forcar: gold.executar(run_id), "saude": rodar_saude}


def novidade(etapa: str) -> str | None:
    """Motivo para rodar a etapa, ou None se ela está em dia."""
    if etapa == "saude":
        return "roda sempre"
    if etapa == "bronze":
        tabelas = tabelas_desatualizadas()
        return f"mudou na fonte: {', '.join(tabelas)}" if tabelas else None
    linhas = execucoes(saude.ler_metricas())
    antes, esta = (ultima(linhas, e, so_sucesso=True) for e in (DEPENDE_DE[etapa][0], etapa))
    if esta is None:
        return "nunca rodou"
    return f"{antes.etapa} mais nova" if antes and antes.fim > esta.fim else None


def tentar(etapa: str, forcar: bool) -> str:
    for n in range(1, TENTATIVAS + 1):
        run_id = str(uuid.uuid4())  # um por tentativa: a que falhou fica no histórico sem manchar a que deu certo
        print(f"\n=== {etapa}: tentativa {n} de {TENTATIVAS} (run {run_id[:8]})", flush=True)
        try:
            RODAR[etapa](run_id, forcar)
            return "SUCESSO"
        except SystemExit as e:  # parada decidida pela própria etapa, que já enviou o alerta
            print(f"[{etapa}] parou: {e}")
            return "FALHA"
        except Exception as e:
            print(f"[{etapa}] {type(e).__name__}: {str(e)[:300]}")
            if isinstance(e, PASSAGEIROS) and n < TENTATIVAS:
                espera = ESPERA_S * 2 ** (n - 1)
                print(f"[{etapa}] erro passageiro: nova tentativa em {espera:,.0f} s", flush=True)
                time.sleep(espera)
                continue
            # Só o tipo do erro: o canal pode ser público (ntfy). O detalhe fica na métrica.
            enviar_alerta(f"Pipeline de alfabetização: a etapa {etapa} falhou na tentativa {n} de {TENTATIVAS} "
                          f"({type(e).__name__}). As etapas que dependem dela não rodaram.")
            return "FALHA"


def executar(etapas: list, forcar: bool = False) -> dict:
    resultado = {}
    for etapa, dependencias in DEPENDE_DE.items():
        if etapa not in etapas:
            continue
        if any(resultado.get(d) in ("FALHA", "BLOQUEADA") for d in dependencias):
            resultado[etapa] = "BLOQUEADA"
            continue
        try:
            motivo = "--forcar" if forcar else novidade(etapa)
        except Exception as e:
            print(f"[{etapa}] não foi possível saber se há novidade: {type(e).__name__}: {str(e)[:300]}")
            enviar_alerta(f"Pipeline de alfabetização: a etapa {etapa} não iniciou ({type(e).__name__}).")
            resultado[etapa] = "FALHA"
            continue
        resultado[etapa] = tentar(etapa, forcar) if motivo else "EM DIA"
    print("\nResumo: " + " | ".join(f"{e} {r}" for e, r in resultado.items()), flush=True)
    return resultado


def planejar(etapas: list, forcar: bool):
    vao_rodar = set()
    for etapa, dependencias in DEPENDE_DE.items():
        if etapa not in etapas:
            continue
        depois = [d for d in dependencias if d in vao_rodar]
        motivo = "--forcar" if forcar else f"depois de {depois[0]}" if depois else novidade(etapa)
        print(f"\n{etapa}: {'RODARIA (' + motivo + ')' if motivo else 'em dia, não rodaria'}")
        if not motivo:
            continue
        vao_rodar.add(etapa)
        if etapa == "bronze":
            for t in ingestao_bronze.TABELAS if forcar else tabelas_desatualizadas():
                lidos = ingestao_bronze.estimar_bytes(f"SELECT * FROM `{ingestao_bronze.FONTE}.{t}`")
                print(f"[{t}] acrescentaria uma cópia da fonte, leitura de {lidos / 2**20:,.1f} MiB")
        elif etapa in ("silver", "gold"):
            {"silver": silver, "gold": gold}[etapa].estimar()
    print("\nNada foi gravado.")


def proxima(agora: datetime, horario: str) -> datetime:
    hora, minuto = map(int, horario.split(":"))
    alvo = agora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
    return alvo if alvo > agora else alvo + timedelta(days=1)


def main() -> int:
    p = argparse.ArgumentParser(description="Orquestração do pipeline batch")
    p.add_argument("--etapas", nargs="+", choices=list(DEPENDE_DE), default=None)
    p.add_argument("--forcar", action="store_true", help="roda mesmo sem novidade")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--diario", metavar="HH:MM", type=lambda v: datetime.strptime(v, "%H:%M").strftime("%H:%M"))
    a = p.parse_args()
    etapas = a.etapas or [e.strip() for e in PADRAO]
    if invalidas := set(etapas) - set(DEPENDE_DE):
        p.error(f"PIPELINE_ETAPAS tem etapa desconhecida: {sorted(invalidas)}. Válidas: {list(DEPENDE_DE)}")
    if a.dry_run:
        planejar(etapas, a.forcar)
        return 0
    while a.diario:  # uma execução com falha não derruba o agendamento
        quando = proxima(datetime.now(BRT), a.diario)
        print(f"Próxima execução: {quando:%d/%m/%Y %H:%M} (horário de Brasília). Ctrl+C encerra.", flush=True)
        while (falta := (quando - datetime.now(BRT)).total_seconds()) > 0:
            time.sleep(min(falta, 60))  # em passos curtos: o relógio continua certo se o computador hibernar
        executar(etapas, a.forcar)
    resultado = executar(etapas, a.forcar)
    return 0 if set(resultado.values()) <= {"SUCESSO", "EM DIA"} else 1


if __name__ == "__main__":
    sys.exit(main())
