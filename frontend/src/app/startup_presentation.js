import { initRightSidebarTabs as createRightSidebar } from '../ui/right_sidebar_tabs.js'
import { applyAppearance } from '../settings/appearance.js'
import { readPreferences } from '../settings/preferences.js'
import { initTextScaling } from '../settings/text_scaling.js'

let rightSidebar = null
let stopEarlyTextScaling = null

export function initRightSidebarTabs(options) {
  return rightSidebar ??= createRightSidebar(options)
}

// Establish the final welcome layout before showing click targets. The editor
// adopts the same right sidebar and installs its ongoing preference effects.
export function prepareWelcomePresentation() {
  applyAppearance(readPreferences())
  stopEarlyTextScaling = initTextScaling()
  initRightSidebarTabs({ document })
  document.getElementById('left-panel')?.classList.add('hidden', 'locked-hidden')
  for (const id of ['right-panel', 'right-tab-strip']) document.getElementById(id)?.classList.add('locked-inactive')
  document.getElementById('filter-view-strip')?.classList.add('locked-disabled')
  for (const id of ['menu-item-edit', 'menu-item-tools', 'menu-item-view', 'menu-item-open-editor']) {
    document.getElementById(id)?.classList.add('disabled')
  }
  for (const button of document.querySelectorAll('#left-tab-strip button')) button.disabled = true
}

export function finishWelcomePresentation() {
  stopEarlyTextScaling?.()
  stopEarlyTextScaling = null
}
