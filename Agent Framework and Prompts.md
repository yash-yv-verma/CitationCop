# Multi-Agent Citation Verification Framework

## Agent 1: Reference List Extractor
Context: Single chat with [Target Paper PDF] attached.
<br>
Prompt:
Read the attached paper and extract every entry from the bibliography or references section. Output ONLY a valid JSON array of objects, with no markdown formatting or extra text. Example schema:

```json
[
  {
    "ref_id": "1",
    "citation_string": "Full text of the bibliography entry",
    "in_text_marker": "How this source is cited in the text, e.g., (Aaronson, 2022)"
  }
]
```

## Agent 2: In-Text Statement Extractor
Context: Start a fresh chat for each item in Agent 1's JSON output. Attach [Target Paper PDF].
<br>
Prompt:
Read the attached paper and find every instance where the following source is cited:
<br>
Target Reference: [Insert citation_string]
<br>
Expected In-Text Marker: [Insert in_text_marker]
<br>
Extract every sentence that cites this source. Output ONLY a valid JSON object with no extra text. Example schema:

```json
{
  "ref_id": "[Insert ref_id]",
  "citation_string": "[Insert citation_string]",
  "usages": [
    {
      "usage_id": "1a",
      "citing_sentence": "Exact sentence from the paper containing the citation.",
      "surrounding_context": "The full paragraph containing the citing sentence."
    }
  ]
}
```

If the reference is listed in the bibliography but never cited in the body text, return an empty "usages": [] array.


## Agent 3: Citation Verification Agent (Loop per Reference)
Context: Start a fresh chat for each reference. Provide a web-search tool and paste Agent 2's JSON output.
<br>
Prompt 1: Read the provided source material for [Insert citation_string].
<br>
Prompt 2: Evaluate each usage in the JSON below against the actual content of the source material. Classify each claim into exactly one of these four classes:
* SUPPORTED: The source directly backs up the claim and context.
* PARTIALLY_SUPPORTED: The source touches on the topic, but the paper exaggerates, overgeneralizes, or misses key nuances.
* NOT_SUPPORTED: The source says the opposite of what the paper claims, or does not contain the claimed information at all.
* SOURCE_UNAVAILABLE: You cannot access or verify the source text.
<br>
Prompt 3: For any usage NOT classified as SUPPORTED, provide a clear reason and a rewritten sentence that accurately reflects the source. Output ONLY a valid JSON object. Example schema:

```json
{
  "ref_id": "[Insert ref_id]",
  "citation_string": "[Insert citation_string]",
  "evaluations": [
    {
      "usage_id": "1a",
      "citing_sentence": "...",
      "classification": "SUPPORTED | PARTIALLY_SUPPORTED | NOT_SUPPORTED | SOURCE_UNAVAILABLE",
      "reason": "Brief explanation referencing specific findings or sections from the cited source.",
      "suggested_repair": "Rewritten sentence if not SUPPORTED, otherwise null."
    }
  ]
}
```


## Agent 4: Missing Citation & Cross-Reference Auditor
Context: Single fresh chat with [Target Paper PDF] attached
<br>
Prompt:
Perform a strict citation audit on the attached paper across three specific areas. Do not flag common background knowledge. Output ONLY a valid JSON object with no extra text.
1. Orphaned In-Text Citations: In-text citations (e.g., (Smith, 2020) or [14]) that do not have a matching entry in the bibliography.
2. Uncited Bibliography Entries: Entries in the bibliography that are never cited in the body text. Example schema:

```json
{
  "orphaned_in_text_citations": [
    { "marker": "(Smith, 2020)", "sentence": "Exact sentence where it appears." }
  ],
  "uncited_bibliography_entries": [
    "Full bibliography string"
  ]
}
```


## Agent 5: Synthesis & Final Report Agent
Context: Paste all JSON outputs from Agent 3 (all references) and Agent 4.
<br>
Prompt: You are a research quality editor. Combine the JSON evaluation outputs from the Citation Verification Agents and the Missing Citation Auditor into a final report.
Format the report using the following structure:
1. Summary:
* Total individual citation usages checked.
* Breakdown count and percentage for SUPPORTED, PARTIALLY_SUPPORTED, NOT_SUPPORTED, and SOURCE_UNAVAILABLE (e.g., "19/23 usages Supported (82.6%)").
* Total orphaned citations and uncited bibliography items.
2. Priority Citation Repairs: List every item marked NOT_SUPPORTED. Show the original sentence, the issue, and the suggested repair.
3. Unverified Sources: List any references marked SOURCE_UNAVAILABLE that require manual human review.
4. Bibliography & Missing Citation Fixes: List all orphaned citations, uncited bibliography entries, and flagged uncited claims from the auditor.
