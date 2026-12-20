"""Produtor de eventos simulados: chaves reais da Silver, com inválidos, duplicados e atrasos.

Uso:
    python src/streaming/produtor.py --dry-run
    python src/streaming/produtor.py --quantidade 100 --taxa-por-segundo 5 --taxa-invalidos 0.1 --taxa-duplicados 0.1
"""
import argparse
import json
import random
import sys
import time
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # permite importar src/comum

from streaming.eventos import ORIGEM, SCHEMA_VERSION, TIPOS  # noqa: E402

INVALIDOS = ("municipio_inexistente", "valor_nulo", "valor_fora_da_faixa", "rede_invalida", "serie_invalida",
             "data_futura", "campo_faltando", "json_malformado")


def novo_evento(refs, rng: random.Random) -> dict:
    tipo = rng.choice(TIPOS)
    agora = datetime.now(timezone.utc)
    id_municipio, sigla_uf, serie, rede = rng.choice(refs.chaves)
    if tipo == "atualizacao_meta":
        ano = rng.choice(refs.anos_meta)
    elif tipo == "nova_medicao":  # o ano seguinte ao último oficial, se ele já começou
        ano = min(max(refs.anos) + 1, agora.year)
    else:
        ano = rng.choice(refs.anos)
    territorio = {"id_municipio": id_municipio} if id_municipio else {"sigla_uf": sigla_uf}
    return {"event_id": str(uuid.uuid4()),  # fora da semente: repetir a semente não gera duplicados sem querer
            "schema_version": SCHEMA_VERSION, "tipo_evento": tipo, **territorio,
            "ano": ano, "rede": rede, "serie": serie, "valor": round(rng.uniform(20, 95), 2),
            "produced_at": agora.isoformat(), "origem": ORIGEM}


def estragar(evento: dict, defeito: str, rng: random.Random) -> str:
    e = dict(evento)
    if defeito == "municipio_inexistente":
        e.pop("sigla_uf", None)
        e["id_municipio"] = "9999999"
    elif defeito == "valor_nulo":
        e["valor"] = None
    elif defeito == "valor_fora_da_faixa":
        e["valor"] = rng.choice([-5.0, 130.0])
    elif defeito == "rede_invalida":
        e["rede"] = "9"
    elif defeito == "serie_invalida":
        e["serie"] = "99"
    elif defeito == "data_futura":
        e["produced_at"] = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    elif defeito == "campo_faltando":
        del e[rng.choice(["valor", "ano", "rede", "produced_at"])]
    texto = json.dumps(e, ensure_ascii=False)
    return texto[:len(texto) // 2] if defeito == "json_malformado" else texto


def gerar(refs, quantidade: int, taxa_invalidos: float, taxa_duplicados: float, rng: random.Random):
    """Gera (categoria, payload). `quantidade` é o total de mensagens, já com inválidos e duplicados."""
    validos = []
    for _ in range(quantidade):
        sorteio = rng.random()
        if validos and sorteio < taxa_duplicados:
            yield "duplicado", rng.choice(validos)  # mesmo event_id, como numa reentrega
        elif sorteio >= 1 - taxa_invalidos:
            yield "invalido", estragar(novo_evento(refs, rng), rng.choice(INVALIDOS), rng)
        else:
            payload = json.dumps(novo_evento(refs, rng), ensure_ascii=False)
            validos.append(payload)
            yield "valido", payload


def produzir(fila, eventos, taxa_por_segundo: float, intervalo_s: float, rng: random.Random) -> Counter:
    """Publica em grupos a cada `intervalo_s`: cada publicação é um load job, e há cota diária deles."""
    contagem, grupo, ultimo = Counter(), [], time.monotonic()

    def publicar():
        job_id = fila.publicar([p for _, p in grupo])
        contagem.update(c for c, _ in grupo)
        print(f"[produtor] {len(grupo)} mensagens publicadas (job_id={job_id})", flush=True)
        grupo.clear()

    for evento in eventos:
        grupo.append(evento)
        time.sleep(rng.expovariate(taxa_por_segundo))  # atraso aleatório, com a taxa média pedida
        if time.monotonic() - ultimo >= intervalo_s:
            publicar()
            ultimo = time.monotonic()
    if grupo:
        publicar()
    return contagem


def fracao(texto: str) -> float:
    v = float(texto)
    if not 0 <= v <= 1:
        raise argparse.ArgumentTypeError("use um valor entre 0 e 1")
    return v


def positivo(texto: str) -> float:
    v = float(texto)
    if not v > 0:
        raise argparse.ArgumentTypeError("use um valor maior que zero")
    return v


def main():
    from comum.alerta import enviar_alerta
    from comum.config import nova_metrica, registrar_metrica
    from comum.config_streaming_gold import CACHE_REFERENCIAS, MAX_EVENTOS
    from streaming import tabelas
    from streaming.fila import FilaBigQuery
    from streaming.referencias import carregar

    p = argparse.ArgumentParser(description="Produtor de eventos simulados")
    p.add_argument("--quantidade", type=int, default=100)
    p.add_argument("--taxa-por-segundo", type=positivo, default=5.0)
    p.add_argument("--taxa-invalidos", type=fracao, default=0.1)
    p.add_argument("--taxa-duplicados", type=fracao, default=0.1)
    p.add_argument("--seed", type=int)
    p.add_argument("--intervalo-publicacao-s", type=positivo, default=5.0)
    p.add_argument("--dry-run", action="store_true", help="mostra o que seria publicado, sem gravar nada")
    a = p.parse_args()
    if not 1 <= a.quantidade <= MAX_EVENTOS:
        p.error(f"--quantidade deve ficar entre 1 e {MAX_EVENTOS} (STREAMING_MAX_EVENTOS)")
    if a.taxa_invalidos + a.taxa_duplicados > 1:
        p.error("a soma das taxas de inválidos e duplicados passa de 1")

    rng = random.Random(a.seed)
    if a.dry_run:
        eventos = list(gerar(carregar(CACHE_REFERENCIAS), a.quantidade, a.taxa_invalidos, a.taxa_duplicados, rng))
        tamanho = sum(len(x.encode()) for _, x in eventos)
        print(f"[dry-run] {len(eventos)} mensagens, cerca de {tamanho / 1024:,.1f} KiB na fila: "
              f"{dict(Counter(c for c, _ in eventos))}")
        print("[dry-run] exemplo:", eventos[0][1])
        print("[dry-run] nada foi gravado")
        return

    run_id = str(uuid.uuid4())
    metrica = nova_metrica(run_id, "streaming", "fila_eventos")
    metrica["linhas_entrada"] = a.quantidade
    try:
        tabelas.preparar()
        eventos = gerar(carregar(CACHE_REFERENCIAS), a.quantidade, a.taxa_invalidos, a.taxa_duplicados, rng)
        contagem = produzir(FilaBigQuery(), eventos, a.taxa_por_segundo, a.intervalo_publicacao_s, rng)
        metrica.update(status="SUCESSO", linhas_saida=sum(contagem.values()))
        print(f"[produtor] total: {sum(contagem.values())} {dict(contagem)}")
    except Exception as e:
        metrica["erro"] = str(e)[:500]
        # Só o tipo do erro: o canal do alerta pode ser público (ntfy). O detalhe fica na métrica.
        enviar_alerta(f"Pipeline de alfabetização: o produtor do streaming falhou (run {run_id[:8]}): "
                      f"{type(e).__name__}")
        raise
    finally:
        registrar_metrica(metrica)


if __name__ == "__main__":
    main()
