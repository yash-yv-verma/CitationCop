# Poster edit guide for Varada

Update your 30×40 poster from this file. Keep the Create / Trace / Repair layout and the AtlasNet demo. Replace the old results block (tests passed, 24 hand-built cases) with Table 1 below. Don’t invent metrics.

Sources: `docs/handoff_varada.md`, `docs/results/scifact_claude_comparison_v2.json`, `docs/poster_audit.md`.  
Print: ≤30×40 in portrait. ITS Fishbowl: order by Mon Dec 7.

---

## Stay / change

| Current block | Action |
| --- | --- |
| Title, authors, hook | Keep |
| CREATE / TRACE / REPAIR | Keep |
| AtlasNet example + repair panel | Keep; mark AtlasNet as synthetic |
| 78 tests, 24 cases, F1 0.53/0.76 | Delete → Table 1 |
| “Next: SciCiteVal” / “no live LLM” footer | Rewrite (live Claude run is done) |
| References | SciFact first |

---

## 1. Header

**Title:** CitationCop: Evidence-Grounded Auditing and Repair of Scientific Citations  

**Authors:** Varada Gupta · Yash Verma · Benjamin Hsieh  
University of Michigan · CSE 592

**Hook:** A real reference can still support only half a sentence.

**Subline:** Manuscript + readable source text → quote-backed findings and edits you approve.

---

## 2. Create / Trace / Repair

| | Copy |
| --- | --- |
| CREATE | Find real papers. Suggest a cite only with supporting evidence. Never invent a reference. |
| TRACE | Split the sentence if needed. Read the passage. Keep the quote link. |
| REPAIR | Show a small before/after. Apply only after accept. |

Optional strip: Shared checker · Author review · Export / re-audit

---

## 3. Demo figure

**Heading:** From a claim to evidence

> “AtlasNet improves accuracy and reduces latency [1].”  
> Source: “AtlasNet improves accuracy.”  
> Accuracy: supported · Latency: insufficient

**Caption:** Demo UI; AtlasNet is invented. Screenshot may be offline; Table 1 is the live eval.

One cropped screenshot (claim+quotes or accept/reject). Readable from a few feet.

---

## 4. Method

**Heading:** What we measured

Does claim splitting beat a strong direct LLM check under the same model and evidence?

| | |
| --- | --- |
| Data | SciFact claim–abstract pairs, paper-disjoint split (seed 42), n=225 |
| Model | Claude Sonnet 5.5 |
| Arms | Direct vs Atomic |
| Metrics | 3-class macro-F1; false-accept rate; paired bootstrap 95% CI on Δ |

---

## 5. Results (largest block)

**Heading:** Results

```
SciFact-adapted test (n=225, Claude Sonnet 5.5, fixed abstracts)

Method     Macro-F1    False accept    95% CI (Δ vs direct)
Direct       0.750         1.4%                 —
Atomic       0.757         1.4%          [−0.021, 0.031]
```

Δ = +0.007; CI includes 0 → no significant atomic win.  
Precision when predicting supported ≈ 95% (2 false accepts).

**Footnote:** Team split, not the official SciFact leaderboard. `partial` has no gold class here, so it counts wrong for primary F1.

Spare space only: 13/225 runs actually split; partials often mean a thin abstract.

---

## 6. Limits

**Heading:** Limits

- No `partial` in SciFact gold → careful partials look like errors.  
- Abstracts only, not full text.  
- Most claims are already atomic, so splitting rarely matters.  
- Table scores claim–abstract checking, not the whole app on other benchmarks.

---

## 7. Takeaway

**Heading:** Takeaway

Quote-backed checking with author-approved repairs. Direct and atomic are close on this set; splitting is not a clear win.

(Numbers stay in Table 1 — don’t repeat them here.)

---

## 8. Footer

Live Claude eval on an adapted SciFact split (n=225). Not a leaderboard score. Not a misconduct detector. AtlasNet is synthetic.

---

## 9. References

1. Wadden et al., SciFact (EMNLP 2020)  
2. Liu et al., SciCiteVal (LREC 2026) — related; not in our table  
3. Gao et al., ALCE (EMNLP 2023)  
4. Optional: CiteWorth (2021) or CiteBART (2025)

---

## 10. Layout

```
Header
Create | Trace | Repair
Screenshot + method
Table 1
Limits | Takeaway
Footer + refs
```

---

## 11. Talk (≈30s)

Problem → system (quotes + approve edits) → Table 1 → takeaway (close race; CI includes 0).

---

## 12. Do not print

- Offline 24-case F1 or test-pass counts as accuracy  
- “Atomic significantly improves…”  
- SciCiteVal / CiteWorth scores we didn’t run  
- All-zero paper audit (no sources attached)  
- Support score as a probability; v1 error counts

---

## 13. Files

| File | Use |
| --- | --- |
| This guide | Poster copy |
| `handoff_varada.md` | Full numbers |
| `poster_audit.md` | Overclaim risks |
| `results/*_v2*` | Source metrics |

Pre-print check: without looking at the screenshot, can you state the problem, both F1s, false-accept rate, and that the CI includes zero?
