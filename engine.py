"""Bounded, typed bridge to the native C17 executable."""
from __future__ import annotations
import json
import os
from pathlib import Path
import subprocess
from typing import Any
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parent

class Request(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

class HeatInput(Request):
    n: int = Field(41, ge=8, le=96, description="Grid points on each side")
    length: float = Field(1.0, ge=.05, le=10, description="Square plate side, metres")
    diffusivity: float = Field(.02, gt=0, le=.5, description="Thermal diffusivity, m²/s")
    duration: float = Field(1.0, gt=0, le=100, description="Simulated seconds")
    hot: float = Field(100, ge=-200, le=1000, description="Left-edge temperature, °C")
    cold: float = Field(20, ge=-200, le=1000, description="Right-edge temperature, °C")
    initial: float = Field(20, ge=-200, le=1000, description="Initial interior temperature, °C")

class FluidInput(Request):
    n: int = Field(48, ge=12, le=64, description="Periodic grid points on each side")
    length: float = Field(6.283185307179586, ge=.1, le=50, description="Periodic domain side, metres")
    viscosity: float = Field(.05, gt=0, le=1, description="Kinematic viscosity, m²/s")
    duration: float = Field(.5, gt=0, le=20, description="Simulated seconds")
    amplitude: float = Field(1.0, ge=0, le=10, description="Initial vortex velocity amplitude, m/s")

class SolverError(RuntimeError):
    """An input exceeds work bounds, binary is missing, or the solver failed."""

def binary_path() -> Path:
    name = "physengine.exe" if os.name == "nt" else "physengine"
    configured = os.environ.get("PHYSENGINE_BIN")
    return Path(configured).expanduser().resolve() if configured else ROOT / name

def _run(kind: str, values: list[float | int]) -> dict[str, Any]:
    binary = binary_path()
    if not binary.is_file():
        raise SolverError("Compile the C engine first with 'python build.py'.")
    try:
        proc = subprocess.run([str(binary), kind, *(str(x) for x in values)],
            capture_output=True, text=True, timeout=25, cwd=ROOT, check=False)
    except subprocess.TimeoutExpired as exc:
        raise SolverError("Native simulation exceeded the execution budget.") from exc
    except OSError as exc:
        raise SolverError("Could not start the native simulation executable.") from exc
    if proc.returncode:
        raise SolverError(proc.stderr.strip()[:300] or "Native simulation failed.")
    try:
        result = json.loads(proc.stdout)
        if result.get("kind") != kind or result.get("n") != values[0]:
            raise ValueError("Unexpected native result")
        fields = ("temperature",) if kind == "heat" else ("u", "v", "omega")
        for key in fields:
            if len(result[key]) != result["n"] ** 2:
                raise ValueError("Unexpected field dimensions")
        return result
    except (ValueError, KeyError, TypeError) as exc:
        raise SolverError("Native simulation produced invalid data.") from exc

def simulate_heat(q: HeatInput) -> dict:
    return _run("heat", [q.n,q.length,q.diffusivity,q.duration,q.hot,q.cold,q.initial])

def simulate_fluid(q: FluidInput) -> dict:
    return _run("fluid", [q.n,q.length,q.viscosity,q.duration,q.amplitude])

def summary(result: dict) -> dict:
    """Small result for model tool calls: never send full grid arrays."""
    return {k:result[k] for k in ("kind","n","length","duration","steps","dt","metrics") if k in result}
