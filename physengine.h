#ifndef PHYSENGINE_H
#define PHYSENGINE_H

#include <stddef.h>

typedef enum { PE_OK = 0, PE_INVALID = 1, PE_MEMORY = 2, PE_LIMIT = 3, PE_CONVERGENCE = 4 } PEStatus;

typedef struct {
    size_t n, steps;
    double length, duration, dt;
    double *temperature;
    double min_value, max_value, mean, center, steady_rmse;
} PEHeat;

typedef struct {
    size_t n, steps;
    double length, duration, dt, viscosity, amplitude;
    double *u, *v, *omega;
    double kinetic_energy, expected_energy, velocity_rmse, divergence_linf, poisson_residual;
} PEFluid;

/* Square plate: fixed left/right temperatures, insulated top/bottom.
   Coordinates include both boundaries. SI units: m, s, m^2/s, deg C. */
PEStatus pe_heat(size_t n, double length, double diffusivity, double duration,
                 double hot, double cold, double initial, PEHeat *out);

/* Periodic incompressible Taylor-Green vortex; cell coordinates [0,L).
   Vorticity transport (upwind advection and central diffusion), periodic
   conjugate-gradient Poisson solve, centered velocity recovery. */
PEStatus pe_fluid(size_t n, double length, double viscosity, double duration,
                  double amplitude, PEFluid *out);
void pe_heat_free(PEHeat *r);
void pe_fluid_free(PEFluid *r);
const char *pe_status(PEStatus status);
#endif
