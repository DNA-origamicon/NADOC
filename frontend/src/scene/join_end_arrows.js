import * as THREE from 'three'
import { C } from './helix_renderer/palette.js'

/** Short 5′→3′ arrows outside the three protected cross-sections. */
export function addJoinEndArrows(root, helices, polarity, moving = false, joinEnd = 'end') {
  for (const h of helices) {
    const direction = polarity(h.id)
    if (!['FORWARD','REVERSE'].includes(direction)) continue
    const axis = h.end.clone().sub(h.start).normalize()
    const flow = axis.clone().multiplyScalar(direction === 'FORWARD' ? 1 : -1)
    for (const end of moving ? [joinEnd === 'end' ? 'start' : 'end'] : ['start','end']) {
      const endpoint = h[end]
      const center = endpoint.clone().addScaledVector(axis, end === 'start' ? -2.2 : 2.2)
      const origin = center.addScaledVector(flow,-1.1)
      // Private geometry: preview disposal must not dispose ArrowHelper's shared geometry.
      const arrow = new THREE.ArrowHelper(flow,origin,2.2,C.axis,.7,.5)
      arrow.line.geometry = arrow.line.geometry.clone()
      arrow.cone.geometry = arrow.cone.geometry.clone()
      arrow.name = 'join-scaffold-end-arrow'
      arrow.userData = {helixId:h.id, end, direction:flow.toArray(), scaffoldDirection:direction, from:'5′',to:'3′', moving}
      root.add(arrow)
    }
  }
}
