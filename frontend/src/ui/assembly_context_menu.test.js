import { expect, it, vi } from 'vitest'
import { initAssemblyContextMenu } from './assembly_context_menu.js'
it('places separate-tab editing immediately below context editing with distinct actions', () => {
  const onEditPart = vi.fn(), onEditInContext = vi.fn()
  const menu = initAssemblyContextMenu({ api: {}, onEditPart, onEditInContext })
  const instance = { id: 'part', name: 'Part', source: {}, representation: 'cylinders' }
  for (const separate of [false, true]) {
    menu.show(instance, 20, 30)
    const context = [...document.querySelectorAll('div')].find(el => el.textContent === 'Edit in assembly context…')
    expect(context.nextElementSibling.textContent).toBe('Edit in separate tab')
    ;(separate ? context.nextElementSibling : context).click()
  }
  expect(onEditInContext).toHaveBeenCalledExactlyOnceWith(instance)
  expect(onEditPart).toHaveBeenCalledExactlyOnceWith(instance)
  menu.hide()
})
