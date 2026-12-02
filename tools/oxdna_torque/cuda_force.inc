case CUDA_BALANCED_TORQUE: {
    const auto &t=extF.balancedtorque;
    double load=t.load+t.rate*step;
    if(t.tangent){
        int index=0;for(;index<t.n;index++) if(t.ids[index]==IND) break;
        if(index==t.n){asm("trap;");}
        double x=poss[IND].x-t.images[3*index]-t.cx,y=poss[IND].y-t.images[3*index+1]-t.cy,z=poss[IND].z-t.images[3*index+2]-t.cz;
        double tx=t.y*z-t.z*y,ty=t.z*x-t.x*z,tz=t.x*y-t.y*x;
        double radius2=tx*tx+ty*ty+tz*tz;
        if(radius2<1e-24) break;
        double rx=t.refs[3*index]-t.cx,ry=t.refs[3*index+1]-t.cy,rz=t.refs[3*index+2]-t.cz,scale;
        if(t.rotation){
            double co=cos(load),si=sin(load),dot=t.x*rx+t.y*ry+t.z*rz;
            double vx=rx*co+(t.y*rz-t.z*ry)*si+t.x*dot*(1-co)-x;
            double vy=ry*co+(t.z*rx-t.x*rz)*si+t.y*dot*(1-co)-y;
            double vz=rz*co+(t.x*ry-t.y*rx)*si+t.z*dot*(1-co)-z;
            scale=t.stiffness*(vx*tx+vy*ty+vz*tz)/radius2;
        }else{
            double denom=0;
            for(int k=0;k<t.n;k++){
                double vx=(t.maintain ? poss[t.ids[k]].x-t.images[3*k] : t.refs[3*k])-t.cx;
                double vy=(t.maintain ? poss[t.ids[k]].y-t.images[3*k+1] : t.refs[3*k+1])-t.cy;
                double vz=(t.maintain ? poss[t.ids[k]].z-t.images[3*k+2] : t.refs[3*k+2])-t.cz;
                double a=t.y*vz-t.z*vy,b=t.z*vx-t.x*vz,c=t.x*vy-t.y*vx;denom+=a*a+b*b+c*c;
            }
            if(denom<1e-20){printf("Tangential torque sites lie on axis\n");asm("trap;");}
            double a=t.y*rz-t.z*ry,b=t.z*rx-t.x*rz,c=t.x*ry-t.y*rx;
            scale=load/denom*(t.maintain ? 1. : sqrt((a*a+b*b+c*c)/radius2));
        }
        F.x+=tx*scale;F.y+=ty*scale;F.z+=tz*scale;break;
    }
    if(load==0) break;
    auto origin=poss[t.ids[0]];
    double mx=0,my=0,mz=0;
    for(int k=0;k<t.n;k++){
        auto r=box->minimum_image(origin,poss[t.ids[k]]);
        mx+=r.x;my+=r.y;mz+=r.z;
    }
    mx/=t.n;my/=t.n;mz/=t.n;
    double a=0,b=0,c=0,d=0,e=0,f=0;
    for(int k=0;k<t.n;k++){
        auto v=box->minimum_image(origin,poss[t.ids[k]]);
        double x=v.x-mx,y=v.y-my,z=v.z-mz;
        a+=y*y+z*z;b-=x*y;c-=x*z;d+=x*x+z*z;e-=y*z;f+=x*x+y*y;
    }
    double det=a*(d*f-e*e)-b*(b*f-c*e)+c*(b*e-c*d),trace=a+d+f;
    if(!isfinite(det)||det<=1e-12*trace*trace*trace){
        printf("Balanced torque: driven sites became collinear or degenerate\n");
        asm("trap;");
    }
    double wx=((d*f-e*e)*t.x+(c*e-b*f)*t.y+(b*e-c*d)*t.z)*load/det;
    double wy=((c*e-b*f)*t.x+(a*f-c*c)*t.y+(b*c-a*e)*t.z)*load/det;
    double wz=((b*e-c*d)*t.x+(b*c-a*e)*t.y+(a*d-b*b)*t.z)*load/det;
    auto v=box->minimum_image(origin,poss[IND]);
    double x=v.x-mx,y=v.y-my,z=v.z-mz;
    F.x+=wy*z-wz*y;F.y+=wz*x-wx*z;F.z+=wx*y-wy*x;
    break;
}
