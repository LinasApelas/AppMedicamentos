import asyncio
import secrets
import time
from dataclasses import dataclass, field

from fastapi import HTTPException


@dataclass
class Conversation:
    token: str
    touched: float
    history: list[dict] = field(default_factory=list)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    deleted: bool = False

    def remember(self, question, answer):
        self.history.extend([{"role": "user", "content": question}, {"role": "assistant", "content": answer}])
        self.history[:] = self.history[-12:]  # 6 pares completos, nunca mensagens system/tool do cliente.


class Conversations:
    def __init__(self, ttl, capacity, clock=time.monotonic):
        self.ttl, self.capacity, self.clock = ttl, capacity, clock
        self.items: dict[str, Conversation] = {}

    def prune(self):
        now = self.clock()
        for token, item in list(self.items.items()):
            if not item.lock.locked() and now - item.touched >= self.ttl:
                item.history.clear()
                del self.items[token]

    def get(self, token=None):
        self.prune()
        if token:
            item = self.items.get(token)
            if item is None or item.deleted:
                raise HTTPException(410, "A conversa expirou. Inicie uma nova conversa.")
            item.touched = self.clock()
            return item
        if len(self.items) >= self.capacity:
            raise HTTPException(503, "O assistente está ocupado. Tente novamente em instantes.")
        token = secrets.token_urlsafe(32)
        item = Conversation(token, self.clock())
        self.items[token] = item
        return item

    def forget(self, token):
        item = self.items.pop(token, None)
        if item:
            item.deleted = True
            item.history.clear()
