"""Exploração da fonte para desenhar a Silver e as regras de qualidade.

Lê direto da fonte (Base dos Dados), então roda em qualquer projeto do BigQuery,
inclusive um sandbox próprio. Não grava nada no BigQuery: o resultado vai para
evidencias/exploracao-fonte.md.

Uso:
    python src/exploracao/explorar_fonte.py --dry-run   # só estima os bytes de cada consulta
    python src/exploracao/explorar_fonte.py             # executa e gera o relatório
"""
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
from google.cloud import bigquery

load_dotenv(override=True)  # o .env do repositório sempre tem prioridade

PROJETO = os.environ["GCP_PROJECT_ID"]
LOCAL = os.environ.get("BQ_LOCATION", "US")
FONTE = "basedosdados.br_inep_avaliacao_alfabetizacao"
# Fonte auxiliar (diretório oficial de municípios), só para medir a correspondência; o uso na Silver é decisão do grupo
DIRETORIO_MUNICIPIOS = "basedosdados.br_bd_diretorios_brasil.municipio"
LIMITE_BYTES = 2 * 1024**3  # trava de custo: nenhuma consulta pode ler mais de 2 GiB
SAIDA = Path(__file__).resolve().parents[2] / "evidencias" / "exploracao-fonte.md"
DRY_RUN = "--dry-run" in sys.argv

TABELAS = [
    "alunos", "municipio", "uf",
    "meta_alfabetizacao_brasil", "meta_alfabetizacao_uf",
    "meta_alfabetizacao_municipio", "dicionario",
]

# Chaves candidatas de cada tabela; o teste de duplicidade confirma ou derruba cada uma
CHAVES = {
    "alunos": [["id_aluno"], ["ano", "id_aluno"]],
    "municipio": [["ano", "id_municipio", "serie", "rede"]],
    "uf": [["ano", "sigla_uf", "serie", "rede"]],
    "meta_alfabetizacao_brasil": [["ano", "rede"]],
    "meta_alfabetizacao_uf": [["ano", "sigla_uf", "rede"]],
    "meta_alfabetizacao_municipio": [["ano", "id_municipio", "rede"]],
    "dicionario": [["id_tabela", "nome_coluna", "chave", "cobertura_temporal"]],
}

# JOINs que a Silver vai precisar: (tabela da esquerda, tabela da direita, colunas da chave)
JOINS = [
    ("municipio", "meta_alfabetizacao_municipio", ["id_municipio", "rede"]),
    ("municipio", "meta_alfabetizacao_municipio", ["ano", "id_municipio", "rede"]),
    ("uf", "meta_alfabetizacao_uf", ["sigla_uf", "rede"]),
    ("uf", "meta_alfabetizacao_uf", ["ano", "sigla_uf", "rede"]),
    ("meta_alfabetizacao_uf", "meta_alfabetizacao_brasil", ["ano", "rede"]),
    ("alunos", "municipio", ["ano", "id_municipio", "serie", "rede"]),
    ("municipio", DIRETORIO_MUNICIPIOS, ["id_municipio"]),
    ("meta_alfabetizacao_municipio", DIRETORIO_MUNICIPIOS, ["id_municipio"]),
]

# Colunas sempre listadas valor a valor, além das que aparecem no dicionário
CATEGORICAS_FIXAS = ["ano", "serie", "rede"]
FORMATOS = {"id_municipio": r"^\d{7}$", "sigla_uf": r"^[A-Z]{2}$"}
PERCENTUAIS = re.compile(r"^(taxa_|meta_alfabetizacao_|percentual_|proporcao_)")
NUMERICOS = {"INT64", "FLOAT64", "NUMERIC", "BIGNUMERIC"}

client = bigquery.Client(project=PROJETO, location=LOCAL)
CUSTOS = []


def ref(tabela: str) -> str:
    return f"`{tabela}`" if "." in tabela else f"`{FONTE}.{tabela}`"


