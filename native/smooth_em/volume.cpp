// Shared, allocation-free Smooth EM preparation. Rendering data only.
// Compile as native C++ or freestanding WebAssembly; all geometry math is double.
using u32 = unsigned int;
static double dot(const double* a, const double* b) { return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]; }
static void cross(const double* a, const double* b, double* c) {
    c[0]=a[1]*b[2]-a[2]*b[1]; c[1]=a[2]*b[0]-a[0]*b[2]; c[2]=a[0]*b[1]-a[1]*b[0];
}
extern "C" int smooth_em_abi() { return 1; }
// Output SoA blocks: p0..p3 (3 each), b0..b2 (4 each), values (4).
// Each block has capacity tet_count; caller owns all buffers. Negative = invalid input.
extern "C" int smooth_em_prepare(const double* xyz, const double* values, u32 point_count,
    const u32* tetra, u32 tet_count, const double* pose, double minimum, float* output) {
    if (!xyz || !values || !tetra || !pose || !output || !__builtin_isfinite(minimum)) return -1;
    for (int k=0;k<12;k++) if (!__builtin_isfinite(pose[k])) return -1;
    for (u32 i=0;i<point_count;i++) {
        if (!__builtin_isfinite(values[i]) || values[i]<0) return -1;
        for (int k=0;k<3;k++) if (!__builtin_isfinite(xyz[3*i+k])) return -1;
    }
    const double cutoff=minimum>1?minimum:1;
    u32 count=0;
    for (u32 t=0;t<tet_count;t++) {
        double p[4][3], v[4], maximum=0;
        for (int j=0;j<4;j++) {
            const u32 id=tetra[4*t+j]; if (id>=point_count) return -1;
            v[j]=values[id]; if(v[j]>maximum)maximum=v[j];
            for (int a=0;a<3;a++) p[j][a]=pose[a]+xyz[3*id]*pose[3+a]+xyz[3*id+1]*pose[6+a]+xyz[3*id+2]*pose[9+a];
        }
        if (maximum<=cutoff) continue;
        double e[3][3], co[3][3];
        for(int j=0;j<3;j++)for(int a=0;a<3;a++)e[j][a]=p[j][a]-p[3][a];
        cross(e[1],e[2],co[0]); cross(e[2],e[0],co[1]); cross(e[0],e[1],co[2]);
        double det=dot(e[0],co[0]);
        const double scale=__builtin_sqrt(dot(e[0],e[0]))*__builtin_sqrt(dot(e[1],e[1]))*__builtin_sqrt(dot(e[2],e[2]));
        if(!__builtin_isfinite(det)||__builtin_fabs(det)<=64*2.220446049250313e-16*scale)continue;
        if(det<0) {
            for(int a=0;a<3;a++){double tmp=p[0][a];p[0][a]=p[1][a];p[1][a]=tmp;}
            double tmp=v[0];v[0]=v[1];v[1]=tmp;
            // Inverse rows swap when the first two basis columns swap.
            for(int a=0;a<3;a++){double tmp=co[0][a];co[0][a]=co[1][a];co[1][a]=tmp;}
        }
        for(int j=0;j<4;j++)for(int a=0;a<3;a++)output[j*3*tet_count+3*count+a]=float(p[j][a]);
        for(int j=0;j<3;j++) {
            double plane[3]; for(int a=0;a<3;a++)plane[a]=co[j][a]/det;
            for(int a=0;a<3;a++)output[(12+4*j)*tet_count+4*count+a]=float(plane[a]);
            output[(12+4*j)*tet_count+4*count+3]=float(-dot(plane,p[3]));
        }
        for(int j=0;j<4;j++)output[24*tet_count+4*count+j]=float(v[j]);
        count++;
    }
    return int(count);
}
