"""Estimativa de custo (FinOps) a partir do que foi medido de verdade no BigQuery.

Uso:
    python src/monitoramento/finops.py

Lê a tabela de métricas, os metadados dos jobs e o tamanho das tabelas (não processa dados da fonte),
projeta o custo mensal do mesmo desenho fora do sandbox e grava evidencias/finops-estimativa.md.
"""
import sys
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum

from comum.config import DATASET_BRONZE, DATASET_SILVER, PREFIXO_STAGING, PROJETO, TABELA_METRICAS, bronze, client, silver  # noqa: E402
from comum.config_streaming_gold import DATASET_GOLD, DATASET_STREAMING  # noqa: E402

# Preços do BigQuery, consultados em 20/12/2026 em https://cloud.google.com/bigquery/pricing (lista de regiões com "US (us)")
PRECO_CONSULTA_TIB = 6.25                # sob demanda, US$ por TiB processado
GRATIS_CONSULTA_TIB = 1                  # por mês, por conta
MINIMO_POR_CONSULTA_MB = 10              # mínimo cobrado por consulta e por tabela referenciada
PRECO_ARMAZ_ATIVO_GIB_HORA = 0.000031507   # armazenamento lógico ativo
PRECO_ARMAZ_LONGO_GIB_HORA = 0.000021918   # lógico de longo prazo (tabela sem alteração há 90 dias)
HORAS_MES = 730                          # a própria página: 1 TiB por um mês inteiro = US$ 23,552
GRATIS_ARMAZ_GIB = 10                    # por mês
# Sandbox (https://cloud.google.com/bigquery/docs/sandbox): 10 GiB de armazenamento para toda a vida do projeto
# ("not refunded upon data deletion"), 1 TiB de consulta por mês, tabelas expiram em 60 dias, sem DML e sem streaming.
LIMITE_SANDBOX_GIB = 10
VERIFICACOES_SAUDE_MES = 30 * 24         # src/monitoramento/saude.py de hora em hora
# Cadências do streaming: a contínua é de 1 em 1 minuto porque o BigQuery aceita 1.500 load jobs por tabela por dia
CADENCIAS_STREAMING = [("1 micro-lote por hora", 30 * 24), ("1 micro-lote por minuto (contínuo)", 30 * 24 * 60)]
# Trecho que identifica cada consulta que o consumidor (src/streaming/consumidor.py) faz por micro-lote
CONSULTAS_DO_LOTE = {"leitura da fila e do ponteiro": "fila_eventos` WHERE sequencia >",
                     "deduplicação": "SELECT event_id, MIN(sequencia)",
                     "proteção contra regravação": "SELECT sequencia FROM",
                     "atualização dos eventos no Gold": "eventos_simulados` AS"}
# Só o dono dos jobs vê quanto eles faturaram. Quando outro integrante roda este script, vale a medição que o dono
# registrou para a mesma execução, em 20/12/2026: (processado, faturado) em MiB
MEDIDO_PELO_DONO = {("7583c239", "silver_staging"): (430.2, 576.0), ("7583c239", "qualidade"): (918.3, 1561.0)}

MIB, GIB = 2**20, 2**30
SAIDA = Path(__file__).resolve().parents[2] / "evidencias" / "finops-estimativa.md"


def br(x: float, casas: int = 2) -> str:
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def custo_consulta(gib_mes: float, com_faixa_gratis: bool = True) -> float:
    tib = gib_mes / 1024 - (GRATIS_CONSULTA_TIB if com_faixa_gratis else 0)
    return max(0.0, tib) * PRECO_CONSULTA_TIB


def custo_armazenamento(gib: float, com_faixa_gratis: bool = True) -> float:
    return max(0.0, gib - (GRATIS_ARMAZ_GIB if com_faixa_gratis else 0)) * PRECO_ARMAZ_ATIVO_GIB_HORA * HORAS_MES


def bytes_faturados(job_ids: list) -> tuple:
    """Soma bytes processados e faturados lendo os metadados dos jobs (não cobra). None se não houver acesso."""
    proc = fat = 0
    for j in job_ids:
        try:
            job = client.get_job(j)
        except Exception:
            return None
        proc += job.total_bytes_processed or 0
        fat += job.total_bytes_billed or 0
    return proc, fat


