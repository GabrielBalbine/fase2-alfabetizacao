"""Gera os dados do site público (pasta site/) a partir do retrato do painel. Não acessa a rede.

Uso:
    python src/painel/exportar_site.py

O site é estático: abre na hora e não depende de conexão aberta com servidor, ao contrário do Streamlit.
Os números saem das mesmas funções do painel (painel/dados.py), então os dois mostram o mesmo resultado.
Só vão para o site agregados por município, UF e Brasil, nunca microdado de aluno.
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum

import pandas as pd  # noqa: E402
from painel import dados  # noqa: E402

SITE = dados.RAIZ / "site" / "dados"
ETAPAS = ["bronze", "silver_staging", "qualidade", "silver", "gold", "streaming"]
FUSO = "America/Sao_Paulo"


def linhas(tabela: pd.DataFrame) -> dict:
    """Tabela em colunas (nomes uma vez, linhas como listas): um quarto do tamanho de uma lista de objetos.

    Datas vão na hora de Brasília e vazio vai como null; o site remonta os registros (função tabela, em app.js).
    """
    tabela = tabela.copy()
    for c in set(dados.DATAS) & set(tabela.columns):
        tabela[c] = tabela[c].dt.tz_convert(FUSO).dt.strftime("%Y-%m-%dT%H:%M:%S")
    tabela = tabela.astype(object).where(tabela.notna(), None)
    return {"colunas": list(tabela.columns), "linhas": tabela.values.tolist()}


def gravar(nome: str, conteudo) -> None:
    arquivo = SITE / nome
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(conteudo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def exportar() -> None:
    exportado = dados.data_do_retrato()
    if exportado is None:
        raise SystemExit("Não há retrato em dados/retrato: rode antes python src/painel/exportar_retrato.py")
    ler = {nome: dados.ler_retrato(nome)[0] for nome in dados.NOMES}
    ind, metas, lotes = ler["indicadores"], ler["metas"], ler["lotes"]
    if ind.empty or metas.empty:
        raise SystemExit("O retrato não tem o Gold: rode o Gold e exporte o retrato de novo")

    if SITE.exists():
        shutil.rmtree(SITE)  # não deixa arquivo de UF de uma exportação antiga
    quando = pd.Timestamp(exportado)
    quando = quando.tz_convert(FUSO) if quando.tzinfo else quando
    gravar("resumo.json", {"exportado_em": f"{quando:%d/%m/%Y, %H:%M}", "capa": dados.resumo_capa(ind, metas, lotes)})
    gravar("uf.json", {"indicadores": linhas(ind[ind["nivel"] != "municipio"]),
                       "metas": linhas(metas[metas["nivel"] != "municipio"])})
    for uf, ind_uf in ind[ind["nivel"] == "municipio"].groupby("sigla_uf"):
        metas_uf = metas[(metas["nivel"] == "municipio") & (metas["sigla_uf"] == uf)]
        gravar(f"municipios/{uf}.json", {"indicadores": linhas(ind_uf), "metas": linhas(metas_uf)})
    quarentena = ler["quarentena"]
    motivos = ([] if quarentena.empty else
               quarentena["motivo"].value_counts().rename_axis("motivo").reset_index(name="eventos").to_dict("records"))
    gravar("streaming.json", {"lotes": linhas(lotes), "eventos": linhas(ler["eventos"]),
                              "quarentena": linhas(quarentena), "motivos": motivos})
    gravar("saude.json", dados.saude(ler["metricas"], ETAPAS, FUSO) if not ler["metricas"].empty
           else {"ultimas": [], "historico": [], "faltam": ETAPAS})
    shutil.copy(dados.RAIZ / "dados" / "mapa" / "uf_ibge.topojson", SITE / "uf.topojson")
    total = sum(f.stat().st_size for f in SITE.rglob("*") if f.is_file())
    print(f"Site atualizado em {SITE}: {total / 2**20:.1f} MiB, retrato de {quando:%d/%m/%Y %H:%M}")


if __name__ == "__main__":
    exportar()
