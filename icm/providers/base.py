from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    @abstractmethod
    def generate(
        self,
        messages: list[dict[str, str]],
        **kwargs: Any
    ) -> str:
        pass

    @abstractmethod
    async def agenerate(
        self,
        messages: list[dict[str, str]],
        **kwargs: Any
    ) -> str:
        pass


class EmbeddingProviderBase(ABC):
    @abstractmethod
    def encode(self, text: str) -> list[float]:
        pass

    @abstractmethod
    def encode_many(
        self,
        texts: list[str]
    ) -> list[list[float]]:
        pass


class TokenizerBase(ABC):
    @abstractmethod
    def count_text(self, text: str) -> int:
        pass

    @abstractmethod
    def truncate_text(
        self,
        text: str,
        max_tokens: int
    ) -> str:
        pass
