#include "physengine.h"
#include <math.h>
#include <stdlib.h>
#include <string.h>

#define PI 3.1415926535897932384626433832795
#define IDX(y,x,n) ((y)*(n)+(x))

static int positive(double x) { return isfinite(x) && x > 0.0; }
static size_t minus(size_t i, size_t n) { return i ? i-1 : n-1; }
static size_t plus(size_t i, size_t n) { return i+1 == n ? 0 : i+1; }

const char *pe_status(PEStatus s) {
    switch(s) {
        case PE_OK: return "ok";
        case PE_INVALID: return "Invalid or non-finite simulation input";
        case PE_MEMORY: return "Unable to allocate grid";
        case PE_LIMIT: return "Simulation exceeds the work budget; reduce grid, duration or diffusivity";
        case PE_CONVERGENCE: return "Poisson solver failed to converge";
        default: return "Unknown error";
    }
}

void pe_heat_free(PEHeat *r) {
    if (r) { free(r->temperature); memset(r,0,sizeof *r); }
}
void pe_fluid_free(PEFluid *r) {
    if (r) { free(r->u); free(r->v); free(r->omega); memset(r,0,sizeof *r); }
}

static void heat_boundary(double *a, size_t n, double hot, double cold) {
    for(size_t y=0;y<n;y++) { a[IDX(y,0,n)]=hot; a[IDX(y,n-1,n)]=cold; }
    for(size_t x=1;x<n-1;x++) {
        a[IDX(0,x,n)]=a[IDX(1,x,n)];
        a[IDX(n-1,x,n)]=a[IDX(n-2,x,n)];
    }
}

PEStatus pe_heat(size_t n, double len, double alpha, double duration,
                 double hot, double cold, double initial, PEHeat *out) {
    if (!out) return PE_INVALID;
    memset(out,0,sizeof *out);
    if(n<8 || n>160 || !positive(len) || !positive(alpha) || !positive(duration) ||
       !isfinite(hot) || !isfinite(cold) || !isfinite(initial) ||
       fabs(hot)>1e6 || fabs(cold)>1e6 || fabs(initial)>1e6) return PE_INVALID;
    double dx=len/(double)(n-1), max_dt=0.225*dx*dx/alpha;
    double raw_steps=ceil(duration/max_dt);
    if(!positive(dx) || !positive(max_dt) || !isfinite(raw_steps) || raw_steps>40000 ||
       raw_steps*(double)n*(double)n>2.0e8) return PE_LIMIT;
    size_t steps=(size_t)fmax(1.0,raw_steps), total=n*n;
    double dt=duration/(double)steps, r=alpha*dt/(dx*dx);
    double *a=malloc(total*sizeof(double)), *b=malloc(total*sizeof(double));
    if(!a || !b) { free(a); free(b); return PE_MEMORY; }
    for(size_t i=0;i<total;i++) a[i]=initial;
    heat_boundary(a,n,hot,cold);
    for(size_t step=0;step<steps;step++) {
        for(size_t y=1;y<n-1;y++) for(size_t x=1;x<n-1;x++) {
            size_t i=IDX(y,x,n);
            b[i]=(1.0-4.0*r)*a[i]+r*(a[i-1]+a[i+1]+a[i-n]+a[i+n]);
        }
        heat_boundary(b,n,hot,cold);
        double *tmp=a; a=b; b=tmp;
    }
    free(b);
    double lo=a[0],hi=a[0],sum=0,err=0;
    for(size_t y=0;y<n;y++) for(size_t x=0;x<n;x++) {
        double v=a[IDX(y,x,n)];
        double exact=hot+(cold-hot)*(double)x/(double)(n-1);
        lo=fmin(lo,v); hi=fmax(hi,v); sum+=v; err+=(v-exact)*(v-exact);
    }
    *out=(PEHeat){.n=n,.steps=steps,.length=len,.duration=duration,.dt=dt,
        .temperature=a,.min_value=lo,.max_value=hi,.mean=sum/(double)total,
        .center=a[IDX(n/2,n/2,n)],.steady_rmse=sqrt(err/(double)total)};
    return PE_OK;
}

