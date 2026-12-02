/** Persist explicit sidebar edits, never a server refresh or historical view. */
export function initStapleGroupPersistence({ store, api }) {
  let timer = null
  const cancel = () => { clearTimeout(timer); timer = null }
  const unsubscribe = store.subscribe((next, previous) => {
    if (next.currentDesign !== previous.currentDesign || next.assemblyActive || next.featureSeekPending) {
      cancel()
      return
    }
    const source = next.currentDesign
    if (!source || next.strandGroups === previous.strandGroups) return
    cancel()
    const groups = next.strandGroups
    timer = setTimeout(() => {
      timer = null
      if (store.getState().currentDesign === source && store.getState().strandGroups === groups)
        void api.saveStapleGroups(groups)
    }, 100)
  })
  return () => { cancel(); unsubscribe() }
}
