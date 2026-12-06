#!/usr/bin/env python3
"""Offline sanity check for SciFact Claude experiment artifacts (no API calls).

Verifies freeze hashes, prediction integrity, split reproducibility, and that
docs/results/scifact_claude_comparison_v2.json matches recomputed metrics.
Exit 0 only if everything checks out.
"""
from __future__ import annotations
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from evaluation.common import config_hashes,load_rows
from evaluation.split import assert_disjoint,source_disjoint_split
from evaluation.metrics import metrics,bootstrap
from evaluation.analyze import remap,auroc,binary

def main():
    issues=[]
    frozen=json.loads((ROOT/"runs/scifact_claude/frozen_v2_quote_norm.json").read_text())
    docs_frozen=json.loads((ROOT/"docs/results/scifact_claude_frozen_v2.json").read_text())
    cur=config_hashes()
    if docs_frozen["hashes"]!=frozen["hashes"]:
        issues.append("docs/results frozen_v2 does not match runs frozen_v2_quote_norm")
    else:
        print("OK docs freeze matches runs freeze")
    # Post-experiment UI/copy edits may change hashes; that must not invalidate locked v2 metrics.
    if frozen["hashes"]!=cur:
        drifted=sorted(k for k in set(cur)|set(frozen["hashes"]) if cur.get(k)!=frozen["hashes"].get(k))
        print("WARN tree differs from frozen_v2_quote_norm (do not live-rerun without frozen_v3):", ", ".join(drifted))
    else:
        print("OK freeze matches current tree")

    pairs=ROOT/"data_eval/pairs.jsonl"
    if not pairs.exists(): issues.append("Missing data_eval/pairs.jsonl (gitignored). Rebuild from SciFact before a live rerun.")
    else:
        saved=(load_rows(ROOT/"data_eval/split/train.jsonl")+load_rows(ROOT/"data_eval/split/dev.jsonl")+load_rows(ROOT/"data_eval/split/test.jsonl"))
        assert_disjoint(saved)
        resplit=source_disjoint_split(load_rows(pairs),42)
        if {(r["id"],r["split"],r["group_id"]) for r in resplit}!={(r["id"],r["split"],r["group_id"]) for r in saved}:
            issues.append("data_eval/split is not reproducible from pairs.jsonl with seed 42")
        else: print("OK split reproducible (seed 42)")

    labels=["supported","contradicted","insufficient"]
    methods={}
    for method in ["direct","atomic"]:
        path=ROOT/f"runs/scifact_claude/test_{method}_v2.jsonl"
        if not path.exists(): issues.append(f"Missing {path}"); continue
        rows=load_rows(path); methods[method]=rows
        test={r["id"]:r for r in load_rows(ROOT/"data_eval/split/test.jsonl")}
        if len(rows)!=225: issues.append(f"{method}: expected 225 rows, got {len(rows)}")
        if {r["id"] for r in rows}!=set(test): issues.append(f"{method}: id set != test split")
        if any(r["gold"]!=test[r["id"]]["label"] for r in rows): issues.append(f"{method}: gold labels drifted")
        if any(r["prediction"]=="error" for r in rows): issues.append(f"{method}: still contains error predictions")
        for r in rows:
            for v in r["verdicts"]:
                if v["label"] in {"supported","partial","contradicted"} and not v.get("quotes"):
                    issues.append(f"{method} {r['id']}: evidence label without quotes")
        m=metrics(rows,labels)
        print(f"OK {method} n={len(rows)} macroF1={m['macro_f1']:.4f} FA={m['false_acceptance']:.4f} remap={metrics(remap(rows),labels)['macro_f1']:.4f} auroc={auroc(rows):.4f}")

    if len(methods)==2:
        d,a=methods["direct"],methods["atomic"]
        dd={r["id"]:r for r in d}; aa={r["id"]:r for r in a}
        if any((dd[i]["gold"],dd[i]["group_id"])!=(aa[i]["gold"],aa[i]["group_id"]) for i in dd):
            issues.append("direct/atomic gold or group mismatch")
        boot=bootstrap(d,2000,42,a,labels)["paired_delta_macro_f1_other_minus_primary"]
        print(f"OK paired delta={boot['point']:.4f} ci={boot['ci_95']}")
        saved=json.loads((ROOT/"docs/results/scifact_claude_comparison_v2.json").read_text())
        for method in methods:
            for key in ["macro_f1","false_acceptance"]:
                if abs(saved["methods"][method]["primary"][key]-metrics(methods[method],labels)[key])>1e-9:
                    issues.append(f"docs comparison_v2 mismatch on {method}.{key}")
        if saved["paired_vs_direct"]["atomic"]["paired_delta_macro_f1_other_minus_primary"]!=boot:
            # bootstrap dict equality
            sp=saved["paired_vs_direct"]["atomic"]["paired_delta_macro_f1_other_minus_primary"]
            if abs(sp["point"]-boot["point"])>1e-12 or sp["ci_95"]!=boot["ci_95"]:
                issues.append("docs comparison_v2 paired bootstrap mismatch")
        else:
            print("OK docs/results comparison_v2 matches recomputation")

    hand=(ROOT/"docs/varada/handoff_varada.md").read_text()
    if "0.750" not in hand or "0.757" not in hand: issues.append("docs/varada/handoff_varada.md missing canonical v2 F1 figures")
    if "0.742" in hand or "0.729" in hand: issues.append("docs/varada/handoff_varada.md still quotes superseded v1 F1")

    if issues:
        print("FAIL")
        for i in issues: print("-",i)
        raise SystemExit(1)
    print("ALL CHECKS PASSED (offline; no API calls)")

if __name__=="__main__":
    main()
