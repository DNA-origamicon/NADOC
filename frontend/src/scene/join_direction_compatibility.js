/** Evaluate the native rail table against the exact axes used by the preview.
 * Direction metadata covers each complete occupied duplex span, as checked by
 * the backend. No polarity is inferred from color, lattice parity or position.
 */
export function joinDirectionCompatibility(layout, rules) {
  if (!layout || rules?.version !== 1) return {state:'checking', reason:'Waiting for native direction data.', pairs:[]}
  const {hg, sg, pairRows, w, v} = layout
  const pairs = [], unknown = []
  const order = axes => [...axes].sort((a,b)=>a.start.dot(w)-b.start.dot(w))
  for (const row of pairRows) {
    const hosts = order(hg[row.host_layer].axes), stems = order(sg[row.stem_layer].axes)
    for (let i=0; i<hosts.length; i++) {
      const h = hosts[i], s = stems[i]
      const pair = {host:h.id, stem:s.id, side:row.side}
      const high = s.end.clone().sub(s.start).dot(v) > 0
      const rails = rules.rails?.find(r=>r.side===row.side && r.stem_high===high)?.connections
      if (rails?.length !== 2 || ![h.scaffoldDirection,s.scaffoldDirection].every(d=>['FORWARD','REVERSE'].includes(d))) {
        unknown.push(pair); continue
      }
      if (rails.some(r=>(h.scaffoldDirection===r.host_direction)!==(s.scaffoldDirection===r.stem_direction))) pairs.push(pair)
    }
  }
  if (pairs.length) return {state:'incompatible', kind:'direction', reason:'The selected ends would connect scaffold to staple. Choose another face, end or rotation.', pairs}
  if (unknown.length) return {state:'unavailable', kind:'direction', reason:'Complete, unambiguous scaffold directions are required on both arms.', pairs:unknown}
  return {state:'compatible', kind:'direction', reason:'Both reciprocal 3′→5′ connections preserve strand roles. Geometry checks follow.', pairs:[]}
}
