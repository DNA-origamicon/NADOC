import { editorSession } from './session.js'

editorSession.ready().then(active => {
  if (active) return import('./main.js')
})
