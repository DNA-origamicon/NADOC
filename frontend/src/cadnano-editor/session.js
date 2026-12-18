import { nadocBroadcast } from '../shared/broadcast.js'
import { initEditorSession } from '../shared/editor_session.js'

export const editorSession = initEditorSession({
  broadcast: nadocBroadcast,
  parent: new URLSearchParams(location.search).get('parent'),
  // Unload the whole editor, including hotkeys, autosave and sync listeners.
  onEnd: () => location.replace('/cadnano-closed.html'),
})
