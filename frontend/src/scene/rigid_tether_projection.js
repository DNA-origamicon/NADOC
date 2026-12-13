import { Vector3, Quaternion } from 'three'

// Simultaneous distance/joint projection avoids the slow convergence of
// alternating a short covalent bond with a long rigid duplex and a graft joint.
export function createRigidTetherProjector(links, weights, angular) {
  const edges=links.filter(e=>e.rigid), axes=[new Vector3(1,0,0),new Vector3(0,1,0),new Vector3(0,0,1)]
  const mobility=weights.flatMap((w,i)=>[w,w,w,angular[i],angular[i],angular[i]])
  const solve=(a,b)=>{
    for(let i=0;i<b.length;i++) {
      let pivot=i
      for(let j=i+1;j<b.length;j++) if(Math.abs(a[j][i])>Math.abs(a[pivot][i]))pivot=j
      ;[a[i],a[pivot]]=[a[pivot],a[i]];[b[i],b[pivot]]=[b[pivot],b[i]]
      if(Math.abs(a[i][i])<1e-20)return null
      for(let j=i+1;j<b.length;j++) {
        const ratio=a[j][i]/a[i][i]
        for(let k=i+1;k<b.length;k++)a[j][k]-=ratio*a[i][k]
        b[j]-=ratio*b[i]
      }
    }
    const x=Array(b.length).fill(0)
    for(let i=b.length-1;i>=0;i--) {
      let value=b[i]
      for(let j=i+1;j<b.length;j++)value-=a[i][j]*x[j]
      x[i]=value/a[i][i]
    }
    return x
  }
  return poses=>{
    if(!edges.length)return
    const rows=[]
    for(const e of edges) {
      const ra=e.pa.clone().applyQuaternion(poses[e.a].quat),rb=e.pb.clone().applyQuaternion(poses[e.b].quat)
      const delta=ra.clone().add(poses[e.a].pos).sub(rb).sub(poses[e.b].pos)
      const distance=delta.length()
      const directions=e.limit===0?axes:[distance>1e-12?delta.clone().multiplyScalar(1/distance):axes[0]]
      for(let c=0;c<directions.length;c++) {
        const n=directions[c],gradient=Array(mobility.length).fill(0)
        const ga=ra.clone().cross(n),gb=rb.clone().cross(n)
        for(let k=0;k<3;k++) {
          gradient[6*e.a+k]+=n.getComponent(k);gradient[6*e.b+k]-=n.getComponent(k)
          gradient[6*e.a+3+k]+=ga.getComponent(k);gradient[6*e.b+3+k]-=gb.getComponent(k)
        }
        rows.push({gradient,error:e.limit===0?delta.getComponent(c):distance-e.limit})
      }
    }
    const matrix=rows.map((r,i)=>rows.map((s,j)=>r.gradient.reduce((v,g,k)=>v+g*mobility[k]*s.gradient[k],i===j?1e-12:0)))
    const multipliers=solve(matrix,rows.map(r=>-r.error))
    if(!multipliers)return
    const dx=mobility.map((w,k)=>w*rows.reduce((v,r,i)=>v+r.gradient[k]*multipliers[i],0))
    for(let i=0;i<poses.length;i++) {
      if(!weights[i])continue
      poses[i].pos.add(new Vector3(...dx.slice(6*i,6*i+3)))
      const turn=new Vector3(...dx.slice(6*i+3,6*i+6)),angle=turn.length()
      if(angle>1e-14)poses[i].quat.premultiply(new Quaternion().setFromAxisAngle(turn.multiplyScalar(1/angle),Math.min(.15,angle))).normalize()
    }
  }
}
