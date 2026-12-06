"""Small synchronous ports used by the orchestration layer.
Person 1: Decomposer / Verifier / Worthiness. Person 2: Parser / Retriever.
Return Pydantic contracts rather than UI-specific dictionaries.
"""
from typing import Protocol
from .models import ParsedDocument, Source, Evidence, Verdict

class Parser(Protocol):
    VERSION: str
    def parse(self, text: str, title: str = "", format: str = "text") -> ParsedDocument: ...

class Decomposer(Protocol):
    def decompose(self, text: str, context: str = "", max_atoms: int = 8) -> list[str]: ...

class Verifier(Protocol):
    def verify(self, claim: str, evidence: list[Evidence], direct: bool = False, review: bool = False) -> Verdict: ...

class Worthiness(Protocol):
    def citation_needed(self, text: str, section: str) -> tuple[bool, str]: ...

class Retriever(Protocol):
    VERSION: str
    def retrieve(self, query: str, sources: list[Source], k: int = 5) -> list[Evidence]: ...

    def rank_sources(self, query: str, sources: list[Source], k: int = 5) -> list[dict]: ...

class Engine(Decomposer, Verifier, Worthiness, Protocol):
    VERSION: str
    def repair_text(self, claim: str, verdicts: list[Verdict]) -> str: ...
