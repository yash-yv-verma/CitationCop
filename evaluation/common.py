from __future__ import annotations
import json,hashlib
from pathlib import Path
from typing import Literal
from pydantic import BaseModel,Field,ConfigDict

LABELS=['supported','partial','contradicted','insufficient']

class Example(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id: str
    group_id: str = ''
    lineage_id: str = ''
    source_paper_ids: list[str] = Field(min_length=1)
    claim: str
    label: Literal['supported','partial','contradicted','insufficient']
    evidence: list[dict]
    split: Literal['train','dev','test'] = 'dev'
    provenance: str
    context: str = ''


def load_rows(path: str | Path) -> list[dict]:
    rows=[]
    for i,line in enumerate(Path(path).read_text(encoding='utf-8').splitlines(),1):
        if line.strip():
            try: rows.append(json.loads(line))
            except ValueError as e:raise ValueError(f'{path}: invalid JSON on line {i}') from e
    ids=[r['id'] for r in rows]
    if len(ids)!=len(set(ids)):raise ValueError('Duplicate example IDs are not allowed')
    return rows


def write_rows(path: str | Path,rows: list[dict]):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')


def config_hashes() -> dict:
    root=Path(__file__).resolve().parents[1]
    files=sorted((root/'citationcop'/'prompts').glob('*.txt'))+sorted((root/'citationcop'/'services').glob('*.py'))+sorted((root/'evaluation').glob('*.py'))+[root/'citationcop'/'components.py',root/'citationcop'/'models.py',root/'citationcop'/'ports.py']
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
