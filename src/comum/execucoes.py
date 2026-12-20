"""Agrupa as linhas de metricas_execucao em execuções. Sem acesso à nuvem: usado pela saúde e pelo painel."""
from types import SimpleNamespace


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
