"""Configurable OpenAI-compatible JSON client with cache and conservative spend guards.
No endpoint is called until LLM_ENABLED=true, a model is set and the user opts in.
Provider accounts must ALSO have their own spending limits.
"""
from __future__ import annotations
import json,time
from pathlib import Path
from urllib.parse import urlparse
import httpx
from ..config import Settings
from ..storage import Store,digest

PROMPTS=Path(__file__).resolve().parent.parent/"prompts"

def prompt(name: str) -> str:
    return (PROMPTS/f"{name}.txt").read_text(encoding="utf-8")

class LLMError(RuntimeError): pass

class JSONClient:
    def __init__(self,settings: Settings,store: Store,run_id: str,max_calls: int,transport=None):
        self.settings=settings; self.store=store; self.run_id=run_id
        self.max_calls=min(max_calls,settings.max_calls); self.transport=transport
        self.cache_hits=0

    def ask(self,system: str,payload: dict) -> dict:
        cfg=self.settings
        if not cfg.public()["live_ready"]:
            raise LLMError("Live LLM is not configured. Set provider/model, opt in, and supply pricing or LLM_LOCAL=true.")
        parsed=urlparse(cfg.llm_base_url)
        if parsed.scheme!="https" and not (cfg.llm_local and parsed.scheme=="http" and parsed.hostname in {"localhost","127.0.0.1","::1"}):
            raise LLMError("Use HTTPS for remote providers; local HTTP is limited to loopback addresses.")
        messages=[{"role":"system","content":system},{"role":"user","content":json.dumps(payload,ensure_ascii=False)}]
        serialized=json.dumps(messages,ensure_ascii=False)
        if len(serialized)>60000:
            raise LLMError("This model request exceeds the per-call size guard; reduce passage count or input length.")
        body={"model":cfg.llm_model,"messages":messages,cfg.llm_token_parameter:cfg.llm_max_output}
        if cfg.llm_json_mode: body["response_format"]={"type":"json_object"}
        key="llm:"+digest({"base":cfg.llm_base_url,"body":body,"schema_version":"1"})
        cached=self.store.cache_get(key)
        if cached is not None:
            self.cache_hits+=1
            return cached
        # Byte-based allowance is deliberately generous; not a provider billing guarantee.
        input_allowance=len(serialized.encode("utf-8"))+2000
        reserve=(input_allowance*cfg.llm_input_rate+cfg.llm_max_output*cfg.llm_output_rate)/1_000_000
        details={"model":cfg.llm_model,"prompt_hash":digest(system),"input_hash":digest(payload),"request_bytes":len(serialized.encode()),"max_output_tokens":cfg.llm_max_output}
        if cfg.log_prompt_text: details["messages"]=messages
        try:
            call_id=self.store.reserve(self.run_id,reserve,cfg.daily_budget,self.max_calls,details)
        except RuntimeError as exc: raise LLMError(str(exc)) from exc
        headers={"Content-Type":"application/json"}
        if cfg.llm_api_key: headers["Authorization"]="Bearer "+cfg.llm_api_key
        usage={}; completed=False
        try:
            response=None
            # One paced retry on HTTP 429 only; other failures stay fail-closed with no hidden retry.
            for attempt in range(2):
                with httpx.Client(timeout=90,transport=self.transport,follow_redirects=False) as client:
                    response=client.post(cfg.llm_base_url.rstrip("/")+"/chat/completions",headers=headers,json=body)
                if response.status_code!=429 or attempt: break
                time.sleep(20)
            if response.status_code>=400:
                raise LLMError(f"Provider returned HTTP {response.status_code}. Check model, endpoint, token-parameter compatibility and provider limits.")
            data=response.json(); usage=data.get("usage") or {}
            choice=data["choices"][0]
            if choice.get("finish_reason")=="length": raise LLMError("Model output hit its token limit; no verdict accepted.")
            message=choice["message"]
            if message.get("refusal"): raise LLMError("Provider declined the request; no verdict accepted.")
            content=message.get("content")
            if not isinstance(content,str): raise LLMError("Provider did not return JSON text.")
            # Accept one JSON object: raw, fenced, or the first balanced {...} block. No prose salvage beyond that.
            cleaned=content.strip()
            if cleaned.startswith("```"):
                cleaned=cleaned.strip("`")
                if cleaned.lower().startswith("json"): cleaned=cleaned[4:].strip()
            try: output=json.loads(cleaned)
            except json.JSONDecodeError:
                start=cleaned.find("{"); end=cleaned.rfind("}")
                if start<0 or end<=start: raise LLMError("Provider did not return JSON text.")
                output=json.loads(cleaned[start:end+1])
            if not isinstance(output,dict): raise LLMError("Model output must be a JSON object.")
            in_tokens=int(usage.get("prompt_tokens",input_allowance)); out_tokens=int(usage.get("completion_tokens",cfg.llm_max_output))
            cost=(in_tokens*cfg.llm_input_rate+out_tokens*cfg.llm_output_rate)/1_000_000
            details["usage_reported"]=bool(usage); details["output_hash"]=digest(output)
            if cfg.log_prompt_text: details["output"]=output
            self.store.finish_usage(call_id,in_tokens,out_tokens,cost,details); completed=True
            self.store.cache_set(key,output)
            return output
        except (httpx.HTTPError,ValueError,KeyError,IndexError,TypeError,LLMError) as exc:
            if not completed:
                self.store.finish_usage(call_id,int(usage.get("prompt_tokens",0)),int(usage.get("completion_tokens",0)),reserve,{**details,"error":type(exc).__name__},status="failed_or_unknown")
            if isinstance(exc,LLMError): raise
            raise LLMError("Provider request or JSON validation failed. No fallback verdict was substituted.") from exc
