"""Validação cruzada: recalcula a taxa de alfabetização no microdado e confronta com a taxa oficial publicada.

Uso:
    python src/qualidade/validacao_cruzada.py --dry-run   # estima os bytes, sem executar
    python src/qualidade/validacao_cruzada.py             # executa e grava evidencias/validacao-cruzada.md

Taxa recalculada = soma do peso amostral dos alfabetizados / soma do peso amostral dos avaliados. Avaliado é
quem preencheu a prova: ausente não entra no denominador. Só lê a Silver; não grava nada no BigQuery.
Termina com código 1 se a diferença média de alguma UF ou município passar do limite.
"""
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum

from google.cloud import bigquery  # noqa: E402
from comum.config import client, silver  # noqa: E402
from gold.modelos import REDES_COMPOSTAS  # noqa: E402

SAIDA = Path(__file__).resolve().parents[2] / "evidencias" / "validacao-cruzada.md"
LIMITE_PP = 0.5  # diferença média aceita, em pontos percentuais; a taxa oficial tem 2 casas


def sql_comparacao() -> str:
    """Uma linha por território, ano, série e rede com taxa oficial, ao lado da recalculada (nula se não há aluno)."""
    pares = ", ".join(f"STRUCT('{rede}' AS rede, '{simples}' AS rede_aluno)"
                      for rede, partes in REDES_COMPOSTAS.items() for simples in partes)
    return f"""
        WITH redes AS (SELECT * FROM UNNEST([{pares}])),
        avaliados AS (
            SELECT ano, id_municipio, sigla_uf, serie, rede AS rede_aluno, COUNT(*) AS alunos,
                   SUM(peso_aluno) AS peso, SUM(IF(alfabetizado = '1', peso_aluno, 0)) AS peso_alfabetizados
            FROM {silver('alunos')}
            WHERE preenchimento_caderno = '1'
            GROUP BY ano, id_municipio, sigla_uf, serie, rede
        ),
        por_rede AS (SELECT a.*, r.rede FROM avaliados a JOIN redes r ON r.rede_aluno = a.rede_aluno),
        recalculada AS (
            SELECT 'municipio' AS nivel, id_municipio AS id_territorio, ano, serie, rede, SUM(alunos) AS alunos,
                   100 * SAFE_DIVIDE(SUM(peso_alfabetizados), SUM(peso)) AS taxa
            FROM por_rede GROUP BY id_municipio, ano, serie, rede
            UNION ALL
            SELECT 'uf', sigla_uf, ano, serie, rede, SUM(alunos), 100 * SAFE_DIVIDE(SUM(peso_alfabetizados), SUM(peso))
            FROM por_rede GROUP BY sigla_uf, ano, serie, rede
        ),
        oficial AS (
            SELECT 'municipio' AS nivel, id_municipio AS id_territorio, ano, serie, rede, taxa_alfabetizacao AS taxa
            FROM {silver('indicador_municipio')}
            UNION ALL
            SELECT 'uf', sigla_uf, ano, serie, rede, taxa_alfabetizacao FROM {silver('indicador_uf')}
        )
        SELECT o.nivel, o.id_territorio, o.ano, o.serie, o.rede, r.alunos,
               o.taxa AS oficial, r.taxa AS recalculada, ABS(r.taxa - o.taxa) AS diferenca
        FROM oficial o
        LEFT JOIN recalculada r ON r.nivel = o.nivel AND r.id_territorio = o.id_territorio
                               AND r.ano = o.ano AND r.serie = o.serie AND r.rede = o.rede
        WHERE o.taxa IS NOT NULL"""


def sql_resumo() -> str:
    return f"""
        SELECT nivel, ano, rede, COUNT(*) AS publicados, COUNT(diferenca) AS comparados,
               AVG(diferenca) AS media, MAX(diferenca) AS maxima,
               100 * COUNTIF(diferenca <= 0.01) / NULLIF(COUNT(diferenca), 0) AS iguais_pct,
               100 * COUNTIF(diferenca <= 1) / NULLIF(COUNT(diferenca), 0) AS ate_1_pct
        FROM ({sql_comparacao()}) AS c
        GROUP BY nivel, ano, rede ORDER BY nivel DESC, ano, rede"""


def br(x, casas: int = 3) -> str:
    return "-" if x is None else f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def relatorio(resumo: list, maiores: list, job_id: str, bytes_processados: int) -> str:
    agora = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y %H:%M")
    md = [
        "# Validação cruzada: microdado x indicador oficial", "",
        f"Gerado por `src/qualidade/validacao_cruzada.py` em {agora} (horário de Brasília). Job `{job_id}`, "
        f"{br(bytes_processados / 2**20, 0)} MiB processados.", "",
        "Taxa recalculada = soma do `peso_aluno` dos alfabetizados / soma do `peso_aluno` de quem preencheu a prova "
        "(ausente não entra no denominador). As diferenças são absolutas, em pontos percentuais (pp).", "",
        "| Nível | Ano | Rede | Taxas oficiais | Comparadas | Diferença média | Diferença máxima | Iguais (até 0,01 pp) | Até 1 pp |",
        "|---|---|---|---|---|---|---|---|---|"]
    md += [f"| {r.nivel} | {r.ano} | {r.rede} | {r.publicados} | {r.comparados} | {br(r.media)} | {br(r.maxima)} | "
           f"{br(r.iguais_pct, 1)}% | {br(r.ate_1_pct, 1)}% |" for r in resumo]
    md += ["", "Publicadas e não comparadas: a fonte traz a taxa, mas não traz aluno avaliado daquele território no microdado.", "",
           "## Maiores diferenças", "",
           "| Nível | Território | Ano | Rede | Alunos avaliados | Oficial (%) | Recalculada (%) | Diferença (pp) |",
           "|---|---|---|---|---|---|---|---|"]
    md += [f"| {r.nivel} | {r.id_territorio} | {r.ano} | {r.rede} | {r.alunos} | {br(r.oficial, 2)} | "
           f"{br(r.recalculada, 2)} | {br(r.diferenca, 2)} |" for r in maiores]
    return "\n".join(md) + "\n"


def reprovados(resumo: list) -> list:
    """Recortes acima do limite. Nada comparado também reprova: ausência de par não é aprovação."""
    return [f"{r.nivel} {r.ano} rede {r.rede}" for r in resumo if r.media is None or r.media > LIMITE_PP]


def main() -> int:
    if "--dry-run" in sys.argv:
        job = client.query(sql_resumo(), job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False))
        print(f"SQL válido | leitura de até {job.total_bytes_processed / 2**20:,.1f} MiB por consulta, 2 consultas (nada foi gravado)")
        return 0
    job = client.query(sql_resumo(), job_config=bigquery.QueryJobConfig(use_query_cache=False))
    resumo = list(job.result())
    maiores = list(client.query(f"SELECT * FROM ({sql_comparacao()}) AS c WHERE diferenca IS NOT NULL "
                                "ORDER BY diferenca DESC, id_territorio, ano, rede LIMIT 10").result())
    texto = relatorio(resumo, maiores, job.job_id, job.total_bytes_processed)
    SAIDA.write_text(texto, encoding="utf-8")
    print(texto)
    ruins = reprovados(resumo)
    print(f"Limite de {br(LIMITE_PP, 1)} pp na diferença média: " + (f"REPROVADO em {', '.join(ruins)}" if ruins or not resumo else "aprovado"))
    return 1 if ruins or not resumo else 0


if __name__ == "__main__":
    sys.exit(main())
