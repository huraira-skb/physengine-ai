# PhysEngine AI

A local computational physics workbench with **native C17 solvers**, a Python API, an experimental simulator-trained surrogate and an optional bounded LLM agent. Built as an AI-assisted learning and scientific computing project.

![Computed heat diffusion and Taylor-Green vortex fields](simulation-preview.png)

## What the engine actually does

- **Heat transfer**: transient two-dimensional diffusion on a square plate. Fixed left and right temperatures, insulated top/bottom, adjustable grid, dimensions, diffusivity and time.
- **Fluid dynamics**: periodic incompressible Taylor-Green vortex, solved using vorticity-streamfunction transport. A periodic Poisson solver recovers velocity; results are checked against the analytical decaying vortex.
- **AI surrogate**: ridge regression with radial basis functions, trained on native simulation samples. Predicts scalar mean and center temperatures within a narrow validated interpolation domain. Unsupported inputs fall back to the C solver.
- **AI agent**: optional OpenAI-compatible tool-calling integration that can invoke only the typed simulation and surrogate tools, with a two-call budget. No shell, arbitrary filesystem or network tools. No account or API key is needed for core solvers.
- **Dashboard**: computed heatmaps, velocity arrows, scientific metrics, JSON export, model diagnostics and optional assistant. Runs locally via FastAPI.

This is an educational research prototype, **not industrial CFD, a general-purpose CAD solver, or certified engineering software**.

## Quick start (VS Code)

Requirements: Python 3.10+, GCC or Clang supporting C17, and Git. The compiler must be on PATH. On Windows, use a GCC-compatible toolchain (such as MSYS2/MinGW-w64); verify with `gcc --version`. Make is optional because the portable Python build runner works on Windows, Linux and macOS.

```sh
git clone https://github.com/huraira-skb/physengine-ai.git
cd physengine-ai
python -m venv .venv
```

Activate the environment:

- Windows PowerShell: `.venv\Scripts\Activate.ps1`
- macOS/Linux: `source .venv/bin/activate`

Then:

```sh
python -m pip install -r requirements.txt
python build.py
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** for the dashboard, or **http://127.0.0.1:8000/docs** for Swagger UI. Bind to loopback; this prototype has no authentication, multi-user safeguards or production hosting configuration.

In VS Code, open `physengine.code-workspace` (File → Open Workspace from File), install the recommended Python and C/C++ extensions, select the `.venv` Python interpreter, and use **Terminal → Run Task**:

| VS Code task | What it does |
|---|---|
| Build C engine | Compiles native source |
| Run all tests | Builds and runs native scientific tests and API tests |
| Start dashboard | Builds the engine and starts the local server |
| Debug local dashboard | Start via Run and Debug |

The C solver also works directly, without installing Python packages:

```sh
gcc -O2 -std=c17 -Wall -Wextra main.c physengine.c -lm -o physengine
./physengine heat 41 1 0.02 1 100 20 20
./physengine fluid 48 6.283185307 0.05 0.5 1
```

On Windows substitute `physengine.exe` and use `.\physengine.exe`. Output is JSON containing the computed grid and metrics. CMake users can run `cmake -S . -B build && cmake --build build`; set `PHYSENGINE_BIN` to the executable if it is not beside app.py.

## Architecture

```text
Local dashboard or CLI
        |
FastAPI + Pydantic (typed, bounded parameters)
        |
        +-- native C17 executable
        |       +-- heat: explicit finite differences / CFL bound
        |       +-- fluid: vorticity transport / CG Poisson solve
        |
        +-- NumPy scalar surrogate (learns from C results)
        |       +-- native fallback outside supported domain
        |
        +-- optional LLM tool-calling assistant
                +-- at most two typed calls
                +-- scalar summaries only
