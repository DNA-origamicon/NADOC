/** Exact nearest-four lookup. Distance ties follow original nucleotide order. */
export function surfaceMotionIndex(rest, candidates) {
  function build(ids, depth) {
    if (!ids.length) return null
    const axis = depth % 3
    ids.sort((a,b) => rest[a*12+axis] - rest[b*12+axis] || a-b)
    const middle = ids.length >> 1
    return { id: ids[middle], axis, left: build(ids.slice(0,middle),depth+1), right: build(ids.slice(middle+1),depth+1) }
  }
  const root = build([...candidates],0)
  return (vertices, p, near, dist) => {
    near.fill(-1); dist.fill(Infinity)
    function visit(node) {
      if (!node) return
      const k=node.id, o=k*12
      const dx=vertices[p]-rest[o],dy=vertices[p+1]-rest[o+1],dz=vertices[p+2]-rest[o+2]
      const d=dx*dx+dy*dy+dz*dz
      if (d < dist[3] || (d === dist[3] && k < near[3])) {
        let at=3
        while(at>0 && (d<dist[at-1] || (d===dist[at-1] && k<near[at-1]))) {
          dist[at]=dist[at-1];near[at]=near[at-1];at--
        }
        dist[at]=d;near[at]=k
      }
      const delta=vertices[p+node.axis]-rest[o+node.axis]
      visit(delta<=0?node.left:node.right)
      if(delta*delta<=dist[3]) visit(delta<=0?node.right:node.left)
    }
    visit(root)
  }
}
