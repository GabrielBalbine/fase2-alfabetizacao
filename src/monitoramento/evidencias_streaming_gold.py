"""Gera as evidências do streaming e do Gold a partir do que está no BigQuery. Só lê, não grava na nuvem.

Uso (depois de rodar o Gold e o streaming):
    python src/monitoramento/evidencias_streaming_gold.py

Escreve evidencias/streaming/execucao.md e evidencias/gold/execucao.md com job_id, linhas, bytes,
latências, amostra da quarentena, tamanho e expiração das tabelas e a comparação dos pesos.
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum

from comum.config import PROJETO, TABELA_METRICAS, bronze, client  # noqa: E402
from comum.config_streaming_gold import DATASET_GOLD, DATASET_STREAMING, gold, streaming  # noqa: E402

PASTA = Path(__file__).resolve().parents[2] / "evidencias"


def celula(v) -> str:
    if v is None:
        return "-"
    if isinstance(v, datetime):
        return v.astimezone(timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")
    # O projeto não vai para o repositório, e uma barra vertical quebraria a tabela
    return str(v).replace(PROJETO, "<projeto>").replace("|", "\\|").replace("\n", " ")


def tabela_md(linhas: list) -> str:
    if not linhas:
        return "(sem linhas)\n"
    colunas = list(linhas[0])
    return "\n".join(["| " + " | ".join(colunas) + " |", "|" + "---|" * len(colunas)]
                     + ["| " + " | ".join(celula(x[c]) for c in colunas) + " |" for x in linhas]) + "\n"


def consulta(sql: str) -> str:
    return tabela_md([dict(r.items()) for r in client.query(sql).result()])


def inventario(dataset: str) -> str:
    linhas = []
    for item in client.list_tables(f"{PROJETO}.{dataset}"):
        t = client.get_table(item.reference)
        linhas.append({"tabela": f"{dataset}.{t.table_id}", "tipo": t.table_type, "linhas": t.num_rows,
                       "bytes": t.num_bytes, "expira em": t.expires})
    return tabela_md(linhas)


def metricas(etapa: str) -> str:
    return consulta(f"SELECT inicio, tabela, status, ROUND(duracao_s, 1) AS duracao_s, linhas_entrada, linhas_saida, "
                    f"bytes_processados, job_id, erro FROM {bronze(TABELA_METRICAS)} "
                    f"WHERE etapa = '{etapa}' ORDER BY inicio DESC LIMIT 40")


def escrever(pasta: str, titulo: str, secoes: list):
    arquivo = PASTA / pasta / "execucao.md"
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    partes = [f"# {titulo}\n", f"Gerado por `src/monitoramento/evidencias_streaming_gold.py` em "
                               f"{celula(datetime.now(timezone.utc))}, com dados lidos do BigQuery.\n"]
    partes += [f"## {nome}\n\n{conteudo}" for nome, conteudo in secoes]
    arquivo.write_text("\n".join(partes), encoding="utf-8")
    print(f"Gravado em {arquivo}")


def main():
    escrever("streaming", "Evidências do streaming", [
        ("Micro-lotes: contagens, latências e job_id",
         consulta(f"SELECT * FROM {streaming('metricas_lote')} ORDER BY processado_em DESC LIMIT 40")),
        ("Eventos por status", consulta(f"SELECT status, COUNT(*) AS eventos, COUNT(DISTINCT event_id) AS ids_distintos "
                                        f"FROM {streaming('eventos_bronze')} GROUP BY status ORDER BY status")),
        ("Quarentena por motivo", consulta(f"SELECT motivo, COUNT(*) AS eventos FROM {streaming('quarentena')} "
                                           f"GROUP BY motivo ORDER BY eventos DESC, motivo")),
        ("Amostra da quarentena", consulta(f"SELECT sequencia, motivo, payload FROM {streaming('quarentena')} "
                                           f"ORDER BY sequencia DESC LIMIT 10")),
        ("Eventos no Gold", consulta(f"SELECT medida, nivel, origem, COUNT(*) AS chaves "
                                     f"FROM {gold('eventos_simulados')} GROUP BY medida, nivel, origem "
                                     f"ORDER BY medida, nivel")),
        ("Métricas de execução", metricas("streaming")),
        ("Tabelas: tamanho e expiração", inventario(DATASET_STREAMING)),
    ])
    escrever("gold", "Evidências do Gold", [
        ("Métricas de execução", metricas("gold")),
        ("Tabelas: tamanho e expiração", inventario(DATASET_GOLD)),
        ("Situação das metas (oficial)",
         consulta(f"SELECT nivel, ano, rede, situacao, COUNT(*) AS territorios FROM {gold('meta_vs_resultado')} "
                  f"GROUP BY nivel, ano, rede, situacao ORDER BY nivel, ano, rede, situacao")),
        ("Qual ponderação reproduz melhor a taxa oficial da UF (diferença média absoluta, em pontos)",
         consulta(f"SELECT ano, rede, COUNT(*) AS ufs, "
                  f"ROUND(AVG(ABS(taxa_ponderada - taxa_alfabetizacao)), 3) AS peso_amostral, "
                  f"ROUND(AVG(ABS(taxa_ponderada_alunos_avaliados - taxa_alfabetizacao)), 3) AS alunos_avaliados, "
                  f"ROUND(AVG(ABS(media_simples_municipios - taxa_alfabetizacao)), 3) AS media_simples "
                  f"FROM {gold('indicador_uf')} WHERE taxa_alfabetizacao IS NOT NULL AND taxa_ponderada IS NOT NULL "
                  f"GROUP BY ano, rede ORDER BY ano, rede")),
        ("Dataset da Fase 3", consulta(f"SELECT ano_alvo, COUNT(*) AS municipios, "
                                       f"SUM(alvo_atingiu_meta) AS atingiram FROM {gold('dataset_fase3')} "
                                       f"GROUP BY ano_alvo ORDER BY ano_alvo")),
    ])


if __name__ == "__main__":
    main()
