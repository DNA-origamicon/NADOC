import { Camera } from 'three'
import { traceOutputKey } from './path_trace_output.js'

const identityCamera = new Camera()
/** Geometry/material preparation is independent of view, except pixel-sized EM
 * emitters and ion paths whose world-space radii depend on the camera. Lights are refreshed
 * separately; ambient light still participates in the environment fingerprint.
 */
export function tracePreparationKey({ scene, camera, settings, viewHeight, ignoreTraceLighting = true }) {
  let viewDependent = false
  scene.traverseVisible(object => {
    if (object.isPoints && object.userData.emSamples && object.material?.visible !== false) viewDependent = true
    if (object.userData.ionPath && !object.material?.worldUnits && object.material?.visible !== false) viewDependent = true
  })
  return traceOutputKey({ scene, camera: viewDependent ? camera : identityCamera,
    settings: { ...settings, traceProjection: camera.type }, viewHeight,
    ignoreTraceLighting })
}
