"""Generate the reproducible README figure: python -m pip install matplotlib; python plot_demo.py."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from engine import HeatInput, FluidInput, simulate_heat, simulate_fluid

heat=simulate_heat(HeatInput(n=61,length=1,diffusivity=.04,duration=2,hot=100,cold=20,initial=20))
fluid=simulate_fluid(FluidInput(n=48))
h=np.array(heat["temperature"]).reshape(heat["n"],heat["n"])
u=np.array(fluid["u"]).reshape(fluid["n"],fluid["n"])
v=np.array(fluid["v"]).reshape(fluid["n"],fluid["n"])
speed=np.hypot(u,v)
cmap=LinearSegmentedColormap.from_list("physengine",["#22225f","#214c9c","#17a6a8","#7ce0c6","#f5d06b","#fa8351","#b9394d"])
plt.rcParams.update({"font.family":"DejaVu Sans","text.color":"#e7eef5","axes.labelcolor":"#a9bed0",
    "xtick.color":"#a9bed0","ytick.color":"#a9bed0","axes.edgecolor":"#42556b","axes.facecolor":"#132334",
    "figure.facecolor":"#0c1522","font.size":10})
fig=plt.figure(figsize=(13,6.5),dpi=150)
fig.text(.055,.938,"PhysEngine AI",fontsize=23,weight="bold",color="#e5f4f6")
fig.text(.055,.89,"C17 numerical solvers  /  reproducible computed fields",fontsize=12,color="#a1b7c7")
gs=fig.add_gridspec(1,2,left=.08,right=.94,bottom=.19,top=.79,wspace=.36)
ax=fig.add_subplot(gs[0,0]); im=ax.imshow(h,origin="lower",extent=[0,1,0,1],cmap=cmap,vmin=20,vmax=100,interpolation="bilinear")
ax.set_title("01  Heat diffusion",loc="left",color="#ecf4f6",fontsize=14,weight="bold",pad=12)
ax.set_xlabel("x (m)");ax.set_ylabel("y (m)"); cb=fig.colorbar(im,ax=ax,fraction=.05,pad=.045);cb.set_label("Temperature (°C)")
ax.text(0,-.24,f"61 × 61 grid  •  t = 2 s  •  mean = {heat['metrics']['mean']:.2f} °C",transform=ax.transAxes,color="#c1d7e2",fontsize=10)
ax2=fig.add_subplot(gs[0,1]);L=fluid["length"]; n=fluid["n"];xy=np.arange(n)*L/n
im2=ax2.imshow(speed,origin="lower",extent=[0,L,0,L],cmap=cmap,interpolation="bilinear",vmin=0)
ax2.quiver(xy[::4],xy[::4],u[::4,::4],v[::4,::4],color="#f2faf9",scale=13,width=.004,alpha=.9)
ax2.set_title("02  Periodic fluid vortex",loc="left",color="#ecf4f6",fontsize=14,weight="bold",pad=12)
ax2.set_xlabel("x (m)");ax2.set_ylabel("y (m)");cb=fig.colorbar(im2,ax=ax2,fraction=.05,pad=.045);cb.set_label("Speed (m/s)")
ax2.text(0,-.24,f"48 × 48 grid  •  t = 0.5 s  •  velocity RMSE = {fluid['metrics']['velocity_rmse']:.4f} m/s",transform=ax2.transAxes,color="#c1d7e2",fontsize=10)
fig.text(.055,.038,"IDEALIZED SCIENTIFIC BENCHMARKS  ·  Actual native solver output, not experimental measurements.",fontsize=9,color="#91a9bc")
fig.savefig(Path(__file__).with_name("simulation-preview.png"),facecolor=fig.get_facecolor())
plt.close(fig)
