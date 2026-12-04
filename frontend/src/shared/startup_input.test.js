import { expect, it, vi } from 'vitest'
import { bufferStartupInput } from './startup_input.js'
it('retains the first shortcut before welcome exists and replays it once', () => {
  const release = bufferStartupInput()
  const received = vi.fn()
  document.addEventListener('keydown', received)
  try {
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', ctrlKey: true }))
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'n', ctrlKey: true }))
    expect(received).not.toHaveBeenCalled()
    release(); release()
    expect(received).toHaveBeenCalledOnce()
    expect(received.mock.calls[0][0]).toMatchObject({ key: 'k', ctrlKey: true })
  } finally { release(); document.removeEventListener('keydown', received) }
})
it('replays an early menu click after its handler is installed', () => {
  document.body.innerHTML = '<div id="menu-bar"><button class="dropdown-item">New</button></div>'
  const button = document.querySelector('button')
  const release = bufferStartupInput()
  button.click()
  const clicked = vi.fn()
  button.addEventListener('click', clicked)
  release()
  expect(clicked).toHaveBeenCalledOnce()
  document.body.replaceChildren()
})
