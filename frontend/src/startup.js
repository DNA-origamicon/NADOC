import { bufferStartupInput } from './shared/startup_input.js'
import { docHeaders } from './shared/doc_id.js'
import { isDirectEditorStart } from './shared/startup_route.js'

const replayStartupInput = bufferStartupInput()
let editorPromise, welcomeModule
const loadEditor = () => editorPromise ??= import('./main.js').then(module => module.editorReady)
  .finally(() => { welcomeModule?.finishWelcomeStartup(); replayStartupInput() })

if (isDirectEditorStart(location.search)) {
  document.getElementById('welcome-screen')?.classList.add('hidden')
  void loadEditor()
} else {
  // Start the authoritative scan while the small library UI module loads.
  const files = fetch('/api/library/files', { headers: docHeaders(), signal: AbortSignal.timeout(30000) })
    .then(response => {
      if (!response.ok) throw new Error(`Workspace request failed (${response.status})`)
      return response.json()
    })
  void files.catch(() => {}) // The panel reports failure after it mounts.
  if (import.meta.env.DEV) {
    // Fetch without executing: welcome still mounts before editor initialization.
    const hint = document.createElement('link')
    hint.rel = 'modulepreload'; hint.href = '/src/main.js'; hint.fetchPriority = 'low'
    document.head.appendChild(hint)
  }
  void import('./app/welcome_startup.js').then(module => {
    welcomeModule = module
    const listed = module.startWelcome(loadEditor, files)
    replayStartupInput()
    // The lightweight panel is mounted. Fetch the editor graph while the
    // authoritative file request finishes, so the first click need not start it.
    void loadEditor()
    return listed
  })
}