def faturado_por_lote(lotes: list) -> dict | None:
    """Mediana faturada (bytes) de cada consulta de um micro-lote, pelos metadados dos jobs. Só o dono os enxerga:
    None sem acesso. Zeros ficam de fora: são repetições respondidas pelo cache ou tabela ainda vazia."""
    margem = timedelta(minutes=1)  # o relógio local e o do BigQuery diferem em alguns segundos
    faturados = {nome: [] for nome in CONSULTAS_DO_LOTE}
    for j in client.list_jobs(min_creation_time=min(m.inicio for m in lotes) - margem,
                              max_creation_time=max(m.fim for m in lotes) + margem):
        sql = " ".join((getattr(j, "query", None) or "").split())
        for nome, trecho in CONSULTAS_DO_LOTE.items():
            if trecho in sql and j.total_bytes_billed:
                faturados[nome].append(j.total_bytes_billed)
    return {nome: median(v) for nome, v in faturados.items()} if all(faturados.values()) else None


def main():
    metricas = list(client.query(
        f"SELECT run_id, etapa, tabela, inicio, fim, status, job_id, bytes_processados, linhas_entrada, linhas_saida "
        f"FROM {bronze(TABELA_METRICAS)}").result())

    def ultimo_run(etapa):
        ok = [m for m in metricas if m.etapa == etapa and m.status == "SUCESSO"]
        if not ok:
            return None, []
        run = max(ok, key=lambda m: m.fim).run_id
        return run, [m for m in metricas if m.run_id == run and m.etapa == etapa]

    # Execução completa de referência: a última Silver publicada (não uma execução barrada pela qualidade)
    run_silver, _ = ultimo_run("silver")

    # 1. Processamento medido por execução
    etapas = []
    for etapa, descricao in [("bronze", "Ingestão da fonte para a Bronze"),
                             ("silver_staging", "Construção da Silver (staging)"),
                             ("qualidade", "Regras de qualidade"),
                             ("silver", "Publicação da Silver (cópia)"),
                             ("gold", "Construção do Gold")]:
        if etapa in ("bronze", "gold"):
            run, linhas = ultimo_run(etapa)
        else:
            run = run_silver
            linhas = [m for m in metricas if m.run_id == run and m.etapa == etapa]
        if etapa == "qualidade":  # 60 consultas: os jobs estão na tabela de resultados
            ids = [r.job_id for r in client.query(
                f"SELECT job_id FROM {silver('resultados_qualidade')} "
                f"WHERE run_id = '{run}' AND job_id IS NOT NULL").result()]
        else:
            ids = [m.job_id for m in linhas if m.job_id]
        medido = bytes_faturados(ids) if etapa != "silver" else (0, 0)
        da_metrica = medido is None
        if da_metrica and (run[:8], etapa) in MEDIDO_PELO_DONO:
            medido = tuple(int(v * MIB) for v in MEDIDO_PELO_DONO[run[:8], etapa])
        elif da_metrica:  # sem acesso aos jobs de outra pessoa: usa o que a métrica registrou
            proc = sum(m.bytes_processados or 0 for m in linhas)
            medido = (proc, proc)
        etapas.append({"etapa": etapa, "descricao": descricao, "run": run[:8], "jobs": len(ids),
                       "proc": medido[0], "fat": medido[1], "nota": "" if not da_metrica else " (2)" if (run[:8], etapa) in MEDIDO_PELO_DONO else " (1)"})
    por_execucao_gib = sum(e["fat"] for e in etapas) / GIB
    saude_gib = VERIFICACOES_SAUDE_MES * MINIMO_POR_CONSULTA_MB * MIB / GIB
    lotes = [m for m in metricas if m.etapa == "streaming" and m.tabela == "eventos_bronze" and m.status == "SUCESSO"]
    if not lotes:
        sys.exit("Nenhum micro-lote registrado: rode o streaming antes (scripts/demo_streaming.sh)")
    por_consulta = faturado_por_lote(lotes)
    if por_consulta is None:
        sys.exit("Sem acesso aos jobs do streaming: rode com a conta de quem executou o consumidor")
    lote_bytes = sum(por_consulta.values())

    # 2. Armazenamento medido (tamanho lógico das tabelas, metadado)
    armaz = {}
    tamanhos = {}
    for ds in [DATASET_BRONZE, DATASET_SILVER, DATASET_GOLD, DATASET_STREAMING]:
        for t in client.list_tables(f"{PROJETO}.{ds}"):
            tb = client.get_table(t)
            tamanhos[f"{ds}.{t.table_id}"] = tb
            armaz[ds] = armaz.get(ds, 0) + (tb.num_bytes or 0)
    staging = sum(tb.num_bytes or 0 for k, tb in tamanhos.items() if k.startswith(f"{DATASET_SILVER}.{PREFIXO_STAGING}"))
    bronze_gib, silver_gib, gold_gib, streaming_gib = (
        armaz.get(ds, 0) / GIB for ds in (DATASET_BRONZE, DATASET_SILVER, DATASET_GOLD, DATASET_STREAMING))
    armazenado_gib = bronze_gib + silver_gib + gold_gib + streaming_gib
    eventos = sum(m.linhas_entrada or 0 for m in lotes)

    # Cada ingestão da Bronze acrescenta uma cópia inteira da fonte: crescimento = linhas da última ingestão
    _, ing = ultimo_run("bronze")
    cresc = 0
    for m in ing:
        tb = tamanhos.get(f"{DATASET_BRONZE}.{m.tabela}")
        if tb and tb.num_rows:
            cresc += (tb.num_bytes or 0) * (m.linhas_saida or 0) / tb.num_rows
    cresc_gib = cresc / GIB

    # Uso acumulado da cota vitalícia do sandbox (leitura conservadora: toda gravação conta)
    n_staging = len({m.run_id for m in metricas if m.etapa == "silver_staging"})
    n_publicacoes = len({m.run_id for m in metricas if m.etapa == "silver" and m.status == "SUCESSO"})
    publicadas = sum(tb.num_bytes or 0 for k, tb in tamanhos.items()
                     if k.startswith(f"{DATASET_SILVER}.") and PREFIXO_STAGING not in k)
    n_gold = len({m.run_id for m in metricas if m.etapa == "gold"})
    acumulado_gib = bronze_gib + (n_staging * staging + n_publicacoes * publicadas) / GIB + n_gold * gold_gib + streaming_gib
    execucao_silver_gib = (staging + publicadas) / GIB

    # 3. Cenários de produção (mesmo desenho, projeto com faturamento)
    cenarios = []
    for nome, execucoes_mes in [("Execução diária (desenho atual)", 30),
                                ("Ingestão só quando a fonte muda (até 1 vez por mês)", 1)]:
        consulta_gib = execucoes_mes * por_execucao_gib + saude_gib
        armaz_12 = bronze_gib + 12 * execucoes_mes * cresc_gib + silver_gib + gold_gib + streaming_gib
        cenarios.append({
            "nome": nome, "execucoes": execucoes_mes, "consulta_gib": consulta_gib, "armaz_12": armaz_12,
            "consulta_us": custo_consulta(consulta_gib), "consulta_us_sem": custo_consulta(consulta_gib, False),
            "armaz_us": custo_armazenamento(armaz_12), "armaz_us_sem": custo_armazenamento(armaz_12, False),
        })

    agora = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y %H:%M")
    q = next(e for e in etapas if e["etapa"] == "qualidade")
    md = [
        "# FinOps: estimativa de custo com quantidades medidas",
        "",
        f"Gerado por `src/monitoramento/finops.py` em {agora} (horário de Brasília), no projeto do grupo no sandbox do BigQuery.",
        "As quantidades vêm da tabela de métricas, dos metadados dos jobs e do tamanho das tabelas. Os preços são os da",
        "página oficial (https://cloud.google.com/bigquery/pricing), consultada em 20/12/2026, região US.",
        "",
        "## Preços usados",
        "",
        "| Serviço | Unidade | Preço unitário | Faixa gratuita |",
        "|---|---|---|---|",
        f"| Consulta sob demanda | TiB processado | US$ {br(PRECO_CONSULTA_TIB)} | {GRATIS_CONSULTA_TIB} TiB por mês |",
        f"| Armazenamento lógico ativo | GiB por mês | US$ {br(PRECO_ARMAZ_ATIVO_GIB_HORA * HORAS_MES, 4)} | {GRATIS_ARMAZ_GIB} GiB por mês |",
        f"| Armazenamento lógico de longo prazo (90 dias sem alteração) | GiB por mês | US$ {br(PRECO_ARMAZ_LONGO_GIB_HORA * HORAS_MES, 4)} | (mesma faixa) |",
        "| Carga em lote | - | sem custo (pool compartilhado) | - |",
        "",
        f"A página publica o armazenamento por GiB-hora; a conversão usa {HORAS_MES} horas por mês, a mesma do exemplo da",
        f"página (1 TiB por um mês = US$ 23,552). Cada consulta paga no mínimo {MINIMO_POR_CONSULTA_MB} MB, e cada tabela",
        "referenciada também.",
        "",
        "## Processamento medido por execução",
        "",
        "| Etapa | Execução | Jobs | Processado (MiB) | Faturado (MiB) |",
        "|---|---|---|---|---|",
    ]
    for e in etapas:
        md.append(f"| {e['descricao']} | `{e['run']}` | {e['jobs']} | {br(e['proc'] / MIB, 1)} | {br(e['fat'] / MIB, 1)}{e['nota']} |")
    md += [
        f"| **Total por execução completa** | | | | **{br(por_execucao_gib * 1024, 1)}** |",
        "",
        "(1) Sem acesso aos metadados dos jobs de outro integrante: vale o que a métrica registrou como processado.",
        "",
        "(2) Medido pelo dono dos jobs, nesta mesma execução, em 20/12/2026.",
        "",
        f"- As regras de qualidade faturam {br(q['fat'] / MIB, 1)} MiB para {br(q['proc'] / MIB, 1)} MiB processados: são",
        f"  {q['jobs']} consultas, e muitas leem menos que o mínimo de {MINIMO_POR_CONSULTA_MB} MB por consulta e por tabela.",
        "- A publicação da Silver é uma cópia de tabela: 0 bytes processados.",
        f"- O Gold grava {br(gold_gib * 1024, 1)} MiB por execução, substituindo a anterior.",
        f"- Verificação de saúde de hora em hora: 1 consulta pequena por vez, cobrada pelo mínimo. São {VERIFICACOES_SAUDE_MES}",
        f"  por mês, cerca de {br(saude_gib, 1)} GiB.",
        "",
        "## Streaming medido",
        "",
        f"- {len(lotes)} micro-lotes, {eventos} eventos. Um micro-lote faz {len(por_consulta)} consultas e fatura {br(lote_bytes / MIB, 0)} MiB:",
        *[f"  - {nome}: {br(v / MIB, 0)} MiB" for nome, v in por_consulta.items()],
        f"- Cada consulta lê poucos KiB, mas paga o mínimo de {MINIMO_POR_CONSULTA_MB} MB por tabela. O custo depende do número de",
        "  micro-lotes, não do número de eventos.",
        "- As cargas em lote (eventos, ponteiro e métricas) não têm custo.",
        "",
        "| Cadência | Micro-lotes por mês | Consulta (TiB por mês) | Custo sem faixa gratuita |",
        "|---|---|---|---|",
        *[f"| {nome} | {br(n, 0)} | {br(n * lote_bytes / 2**40, 3)} | US$ {br(custo_consulta(n * lote_bytes / GIB, False))} |"
          for nome, n in CADENCIAS_STREAMING],
        "",
        "## Armazenamento medido",
        "",
        "| Dataset | Tamanho lógico (GiB) | Observação |",
        "|---|---|---|",
        f"| bronze | {br(bronze_gib, 3)} | Cada ingestão acrescenta uma cópia inteira da fonte: cerca de {br(cresc_gib, 3)} GiB por ingestão |",
        f"| silver | {br(silver_gib, 3)} | Inclui o staging (`stg_*`), {br(staging / GIB, 3)} GiB, que duplica as tabelas publicadas |",
        f"| gold | {br(gold_gib, 3)} | Só agregados; substituído a cada execução |",
        f"| streaming | {br(streaming_gib, 4)} | {br(streaming_gib * GIB / max(eventos, 1), 0)} bytes por evento, somando fila e eventos |",
        "",
        "## Custo mensal projetado em produção (mesmo desenho, projeto com faturamento)",
        "",
        "| Cenário | Execuções por mês | Consulta (GiB por mês) | Custo de consulta | Armazenamento no 12º mês (GiB) | Custo de armazenamento no 12º mês | Total no 12º mês |",
        "|---|---|---|---|---|---|---|",
    ]
    for c in cenarios:
        md.append(f"| {c['nome']} | {c['execucoes']} | {br(c['consulta_gib'], 1)} | US$ {br(c['consulta_us'])} "
                  f"(sem faixa gratuita: US$ {br(c['consulta_us_sem'])}) | {br(c['armaz_12'], 1)} | "
                  f"US$ {br(c['armaz_us'])} (sem faixa gratuita: US$ {br(c['armaz_us_sem'])}) | "
                  f"US$ {br(c['consulta_us'] + c['armaz_us'])} |")
    a, b = cenarios
    md += [
        "",
        "Leitura:",
        f"- O processamento é pequeno: mesmo com execução diária, fica em {br(a['consulta_gib'], 1)} GiB por mês, dentro",
        f"  do 1 TiB gratuito. Sem a faixa gratuita, seriam US$ {br(a['consulta_us_sem'])} por mês.",
        f"- O que cresce é o armazenamento da Bronze, porque cada ingestão acrescenta a fonte inteira. Com execução",
        f"  diária, o armazenamento chega a {br(a['armaz_12'], 1)} GiB em 12 meses. O indicador é anual, e a última",
        "  modificação das tabelas da fonte foi em 14/01, 24/03 e 07/12/2026: ingerir só quando a fonte muda mantém o armazenamento",
        f"  perto de {br(b['armaz_12'], 1)} GiB, sem perder nenhuma versão. A verificação de saúde já detecta essa mudança",
        "  pelos metadados da fonte, sem custo.",
        "- Os cenários acima incluem o Gold e não incluem as consultas do streaming, porque dependem da cadência:",
        *[f"  - {nome}: o total de consultas da execução diária vai a {br((a['consulta_gib'] + n * lote_bytes / GIB) / 1024, 2)} TiB por mês, "
          f"US$ {br(custo_consulta(a['consulta_gib'] + n * lote_bytes / GIB))} (sem faixa gratuita: "
          f"US$ {br(custo_consulta(a['consulta_gib'] + n * lote_bytes / GIB, False))})." for nome, n in CADENCIAS_STREAMING],
        "",
        "## Sandbox: o limite que importa para o grupo",
        "",
        f"No sandbox, o armazenamento tem limite de {LIMITE_SANDBOX_GIB} GiB para toda a vida do projeto, e apagar dados",
        "não devolve a cota (https://cloud.google.com/bigquery/docs/sandbox).",
        "",
        f"- Armazenado hoje: {br(armazenado_gib, 2)} GiB.",
        f"- Estimativa conservadora do que já foi gravado, supondo que toda gravação conta: {br(acumulado_gib, 2)} GiB",
        f"  ({n_staging} construções de staging e {n_publicacoes} publicação da Silver, {n_gold} do Gold, além da Bronze e do streaming).",
        f"- Cada execução completa da Silver grava cerca de {br(execucao_silver_gib, 2)} GiB (staging + publicação).",
        "- A Silver tem 3.867.999 linhas de `alunos`, de 2023 e 2024. Com 2025 seriam 6.090.791, e cada execução gravaria",
        f"  cerca de {br(execucao_silver_gib * 6_090_791 / 3_867_999, 1)} GiB: a segunda passaria do limite. Por isso o grupo deixou 2025 só na Bronze.",
        "",
        "## Boas práticas aplicadas",
        "",
        "- `alunos` (a maior tabela) é particionada por ano e agrupada por `sigla_uf` e `id_municipio` na Silver.",
        "- A publicação da Silver é uma cópia de tabela (0 bytes processados), não uma nova consulta.",
        "- Dry run antes de executar: `silver.py --dry-run` e `explorar_fonte.py --dry-run` estimam os bytes sem custo.",
        "- A exploração da fonte tem trava de bytes por consulta (`maximum_bytes_billed`).",
        "- A fonte e o projeto ficam na mesma localização (US): não há transferência entre regiões.",
        "- O monitoramento lê metadados (gratuitos) e faz uma única consulta por verificação.",
        "- O armazenamento é colunar (nativo do BigQuery), então cada consulta lê só as colunas que usa.",
        "- A orquestração (`src/orquestracao/pipeline.py`) só ingere na Bronze as tabelas que mudaram na fonte.",
        "",
        "## Recomendações ainda não aplicadas",
        "",
        "- No streaming contínuo, guardar o ponteiro e os `event_id` recentes fora do BigQuery (ou usar Pub/Sub), para",
        "  não pagar o mínimo por consulta a cada micro-lote.",
        "- Juntar as regras de qualidade de uma mesma tabela em menos consultas, para reduzir o efeito do mínimo de 10 MB.",
        "- Particionar a Bronze pela data de ingestão: as partições antigas, sem alteração há 90 dias, passam a ser",
        f"  cobradas como longo prazo (US$ {br(PRECO_ARMAZ_LONGO_GIB_HORA * HORAS_MES, 4)} em vez de US$ {br(PRECO_ARMAZ_ATIVO_GIB_HORA * HORAS_MES, 4)} por GiB por mês).",
        "- Em produção, dar expiração curta às tabelas `stg_*`. No sandbox isso não ajuda, porque apagar não devolve a cota.",
        "",
    ]
    SAIDA.write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))
    print(f"\nGravado em {SAIDA}")


if __name__ == "__main__":
    main()
