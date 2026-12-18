/**
 * Messages and successes count down until clicked or expired. Warnings
 * and errors require explicit dismissal and never occupy the progress slot.
 * showPersistentToast/dismissToast own a single replaceable operation.
 * showActivityToast returns a separate operation's completion callback.
 */
import { copyText } from './op_progress.js'
import { mountToast, unmountToast } from './toast_stack.js'
import { recordNotification } from '../settings/notification_history.js'
import { preference } from '../settings/preferences.js'

let progress
const ATOMISTIC_LOADING_TEXT = 'Loading atomistic model…'
const ATOMISTIC_LOADING_CALL_EVENT = 'nadoc:atomistic-loading-toast-call'

/** Capture the synchronous caller before MutationObserver loses the call stack. */
function _traceAtomisticLoadingCall(msg, opts) {
  if (msg !== ATOMISTIC_LOADING_TEXT || !window.__nadocAtomisticLoadingProbeCount) return
  const existing = progress
  const stack = new Error('atomistic loading toast requested').stack
    ?.split('\n').slice(2).join('\n') ?? null
  window.dispatchEvent(new CustomEvent(ATOMISTIC_LOADING_CALL_EVENT, {
    detail: {
      atMs: performance.now(),
      wallTime: new Date().toISOString(),
      stack,
      diagnostic: opts?.diagnostic ?? null,
      loadingOption: !!opts?.loading,
      documentVisibility: document.visibilityState,
      persistentToastBefore: existing?.el.querySelector('.toast-message')?.textContent ?? null,
    },
  }))
}

function options(value) {
  const opts = typeof value === 'number' ? { duration: value }
    : typeof value === 'string' ? { severity: value } : value ?? {}
  const severity = opts.severity ?? opts.type ?? 'info'
  return { ...opts, severity: severity === 'warn' ? 'warning' : severity === 'ok' ? 'success' : severity }
}

function button(label, className, onClick) {
  const el = document.createElement('button')
  el.type = 'button'
  el.className = className
  el.title = label
  el.setAttribute('aria-label', label)
  el.addEventListener('click', event => {
    event.stopPropagation()
    onClick(el)
  })
  return el
}

function copyButton(text) {
  const btn = button('Copy error', 'toast-icon', async el => {
    const ok = await copyText(text)
    el.title = ok ? 'Copied' : 'Copy failed. Select the error text to copy it manually.'
    el.setAttribute('aria-label', el.title)
    el.textContent = ok ? '✓' : '!'
    setTimeout(() => {
      el.innerHTML = icon
      el.title = 'Copy error'
      el.setAttribute('aria-label', el.title)
    }, 2000)
  })
  const icon = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="8" y="8" width="13" height="13" rx="2"/><path d="M15 5V4a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h1"/></svg>'
  btn.innerHTML = icon
  return btn
}

function create(msg, opts, mode) {
  const { severity, action, loading, detail } = opts
  const error = severity === 'error'
  const sticky = error || severity === 'warning'
  const timed = !sticky && mode === 'message'
  const text = detail ? msg + '\n' + detail : String(msg)
  recordNotification(text, severity)
  const el = document.createElement('div')
  el.className = 'toast toast--visible'
  if (opts.testId) el.dataset.testid = opts.testId
  if (severity !== 'info') el.classList.add('toast--' + severity)
  el.setAttribute('role', error ? 'alert' : 'status')
  el.setAttribute('aria-live', error ? 'assertive' : 'polite')
  el.setAttribute('aria-atomic', 'true')
  let timer
  function dismiss() {
    clearTimeout(timer)
    if (progress?.el === el) progress = null
    unmountToast(el)
  }

  if (loading) {
    const spinner = document.createElement('span')
    spinner.className = 'nadoc-spinner'
    spinner.setAttribute('aria-hidden', 'true')
    el.append(spinner)
  }
  const message = document.createElement(detail ? 'details' : 'div')
  message.className = 'toast-message'
  if (detail) {
    const summary = document.createElement('summary')
    summary.textContent = msg
    summary.title = detail
    const body = document.createElement('p')
    body.textContent = detail
    message.append(summary, body)
  } else message.textContent = msg
  el.append(message)
  if (mode === 'activity') {
    const bar = document.createElement('span')
    bar.className = 'toast-activity'
    bar.setAttribute('role', 'progressbar')
    bar.setAttribute('aria-label', msg)
    message.append(bar)
  }
  if (action) {
    const btn = button(action.label, 'btn btn--ghost btn--sm toast-action', () => {
      try { action.onClick?.() } finally { if (!sticky) dismiss() }
    })
    if (action.signal) {
      btn.disabled = action.signal.aborted
      action.signal.addEventListener('abort', () => { btn.disabled = true }, { once: true })
    }
    btn.textContent = action.label
    el.append(btn)
  }
  if (error) el.append(copyButton(text))
  const close = button('Dismiss', 'toast-icon', dismiss)
  close.textContent = '×'
  el.append(close)
  if (timed) {
    const duration = opts.duration ?? preference('toastSeconds') * 1000
    const bar = document.createElement('span')
    bar.className = 'toast-countdown'
    bar.style.animationDuration = duration + 'ms'
    bar.setAttribute('aria-hidden', 'true')
    el.append(bar)
    el.classList.add('toast--timed')
    el.addEventListener('click', dismiss)
    timer = setTimeout(dismiss, duration)
  }
  mountToast(el)
  return { el, dismiss }
}

export function showToast(msg, optsOrDuration) {
  create(msg, options(optsOrDuration), 'message')
}

export function showActivityToast(msg) {
  return create(msg, { severity: 'info', loading: true }, 'activity').dismiss
}

export function showPersistentToast(msg, opts = {}) {
  _traceAtomisticLoadingCall(msg, opts)
  const normalized = options(opts)
  if (['error', 'warning'].includes(normalized.severity)) return showToast(msg, normalized)
  dismissToast()
  progress = create(msg, normalized, 'progress')
  progress.el.dataset.persistent = '1'
}

export function dismissToast() {
  progress?.dismiss()
}
