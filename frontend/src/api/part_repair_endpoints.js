import { expandCompactNucleotides } from '../viewer/geometry_codec.js'
import { createGeometryBaseline } from './geometry_baseline.js'
import { decodeNanoparticleAttachmentUpdate } from './nanoparticle_attachment_response.js'

/** Repair transport returns data only. The controller owns context checks and publication. */
export class RepairRequestError extends Error {
  constructor(status, detail) {
    super(typeof detail === 'string' ? detail : detail?.detail ?? detail?.message ?? `Repair request failed (${status})`)
    this.name = 'RepairRequestError'; this.status = status; this.detail = detail
  }
}

const DRAFT = '/design/features/repair-draft'
const JOBS = '/design/features/evaluation/jobs'
const MAX_RAW_BYTES = 350000, MAX_HEADER_BYTES = 8192

export function createPartRepairEndpoints({ request, rawRequest = (...args) => fetch(...args), headersFor,
  acknowledge = () => true, apply = () => {}, attachmentState = () => null, uploadTimeoutMs = 20000 }) {
  const geometryBaseline = createGeometryBaseline()
  async function json(method, path, body, { context, signal, interactive = false } = {}) {
    let failure
    const result = await request(method, path, body, { docId: context.docId, signal,
      suppressBusy: true, protectedRetry: false, skipSimulationPrepare: true,
      ...(interactive ? { interactive: true } : {}),
      onError: (status, detail) => { failure = new RepairRequestError(status, detail) } })
    if (failure) throw failure
    if (result == null) throw new RepairRequestError(0, 'Repair request was cancelled or unavailable')
    return result
  }
  const jobPath = id => `${JOBS}/${encodeURIComponent(id)}`
  return {
    async prepareGeometryBaseline(options = {}) {
      const context = options.context
      if (!context?.designId || !Number.isSafeInteger(context.revision) || geometryBaseline.capture(context)) return
      const packet = await json('GET', '/design?include_geometry=true&compact_geometry=true', undefined, options)
      if (packet.design?.id === context.designId && packet.revision === context.revision
          && (packet.design.active_loadout_id ?? null) === context.loadoutId
          && !packet.partial_geometry && !packet.geometry_delta) geometryBaseline.remember(packet, context)
    },
    inspect: options => json('GET', DRAFT, undefined, options),
    inspectInputs: (body, options) => json('POST', '/design/features/repair-inputs', body, options),
    mutate: (body, options) => json('POST', DRAFT, body, options),
    evaluate: (body, options) => json('POST', `${DRAFT}/evaluate`, body, options),
    start: (body, options) => json('POST', JOBS, body, options),
    poll: (id, options) => json('GET', jobPath(id), undefined, options),
    waitAttachment: (id, options) => json('GET', `${jobPath(id)}/attachment-completion?wait_ms=1000`, undefined,
      { ...options, interactive: true }),
    cancel: (id, options) => json('DELETE', jobPath(id), undefined, options),
    commit: (id, options) => json('POST', `${jobPath(id)}/commit`, undefined, options),
    completeAttachment: (id, options) => json('POST', `${jobPath(id)}/commit?wait_ms=1000`, undefined,
      { ...options, interactive: true }),
    compare: (id, body, options) => json('POST', `${jobPath(id)}/comparison`, body, options),
    async refreshCommitted(receipt, options = {}) {
      const context = options.context
      if (receipt?.status !== 'committed' || typeof receipt.job_id !== 'string' || !receipt.job_id
          || receipt.design_id !== context?.designId || !Number.isSafeInteger(receipt.revision)
          || receipt.revision < context.revision || receipt.revision > context.revision + 1) {
        throw new RepairRequestError(409, 'The publication receipt belongs to another design or revision')
      }
      const changed = () => new RepairRequestError(409, 'The published result changed or expired. Refresh the current design before continuing')
      if (receipt.local_update) {
        // This receipt already contains the host-published native changes. No
        // full geometry baseline, cache reconstruction or extra read is needed.
        // A late/missing baseline retains the existing guarded refresh path.
        try { return decodeNanoparticleAttachmentUpdate(receipt, context, attachmentState()) }
        catch { /* unsupported or stale local projection: read this publication */ }
      }
      // These reads stay private. In particular, ordinary getGeometry() would
      // mutate global display state before the revision/session checks below.
      const baseline = geometryBaseline.capture(context)
      const fullPath = '/design?include_geometry=true&compact_geometry=true'
      let design = await json('GET', fullPath + (baseline ? `&geometry_base_key=${baseline.key}` : ''), undefined, options)
      if (design.geometry_delta) {
        try { design = geometryBaseline.resolve(design, baseline) }
        catch { design = await json('GET', fullPath, undefined, options) }
      }
      if (design.geometry_delta) throw new RepairRequestError(422, 'A complete geometry fallback was not returned')
      if (design.design?.id !== receipt.design_id || design.revision !== receipt.revision
          || (design.design.active_loadout_id ?? null) !== context.loadoutId) throw changed()
      const projection = Object.hasOwn(design, 'nucleotides') || Object.hasOwn(design, 'nucleotides_compact') ? design
        : await json('GET', '/design/geometry', undefined, options)
      const geometry = !Object.hasOwn(projection, 'nucleotides') && projection.nucleotides_compact
        ? { ...projection, nucleotides: expandCompactNucleotides(projection.nucleotides_compact) }
        : projection
      if (!Array.isArray(geometry.nucleotides) || !Array.isArray(geometry.helix_axes) || geometry.partial_geometry) {
        throw new RepairRequestError(422, 'The published geometry response is incomplete')
      }
      // Both are read-only guards on the same published projection. Neither
      // response becomes visible until both checks and the controller pass.
      const [revision, status] = await Promise.all([
        json('GET', '/design/revision', undefined, options),
        json('GET', jobPath(receipt.job_id), undefined, options),
      ])
      if (revision.design_id !== receipt.design_id || revision.revision !== receipt.revision || !revision.has_design
          || revision.doc_id !== (context.docId ?? '__default__')) throw changed()
      if (status.job_id !== receipt.job_id || status.status !== 'committed' || status.revision !== receipt.revision
          || status.stale !== false || status.source_busy !== false) throw changed()
      geometryBaseline.remember(design, { ...context, revision: receipt.revision })
      // Allow-list render fields: this read cannot replace the checked design,
      // receipt revision or proposal summary through an unrelated geometry key.
      const { nucleotides_compact: _compact, ...decodedDesign } = design
      return { ...decodedDesign, nucleotides: geometry.nucleotides, helix_axes: geometry.helix_axes,
        ...(geometry.straight_positions_by_helix ? { straight_positions_by_helix: geometry.straight_positions_by_helix,
          straight_helix_axes: geometry.straight_helix_axes } : {}) }
    },
    inspectSource: (body, options) => json('POST', `${DRAFT}/source/inspect`, body, options),
    async uploadSource(receipt, file, { context, signal } = {}) {
      if (!file || !Number.isSafeInteger(file.size) || file.size < 1 || file.size > MAX_RAW_BYTES
          || file.size !== receipt?.source?.size_bytes) {
        throw new RepairRequestError(413, 'Choose the original source file with the exact declared byte count')
      }
      // ASCII JSON is required by the bounded HTTP header contract, including
      // Unicode authored IDs. Send the File itself: no base64 or full-buffer copy.
      const metadata = JSON.stringify(receipt).replace(/[^\x20-\x7e]/g, c => `\\u${c.charCodeAt(0).toString(16).padStart(4, '0')}`)
      if (metadata.length > MAX_HEADER_BYTES) throw new RepairRequestError(413, 'Source metadata exceeds the upload limit')
      const abort = new AbortController()
      const forward = () => abort.abort(signal.reason)
      if (signal?.aborted) forward()
      else signal?.addEventListener('abort', forward, { once: true })
      const timer = setTimeout(() => abort.abort(new DOMException('Source upload timed out', 'TimeoutError')), uploadTimeoutMs)
      try {
        const response = await rawRequest(`/api${DRAFT}/source`, { method: 'POST', signal: abort.signal,
          headers: { ...headersFor(context.docId), 'Content-Type': 'application/octet-stream',
            'X-NADOC-Repair-Source': metadata }, body: file })
        const result = await response.json()
        if (!response.ok) throw new RepairRequestError(response.status, result.detail)
        return result
      } finally {
        clearTimeout(timer); signal?.removeEventListener('abort', forward)
      }
    },
    acknowledge, apply,
  }
}
