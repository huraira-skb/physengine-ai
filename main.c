#include "physengine.h"
#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int number(const char *s,double *v) {
    char *end; errno=0; *v=strtod(s,&end);
    return s!=end && *end=='\0' && errno==0 && isfinite(*v);
}
static void field(const char *key,const double *a,size_t m) {
    printf(",\"%s\":[",key);
    for(size_t i=0;i<m;i++) printf("%s%.9g",i?",":"",a[i]);
    putchar(']');
}
static int usage(void) {
    fprintf(stderr,"Usage:\n  physengine heat n length diffusivity duration hot cold initial\n"
        "  physengine fluid n length viscosity duration amplitude\n");
    return 2;
}
int main(int argc,char **argv) {
    double vals[7]; if(argc<2) return usage();
    int heat=strcmp(argv[1],"heat")==0,fluid=strcmp(argv[1],"fluid")==0;
    if((!heat&&!fluid)||(heat&&argc!=9)||(fluid&&argc!=7)) return usage();
    for(int i=2;i<argc;i++) if(!number(argv[i],&vals[i-2])) return usage();
    if(vals[0]<0||vals[0]>160||floor(vals[0])!=vals[0]) return usage();
    size_t n=(size_t)vals[0]; PEStatus st;
    if(heat) {
        PEHeat h; st=pe_heat(n,vals[1],vals[2],vals[3],vals[4],vals[5],vals[6],&h);
        if(st!=PE_OK) { fprintf(stderr,"%s\n",pe_status(st)); return (int)st; }
        printf("{\"kind\":\"heat\",\"n\":%zu,\"length\":%.9g,\"duration\":%.9g,\"steps\":%zu,\"dt\":%.9g,"
               "\"metrics\":{\"min\":%.9g,\"max\":%.9g,\"mean\":%.9g,\"center\":%.9g,\"steady_rmse\":%.9g}",
               h.n,h.length,h.duration,h.steps,h.dt,h.min_value,h.max_value,h.mean,h.center,h.steady_rmse);
        field("temperature",h.temperature,n*n); puts("}"); pe_heat_free(&h);
    } else {
        PEFluid f; st=pe_fluid(n,vals[1],vals[2],vals[3],vals[4],&f);
        if(st!=PE_OK) { fprintf(stderr,"%s\n",pe_status(st)); return (int)st; }
        printf("{\"kind\":\"fluid\",\"n\":%zu,\"length\":%.9g,\"duration\":%.9g,\"steps\":%zu,\"dt\":%.9g,"
               "\"metrics\":{\"kinetic_energy\":%.9g,\"expected_energy\":%.9g,\"velocity_rmse\":%.9g,"
               "\"divergence_linf\":%.9g,\"poisson_residual\":%.9g}",f.n,f.length,f.duration,f.steps,
               f.dt,f.kinetic_energy,f.expected_energy,f.velocity_rmse,f.divergence_linf,f.poisson_residual);
        field("u",f.u,n*n); field("v",f.v,n*n); field("omega",f.omega,n*n); puts("}"); pe_fluid_free(&f);
    }
    return 0;
}
