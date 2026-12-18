import { squareCellWorldPos, honeycombCellWorldPos } from '../scene/slice_plane/lattice_math.js'
import { phaseAngleRange, phaseRange, validPhaseAngle } from './join_angle.js'

// Both Join calls use the painted brace as their stem. Its local XY frame
// preserves the honeycomb stagger and holes regardless of the moving pose.
export function braceAngleLimit(host, site, cells, i, length, check) {
  const depth = site.corner_depth ?? check?.corner_depth
  if (!depth || !cells.length) return { range: phaseRange, locationError: false }

  const face = i ? 'end' : 'start'
  const project = host.lattice_type === 'HONEYCOMB' ? honeycombCellWorldPos : squareCellWorldPos
  const returns = !length || length === check?.stock_bp ? check?.last_returns : null
  const axes = cells.map(([row, col], j) => ({
    helix_id: String(j),
    start: project(row, col, 'XY', 0).toArray(),
    last_returns: returns && { [face]: returns[j] },
  }))
  const stem = {
    cluster_id: 'brace-stock',
    min_bp: 0,
    max_bp: (length ?? check?.stock_bp ?? Number.MAX_SAFE_INTEGER) - 1,
    display_frame: { row: [0, 1, 0], axis: [0, 0, 1], axes },
  }
  const params = {
    corner_depth: depth,
    azimuth_deg: site.azimuth_deg,
    attachment_bp: site.attachment_bp,
    autoRoll: site.quarter_turns == null,
    // The moving-only control describes the inverse of the far Join.
    quarter_turns: i ? (4 - (site.quarter_turns ?? 0)) % 4 : site.quarter_turns,
  }
  const limits = (arm) =>
    phaseAngleRange([arm, stem], { cluster_id: stem.cluster_id, face_id: face }, params, {
      cluster_id: site.cluster_id,
      face_id: site.side_face,
    })
  const range = limits(host)
  // Isolate failures caused by the station from short stock and bad angles.
  const angle = site.angle_deg
  const locationError =
    validPhaseAngle(angle) &&
    !validPhaseAngle(angle, range) &&
    validPhaseAngle(angle, limits({ ...host, min_bp: -Number.MAX_SAFE_INTEGER, max_bp: Number.MAX_SAFE_INTEGER }))
  return { range, locationError }
}
