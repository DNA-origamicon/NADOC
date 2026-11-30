import {chromium} from '../../frontend/node_modules/playwright/index.mjs'
const args=JSON.parse(process.env.NADOC_VIDEO_BROWSER_ARGS??'["--enable-gpu","--ignore-gpu-blocklist","--use-angle=vulkan","--enable-features=Vulkan","--disable-vulkan-surface"]')
const browser=await chromium.launch({headless:true,args})
try{
  const page=await browser.newPage()
  const result=await page.evaluate(async()=>{
    const gl=document.createElement('canvas').getContext('webgl2')
    if(!gl)throw new Error('No WebGL2 context')
    const ext=gl.getExtension('WEBGL_debug_renderer_info')
    const gpu=ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'unknown'
    if(/swiftshader|llvmpipe|software|unknown/i.test(gpu))throw new Error(`Hardware GPU required: ${gpu}`)
    return {gpu,webgl:gl.getParameter(gl.VERSION),max_texture_size:gl.getParameter(gl.MAX_TEXTURE_SIZE)}
  })
  console.log(JSON.stringify({args,...result},null,2))
}finally{await browser.close()}
