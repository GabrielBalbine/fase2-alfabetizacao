"""Verificação de saúde do pipeline: lê a tabela de métricas e os metadados da fonte e acusa problemas.

Uso:
    python src/monitoramento/saude.py

Verifica:
  1. se a última execução de cada etapa terminou com SUCESSO;
  2. se a fonte foi atualizada depois da última ingestão da Bronze (Bronze desatualizada);
  3. se a Bronze tem ingestão mais nova que a última publicação da Silver (Silver desatualizada);
  4. se alguma tabela expira em breve (no sandbox, as tabelas expiram 60 dias após a criação).
Mostra também a duração de cada etapa e o tempo total do pipeline.

Se encontrar problema, envia alerta pelo webhook do .env e termina com código 1. Em produção, este
script roda agendado (por exemplo, a cada hora): o tempo para descobrir uma falha é, no máximo,
o intervalo do agendamento. Faz uma única consulta (à tabela de métricas) e lê metadados, que não cobram.
"""
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum

from comum.alerta import enviar_alerta  # noqa: E402
from comum.config import DATASET_BRONZE, DATASET_SILVER, PROJETO, TABELA_METRICAS, TABELAS, bronze, client  # noqa: E402

FONTE = "basedosdados.br_inep_avaliacao_alfabetizacao"
TABELAS_FONTE = sorted({t["bronze"] for t in TABELAS.values()} | {"dicionario"})
ETAPAS = ["bronze", "silver_staging", "qualidade", "silver"]
LIMITE_EXPIRACAO_DIAS = 15
BRT = ZoneInfo("America/Sao_Paulo")


def hora(ts: datetime) -> str:
    return ts.astimezone(BRT).strftime("%d/%m/%Y %H:%M")


def idade(delta: timedelta) -> str:
    horas = delta.total_seconds() / 3600
    return f"{horas:,.1f} horas" if horas < 48 else f"{horas / 24:,.1f} dias"


def ler_metricas() -> list:
    """Uma única consulta à tabela de métricas (o BigQuery cobra no mínimo 10 MB por consulta)."""
    q = f"SELECT run_id, etapa, tabela, inicio, fim, status, erro FROM {bronze(TABELA_METRICAS)}"
    return list(client.query(q).result())


def execucoes(metricas: list) -> list:
    """Uma linha por execução e etapa, em ordem de término: duração de relógio e status
    (FALHA se alguma tabela da etapa falhou)."""
    grupos = {}
    for m in metricas:
        grupos.setdefault((m.run_id, m.etapa), []).append(m)
    linhas = []
    for (run_id, etapa), ms in grupos.items():
        inicio, fim = min(m.inicio for m in ms), max(m.fim for m in ms)
        erros = sorted({m.erro for m in ms if m.erro})
        linhas.append(SimpleNamespace(
            run_id=run_id, etapa=etapa, inicio=inicio, fim=fim,
            duracao_s=(fim - inicio).total_seconds(),
            status="SUCESSO" if all(m.status == "SUCESSO" for m in ms) else "FALHA",
            erro=" | ".join(erros) or None))
    return sorted(linhas, key=lambda r: r.fim)


def ultima(linhas: list, etapa: str, so_sucesso: bool = False):
    candidatas = [r for r in linhas if r.etapa == etapa and (r.status == "SUCESSO" or not so_sucesso)]
    return candidatas[-1] if candidatas else None


def ultima_ingestao_por_tabela(metricas: list) -> dict:
    fins = {}
    for m in metricas:
        if m.etapa == "bronze" and m.status == "SUCESSO":
            fins[m.tabela] = max(fins.get(m.tabela, m.fim), m.fim)
    return fins