def consultar(sql: str, titulo: str, sempre_executar: bool = False):
    """Estima os bytes (dry run) e, fora do modo --dry-run, executa com a trava de custo.

    Em caso de erro, registra na tabela de custos e devolve None, para o relatório seguir.
    """
    custo = {"consulta": titulo, "bytes_estimados": None, "bytes_processados": None, "job_id": None, "erro": None}
    CUSTOS.append(custo)
    try:
        cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
        custo["bytes_estimados"] = client.query(sql, job_config=cfg).total_bytes_processed
    except Exception as e:
        custo["erro"] = f"dry run: {str(e)[:280]}"
    if DRY_RUN and not sempre_executar:
        print(f"[{titulo}] bytes estimados: {custo['bytes_estimados']}" + (f" ERRO: {custo['erro']}" if custo["erro"] else ""))
        return None
    try:
        job = client.query(sql, job_config=bigquery.QueryJobConfig(maximum_bytes_billed=LIMITE_BYTES))
        linhas = [dict(r.items()) for r in job.result()]
        custo["job_id"] = job.job_id
        custo["bytes_processados"] = job.total_bytes_processed
        custo["erro"] = None
        print(f"[{titulo}] job_id={job.job_id} bytes_processados={job.total_bytes_processed}")
        return linhas
    except Exception as e:
        custo["erro"] = str(e)[:300]
        print(f"[{titulo}] ERRO: {custo['erro']}")
        return None


def fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "sim" if v else "não"
    if isinstance(v, int):
        return f"{v:,}".replace(",", ".") if abs(v) >= 10000 else str(v)
    if isinstance(v, float):
        return f"{v:,.4f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return str(v).replace("|", "\\|").replace("\n", " ")


def pct(parte, total) -> str:
    if not total:
        return ""
    return f"{100 * parte / total:.2f}".replace(".", ",") + "%"


