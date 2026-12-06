import {errorDetailToMessage} from '../api/client.js'
/** Backend-owned local MP4/WebM export. After submission the tab may close: a
 *  detached NADOC worker reproduces the frozen scene headlessly and renders it. */
import {dedicatedEligibility} from './dedicated_local_video.js'

export const BACKEND_VIDEO_FORMATS = Object.freeze(['mp4', 'webm'])

export function usesBackendWorker(format) {
  return BACKEND_VIDEO_FORMATS.includes(format)
}

/** Which renderer the worker uses: the compiled native renderer when the
 *  dedicated package supports the scene, else the browser frame session. */
export function backendRenderer(args) {
  return dedicatedEligibility(args) ? 'session' : 'dedicated'
}

/** Pure: the reviewed spec, restricted to the requested frame range. */
export function backendRenderRequest(spec, {start = 0, count = null} = {}, renderer = 'session', localDevice = null) {
  const total = spec.frame_count
  if (!Number.isInteger(start) || start < 0 || start >= total) throw new Error(`Choose a first frame within 0–${total - 1}.`)
  const frames = count ?? total - start
  if (!Number.isInteger(frames) || frames < 1 || start + frames > total) throw new Error(`Choose a frame count within 1–${total - start}.`)
  return {...spec, start_frame: start, frame_count: frames, execution: 'local', renderer,
    ...(localDevice ? {local_device: localDevice} : {})}
}

export async function submitBackendVideo({args, getSpec, range, fetchImpl = fetch, localDevice = null}) {
  const spec = await getSpec()
  const body = backendRenderRequest(spec, range, backendRenderer(args), localDevice)
  const response = await fetchImpl('/api/video-jobs/local-render', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})
  const value = await response.json()
  if (!response.ok) throw new Error(errorDetailToMessage(value.detail, `Video request failed (${response.status})`))
  return value
}
