// Display-only four-anchor skinning. Preserve JS double arithmetic and each
// float32 accumulation; compile without contraction/fast-math.
extern "C" void motion_bind(const double* vertices, const double* rest,
                            const int* ids, const double* distances,
                            float* weights, float* local, int n) {
    for (int j=0;j<n;j++) {
        double sum=0;
        for (int k=0;k<4;k++) {
            int q=j*4+k;
            if(ids[q]<0) continue;
            double d=distances[q]*distances[q];
            sum+=1/(d<1e-8?1e-8:d);
        }
        for (int k=0;k<4;k++) {
            int q=j*4+k, id=ids[q];
            weights[q]=0;
            for(int a=0;a<3;a++)local[q*3+a]=0;
            if(id<0)continue;
            double d=distances[q]*distances[q];
            weights[q]=(1/(d<1e-8?1e-8:d))/sum;
            int o=id*12,p=j*3;
            double dx=vertices[p]-rest[o],dy=vertices[p+1]-rest[o+1],dz=vertices[p+2]-rest[o+2];
            for(int a=0;a<3;a++)local[q*3+a]=dx*rest[o+3+a*3]+dy*rest[o+4+a*3]+dz*rest[o+5+a*3];
        }
    }
}
extern "C" void motion_deform(const double* current,const int* ids,
                              const float* weights,const float* local,float* out,int n) {
    for(int j=0;j<n;j++) {
        for(int a=0;a<3;a++)out[j*3+a]=0;
        for(int k=0;k<4;k++) {
            int q=j*4+k,o=ids[q]*12,l=q*3;
            double w=weights[q];
            if(!w)continue;
            for(int a=0;a<3;a++)out[j*3+a]=(double)out[j*3+a]+w*(current[o+a]+(double)local[l]*current[o+3+a]+(double)local[l+1]*current[o+6+a]+(double)local[l+2]*current[o+9+a]);
        }
    }
}