def main() -> int:
    agora = datetime.now(timezone.utc)
    problemas = []
    metricas = ler_metricas()
    linhas = execucoes(metricas)
    print(f"Saúde do pipeline em {hora(agora)} (horário de Brasília)\n")

    print("Última execução de cada etapa")
    for etapa in ETAPAS:
        r = ultima(linhas, etapa)
        if r is None:
            print(f"  {etapa:<15} sem execução registrada")
            problemas.append(f"etapa {etapa} sem execução registrada")
            continue
        print(f"  {etapa:<15} {r.run_id[:8]}  {hora(r.fim)}  {r.status:<7}  {r.duracao_s:,.0f} s")
        if r.status != "SUCESSO":
            problemas.append(f"a última execução de {etapa} ({r.run_id[:8]}, {hora(r.fim)}) falhou: {r.erro}")

    print("\nLatência (última ingestão da Bronze e última execução que publicou a Silver)")
    ok = {e: ultima(linhas, e, so_sucesso=True) for e in ETAPAS}
    if ok["silver"]:  # staging e qualidade da mesma execução que publicou, não de uma execução barrada
        for e in ["silver_staging", "qualidade"]:
            ok[e] = next((r for r in linhas if r.etapa == e and r.run_id == ok["silver"].run_id), ok[e])
    partes = [f"{e} {ok[e].duracao_s:,.0f} s" for e in ETAPAS if ok[e]]
    total = sum(ok[e].duracao_s for e in ETAPAS if ok[e])
    print(f"  {' | '.join(partes)}")
    print(f"  Pipeline completo (soma das etapas): {total / 60:,.1f} min")
    if ok["bronze"]:
        print(f"  Idade da Bronze: {idade(agora - ok['bronze'].fim)}")
    if ok["silver"]:
        print(f"  Idade da Silver publicada: {idade(agora - ok['silver'].fim)}")

    print("\nFonte x Bronze (data de modificação da tabela na fonte)")
    ingestoes = ultima_ingestao_por_tabela(metricas)
    for t in TABELAS_FONTE:
        modificada = client.get_table(f"{FONTE}.{t}").modified  # metadado: não cobra
        ingerida = ingestoes.get(t)
        atrasada = ingerida is None or modificada > ingerida
        situacao = "DESATUALIZADA" if atrasada else "ok"
        print(f"  {t:<30} fonte {hora(modificada)} | Bronze {hora(ingerida) if ingerida else '-':<16} | {situacao}")
        if atrasada:
            problemas.append(f"a fonte {t} mudou em {hora(modificada)}, depois da última ingestão da Bronze "
                             f"({hora(ingerida) if ingerida else 'nunca'})")

    if ok["bronze"] and ok["silver"] and ok["bronze"].fim > ok["silver"].fim:
        problemas.append(f"a Bronze tem ingestão de {hora(ok['bronze'].fim)}, mais nova que a última "
                         f"publicação da Silver ({hora(ok['silver'].fim)})")

    print(f"\nExpiração das tabelas (alerta com menos de {LIMITE_EXPIRACAO_DIAS} dias)")
    for ds in [DATASET_BRONZE, DATASET_SILVER]:
        tabelas = [client.get_table(t) for t in client.list_tables(f"{PROJETO}.{ds}")]
        com_prazo = [t for t in tabelas if t.expires]
        if not com_prazo:
            print(f"  {ds:<7} sem data de expiração")
            continue
        primeira = min(com_prazo, key=lambda t: t.expires)
        dias = (primeira.expires - agora).total_seconds() / 86400
        print(f"  {ds:<7} primeira a expirar: {primeira.table_id} em {hora(primeira.expires)} ({dias:,.0f} dias)")
        if primeira.expires - agora < timedelta(days=LIMITE_EXPIRACAO_DIAS):
            problemas.append(f"a tabela {ds}.{primeira.table_id} expira em {hora(primeira.expires)}")

    print(f"\nProblemas encontrados: {len(problemas)}")
    for p in problemas:
        print(f"  - {p}")
    if problemas:
        enviar_alerta("Pipeline de alfabetização, verificação de saúde: " + "; ".join(problemas))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
