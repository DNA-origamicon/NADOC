// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { initEMTabAvailability } from './em_tab_availability.js'
import { createMockStore } from '../test-helpers/mock_store.js'

let feature
const particle = { id: 'np', kind: 'quantum_dot', visible: false }
const part = nanoparticles => ({ id: 'part', nanoparticles })
const inline = nanoparticles => ({ id: 'instance', source: { type: 'inline', design: part(nanoparticles) } })
afterEach(() => { feature?.dispose(); document.body.innerHTML = ''; localStorage.clear() })
function setup(state, api = {}) {
 document.body.innerHTML = '<div id="right-tab-strip"><button data-tab="em" hidden>EM Analysis</button></div>'
 const store = createMockStore(state), rightSidebar = { setEMAvailable: vi.fn(value => { document.querySelector('[data-tab="em"]').hidden = !value }) }
 feature = initEMTabAvailability({store, rightSidebar, api})
 return {store, rightSidebar}
}
it('points out the first particle addition, dismisses with OK, and hides after the last removal', () => {
 const {store,rightSidebar} = setup({currentDesign:part([])})
 expect(rightSidebar.setEMAvailable).toHaveBeenLastCalledWith(false)
 store.setState({currentDesign:part([particle])})
 expect(rightSidebar.setEMAvailable).toHaveBeenLastCalledWith(true)
 const popup = document.querySelector('.em-tab-intro')
 expect(popup.getAttribute('role')).toBe('dialog')
 expect(popup.textContent).toContain('EM Analysis')
 popup.querySelector('button').click()
 expect(document.querySelector('.em-tab-intro')).toBeNull()
 store.setState({currentDesign:part([])})
 expect(rightSidebar.setEMAvailable).toHaveBeenLastCalledWith(false)
 store.setState({currentDesign:part([particle])})
 expect(document.querySelector('.em-tab-intro')).toBeNull()
})
it('shows the tab without an addition popup when opening a populated document', () => {
 const {store,rightSidebar} = setup({currentDesign:part([particle])})
 expect(rightSidebar.setEMAvailable).toHaveBeenLastCalledWith(true)
 expect(document.querySelector('.em-tab-intro')).toBeNull()
 store.setState({currentDesign:{id:'other',nanoparticles:[particle]}})
 expect(document.querySelector('.em-tab-intro')).toBeNull()
})
it('removes an undismissed callout on removal or document switch', () => {
 const {store} = setup({currentDesign:part([])})
 store.setState({currentDesign:part([particle])})
 store.setState({currentDesign:part([])})
 expect(document.querySelector('.em-tab-intro')).toBeNull()
 store.setState({currentDesign:part([particle])})
 expect(document.querySelector('.em-tab-intro')).not.toBeNull()
 store.setState({currentDesign:{id:'other',nanoparticles:[]}})
 expect(document.querySelector('.em-tab-intro')).toBeNull()
})
it('keeps EM available in empty, loading and populated assemblies', () => {
 const assembly = instances => ({id:'assembly',instances})
 const {store,rightSidebar} = setup({assemblyActive:true,currentAssembly:assembly([])})
 expect(rightSidebar.setEMAvailable).toHaveBeenLastCalledWith(true)
 for (const instances of [[{id:'loading',source:{type:'file'}}], [inline([particle])], []]) {
  store.setState({currentAssembly:assembly(instances)})
  expect(rightSidebar.setEMAvailable).toHaveBeenLastCalledWith(true)
 }
 expect(document.querySelector('.em-tab-intro')).toBeNull()
 store.setState({assemblyActive:false,currentDesign:part([])})
 expect(rightSidebar.setEMAvailable).toHaveBeenLastCalledWith(false)
})
it('does not fetch assembly sources for tab visibility and removes listeners on disposal', () => {
 const api={getInstanceDesign:vi.fn()}
 const {store,rightSidebar}=setup({assemblyActive:true,currentAssembly:{id:'assembly',instances:[{id:'file',source:{type:'file'}}]}},api)
 expect(api.getInstanceDesign).not.toHaveBeenCalled()
 expect(rightSidebar.setEMAvailable).toHaveBeenLastCalledWith(true)
 feature.dispose(); rightSidebar.setEMAvailable.mockClear()
 store.setState({currentAssembly:{id:'assembly',instances:[]}})
 expect(rightSidebar.setEMAvailable).not.toHaveBeenCalled()
})
