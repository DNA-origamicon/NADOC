import {it,expect,vi} from 'vitest'
import {initPhotoPathTracing} from './photo_path_tracing.js'

it('makes adaptive export opt-in and native-only, keeping the selected maximum clear',()=>{
  document.body.innerHTML='<input id="photo-trace-adaptive" type="checkbox"><select id="photo-trace-backend"><option>webgl</option><option>optix</option></select><label for="photo-path-samples">Trace samples</label>'
  const settings={pathTraceExportBackend:'webgl',pathTraceAdaptive:false}
  const mode={getSettings:()=>settings,setTraceAdaptive:v=>settings.pathTraceAdaptive=v,setPathTraceExportBackend:v=>settings.pathTraceExportBackend=v}
  const changed=vi.fn(),ui=initPhotoPathTracing({mode,changed}),box=document.getElementById('photo-trace-adaptive'),select=document.getElementById('photo-trace-backend')
  expect(box.checked).toBe(false);expect(box.disabled).toBe(true)
  select.value='optix';select.dispatchEvent(new Event('change'));box.click()
  expect(settings.pathTraceAdaptive).toBe(true);expect(box.disabled).toBe(false)
  expect(document.querySelector('label').textContent).toBe('Max samples')
  select.value='webgl';select.dispatchEvent(new Event('change'))
  expect(box.disabled).toBe(true);expect(document.querySelector('label').textContent).toBe('Trace samples')
  ui.dispose();document.body.innerHTML=''
})
