import { expect, it } from 'vitest'
import { createDeferredDraws } from './deferred_draws.js'

it('keeps nested asynchronous owners independent and releases idempotently', () => {
  const draws = createDeferredDraws()
  expect(draws.active()).toBe(false)
  const first = draws.defer(), second = draws.defer()
  expect(draws.active()).toBe(true)
  first(); first()
  expect(draws.active()).toBe(true)
  second()
  expect(draws.active()).toBe(false)
})
