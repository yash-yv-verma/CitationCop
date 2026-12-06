"""Optional canonical metadata discovery. A real DOI is not evidence of claim support.
Only fixed public API hosts are requested; no arbitrary PDF/URL fetching.
"""
from __future__ import annotations
import html
import re
from urllib.parse import quote
import httpx
from ..config import Settings
from ..models import Source
from ..storage import Store,digest
from .parsing import normalize_doi


def plain(value: str) -> str:
    return html.unescape(re.sub(r"<[^>]*>"," ",value)).strip()


def rebuild_abstract(inverted: dict | None) -> str:
    if not inverted: return ""
    positions={pos:word for word,locs in inverted.items() for pos in locs if isinstance(pos,int) and 0<=pos<30000}
    return " ".join(positions.get(i,"") for i in range(max(positions,default=-1)+1)).strip()

class ScholarError(RuntimeError): pass

class ScholarClient:
    def __init__(self,settings: Settings,store: Store,transport=None):
        self.settings=settings; self.store=store; self.transport=transport

    def _get(self,url: str,params: dict,provider: str) -> dict:
        if not self.settings.external_search: raise ScholarError("External discovery is disabled. Set ENABLE_EXTERNAL_SEARCH=true to opt in.")
        key="scholar:"+digest({"url":url,"params":params})
        cached=self.store.cache_get(key)
        if cached is not None: return cached
        headers={"User-Agent":"CitationCop/1.0 (local academic research prototype)","Accept":"application/json"}
        if provider=="openalex" and self.settings.openalex_key: headers["Authorization"]="Bearer "+self.settings.openalex_key
        if self.settings.contact_email and provider=="crossref": params={**params,"mailto":self.settings.contact_email}
        try:
            with httpx.Client(timeout=25,transport=self.transport,follow_redirects=False) as client:
                response=client.get(url,params=params,headers=headers)
            if response.status_code>=400:
                raise ScholarError(f"{provider} returned HTTP {response.status_code}. Check API access/rate limits. No source was invented.")
            data=response.json()
            self.store.cache_set(key,data)
            return data
        except (httpx.HTTPError,ValueError) as exc: raise ScholarError("Scholarly metadata service was unreachable or returned invalid data.") from exc

    def search(self,query: str,provider: str="crossref",limit: int=5,year_to: int | None=None) -> list[Source]:
        if provider=="crossref":
            params={"query.bibliographic":query,"rows":limit}
            if year_to: params["filter"]=f"until-pub-date:{year_to}-12-31"
            data=self._get("https://api.crossref.org/works",params,"crossref")
            return [self._crossref(item) for item in data.get("message",{}).get("items",[])]
        if provider=="openalex":
            params={"search":query,"per_page":limit}
            if year_to: params["filter"]=f"to_publication_date:{year_to}-12-31"
            data=self._get("https://api.openalex.org/works",params,"openalex")
            return [self._openalex(item) for item in data.get("results",[])]
        raise ValueError("Unknown scholarly provider")

    def resolve_doi(self,doi: str) -> Source:
        normalized=normalize_doi(doi)
        if not normalized: raise ValueError("Provide a valid DOI syntax; validity of the record is checked separately.")
        data=self._get("https://api.crossref.org/works/"+quote(normalized,safe=""),{},"crossref")
        return self._crossref(data["message"])

    @staticmethod
    def _crossref(item: dict) -> Source:
        doi=normalize_doi(item.get("DOI","")); title=(item.get("title") or ["Untitled record"])[0]
        dates=item.get("published",item.get("issued",{})).get("date-parts",[[]])
        year=dates[0][0] if dates and dates[0] else None
        abstract=plain(item.get("abstract", ""))
        return Source(id="src_"+digest("doi:"+doi if doi else title)[:12],title=title,text=abstract,authors=[" ".join(filter(None,[a.get("given"),a.get("family")])) for a in item.get("author",[])],year=year,doi=doi,url="https://doi.org/"+doi if doi else item.get("URL",""),scope="abstract" if abstract else "metadata_only",origin="crossref",metadata_verified=True)

    @staticmethod
    def _openalex(item: dict) -> Source:
        doi=normalize_doi(item.get("doi") or ""); title=item.get("display_name") or "Untitled record"
        abstract=rebuild_abstract(item.get("abstract_inverted_index"))
        return Source(id="src_"+digest("doi:"+doi if doi else item.get("id",title))[:12],title=title,text=abstract,authors=[a.get("author",{}).get("display_name","") for a in item.get("authorships",[])],year=item.get("publication_year"),doi=doi,url=item.get("id",""),scope="abstract" if abstract else "metadata_only",origin="openalex",metadata_verified=True)
