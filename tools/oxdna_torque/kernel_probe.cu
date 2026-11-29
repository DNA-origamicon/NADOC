// Directly execute the production external-force CUDA kernel (no MD inference).
#include <string>
#include "CUDA/Backends/MD_CUDABackend.h"
#include "CUDA/Forces/forces_defs.cuh"
#include "CUDA/Backends/CUDA_MD.cuh"
#include <iostream>
#include <iomanip>
int main(int argc, char **argv){
    int n;double load,x,y,z,side;std::cin>>n>>load>>x>>y>>z>>side;
    std::vector<c_number4> pos(n),force(n),torque(n);
    std::vector<GPU_quat> orientations(n);
    std::vector<int> ids(n);std::vector<CUDA_trap> traps(n);
    for(int i=0;i<n;i++){std::cin>>pos[i].x>>pos[i].y>>pos[i].z;ids[i]=i;orientations[i]={0,0,0,1};}
    int rotation=0,maintain=1;double cx=0,cy=0,cz=0,stiff=5;
    std::vector<double> refs(3*n),images(3*n);double *dr=nullptr,*dm=nullptr;
    bool tangent=argc>1 && std::string(argv[1])=="--tangent";
    if(tangent){
        std::cin>>rotation>>maintain>>cx>>cy>>cz>>stiff;
        for(auto &v:refs)std::cin>>v;for(auto &v:images)std::cin>>v;
        cudaMalloc(&dr,3*n*sizeof(double));cudaMalloc(&dm,3*n*sizeof(double));
        cudaMemcpy(dr,refs.data(),3*n*sizeof(double),cudaMemcpyHostToDevice);cudaMemcpy(dm,images.data(),3*n*sizeof(double),cudaMemcpyHostToDevice);
    }
    c_number4 *dp,*df,*dt;GPU_quat *dq;CUDA_trap *de;int *di;CUDABox *db;
    cudaMalloc(&dp,n*sizeof(*dp));cudaMalloc(&df,n*sizeof(*df));cudaMalloc(&dt,n*sizeof(*dt));
    cudaMalloc(&dq,n*sizeof(*dq));cudaMalloc(&de,n*sizeof(*de));cudaMalloc(&di,n*sizeof(*di));cudaMalloc(&db,sizeof(*db));
    cudaMemcpy(di,ids.data(),n*sizeof(int),cudaMemcpyHostToDevice);
    for(auto &t:traps){t.balancedtorque={CUDA_BALANCED_TORQUE,n,di,x,y,z,load,0,int(tangent),rotation,maintain,cx,cy,cz,stiff,dr,dm};}
    CUDABox box;box.change_sides(side,side,side);
    cudaMemcpy(db,&box,sizeof(box),cudaMemcpyHostToDevice);
    cudaMemcpy(dp,pos.data(),n*sizeof(*dp),cudaMemcpyHostToDevice);
    cudaMemcpy(dq,orientations.data(),n*sizeof(*dq),cudaMemcpyHostToDevice);
    cudaMemcpy(de,traps.data(),n*sizeof(*de),cudaMemcpyHostToDevice);
    cudaMemcpyToSymbol(MD_N,&n,sizeof(int));
    set_external_forces<<<1,128>>>(dp,dq,de,df,dt,0,1,db);
    if(cudaDeviceSynchronize()!=cudaSuccess)return 2;
    cudaMemcpy(force.data(),df,n*sizeof(*df),cudaMemcpyDeviceToHost);
    for(auto f:force)std::cout<<std::setprecision(15)<<f.x<<" "<<f.y<<" "<<f.z<<"\n";
    cudaFree(dr);cudaFree(dm);
    cudaFree(dp);cudaFree(df);cudaFree(dt);cudaFree(dq);cudaFree(de);cudaFree(di);cudaFree(db);
}
