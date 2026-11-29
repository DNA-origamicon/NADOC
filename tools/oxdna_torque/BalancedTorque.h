// NADOC balanced torque controller. Native MD only; nonconservative actuator.
#pragma once
#include "BaseForce.h"
#include "../Boxes/BaseBox.h"
#include "../Particles/BaseParticle.h"
#include <cmath>

class BalancedTorque : public BaseForce {
public:
    std::vector<int> ids;
    LR_vector axis, center;
    std::vector<LR_vector> references, images;
    int tangential_only=0, rotation_control=0, maintain=1;
    number stiffness=5;

    std::tuple<std::vector<int>, std::string> init(input_file &inp) override {
        BaseForce::init(inp);
        std::string list, direction, simulation;
        getInputString(&inp,"particles",list,1);
        getInputString(&inp,"axis",direction,1);
        getInputString(CONFIG_INFO->sim_input,"sim_type",simulation,1);
        if(simulation != "MD") throw oxDNAException("Balanced torque requires MD (nonconservative actuator)");
        ids=Utils::get_particles_from_string(CONFIG_INFO->particles(),list,"BalancedTorque");
        getInputInt(&inp,"tangential_only",&tangential_only,0);
        if(ids.empty()) throw oxDNAException("No driven sites");
        if(!tangential_only && ids.size()<3) throw oxDNAException("Balanced torque needs at least three noncollinear driven sites");
        auto parts=Utils::split(direction,',');
        if(parts.size()!=3) throw oxDNAException("Invalid balanced torque axis");
        axis=LR_vector(atof(parts[0].c_str()),atof(parts[1].c_str()),atof(parts[2].c_str()));
        if(!std::isfinite(axis.norm()) || axis.norm()<1e-20) throw oxDNAException("Invalid balanced torque axis");
        axis.normalize();
        getInputNumber(&inp,"torque",&_F0,1);
        getInputNumber(&inp,"rate",&_rate,1);
        if(tangential_only) {
            getInputInt(&inp,"rotation_control",&rotation_control,1);
            getInputInt(&inp,"maintain",&maintain,1);
            getInputNumber(&inp,"stiff",&stiffness,1);
            auto vector=[](std::string text) { auto a=Utils::split(text,',');
                if(a.size()!=3) throw oxDNAException("Invalid tangential vector");
                return LR_vector(atof(a[0].c_str()),atof(a[1].c_str()),atof(a[2].c_str())); };
            std::string text;getInputString(&inp,"center",text,1);center=vector(text);
            getInputString(&inp,"references",text,1);for(auto v:Utils::split(text,'|')) references.push_back(vector(v));
            getInputString(&inp,"images",text,1);for(auto v:Utils::split(text,'|')) images.push_back(vector(v));
            if(references.size()!=ids.size() || images.size()!=ids.size()) throw oxDNAException("Tangential reference count mismatch");
        }
        int sorting=0; getInputInt(CONFIG_INFO->sim_input,"CUDA_sort_every",&sorting,0);
        if(sorting) throw oxDNAException("Balanced torque requires CUDA_sort_every=0");
        return std::make_tuple(ids,"NADOC balanced torque v1 (updated every force evaluation)");
    }
    LR_vector force(llint step, LR_vector &pos) override {
        number load=_F0+_rate*step;
        if(tangential_only) {
            auto &particles=CONFIG_INFO->particles();
            size_t index=0;for(;index<ids.size();index++) if(particles[ids[index]]==_current_particle) break;
            if(index==ids.size()) throw oxDNAException("Tangential force particle missing");
            auto r=pos-images[index]-center, r0=references[index]-center;
            auto t=axis.cross(r);number radius=t.module();
            if(radius<1e-12) return LR_vector(0,0,0);
            if(rotation_control) {
                auto target=r0*cos(load)+axis.cross(r0)*sin(load)+axis*(axis*r0)*(1-cos(load));
                return t*(stiffness*((target-r)*t)/(radius*radius));
            }
            number denom=0;
            for(size_t k=0;k<ids.size();k++) {
                auto v=(maintain ? particles[ids[k]]->pos-images[k] : references[k])-center;
                denom+=axis.cross(v).norm();
            }
            if(denom<1e-20) throw oxDNAException("Tangential torque sites lie on axis");
            return t*(load/denom*(maintain ? 1. : axis.cross(r0).module()/radius));
        }
        if(load==0) return LR_vector(0,0,0);
        auto &particles=CONFIG_INFO->particles();
        auto origin=particles[ids[0]]->pos;
        LR_vector mean(0,0,0);
        for(int id:ids) mean+=CONFIG_INFO->box->min_image(origin,particles[id]->pos);
        mean/=ids.size();
        number a=0,b=0,c=0,d=0,e=0,f=0;
        for(int id:ids){
            auto r=CONFIG_INFO->box->min_image(origin,particles[id]->pos)-mean;
            a+=r.y*r.y+r.z*r.z;b-=r.x*r.y;c-=r.x*r.z;
            d+=r.x*r.x+r.z*r.z;e-=r.y*r.z;f+=r.x*r.x+r.y*r.y;
        }
        number det=a*(d*f-e*e)-b*(b*f-c*e)+c*(b*e-c*d),trace=a+d+f;
        if(!std::isfinite(det)||det<=1e-12*trace*trace*trace) throw oxDNAException("Balanced torque: driven sites became collinear or degenerate");
        LR_vector w((d*f-e*e)*axis.x+(c*e-b*f)*axis.y+(b*e-c*d)*axis.z,
                    (c*e-b*f)*axis.x+(a*f-c*c)*axis.y+(b*c-a*e)*axis.z,
                    (b*e-c*d)*axis.x+(b*c-a*e)*axis.y+(a*d-b*b)*axis.z);
        w*=load/det;
        auto r=CONFIG_INFO->box->min_image(origin,pos)-mean;
        return w.cross(r);
    }
    number potential(llint, LR_vector &) override { return 0.; }
};
