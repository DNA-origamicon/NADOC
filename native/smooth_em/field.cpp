// Double-precision outgoing VSH evaluation. Same recurrence/conventions as
// backend/physics/em_gpu.py. MiePy supplies coefficients and normalization.
#include <cmath>
#include <complex>
using C = std::complex<double>;
extern "C" int smooth_em_exterior(const double* xyz, int count, const double* centers,
    int particles, int L, double k, const double* coeff, const double* prefactors,
    const double* negative, double* output) {
    if(count<0||particles<1||L<1||L>12||!std::isfinite(k)||k<=0) return -1;
    const int modes=L*(L+2); const C I(0,1);
    // One thread by default: safe inside NADOC's separately bounded trajectory pool.
    for(int i=0;i<count;i++) {
        C ex=0,ey=0,ez=0;
        for(int p=0;p<particles;p++) {
            double x=xyz[3*i]-centers[3*p], y=xyz[3*i+1]-centers[3*p+1], z=xyz[3*i+2]-centers[3*p+2];
            double r=std::sqrt(x*x+y*y+z*z), c=z/r, s=std::sqrt(x*x+y*y)/r;
            if(!std::isfinite(r)||r<=0||s<1e-5) return -2; // caller handles pole convention
            double phi=std::atan2(y,x), cp=std::cos(phi), sp=std::sin(phi), t=k*r;
            double P[13][13]={}; P[0][0]=1;
            for(int m=1;m<=L;m++) P[m][m]=(2*m-1)*s*P[m-1][m-1];
            for(int m=0;m<L;m++) P[m+1][m]=(2*m+1)*c*P[m][m];
            for(int m=0;m<=L;m++)for(int n=m+2;n<=L;n++)P[n][m]=((2*n-1)*c*P[n-1][m]-(n+m-1)*P[n-2][m])/(n-m);
            C hp(std::sin(t)/t,-std::cos(t)/t),h(std::sin(t)/(t*t)-std::cos(t)/t,-std::cos(t)/(t*t)-std::sin(t)/t);
            C er=0,et=0,ep=0;
            for(int n=1;n<=L;n++) {
                C tangent=hp-double(n)*h/t;
                for(int m=-n;m<=n;m++) {
                    int a=std::abs(m),j=n*n+n+m-1; double leg=P[n][a],pi=a*leg/s;
                    double tau=(n*c*leg-(n+a)*(a<n?P[n-1][a]:0))/s;
                    if(m<0){double f=negative[n*(L+1)+a];leg*=f;pi*=-f;tau*=f;}
                    C f=C(prefactors[2*j],prefactors[2*j+1])*C(std::cos(m*phi),std::sin(m*phi));
                    int ei=2*(p*2*modes+j),bi=2*((p*2+1)*modes+j);
                    C e(coeff[ei],coeff[ei+1]),b(coeff[bi],coeff[bi+1]);
                    er+=f*e*double(n*(n+1))*leg*h/t;
                    et+=f*(e*tau*tangent+b*I*pi*h); ep+=f*(e*I*pi*tangent-b*tau*h);
                }
                C next=double(2*n+1)*h/t-hp;hp=h;h=next;
            }
            ex+=s*cp*er+c*cp*et-sp*ep;ey+=s*sp*er+c*sp*et+cp*ep;ez+=c*er-s*et;
        }
        C result[3]={ex,ey,ez};for(int a=0;a<3;a++){output[6*i+2*a]=result[a].real();output[6*i+2*a+1]=result[a].imag();}
    }
    return 0;
}
