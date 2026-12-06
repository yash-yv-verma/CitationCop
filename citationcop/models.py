"""Versioned integration contracts. Person 1 and Person 2 should preserve these fields."""
from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

Label = Literal["supported", "partial", "contradicted", "insufficient", "not_assessed", "error"]

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Reference(StrictModel):
    id: str
    raw: str
    title: str = ""
    doi: str = ""
    year: int | None = None
    start: int = 0
    end: int = 0

class Sentence(StrictModel):
    id: str
    text: str
    start: int
    end: int
    section: str = "Body"
    paragraph: int = 0
    citation_ids: list[str] = Field(default_factory=list)

class ParsedDocument(StrictModel):
    text: str
    title: str
    sentences: list[Sentence]
    references: list[Reference]
    warnings: list[str] = Field(default_factory=list)
    bibliography_start: int | None = None
    format: str = "text"
    citation_style: str = "numeric"

class Source(StrictModel):
    id: str
    title: str
    text: str = ""
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    doi: str = ""
    url: str = ""
    ref_ids: list[str] = Field(default_factory=list)
    scope: Literal["full_text", "abstract", "excerpt", "metadata_only"] = "excerpt"
    origin: str = "user"
    pages: list[dict] = Field(default_factory=list)
    metadata_verified: bool = False
    synthetic: bool = False

class Evidence(StrictModel):
    id: str
    source_id: str
    text: str
    start: int
    end: int
    page: int | None = None
    scope: str
    score: float = 0.0

class Quote(StrictModel):
    evidence_id: str
    source_id: str
    text: str
    start: int
    end: int

class Verdict(StrictModel):
    claim: str
    label: Label
    reason: str
    quotes: list[Quote] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    engine: str = "heuristic"

class ClaimResult(StrictModel):
    sentence_id: str
    sentence: str
    citation_ids: list[str]
    citation_needed: bool
    citation_reason: str
    label: Label
    atoms: list[Verdict]
    evidence: list[Evidence] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    unassessed_citation_ids: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    # Share of checked assertions supported (partial = 0.5); None when not assessed. Not a calibrated probability.
    support_score: float | None = None
    # Citation-worthiness of an already-cited sentence; None when not screened.
    citation_necessary: bool | None = None
    necessity_reason: str = ""

class CitationRecord(StrictModel):
    marker: str
    in_bibliography: bool
    reference: str = ""
    title: str = ""
    doi: str = ""
    year: int | None = None
    sentence_ids: list[str] = Field(default_factory=list)
    source_ids: list[str] = Field(default_factory=list)
    access: Literal["full_text", "abstract", "excerpt", "metadata_only", "unmapped"] = "unmapped"
    assessed_statements: int = 0
    quoted_statements: int = 0
    support_score: float | None = None

class Issue(StrictModel):
    id: str
    code: str
    sentence_id: str = ""
    title: str
    detail: str
    severity: Literal["info", "review", "high"] = "review"
    source_ids: list[str] = Field(default_factory=list)
    ref_ids: list[str] = Field(default_factory=list)
    repair_ids: list[str] = Field(default_factory=list)

class Repair(StrictModel):
    id: str
    issue_id: str
    sentence_id: str = ""
    kind: Literal["replace_text", "add_citation", "replace_citation", "swap_citations", "metadata"]
    description: str
    patches: list[dict] = Field(default_factory=list)
    additions: list[dict] = Field(default_factory=list)
    evidence_source_ids: list[str] = Field(default_factory=list)
    status: Literal["pending", "accepted", "rejected"] = "pending"
    warning: str = "Author review required; support is relative to the inspected evidence."

class AuditOptions(StrictModel):
    engine: Literal["heuristic", "live"] = "heuristic"
    provider: str = Field(default="", max_length=40, pattern=r"^[a-z]*$")
    method: Literal["atomic", "direct", "direct_review"] = "atomic"
    top_k: int = Field(default=5, ge=1, le=12)
    max_sentences: int = Field(default=100, ge=1, le=250)
    max_calls: int = Field(default=60, ge=1, le=2500)
    check_uncited: bool = True
    check_cited_necessity: bool = True
    detect_placement: bool = True
    max_atoms: int = Field(default=8, ge=1, le=16)
    consent_live: bool = False

class CreateProject(StrictModel):
    title: str = Field(default="Untitled manuscript", max_length=200)
    text: str = Field(min_length=10, max_length=180000)

class SourceInput(StrictModel):
    title: str = Field(min_length=1, max_length=1000)
    text: str = Field(default="", max_length=250000)
    ref_ids: list[str] = Field(default_factory=list)
    doi: str = Field(default="", max_length=300)
    authors: list[str] = Field(default_factory=list)
    year: int | None = Field(default=None, ge=1400, le=2200)
    url: str = Field(default="", max_length=2000)
    scope: Literal["full_text", "abstract", "excerpt", "metadata_only"] = "excerpt"

class SearchRequest(StrictModel):
    query: str = Field(min_length=3, max_length=600)
    provider: Literal["local", "crossref", "openalex"] = "local"
    limit: int = Field(default=5, ge=1, le=10)
    year_to: int | None = Field(default=None, ge=1400, le=2200)

class RecommendRequest(StrictModel):
    sentence_id: str
    source_ids: list[str] = Field(default_factory=list, max_length=10)
    max_candidates: int = Field(default=3, ge=1, le=5)

class DecisionRequest(StrictModel):
    status: Literal["accepted", "rejected", "pending"]

class CustomRepairRequest(StrictModel):
    sentence_id: str
    replacement: str = Field(min_length=1, max_length=6000)
