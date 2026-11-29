#include "../../Forces/BalancedTorque.h"
#define CUDA_BALANCED_TORQUE 29
struct balanced_torque {
    int type, n;
    int *ids;
    double x,y,z,load,rate;
    int tangent, rotation, maintain;
    double cx,cy,cz,stiffness;
    double *refs, *images;
};
void init_BalancedTorque_from_CPU(balanced_torque *gpu, BalancedTorque *cpu, bool first_time) {
    gpu->type=CUDA_BALANCED_TORQUE;gpu->n=cpu->ids.size();
    gpu->x=cpu->axis.x;gpu->y=cpu->axis.y;gpu->z=cpu->axis.z;
    gpu->load=cpu->_F0;gpu->rate=cpu->_rate;
    gpu->tangent=cpu->tangential_only;gpu->rotation=cpu->rotation_control;gpu->maintain=cpu->maintain;
    gpu->cx=cpu->center.x;gpu->cy=cpu->center.y;gpu->cz=cpu->center.z;gpu->stiffness=cpu->stiffness;
    if(cpu->tangential_only){
        std::vector<double> refs,images;
        for(auto v:cpu->references){refs.push_back(v.x);refs.push_back(v.y);refs.push_back(v.z);}
        for(auto v:cpu->images){images.push_back(v.x);images.push_back(v.y);images.push_back(v.z);}
        if(first_time){CUDA_SAFE_CALL(GpuUtils::LR_cudaMalloc<double>(&gpu->refs,sizeof(double)*3*gpu->n));CUDA_SAFE_CALL(GpuUtils::LR_cudaMalloc<double>(&gpu->images,sizeof(double)*3*gpu->n));}
        CUDA_SAFE_CALL(cudaMemcpy(gpu->refs,refs.data(),sizeof(double)*3*gpu->n,cudaMemcpyHostToDevice));
        CUDA_SAFE_CALL(cudaMemcpy(gpu->images,images.data(),sizeof(double)*3*gpu->n,cudaMemcpyHostToDevice));
    }
    if(first_time) CUDA_SAFE_CALL(GpuUtils::LR_cudaMalloc<int>(&gpu->ids,sizeof(int)*gpu->n));
    CUDA_SAFE_CALL(cudaMemcpy(gpu->ids,cpu->ids.data(),sizeof(int)*gpu->n,cudaMemcpyHostToDevice));
}