```

## Scientific methods

**Heat** solves ∂T/∂t = α∇²T on a uniform square grid. The explicit finite difference update uses \(r=\alpha\,\Delta t/\Delta x^2\) with r ≤ 0.225 < 0.25. Left/right boundaries are Dirichlet, top/bottom use an adjacent-cell zero-gradient condition. The analytical steady solution is linear in x. The dashboard reports distance from that steady solution; a transient solution is not expected to equal it.

**Fluid** solves 2D incompressible vorticity transport ∂ω/∂t + u·∇ω = ν∇²ω on a periodic square. First-order upwind convection, second-order centered diffusion, periodic conjugate-gradient Poisson solve for streamfunction, and centered velocity derivatives yield a divergence-free discrete field. Adaptive time steps constrain advection plus diffusion. Validation uses the analytical Taylor-Green velocity decay. This is a deliberately narrow benchmark, not a general geometry solver.

**Surrogate** learns normalized mean and center temperatures as a function of Fourier number Fo = αt/L². It uses 40 training samples and 10 held-out simulator samples. The valid domain is a 41×41 grid, initial interior equal to the right boundary temperature and 0.005 ≤ Fo ≤ 0.5. Scaling follows the linear model. Held-out prediction errors are *not* experimental uncertainty bounds. The exact C solver is used outside this supported domain.

## Reproducible validation

The following results were measured by running the code; not estimated or invented. Numerical values may vary slightly with compiler and platform.

| Validation | Observed result |
|---|---:|
| C test groups | 6 passed |
| Python API/agent tests | 9 passed |
| Analytical heat steady state RMSE, 31×31 | 1.18 × 10⁻⁷ °C |
| Taylor-Green velocity RMSE, 24×24 | 0.023419 m/s |
| Taylor-Green velocity RMSE, 48×48 | 0.011429 m/s |
| 48×48 maximum discrete divergence | 8.48 × 10⁻¹⁶ s⁻¹ |
| Mean-temperature surrogate normalized MAE, 10 held-out cases | 4.00 × 10⁻⁶ |
| Center-temperature surrogate normalized MAE, 10 held-out cases | 4.81 × 10⁻⁶ |

The improvement in vortex error as the grid is refined is evidence of convergence on this specific benchmark. The surrogate errors compare its predictions with the simulator only.

```sh
python build.py --test
python benchmark.py
# Optional: regenerate the preview using actual computed fields
python -m pip install matplotlib
python plot_demo.py
```

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/status` | C binary / optional model health |
| POST | `/api/heat` | Temperature grid and metrics |
| POST | `/api/fluid` | Velocity and vorticity grids with analytical diagnostics |
| POST | `/api/surrogate` | Experimental scalar prediction or native fallback |
| POST | `/api/agent` | Optional model-guided simulation with bounded tools |

Example: send JSON `{"n":41,"length":1,"diffusivity":0.02,"duration":1,"hot":100,"cold":20,"initial":20}` to `/api/heat`. The engine validates inputs and rejects simulations that exceed the computation budget.

## Optional AI agent

The core dashboard and surrogate run without a model endpoint. To enable the agent, choose an OpenAI-compatible endpoint you are authorized to use and set its base URL (including the version prefix, such as `/v1`) and model name before starting the server.

PowerShell:

```powershell
$env:PHYSENGINE_LLM_BASE_URL = "http://localhost:11434/v1"
$env:PHYSENGINE_LLM_MODEL = "YOUR_INSTALLED_TOOL_CALLING_MODEL"
# Only if your selected endpoint requires an API key:
# $env:PHYSENGINE_LLM_API_KEY = "YOUR_KEY"
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

On macOS/Linux use `export PHYSENGINE_LLM_BASE_URL=...` and `export PHYSENGINE_LLM_MODEL=...`. The local example requires a separately running, compatible model server. Use an HTTPS hosted endpoint if wanted. Only your prompt and scalar simulation summaries are sent to that chosen endpoint; the API key is read from the environment and is never printed or sent in a tool result. Local inference may require significant memory. Do not commit credentials. Live provider compatibility is **not** claimed; tool dispatch, error handling and budgets are tested using a mock completion.

## Project structure

```text
physengine-ai/
├── physengine.h             # C public API, result ownership and units
├── physengine.c             # Native numerical solvers and CG Poisson solver
├── main.c                   # Standalone native JSON CLI
├── test_engine.c            # Analytical and stability checks
├── Makefile / CMakeLists.txt # Native build options
├── build.py                 # Cross-platform GCC/Clang build and test runner
├── engine.py                # Typed Python bridge and bounded subprocess
├── surrogate.py             # RBF ridge surrogate and fallback
├── agent.py                 # Optional scoped LLM tools
├── app.py                   # FastAPI service
├── index.html               # Browser visualization (no frontend dependencies)
├── test_api.py              # API and mocked agent tests
├── benchmark.py             # Repeatable numerical metrics and local timing
├── plot_demo.py             # Regenerate scientific result figure
├── simulation-preview.png   # Actual C solver output visualization
├── requirements.txt         # Python dependencies
└── physengine.code-workspace # VS Code configuration
```

## Skills and tools demonstrated

| Area | Project technologies |
|---|---|
| Systems programming | C17, memory management, typed interfaces, numerical loops |
| Computational physics | Heat diffusion, incompressible flow, boundary conditions, stability, analytical verification |
| AI engineering | Typed tool schemas, bounded tool calling, explicit optional model integration, output grounding |
| Surrogate modelling | NumPy, ridge regression, domain guards, held-out evaluation |
| Application engineering | Python, FastAPI, Pydantic, HTTP/JSON, HTML/CSS/JS dashboard (AI-assisted) |
| Developer tooling | GCC/Clang, Make, CMake, VS Code tasks, Git, unittest |

The technologies listed here describe the repository, not a claim of individual proficiency in every one of them.

## Limitations and roadmap

Potential future uses include educational laboratories and early engineering design exploration. General airflow around objects, turbulent flows, arbitrary geometries, multiphysics, material interfaces, real-world calibration, uncertainty quantification, GPU acceleration and certified engineering validation are **not implemented**. The next scientific milestone is a validated non-periodic cavity-flow case and refinement-error analysis. Real engineering decisions require verified solvers, appropriate boundary conditions, experimental validation and qualified review.

Project author: Abu Huraira • [GitHub profile](https://github.com/huraira-skb)