def tabela_md(linhas: list[dict]) -> str:
    if not linhas:
        return "_(sem linhas)_\n"
    cab = list(linhas[0])
    saida = ["| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)]
    saida += ["| " + " | ".join(fmt(l.get(c)) for c in cab) + " |" for l in linhas]
    return "\n".join(saida) + "\n"


def nao_executada(md: list):
    md.append("_Não executada (modo dry run ou erro; ver a tabela de custos no fim)._\n")


def ler_esquema() -> dict:
    sql = f"""
        SELECT table_name, column_name, data_type
        FROM `{FONTE}.INFORMATION_SCHEMA.COLUMNS`
        ORDER BY table_name, ordinal_position
    """
    linhas = consultar(sql, "esquema", sempre_executar=True)
    if linhas is None:
        sys.exit("Não foi possível ler o esquema da fonte. Confira o .env e a autenticação.")
    esquema = {}
    for r in linhas:
        esquema.setdefault(r["table_name"], []).append((r["column_name"], r["data_type"]))
    return esquema


def ler_dicionario() -> list[dict]:
    sql = f"SELECT * FROM {ref('dicionario')} ORDER BY id_tabela, nome_coluna, chave"
    return consultar(sql, "dicionario", sempre_executar=True) or []


def perfil(md: list, tabela: str, colunas: list) -> dict:
    """Uma leitura por tabela: linhas, nulos, distintos, faixas e formatos de cada coluna."""
    exprs = ["COUNT(*) AS total_linhas"]
    for c, tipo in colunas:
        exprs.append(f"COUNTIF(`{c}` IS NULL) AS `nulos__{c}`")
        exprs.append(f"COUNT(DISTINCT `{c}`) AS `distintos__{c}`")
        if tipo in NUMERICOS:
            exprs += [f"MIN(`{c}`) AS `min__{c}`", f"MAX(`{c}`) AS `max__{c}`"]
            if PERCENTUAIS.match(c):
                exprs.append(f"COUNTIF(`{c}` < 0 OR `{c}` > 100) AS `fora_0_100__{c}`")
        if c in FORMATOS and tipo == "STRING":
            exprs.append(f"COUNTIF(NOT REGEXP_CONTAINS(`{c}`, r'{FORMATOS[c]}')) AS `formato_invalido__{c}`")
    linhas = consultar(f"SELECT {', '.join(exprs)} FROM {ref(tabela)}", f"perfil {tabela}")
    md.append(f"\n### {tabela}\n")
    if linhas is None:
        nao_executada(md)
        return {}
    r = linhas[0]
    total = r["total_linhas"]
    md.append(f"Linhas: {fmt(total)}\n")
    md.append(tabela_md([{
        "coluna": c,
        "tipo": tipo,
        "nulos": r[f"nulos__{c}"],
        "% nulos": pct(r[f"nulos__{c}"], total),
        "distintos": r[f"distintos__{c}"],
        "mín": r.get(f"min__{c}"),
        "máx": r.get(f"max__{c}"),
        "fora de 0 a 100": r.get(f"fora_0_100__{c}"),
        "formato inválido": r.get(f"formato_invalido__{c}"),
    } for c, tipo in colunas]))
    return r


def soma_proporcoes(md: list, tabela: str, colunas: list):
    props = [c for c, _ in colunas if c.startswith("proporcao_aluno_nivel_")]
    if not props:
        return
    soma = " + ".join(f"`{c}`" for c in props)
    completas = " AND ".join(f"`{c}` IS NOT NULL" for c in props)
    sql = f"""
        SELECT COUNT(*) AS linhas_completas, MIN(s) AS soma_min, MAX(s) AS soma_max,
               COUNTIF(ABS(s - 100) > 1) AS linhas_com_soma_fora_de_100
        FROM (SELECT {soma} AS s FROM {ref(tabela)} WHERE {completas})
    """
    linhas = consultar(sql, f"soma das proporções {tabela}")
    md.append(f"\n**{tabela}** ({len(props)} colunas de proporção)\n\n")
    if linhas is None:
        nao_executada(md)
    else:
        md.append(tabela_md(linhas))


def duplicidade(tabela: str, chave: list) -> dict:
    cols = ", ".join(f"`{c}`" for c in chave)
    sql = f"""
        SELECT COUNT(*) AS chaves_repetidas, IFNULL(SUM(n), 0) AS linhas_envolvidas
        FROM (SELECT {cols}, COUNT(*) AS n FROM {ref(tabela)} GROUP BY {cols} HAVING COUNT(*) > 1)
    """
    linhas = consultar(sql, f"duplicidade {tabela} ({', '.join(chave)})")
    r = linhas[0] if linhas else {}
    return {"tabela": tabela, "chave candidata": ", ".join(chave),
            "chaves repetidas": r.get("chaves_repetidas"), "linhas envolvidas": r.get("linhas_envolvidas")}


def valores(md: list, tabela: str, coluna: str, dic: dict):
    """Lista os valores da coluna e confere cada um contra o dicionário."""
    sql = f"""
        SELECT CAST(`{coluna}` AS STRING) AS codigo, COUNT(*) AS linhas
        FROM {ref(tabela)} GROUP BY codigo ORDER BY codigo
    """
    linhas = consultar(sql, f"valores {tabela}.{coluna}")
    md.append(f"\n**{tabela}.{coluna}**\n\n")
    if linhas is None:
        nao_executada(md)
        return
    entradas = dic.get((tabela, coluna))
    total = sum(l["linhas"] for l in linhas)
    saida = []
    for l in linhas:
        linha = {"código": "(nulo)" if l["codigo"] is None else l["codigo"],
                 "linhas": l["linhas"], "% linhas": pct(l["linhas"], total)}
        if entradas is not None:
            linha["no dicionário"] = l["codigo"] in entradas if l["codigo"] is not None else None
            linha["significado"] = entradas.get(l["codigo"], "")
        saida.append(linha)
    md.append(tabela_md(saida))
    if entradas is not None:
        sobrando = sorted(set(entradas) - {l["codigo"] for l in linhas})
        if sobrando:
            md.append(f"\nNo dicionário, mas sem linhas na tabela: {', '.join(sobrando)}\n")


def correspondencia(esq: str, dir_: str, chave: list) -> dict:
    cols = ", ".join(f"`{c}`" for c in chave)
    sql = f"""
        WITH e AS (SELECT DISTINCT {cols} FROM {ref(esq)}),
             d AS (SELECT DISTINCT {cols} FROM {ref(dir_)})
        SELECT (SELECT COUNT(*) FROM e) AS chaves_esq,
               (SELECT COUNT(*) FROM d) AS chaves_dir,
               (SELECT COUNT(*) FROM e JOIN d USING ({cols})) AS em_comum
    """
    nome_dir = "diretório de municípios (auxiliar)" if dir_ == DIRETORIO_MUNICIPIOS else dir_
    linhas = consultar(sql, f"join {esq} x {nome_dir} ({', '.join(chave)})")
    r = linhas[0] if linhas else {}
    return {
        "esquerda": esq, "direita": nome_dir, "chave": ", ".join(chave),
        "chaves esq.": r.get("chaves_esq"), "chaves dir.": r.get("chaves_dir"), "em comum": r.get("em_comum"),
        "% da esq. encontrada": pct(r.get("em_comum") or 0, r.get("chaves_esq")),
        "% da dir. encontrada": pct(r.get("em_comum") or 0, r.get("chaves_dir")),
    }


if __name__ == "__main__":
    inicio = datetime.now(timezone.utc)
    print("modo:", "dry run (só estimativa)" if DRY_RUN else "execução")
    md = [
        "# Exploração da fonte para a Silver e a qualidade\n\n",
        f"Fonte: `{FONTE}`  \n",
        f"Execução: {inicio:%d/%m/%Y %H:%M} UTC  \n",
        "Gerado por `src/exploracao/explorar_fonte.py`. Só leitura: nada é gravado no BigQuery.\n",
    ]

    esquema = ler_esquema()
    faltando = [t for t in TABELAS if t not in esquema]
    if faltando:
        print("Tabelas não encontradas na fonte:", faltando)
    tabelas = [t for t in TABELAS if t in esquema]

    # 1. Esquema
    md.append("\n## 1. Esquema confirmado na fonte\n")
    if faltando:
        md.append(f"\nTabelas não encontradas: {', '.join(faltando)}\n")
    for t in tabelas:
        md.append(f"\n**{t}**: " + ", ".join(f"`{c}` ({tipo})" for c, tipo in esquema[t]) + "\n")

    # 2. Dicionário
    dicionario = ler_dicionario()
    dic = {}
    for d in dicionario:
        dic.setdefault((d["id_tabela"], d["nome_coluna"]), {})[d["chave"]] = d["valor"]
    md.append("\n## 2. Dicionário completo\n\n")
    md.append(tabela_md(dicionario))
    orfas = [f"{t}.{c}" for t, c in dic if t not in esquema or c not in dict(esquema[t])]
    if orfas:
        md.append(f"\nEntradas do dicionário sem tabela ou coluna correspondente na fonte: {', '.join(orfas)}\n")

    # 3. Perfil por tabela
    md.append("\n## 3. Perfil das colunas (nulos, distintos, faixas e formatos)\n")
    perfis = {t: perfil(md, t, esquema[t]) for t in tabelas}

    # 4. Soma das proporções por nível
    md.append("\n## 4. Soma das proporções por nível (esperado: perto de 100)\n")
    for t in tabelas:
        soma_proporcoes(md, t, esquema[t])

    # 5. Chaves candidatas
    md.append("\n## 5. Duplicidade das chaves candidatas\n\n")
    md.append(tabela_md([
        duplicidade(t, chave)
        for t in tabelas for chave in CHAVES.get(t, [])
        if all(c in dict(esquema[t]) for c in chave)
    ]))

    # 6. Códigos e categorias
    md.append("\n## 6. Valores das colunas categóricas, conferidos contra o dicionário\n")
    for t in tabelas:
        if t == "dicionario":
            continue
        tipos = dict(esquema[t])
        candidatas = [c for c in tipos if (t, c) in dic or c in CATEGORICAS_FIXAS]
        # Textos com poucos valores distintos também entram, mesmo fora do dicionário
        candidatas += [
            c for c, tipo in esquema[t]
            if c not in candidatas and tipo == "STRING" and not c.startswith("id_")
            and (perfis[t].get(f"distintos__{c}") or 99) <= 30
        ]
        for c in candidatas:
            valores(md, t, c, dic)

    # 7. JOINs
    md.append("\n## 7. Taxa de correspondência dos JOINs (chaves distintas)\n\n")
    md.append(tabela_md([
        correspondencia(e, d, chave) for e, d, chave in JOINS
        if e in esquema and ("." in d or d in esquema)
    ]))

    # 8. Custos
    md.append("\n## 8. Consultas executadas e custo\n\n")
    md.append(f"Trava por consulta: {LIMITE_BYTES:,} bytes.\n\n".replace(",", "."))
    md.append(tabela_md(CUSTOS))
    total_bytes = sum(c["bytes_processados"] or 0 for c in CUSTOS)
    total_estimado = sum(c["bytes_estimados"] or 0 for c in CUSTOS)
    md.append(f"\nTotal processado: {fmt(total_bytes)} bytes (estimado: {fmt(total_estimado)} bytes).\n")

    if DRY_RUN:
        print(f"Total estimado: {total_estimado} bytes ({total_estimado / 1024**2:.1f} MiB). Nada foi executado.")
    else:
        SAIDA.parent.mkdir(exist_ok=True)
        SAIDA.write_text("".join(md), encoding="utf-8")
        print(f"Total processado: {total_bytes} bytes ({total_bytes / 1024**2:.1f} MiB)")
        print("Relatório salvo em", SAIDA)
