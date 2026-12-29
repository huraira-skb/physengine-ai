"""Optional bounded tool-calling agent. Configure an OpenAI-compatible endpoint explicitly.
No shell, filesystem or arbitrary URL tools are exposed to the model.
Only the user prompt and small simulator summaries are sent to the selected endpoint."""
from __future__ import annotations
import json
import os
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from urllib.error import URLError
from pydantic import ValidationError
from engine import HeatInput, FluidInput, simulate_heat, simulate_fluid, summary, SolverError
from surrogate import estimate

class AgentError(RuntimeError):
    pass

TOOLS={
    "simulate_heat": (HeatInput,lambda q:summary(simulate_heat(q)),
        "Solve transient 2D plate heat diffusion with fixed left/right and insulated top/bottom edges."),
    "simulate_vortex": (FluidInput,lambda q:summary(simulate_fluid(q)),
        "Solve a periodic incompressible Taylor-Green vortex and compare to the analytical benchmark."),
    "estimate_heat": (HeatInput,estimate,
        "Estimate scalar mean/center temperature in the supported heat surrogate domain, otherwise use the native solver."),
}
SCHEMA=[{"type":"function","function":{"name":name,"description":desc,
    "parameters":model.model_json_schema()}} for name,(model,fn,desc) in TOOLS.items()]
SYSTEM="""You are PhysEngine's simulation assistant for an educational research prototype.
Use available simulation tools for numeric predictions. Never invent results.
Make assumptions and units explicit. Explain the method, actual metrics and limits.
Heat is a square plate with fixed left/right edges and insulated top/bottom.
Fluid is a periodic Taylor-Green benchmark, not general CAD/airflow.
The surrogate is trained on synthetic simulator results, not experimental data.
Do not give certified-design or safety-critical recommendations.
You may make at most two tool calls. Do not request files, commands, URLs, secrets or personal data."""

def configured() -> bool:
    return bool(os.getenv("PHYSENGINE_LLM_BASE_URL") and os.getenv("PHYSENGINE_LLM_MODEL"))

def chat(messages,tools=None):
    base=os.getenv("PHYSENGINE_LLM_BASE_URL","").rstrip("/")
    model=os.getenv("PHYSENGINE_LLM_MODEL","")
    if not base or not model:
        raise AgentError("Set PHYSENGINE_LLM_BASE_URL and PHYSENGINE_LLM_MODEL to enable the optional agent.")
    parsed=urlsplit(base)
    if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or (
        parsed.scheme!="https" and not(parsed.scheme=="http" and parsed.hostname in {"localhost","127.0.0.1","::1"})):
        raise AgentError("Use an HTTPS endpoint or an explicitly configured loopback HTTP endpoint.")
    payload={"model":model,"messages":messages,"max_tokens":650,"temperature":.2}
    if tools: payload.update({"tools":tools,"tool_choice":"auto"})
    headers={"Content-Type":"application/json"}
    key=os.getenv("PHYSENGINE_LLM_API_KEY")
    if key: headers["Authorization"]="Bearer "+key
    req=Request(base+"/chat/completions",data=json.dumps(payload).encode(),headers=headers,method="POST")
    try:
        with urlopen(req,timeout=30) as response:
            raw=response.read(250001)
            if len(raw)>250000: raise AgentError("Model response was too large.")
        msg=json.loads(raw)["choices"][0]["message"]
        if not isinstance(msg,dict): raise ValueError("Invalid message")
        return msg
    except (URLError,TimeoutError,ValueError,KeyError,IndexError,TypeError) as exc:
        raise AgentError("Configured model endpoint did not return a usable response.") from exc

def dispatch(name: str, arguments: str) -> dict:
    if not isinstance(name,str) or name not in TOOLS: return {"error":"Unknown simulation tool."}
    if not isinstance(arguments,str) or len(arguments)>4000: return {"error":"Invalid tool arguments."}
    model,run,_=TOOLS[name]
    try:
        return run(model.model_validate_json(arguments))
    except ValidationError:
        return {"error":"Invalid or out-of-range simulation parameters. Review the tool schema."}
    except SolverError as exc:
        return {"error":str(exc)}

def run_agent(prompt: str, completion=chat) -> dict:
    if not isinstance(prompt,str) or not 1<=len(prompt.strip())<=1000:
        raise AgentError("Enter a question of 1 to 1000 characters.")
    messages=[{"role":"system","content":SYSTEM},{"role":"user","content":prompt.strip()}]
    trace=[]; budget=2
    # At most two tool-producing rounds plus a final response, with bounded tool count.
    for _ in range(3):
        msg=completion(messages,SCHEMA if budget else None)
        calls=msg.get("tool_calls") or []
        if not calls:
            answer=msg.get("content")
            if not isinstance(answer,str) or not answer.strip(): raise AgentError("Model returned no answer.")
            return {"answer":answer,"tool_trace":trace,"notice":"Experimental assistant. Verify simulation results."}
        if not isinstance(calls,list) or len(calls)>budget:
            raise AgentError("The model exceeded the permitted simulation tool budget.")
        messages.append({"role":"assistant","content":msg.get("content") or "", "tool_calls":calls})
        for call in calls:
            try: function=call["function"]; name=function["name"]; args=function["arguments"]; call_id=call["id"]
            except (KeyError,TypeError) as exc: raise AgentError("Invalid tool request from model.") from exc
            if not isinstance(name,str) or not isinstance(call_id,str): raise AgentError("Invalid tool request from model.")
            result=dispatch(name,args)
            trace.append({"tool":name,"result":result})
            messages.append({"role":"tool","tool_call_id":call_id,"content":json.dumps(result)})
            budget-=1
    raise AgentError("The agent did not finish within its tool budget.")
