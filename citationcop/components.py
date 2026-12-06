"""THE integration seam: replace implementations here, not the web/API layer.
P1 replaces make_engine(), preserving methods in ports.py.
P2 replaces make_parser()/make_retriever(), preserving Pydantic contracts.
"""
from .config import Settings
from .storage import Store
from .models import AuditOptions
from .services.parsing import NumericParser
from .services.retrieval import BM25Retriever
from .services.verification import HeuristicEngine,LLMEngine
from .services.llm import JSONClient

def make_parser(): return NumericParser()
def make_retriever(): return BM25Retriever()
def make_engine(options: AuditOptions,settings: Settings,store: Store,run_id: str):
    if options.engine=="heuristic": return HeuristicEngine()
    if not options.consent_live:
        raise ValueError("Explicit live-processing consent is required.")
    return LLMEngine(JSONClient(settings.for_provider(options.provider),store,run_id,options.max_calls))
