"""PhysEngine AI's local web dashboard and typed simulation API."""
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import Field
from engine import Request, HeatInput, FluidInput, simulate_heat, simulate_fluid, SolverError, binary_path
from surrogate import estimate
from agent import configured, run_agent, AgentError

ROOT=Path(__file__).resolve().parent
app=FastAPI(title="PhysEngine AI",version="1.0.0",
    description="C17 numerical physics solvers, experimental surrogate, optional bounded simulation agent.")

class Question(Request):
    prompt: str=Field(min_length=1,max_length=1000)

def _simulate(fn,q):
    try: return fn(q)
    except SolverError as exc: raise HTTPException(status_code=422,detail=str(exc)) from exc

@app.get("/",include_in_schema=False)
def home(): return FileResponse(ROOT/"index.html")

@app.get("/api/status")
def status(): return {"native_engine":binary_path().is_file(),"agent_configured":configured(),
                      "agent_notice":"Optional. When enabled, prompt and scalar tool summaries go to your configured endpoint."}

@app.post("/api/heat")
def heat(q:HeatInput): return _simulate(simulate_heat,q)

@app.post("/api/fluid")
def fluid(q:FluidInput): return _simulate(simulate_fluid,q)

@app.post("/api/surrogate")
def surrogate(q:HeatInput): return _simulate(estimate,q)

@app.post("/api/agent")
def agent(q:Question):
    if not configured(): raise HTTPException(status_code=503,detail="No model endpoint configured. All simulations work without AI.")
    try: return run_agent(q.prompt)
    except AgentError as exc: raise HTTPException(status_code=502,detail=str(exc)) from exc