/* SPD negative periodic Laplacian on the zero-mean subspace. */
static void neg_laplacian(const double *x,double *y,size_t n,double invdx2) {
    for(size_t j=0;j<n;j++) for(size_t i=0;i<n;i++) {
        size_t k=IDX(j,i,n);
        y[k]=(4*x[k]-x[IDX(j,minus(i,n),n)]-x[IDX(j,plus(i,n),n)]-
              x[IDX(minus(j,n),i,n)]-x[IDX(plus(j,n),i,n)])*invdx2;
    }
}
static double dot(const double *x,const double *y,size_t m) {
    double sum=0; for(size_t i=0;i<m;i++) sum+=x[i]*y[i]; return sum;
}
static void zero_mean(double *x,size_t m) {
    double mean=0; for(size_t i=0;i<m;i++) mean+=x[i]; mean/=(double)m;
    for(size_t i=0;i<m;i++) x[i]-=mean;
}
static int poisson(double *psi,const double *omega,double *r,double *p,double *ap,
                   size_t n,double dx,double *residual) {
    size_t m=n*n; double invdx2=1.0/(dx*dx);
    neg_laplacian(psi,ap,n,invdx2);
    for(size_t i=0;i<m;i++) r[i]=omega[i]-ap[i];
    zero_mean(r,m); memcpy(p,r,m*sizeof(double));
    double rr=dot(r,r,m), norm=sqrt(dot(omega,omega,m));
    double tol=1e-10*fmax(norm,1.0);
    for(size_t k=0;k<2*m && sqrt(rr)>tol;k++) {
        neg_laplacian(p,ap,n,invdx2);
        double pap=dot(p,ap,m);
        if(!(pap>0.0) || !isfinite(pap)) return 0;
        double a=rr/pap;
        for(size_t i=0;i<m;i++) { psi[i]+=a*p[i]; r[i]-=a*ap[i]; }
        zero_mean(r,m);
        double next=dot(r,r,m);
        if(!isfinite(next)) return 0;
        if(sqrt(next)<=tol) { rr=next; break; }
        double beta=next/rr; rr=next;
        for(size_t i=0;i<m;i++) p[i]=r[i]+beta*p[i];
        zero_mean(p,m);
    }
    zero_mean(psi,m);
    *residual=sqrt(rr)/fmax(norm,1.0);
    return sqrt(rr)<=tol;
}
static void velocity(const double *psi,double *u,double *v,size_t n,double dx) {
    for(size_t y=0;y<n;y++) for(size_t x=0;x<n;x++) {
        size_t i=IDX(y,x,n);
        u[i]=(psi[IDX(plus(y,n),x,n)]-psi[IDX(minus(y,n),x,n)])/(2*dx);
        v[i]=-(psi[IDX(y,plus(x,n),n)]-psi[IDX(y,minus(x,n),n)])/(2*dx);
    }
}

