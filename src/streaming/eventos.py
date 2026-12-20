"""Contrato do evento: leitura e validação. Só regra de negócio, sem acesso à nuvem."""
import json
import math
import uuid
from datetime import datetime, timedelta, timezone

SCHEMA_VERSION = "1.0"
ORIGEM = "simulado"
TIPOS = ("atualizacao_indicador", "nova_medicao", "atualizacao_meta")
OBRIGATORIOS = ("event_id", "schema_version", "tipo_evento", "ano", "rede", "serie", "valor", "produced_at", "origem")


class EventoInvalido(Exception):
    """A mensagem é o motivo gravado na quarentena."""


def ler_json(payload: str) -> dict:
    try:
        evento = json.loads(payload)
    except (ValueError, RecursionError):
        raise EventoInvalido("json_malformado")
    if not isinstance(evento, dict):
        raise EventoInvalido("json_malformado")
    return evento


def _instante(texto) -> datetime:
    try:
        instante = datetime.fromisoformat(texto)
    except (TypeError, ValueError):
        raise EventoInvalido("produced_at_invalido")
    if instante.tzinfo is None:
        raise EventoInvalido("produced_at_sem_fuso")
    try:
        return instante.astimezone(timezone.utc)
    except OverflowError:
        raise EventoInvalido("produced_at_invalido")


def validar(payload: str, refs, ingested_at: datetime, tolerancia_s: float) -> dict:
    """Devolve o evento normalizado ou levanta EventoInvalido com o primeiro motivo encontrado."""
    e = ler_json(payload)
    for campo in OBRIGATORIOS:
        if campo not in e:
            raise EventoInvalido(f"campo_faltando:{campo}")
    if "id_municipio" not in e and "sigla_uf" not in e:
        raise EventoInvalido("campo_faltando:id_municipio_ou_sigla_uf")
    if "id_municipio" in e and "sigla_uf" in e:
        raise EventoInvalido("territorio_ambiguo")
    try:
        event_id = str(uuid.UUID(e["event_id"]))
    except (TypeError, ValueError, AttributeError):
        raise EventoInvalido("event_id_invalido")
    if e["schema_version"] != SCHEMA_VERSION:
        raise EventoInvalido("schema_version_desconhecida")
    if e["tipo_evento"] not in TIPOS:
        raise EventoInvalido("tipo_evento_desconhecido")
    if e["origem"] != ORIGEM:
        raise EventoInvalido("origem_invalida")  # este canal nunca pode se passar por dado oficial

    municipio = e.get("id_municipio")
    if "id_municipio" in e:
        if not isinstance(municipio, str) or municipio not in refs.municipios:
            raise EventoInvalido("municipio_inexistente")
        uf = refs.municipios[municipio]
    else:
        uf = e["sigla_uf"]
        if uf not in refs.ufs:
            raise EventoInvalido("uf_inexistente")
    if e["rede"] not in refs.redes:
        raise EventoInvalido("rede_fora_do_dicionario")
    if e["serie"] not in refs.series:
        raise EventoInvalido("serie_fora_do_dicionario")

    ano = e["ano"]
    if type(ano) is not int:
        raise EventoInvalido("ano_invalido")
    if e["tipo_evento"] == "atualizacao_meta":
        ano_valido = ano in refs.anos_meta
    else:  # não existe medição de um ano que ainda não aconteceu
        ano_valido = min(refs.anos) <= ano <= ingested_at.year
    if not ano_valido:
        raise EventoInvalido("ano_invalido")

    valor = e["valor"]
    if valor is None:
        raise EventoInvalido("valor_nulo")
    if type(valor) not in (int, float) or (type(valor) is float and not math.isfinite(valor)):
        raise EventoInvalido("valor_nao_numerico")
    if not 0 <= valor <= 100:
        raise EventoInvalido("valor_fora_de_0_a_100")

    produced_at = _instante(e["produced_at"])
    if produced_at > ingested_at + timedelta(seconds=tolerancia_s):
        raise EventoInvalido("produced_at_no_futuro")

    return {"event_id": event_id, "tipo_evento": e["tipo_evento"], "id_municipio": municipio, "sigla_uf": uf,
            "ano": ano, "rede": e["rede"], "serie": e["serie"], "valor": float(valor), "produced_at": produced_at}


def latencia_ms(produced_at: datetime, instante: datetime) -> float:
    return (instante - produced_at) / timedelta(milliseconds=1)
