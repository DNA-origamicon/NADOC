import {it,expect} from 'vitest'
import {holdMediaExport,withMediaExport,onMediaExportChange} from './media_export_activity.js'
it('keeps preview paused for overlapping foreground and background renders',async()=>{
 const states=[],unsubscribe=onMediaExportChange(active=>states.push(active))
 const release=holdMediaExport()
 await expect(withMediaExport(async()=>{throw new Error('cancel')})).rejects.toThrow('cancel')
 expect(states.at(-1)).toBe(true)
 release();release();expect(states.at(-1)).toBe(false)
 await withMediaExport(async()=>expect(states.at(-1)).toBe(true))
 expect(states.at(-1)).toBe(false);unsubscribe()
})