PEStatus pe_fluid(size_t n,double len,double nu,double duration,double amplitude,PEFluid *out) {
    if (!out) return PE_INVALID;
    memset(out,0,sizeof *out);
    if(n<12 || n>64 || !positive(len) || !positive(nu) || !positive(duration) ||
       !isfinite(amplitude) || amplitude<0 || amplitude>20 || len<0.05 || len>100 ||
       nu>10 || duration>100) return PE_INVALID;
    size_t m=n*n;
    double dx=len/(double)n,k=2*PI/len, invdx=1/dx, invdx2=invdx*invdx;
    double *omega=calloc(m,sizeof(double)),*next=calloc(m,sizeof(double)),
           *psi=calloc(m,sizeof(double)),*u=calloc(m,sizeof(double)),*v=calloc(m,sizeof(double)),
           *r=calloc(m,sizeof(double)),*p=calloc(m,sizeof(double)),*ap=calloc(m,sizeof(double));
    PEStatus status=PE_OK;
    if(!omega||!next||!psi||!u||!v||!r||!p||!ap) { status=PE_MEMORY; goto done; }
    /* Analytic initial vorticity; initialize psi consistently with the discrete Laplacian. */
    double lambda=4.0*(1.0-cos(k*dx))*invdx2;
    for(size_t y=0;y<n;y++) for(size_t x=0;x<n;x++) {
        size_t i=IDX(y,x,n);
        omega[i]=2.0*k*amplitude*sin(k*x*dx)*sin(k*y*dx);
        psi[i]=omega[i]/lambda;
    }
    zero_mean(omega,m);
    double t=0,last_dt=0,poisson_residual=0;
    size_t steps=0;
    while(t<duration) {
        if(steps>=3000 || (double)steps*(double)m>8.0e6) { status=PE_LIMIT; goto done; }
        if(!poisson(psi,omega,r,p,ap,n,dx,&poisson_residual)) { status=PE_CONVERGENCE; goto done; }
        velocity(psi,u,v,n,dx);
        double maxu=0,maxv=0;
        for(size_t i=0;i<m;i++) { maxu=fmax(maxu,fabs(u[i])); maxv=fmax(maxv,fabs(v[i])); }
        /* Positive weights: conservative CFL for upwind advection + diffusion. */
        double rate=(maxu+maxv)*invdx+4.0*nu*invdx2;
        double dt=fmin(duration-t,0.70/rate);
        if(!positive(dt)||dt<1e-14) { status=PE_LIMIT; goto done; }
        for(size_t y=0;y<n;y++) for(size_t x=0;x<n;x++) {
            size_t i=IDX(y,x,n),xm=IDX(y,minus(x,n),n),xp=IDX(y,plus(x,n),n),
                   ym=IDX(minus(y,n),x,n),yp=IDX(plus(y,n),x,n);
            double o=omega[i];
            double ox=(u[i]>=0?o-omega[xm]:omega[xp]-o)*invdx;
            double oy=(v[i]>=0?o-omega[ym]:omega[yp]-o)*invdx;
            double lap=(omega[xm]+omega[xp]+omega[ym]+omega[yp]-4*o)*invdx2;
            next[i]=o+dt*(-u[i]*ox-v[i]*oy+nu*lap);
        }
        zero_mean(next,m);
        double *tmp=omega; omega=next; next=tmp;
        t+=dt; last_dt=dt; steps++;
        if(duration-t<=1e-12*duration) t=duration;
    }
    if(!poisson(psi,omega,r,p,ap,n,dx,&poisson_residual)) { status=PE_CONVERGENCE; goto done; }
    velocity(psi,u,v,n,dx);
    double energy=0,err=0,maxdiv=0,exact_amp=amplitude*exp(-2.0*nu*k*k*duration);
    for(size_t y=0;y<n;y++) for(size_t x=0;x<n;x++) {
        size_t i=IDX(y,x,n);
        double ue=exact_amp*sin(k*x*dx)*cos(k*y*dx);
        double ve=-exact_amp*cos(k*x*dx)*sin(k*y*dx);
        energy+=0.5*(u[i]*u[i]+v[i]*v[i]);
        err+=(u[i]-ue)*(u[i]-ue)+(v[i]-ve)*(v[i]-ve);
        double div=(u[IDX(y,plus(x,n),n)]-u[IDX(y,minus(x,n),n)]+
                    v[IDX(plus(y,n),x,n)]-v[IDX(minus(y,n),x,n)])/(2*dx);
        maxdiv=fmax(maxdiv,fabs(div));
    }
    *out=(PEFluid){.n=n,.steps=steps,.length=len,.duration=duration,.dt=last_dt,.viscosity=nu,
        .amplitude=amplitude,.u=u,.v=v,.omega=omega,.kinetic_energy=energy/(double)m,
        .expected_energy=0.25*exact_amp*exact_amp,.velocity_rmse=sqrt(err/(2*(double)m)),
        .divergence_linf=maxdiv,.poisson_residual=poisson_residual};
    u=NULL; v=NULL; omega=NULL;
done:
    free(omega); free(next); free(psi); free(u); free(v); free(r); free(p); free(ap);
    return status;
}
