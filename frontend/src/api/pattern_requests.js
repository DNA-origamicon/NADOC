import { createSourceBoundRequests } from './source_bound_requests.js'

/** Bind pattern publication to the document and source shown by the tool. */
export function createPatternRequests(deps) {
  const bound = createSourceBoundRequests({ ...deps, label: 'pattern', requireRevision: false })
  return { capture: bound.capture, isCurrent: bound.isCurrent, edit: bound.edit,
    async preview(body, context = bound.capture()) {
      if (!bound.isCurrent(context)) throw new Error('The part changed. Reopen the pattern tool.')
      let failure
      const result = await deps.request('POST', '/design/linear-pattern/preview', { ...body,
        expected_design_id: context.designId, expected_revision: context.revision,
      }, { docId: context.docId, protectedRetry: false, skipSimulationPrepare: true,
        onError: (_status, detail) => { failure = typeof detail === 'string' ? detail : detail?.detail },
      })
      if (!bound.isCurrent(context)) throw new Error('The part changed. Reopen the pattern tool.')
      if (!result) throw new Error(failure || 'Pattern validation failed.')
      return result
    },
    create(kind, body, context = bound.capture()) {
      if (kind !== 'linear-pattern' && kind !== 'circular-pattern') throw new Error('Unsupported pattern kind.')
      return bound.send(`/design/${kind}`, body, context)
    },
  }
}
