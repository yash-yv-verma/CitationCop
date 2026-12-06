"""Person 2 integration point: local BM25 retrieval with stable evidence offsets.
No sentence-transformer download or vector database is needed for the baseline.
"""
from __future__ import annotations
from collections import Counter
import math
import re
from ..models import Source,Evidence
from ..storage import digest

STOP=set("a an the and or is are was were be been to of in on at by for from as it this that with we our its their into using can may has have had than also".split())

def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+",text.lower()) if t not in STOP]


def passages(source: Source, size: int=1050, overlap: int=180) -> list[Evidence]:
    if not source.text.strip(): return []
    result=[]; start=0
    while start<len(source.text):
        end=min(start+size,len(source.text))
        if end<len(source.text):
            cut=max(source.text.rfind(". ",start+size//2,end),source.text.rfind("\n",start+size//2,end))
            if cut>start: end=cut+1
        raw=source.text[start:end]; lstrip=len(raw)-len(raw.lstrip()); text=raw.strip(); actual=start+lstrip
        if text:
            page=next((p["page"] for p in source.pages if p["start"]<=actual<p["end"]),None)
            result.append(Evidence(id="ev_"+digest(source.id+":"+str(actual)+":"+text)[:14],source_id=source.id,text=text,start=actual,end=actual+len(text),page=page,scope=source.scope))
        if end>=len(source.text): break
        start=max(start+1,end-overlap)
    return result

class BM25Retriever:
    VERSION="bm25-offset-v1"
    def retrieve(self,query: str,sources: list[Source],k: int=5) -> list[Evidence]:
        chunks=[p for s in sources for p in passages(s)]
        if not chunks: return []
        counts=[Counter(tokens(c.text)) for c in chunks]
        q=set(tokens(query)); n=len(chunks); avg=sum(sum(c.values()) for c in counts)/n or 1
        df={t:sum(t in c for c in counts) for t in q}
        for chunk,count in zip(chunks,counts):
            length=sum(count.values()); score=0.0
            for t in q:
                f=count[t]
                if f:
                    idf=math.log(1+(n-df[t]+0.5)/(df[t]+0.5))
                    score+=idf*f*2.5/(f+1.5*(0.25+0.75*length/avg))
            chunk.score=round(score,6)
        return sorted(chunks,key=lambda c:(-c.score,c.source_id,c.start))[:k]

    def rank_sources(self,query: str,sources: list[Source],k: int=5) -> list[dict]:
        # Titles aid discovery but are never passed off as verification evidence.
        augmented=[s.model_copy(update={"text":s.title+"\n"+s.text,"pages":[]}) for s in sources]
        ranked=self.retrieve(query,augmented,k=max(1,len(augmented)*20))
        scores={}
        for p in ranked: scores[p.source_id]=max(scores.get(p.source_id,0),p.score)
        byid={s.id:s for s in sources}
        return [{"source":byid[id].model_dump(),"retrieval_score":score} for id,score in sorted(scores.items(),key=lambda x:-x[1])[:k]]
