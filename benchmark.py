"""Reproducible benchmark. Times are local measurements, not universal performance claims."""
from time import perf_counter
import json
from engine import HeatInput, FluidInput, simulate_heat, simulate_fluid
from surrogate import train, estimate

def timed(fn,q):
    start=perf_counter();result=fn(q)
    return round(1000*(perf_counter()-start),3),result

def main():
    out={}
    for n in (24,48):
        ms,r=timed(simulate_fluid,FluidInput(n=n))
        out[f"vortex_{n}"]={"runtime_ms":ms,**r["metrics"]}
    ms,r=timed(simulate_heat,HeatInput(n=31,diffusivity=.5,duration=4))
    out["heat_steady_31"]={"runtime_ms":ms,**r["metrics"]}
    start=perf_counter();_,metrics=train()
    out["surrogate_validation"]={"training_ms":round((perf_counter()-start)*1000,3),**metrics}
    ms,r=timed(estimate,HeatInput())
    out["surrogate_example"]={"warm_runtime_ms":ms,"mean":r["mean"],"center":r["center"]}
    print(json.dumps(out,indent=2))

if __name__=="__main__":main()
