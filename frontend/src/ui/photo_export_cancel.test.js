// @vitest-environment jsdom
import {it,expect,vi} from 'vitest'
import {showExportCancel} from './photo_export_cancel.js'
it('cancels once and removes the temporary control after processing',()=>{
 document.body.innerHTML='<button id="export">Export</button>'
 const cancel=vi.fn(),remove=showExportCancel(document.getElementById('export'),cancel)
 const button=document.querySelector('.photo-export-cancel')
 expect(button.classList.contains('btn--danger')).toBe(true)
 button.click();button.click();expect(cancel).toHaveBeenCalledTimes(1)
 expect(button.textContent).toBe('Cancelling…');remove();expect(document.querySelector('.photo-export-cancel')).toBeNull()
 document.body.innerHTML=''
})
