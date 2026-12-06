import { expect, it } from 'vitest'
import { gpuChoiceRow, gpuTimeLimit } from './cluster_gpu_choices.js'
it('renders different per-partition limits and distinguishes missing and unlimited limits', () => {
  expect(gpuTimeLimit({ maxTime: '01:00:00' })).toBe('01:00:00')
  expect(gpuTimeLimit({ maxTime: '2-00:00:00' })).toBe('2-00:00:00')
  expect(gpuTimeLimit({ maxWalltimeH: 24 })).toBe('24 h')
  expect(gpuTimeLimit({ maxTime: 'UNLIMITED' })).toBe('UNLIMITED')
  expect(gpuTimeLimit()).toBe('unknown')
  expect(gpuChoiceRow({ partition: 'interactive', maxTime: '01:00:00' })).toContain('01:00:00')
  expect(gpuChoiceRow({ partition: '<img>', maxTime: '<script>' })).not.toContain('<script>')
})
