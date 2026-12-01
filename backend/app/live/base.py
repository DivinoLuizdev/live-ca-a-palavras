"""Contrato dos provedores de live. Para adicionar YouTube/Twitch, implemente LiveProvider
e registre a classe em PROVIDERS (live/manager.py). O restante do sistema não precisa mudar."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Awaitable, Callable, Optional


@dataclass
class ChatMessage:
    platform: str
    msg_id: str
    user_id: str
    username: str
    text: str


Emit = Callable[[ChatMessage], Awaitable[None]]
OnState = Callable[[str, Optional[str]], None]  # (estado, detalhe) com estado em {"connecting","connected"}


class LiveProvider(ABC):
    name: str = ""

    @abstractmethod
    async def run(self, target: str, emit: Emit, on_state: OnState) -> None:
        """Conecta e entrega comentários via emit() até a conexão cair (retorna) ou falhar (levanta exceção).
        O gerenciador cuida de reconexão com espera progressiva."""

    @abstractmethod
    async def stop(self) -> None:
        """Encerra a conexão (chamado ao desconectar manualmente ou ao cancelar a tarefa)."""
