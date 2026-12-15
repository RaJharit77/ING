from abc import ABC, abstractmethod
import time

import requests

from .languages import AUTO_DETECT

DEFAULT_URL = "https://libretranslate.com/translate"


class TranslationError(Exception):
    pass


class Translator(ABC):
    @abstractmethod
    def translate(self, text: str) -> str:
        raise NotImplementedError


class NullTranslator(Translator):
    def translate(self, text: str) -> str:
        return text


class LibreTranslate(Translator):
    def __init__(
        self,
        source: str = AUTO_DETECT,
        target: str = "fr",
        url: str = DEFAULT_URL,
        api_key: str | None = None,
        max_retries: int = 3,
        chunk_size: int = 4000,
        timeout: int = 30,
    ):
        self.source = source
        self.target = target
        self.url = url
        self.api_key = api_key
        self.max_retries = max_retries
        self.chunk_size = chunk_size
        self.timeout = timeout
        self.cache: dict[str, str] = {}

    def translate(self, text: str) -> str:
        if not text or not text.strip():
            return text
        if text not in self.cache:
            self.cache[text] = self._translate_full(text)
        return self.cache[text]

    def _translate_full(self, text: str) -> str:
        if len(text) <= self.chunk_size:
            return self._translate_chunk(text)
        return " ".join(self._translate_chunk(c) for c in self._split(text))

    def _translate_chunk(self, text: str) -> str:
        payload = {
            "q": text,
            "source": self.source,
            "target": self.target,
            "format": "text",
        }
        if self.api_key:
            payload["api_key"] = self.api_key

        last_error = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = requests.post(self.url, data=payload, timeout=self.timeout)
                if response.status_code == 200:
                    return response.json().get("translatedText") or text
                if response.status_code == 429:
                    time.sleep(2**attempt)
                    continue
                last_error = f"HTTP {response.status_code}: {response.text[:200]}"
            except requests.RequestException as exc:
                last_error = str(exc)
                time.sleep(1.5 * attempt)

        raise TranslationError(f"Traduction échouée après {self.max_retries} tentatives: {last_error}")

    def _split(self, text: str) -> list[str]:
        chunks = []
        current = ""
        for sentence in text.replace("\n", " ").split(". "):
            candidate = f"{current}. {sentence}" if current else sentence
            if len(candidate) > self.chunk_size and current:
                chunks.append(current.strip())
                current = sentence
            else:
                current = candidate
        if current:
            chunks.append(current.strip())
        return chunks or [text[i : i + self.chunk_size] for i in range(0, len(text), self.chunk_size)]
