// @vitest-environment jsdom
import { expect, it } from 'vitest'
import { scaffoldClosures } from '../design/scaffold_closures.js'
import { closureWarning } from './scaffold_closure.js'

it('keeps the count in the Brace preview and never adds a menu notification', () => {
  document.body.innerHTML = '<span id="sync-status"></span>'
  expect(closureWarning(0)).toBeNull()
  expect(closureWarning(1).textContent).toBe('⚠ 1 closed scaffold')
  expect(closureWarning(8).getAttribute('aria-label')).toMatch(/AutoScaffold.*AutoStaple.*Nick/)
  expect(document.querySelector('.scaffold-closure-warning')).toBeNull()
})

it('anchors both views to the closing bond in traversal order, excluding nicks and references', () => {
  const ring = { strand_type: 'scaffold', circular: true, domains: [
    { helix_id: 'a', start_bp: 66, direction: 'REVERSE' },
    { helix_id: 'a', end_bp: 67, direction: 'REVERSE' },
  ] }
  expect(scaffoldClosures({ strands: [
    ring, { ...ring, circular: false }, { ...ring, is_reference: true }, { ...ring, strand_type: 'staple' },
  ] })).toEqual([{ helix: 'a', direction: 'REVERSE', from: 67, to: 66 }])
  expect(scaffoldClosures(null)).toEqual([])
})
