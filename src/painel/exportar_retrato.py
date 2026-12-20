"""Exporta o retrato do modo demonstração do painel: um CSV por consulta. Só lê o BigQuery.

Uso:
    python src/painel/exportar_retrato.py
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum

import pandas as pd  # noqa: E402
from comum.config import PROJETO  # noqa: E402
from painel.dados import NOMES, RESUMO, RETRATO, ler_bigquery  # noqa: E402


def exportar():
    RETRATO.mkdir(parents=True, exist_ok=True)
    agora, resumo = datetime.now(timezone.utc).isoformat(timespec="seconds"), []
    for nome in NOMES:
        dados, lidos = ler_bigquery(nome)
        if dados.empty:
            (RETRATO / f"{nome}.csv").unlink(missing_ok=True)  # não deixa dado de uma exportação antiga
            print(f"[{nome}] sem dados: rode a etapa correspondente antes de exportar")
        else:
            if "erro" in dados:  # mensagens de erro do BigQuery citam o projeto, e o retrato pode ir para o Git
                dados["erro"] = dados["erro"].str.replace(PROJETO, "<projeto>", regex=False)
            dados.to_csv(RETRATO / f"{nome}.csv", index=False, encoding="utf-8")
            print(f"[{nome}] {len(dados)} linhas, {lidos} bytes processados")
        resumo.append({"consulta": nome, "linhas": len(dados), "bytes": lidos, "exportado_em": agora})
    pd.DataFrame(resumo).to_csv(RETRATO / f"{RESUMO}.csv", index=False)


if __name__ == "__main__":
    exportar()
