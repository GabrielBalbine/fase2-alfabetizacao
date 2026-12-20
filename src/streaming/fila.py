"""Mensageria simulada: uma interface de fila e duas implementações.

FilaBigQuery é a usada na nuvem (tabela alimentada por load job, porque o sandbox não tem Pub/Sub,
streaming insert nem DML). FilaMemoria serve para os testes.

As duas entregam "pelo menos uma vez": uma mensagem recebida e não confirmada volta no próximo
recebimento. Quem consome precisa deduplicar e gravar de forma idempotente.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class Mensagem:
    sequencia: int  # posição na fila, usada como ponteiro de progresso
    payload: str    # texto bruto: pode não ser um JSON válido


class Fila(ABC):
    @abstractmethod
    def publicar(self, payloads: list) -> str | None:
        """Acrescenta as mensagens ao fim da fila e devolve o job_id, se houver."""

    @abstractmethod
    def receber(self, maximo: int) -> list:
        """Até `maximo` mensagens ainda não confirmadas, em ordem. Não avança o ponteiro."""

    @abstractmethod
    def confirmar(self, sequencia: int, lote_id: str) -> None:
        """Avança o ponteiro: tudo até `sequencia` foi processado."""


class FilaMemoria(Fila):
    def __init__(self):
        self.mensagens, self.ponteiro = [], 0

    def publicar(self, payloads):
        for p in payloads:
            self.mensagens.append(Mensagem(len(self.mensagens) + 1, p))

    def receber(self, maximo):
        return [m for m in self.mensagens if m.sequencia > self.ponteiro][:maximo]

    def confirmar(self, sequencia, lote_id):
        self.ponteiro = max(self.ponteiro, sequencia)


class FilaBigQuery(Fila):
    """shortcut: a sequência é MAX + 1, então só um produtor e um consumidor por vez;
    com mais de um, trocar por Pub/Sub."""

    def __init__(self):
        from streaming import tabelas  # importado aqui para a FilaMemoria não depender do BigQuery
        self.t = tabelas
        self.ultima = None

    def publicar(self, payloads):
        if self.ultima is None:
            # Inclui o ponteiro: se a fila expirar e o controle não, a sequência não volta para trás
            self.ultima = self.t.valor(
                f"SELECT GREATEST((SELECT IFNULL(MAX(sequencia), 0) FROM {self.t.streaming('fila_eventos')}), "
                f"{self.t.PONTEIRO}) AS valor")
        agora = datetime.now(timezone.utc).isoformat()
        linhas = [{"sequencia": self.ultima + i, "payload": p, "publicado_em": agora}
                  for i, p in enumerate(payloads, 1)]
        job_id = self.t.acrescentar("fila_eventos", linhas)
        self.ultima += len(linhas)
        return job_id

    def receber(self, maximo):
        linhas = self.t.consultar(
            f"SELECT sequencia, payload FROM {self.t.streaming('fila_eventos')} "
            f"WHERE sequencia > {self.t.PONTEIRO} ORDER BY sequencia LIMIT {int(maximo)}")
        return [Mensagem(r.sequencia, r.payload) for r in linhas]

    def confirmar(self, sequencia, lote_id):
        self.t.acrescentar("controle_consumo", [{
            "ponteiro": sequencia, "lote_id": lote_id,
            "confirmado_em": datetime.now(timezone.utc).isoformat()}])
