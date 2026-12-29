"""Experimental, solver-trained scalar surrogate; not a replacement for the solver."""
from __future__ import annotations
from functools import lru_cache
import numpy as np
from engine import HeatInput, simulate_heat

GRID = 41
FO_MIN, FO_MAX = .005, .5

def _basis(fo):
    z=(np.log(np.asarray(fo))-np.log(FO_MIN))/(np.log(FO_MAX)-np.log(FO_MIN))
    z=np.atleast_1d(z)
    centers=np.linspace(0,1,12)
    return np.column_stack((np.ones_like(z),z,np.exp(-((z[:,None]-centers[None,:])/.16)**2)))

@lru_cache(maxsize=1)
def train():
    """Fit ridge regression on solver-generated dimensionless mean and center temperatures.
    Hold out every fifth interior sample; never train on held-out targets."""
    fo=np.geomspace(FO_MIN,FO_MAX,50)
    targets=[]
    for f in fo:
        r=simulate_heat(HeatInput(n=GRID,length=1,diffusivity=.5,duration=float(f/.5),
                                  hot=1,cold=0,initial=0))
        targets.append([r["metrics"]["mean"],r["metrics"]["center"]])
    y=np.asarray(targets)
    held_out=(np.arange(len(fo))%5==2)
    x=_basis(fo[~held_out])
    reg=1e-7*np.eye(x.shape[1]); reg[0,0]=0
    coef=np.linalg.solve(x.T@x+reg,x.T@y[~held_out])
    predictions=np.clip(_basis(fo[held_out])@coef,0,1)
    errors=np.abs(predictions-y[held_out])
    return coef,{
        "train_samples":int((~held_out).sum()),"held_out_samples":int(held_out.sum()),
        "mean_normalized_mae":float(errors[:,0].mean()),
        "center_normalized_mae":float(errors[:,1].mean()),
        "mean_normalized_max_error":float(errors[:,0].max()),
        "center_normalized_max_error":float(errors[:,1].max()),
        "fo_range":[FO_MIN,FO_MAX],"grid":GRID,
        "validation":"Held-out simulator cases only; not independent experimental validation."
    }

def estimate(q: HeatInput) -> dict:
    fo=q.diffusivity*q.duration/q.length**2
    if q.n!=GRID or abs(q.initial-q.cold)>1e-9 or not FO_MIN<=fo<=FO_MAX:
        exact=simulate_heat(q)
        return {"method":"native_solver_fallback","fourier_number":fo,
                "mean":exact["metrics"]["mean"],"center":exact["metrics"]["center"],
                "reason":"Outside surrogate domain (41×41 grid, initial = right temperature, 0.005 ≤ Fo ≤ 0.5)."}
    coef,validation=train()
    pred=np.clip((_basis([fo])@coef)[0],0,1)
    span=q.hot-q.cold
    return {"method":"experimental_ridge_surrogate","fourier_number":fo,
            "mean":float(q.cold+span*pred[0]),"center":float(q.cold+span*pred[1]),
            "mean_holdout_mae_scaled":abs(span)*validation["mean_normalized_mae"],
            "center_holdout_mae_scaled":abs(span)*validation["center_normalized_mae"],
            "validation":validation,
            "caution":"Interpolated scalar estimates only; held-out error is not an uncertainty bound."}
