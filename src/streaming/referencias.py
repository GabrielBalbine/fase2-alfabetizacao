"""Referências de validação, lidas das tabelas publicadas da Silver.

A última leitura fica num arquivo local. Se a Silver estiver indisponível, usa esse arquivo e
informa isso em streaming.metricas_lote (referencias_origem = 'cache').
"""
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class Referencias:
    municipios: dict   # id_municipio -> sigla_uf
    ufs: list
    redes: list
    series: list
    anos: list
    anos_meta: list
    chaves: list       # [id_municipio ou None, sigla_uf, serie, rede] com indicador oficial, para o produtor
    origem: str = "silver"


def _ler_silver() -> Referencias:
    from comum.config import client, silver
    sql = f"""
        SELECT id_municipio, sigla_uf, serie, rede, ano FROM {silver('indicador_municipio')}
        UNION ALL
        SELECT CAST(NULL AS STRING) AS id_municipio, sigla_uf, serie, rede, ano FROM {silver('indicador_uf')}
    """
    linhas = list(client.query(sql).result())
    if not linhas:
        raise RuntimeError("a Silver não tem indicadores")
    metas = client.query(f"SELECT ano_meta FROM {silver('meta_municipio')} "
                         f"UNION DISTINCT SELECT ano_meta FROM {silver('meta_uf')}").result()
    return Referencias(
        municipios={r.id_municipio: r.sigla_uf for r in linhas if r.id_municipio},
        ufs=sorted({r.sigla_uf for r in linhas}),
        redes=sorted({r.rede for r in linhas}),
        series=sorted({r.serie for r in linhas}),
        anos=sorted({r.ano for r in linhas}),
        anos_meta=sorted(int(m.ano_meta) for m in metas),
        chaves=[list(c) for c in sorted({(r.id_municipio, r.sigla_uf, r.serie, r.rede) for r in linhas},
                                        key=lambda c: (c[0] or "", *c[1:]))])


def carregar(cache: str) -> Referencias:
    arquivo = Path(cache)
    try:
        refs = _ler_silver()
    except Exception as e:
        if not arquivo.exists():
            raise
        print(f"[referencias] Silver indisponível ({type(e).__name__}); usando a última versão carregada")
        return Referencias(**{**json.loads(arquivo.read_text(encoding="utf-8")), "origem": "cache"})
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    temporario = arquivo.with_suffix(".tmp")
    temporario.write_text(json.dumps(asdict(refs)), encoding="utf-8")
    os.replace(temporario, arquivo)  # troca atômica: nunca deixa um cache pela metade
    return refs
