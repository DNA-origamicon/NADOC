/** Durable native part drafts. Transactions retain edits made during an update. */
export function createPartDraftStorage(indexedDB = window.indexedDB) {
  let opening
  function open() {
    return opening ??= new Promise((resolve, reject) => {
      const request = indexedDB.open('nadoc-assembly-part-drafts', 1)
      request.onupgradeneeded = () => request.result.createObjectStore('drafts', { keyPath: 'key' })
      request.onsuccess = () => resolve(request.result)
      request.onerror = () => { opening = null; reject(request.error) }
    })
  }
  async function transaction(key, change) {
    const db = await open()
    return new Promise((resolve, reject) => {
      const tx = db.transaction('drafts', change ? 'readwrite' : 'readonly')
      const records = tx.objectStore('drafts')
      const request = key == null ? records.getAll() : records.get(key)
      let result
      request.onsuccess = () => {
        result = change ? change(request.result) : request.result
        if (change && result) records.put(result)
      }
      tx.oncomplete = () => resolve(result)
      tx.onerror = tx.onabort = () => reject(tx.error ?? new Error('Could not retain part draft.'))
    })
  }
  return { get: key => transaction(key), list: () => transaction(null), change: (key, fn) => transaction(key, fn) }
}

export const partDraftStorage = createPartDraftStorage()
export const partDraftKey = (assemblyDoc, assemblyId, instanceId) => JSON.stringify([assemblyDoc, assemblyId, instanceId])
export const nativeContent = content => JSON.stringify(typeof content === 'string' ? JSON.parse(content) : content)
