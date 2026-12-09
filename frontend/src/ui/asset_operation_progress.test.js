// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { showAssetOperationProgress } from './asset_operation_progress.js'
afterEach(() => { document.body.innerHTML = '' })
it('cancels before publication and keeps recovery visible during publication', () => {
  const cancel = vi.fn(), retry = vi.fn()
  let view = showAssetOperationProgress({ title: 'Fit nanoparticle', cancel })
  document.querySelector('button').click()
  expect(cancel).toHaveBeenCalledTimes(1)
  view = showAssetOperationProgress({ title: 'Fit nanoparticle', cancel })
  view.update('Refresh the saved result', { committing: true, refresh: retry })
  window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
  expect(document.querySelector('[role="dialog"]')).not.toBeNull()
  expect(document.querySelector('[role="status"]').textContent).toBe('Refresh the saved result')
  const buttons = [...document.querySelectorAll('button')]
  expect(buttons.find(b => b.textContent === 'Cancel').disabled).toBe(true)
  buttons.find(b => b.textContent === 'Refresh result').click()
  expect(retry).toHaveBeenCalledTimes(1)
  view.close()
  expect(document.querySelector('[role="dialog"]')).toBeNull()
  expect(cancel).toHaveBeenCalledTimes(1)
})

it('background rebuild progress leaves the rest of the app interactive', () => {
  const create = document.createElement.bind(document)
  const show = vi.fn(function () { this.open = true }), showModal = vi.fn()
  const creation = vi.spyOn(document, 'createElement').mockImplementation(tag => {
    const element = create(tag)
    if (tag === 'dialog') { element.show = show; element.showModal = showModal }
    return element
  })
  const cancel = vi.fn(), other = vi.fn()
  const button = document.createElement('button'); button.onclick = other; document.body.append(button)
  const view = showAssetOperationProgress({ title: 'Rebuilding feature', cancel, background: true })
  expect(show).toHaveBeenCalledOnce()
  expect(showModal).not.toHaveBeenCalled()
  button.click()
  expect(other).toHaveBeenCalledOnce()
  window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
  expect(cancel).not.toHaveBeenCalled()
  view.close()
  creation.mockRestore()
})
