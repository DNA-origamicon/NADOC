/** Keep cancellation beside the export that owns it, for the whole async run. */
export function showExportCancel(anchor,onCancel) {
  const button=document.createElement('button')
  button.className='btn btn--danger photo-export-cancel'
  button.textContent='Cancel'
  button.onclick=()=>{button.disabled=true;button.textContent='Cancelling…';onCancel()}
  anchor?.after(button)
  return ()=>button.remove()
}
