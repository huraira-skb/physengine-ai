#include "physengine.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

#define CHECK(x) do { if(!(x)){fprintf(stderr,"FAIL %s:%d: %s\n",__FILE__,__LINE__,#x);exit(1);} }while(0)
static void heat_constant(void) {
    PEHeat h; CHECK(pe_heat(32,1,.02,.5,30,30,30,&h)==PE_OK);
    CHECK(fabs(h.mean-30)<1e-10); CHECK(fabs(h.min_value-30)<1e-10); pe_heat_free(&h);
    puts("PASS constant temperature remains constant");
}
static void heat_bounds(void) {
    PEHeat h; CHECK(pe_heat(41,1,.015,1,100,20,20,&h)==PE_OK);
    CHECK(h.min_value>=20-1e-9 && h.max_value<=100+1e-9);
    for(size_t y=0;y<h.n;y++) {CHECK(h.temperature[y*h.n]==100);CHECK(h.temperature[y*h.n+h.n-1]==20);}
    CHECK(h.mean>20 && h.mean<60); CHECK(h.dt*.015*40*40<=.2250000001);
    pe_heat_free(&h); puts("PASS fixed boundaries, maximum principle and stable step");
}
static void heat_steady(void) {
    PEHeat h; CHECK(pe_heat(31,1,1,2,100,0,0,&h)==PE_OK);
    CHECK(h.steady_rmse<0.001); printf("PASS analytical steady state RMSE %.6g C\n",h.steady_rmse);
    pe_heat_free(&h);
}
static void heat_reject(void) {
    PEHeat h; CHECK(pe_heat(0,1,.01,1,100,0,0,&h)==PE_INVALID);
    CHECK(pe_heat(32,1,-1,1,100,0,0,&h)==PE_INVALID);
    CHECK(pe_heat(160,1,20,100,100,0,0,&h)==PE_LIMIT);
    puts("PASS invalid inputs and computation budget");
}
static void vortex_zero(void) {
    PEFluid f; CHECK(pe_fluid(24,6.28318530718,.05,.2,0,&f)==PE_OK);
    CHECK(f.kinetic_energy==0 && f.divergence_linf==0); pe_fluid_free(&f);
    puts("PASS zero velocity remains zero");
}
static void vortex_benchmark(void) {
    PEFluid lo,hi; CHECK(pe_fluid(24,6.28318530718,.05,.5,1,&lo)==PE_OK);
    CHECK(pe_fluid(48,6.28318530718,.05,.5,1,&hi)==PE_OK);
    CHECK(hi.divergence_linf<1e-10); CHECK(hi.poisson_residual<1e-9);
    CHECK(hi.velocity_rmse<.025 && hi.velocity_rmse<lo.velocity_rmse);
    CHECK(hi.kinetic_energy<.25 && hi.kinetic_energy>0);
    printf("PASS Taylor-Green velocity RMSE: n=24 %.6g, n=48 %.6g; max divergence %.3g\n",
           lo.velocity_rmse,hi.velocity_rmse,hi.divergence_linf);
    pe_fluid_free(&lo); pe_fluid_free(&hi);
}
int main(void) {
    heat_constant(); heat_bounds(); heat_steady(); heat_reject(); vortex_zero(); vortex_benchmark();
    puts("6 C test groups passed"); return 0;
}
