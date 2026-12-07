/** Evidence comes from the browser-composited screenshot, never a forced render. */
export async function inspectViewport(page) {
  await page.locator('#canvas').scrollIntoViewIfNeeded()
  const evidence = await page.evaluate(async () => {
    const { Vector3 } = await import('/node_modules/.vite/deps/three.js')
    const t = window.__nadocTest, canvas = document.querySelector('#canvas'), rect = canvas.getBoundingClientRect()
    const points = t.store.getState().currentGeometry ?? []
    t.camera.updateMatrixWorld()
    let renderedInstances = 0
    t.scene.traverse(o => {
      if (o.name !== 'backboneSpheres' || !o.isInstancedMesh) return
      let shown = true
      for (let p = o; p; p = p.parent) shown &&= p.visible
      if (shown) renderedInstances += o.count
    })
    const projected = points.map(n => new Vector3(...n.backbone_position).project(t.camera))
      .filter(p => [p.x,p.y,p.z].every(Number.isFinite) && Math.abs(p.x) < .95 && Math.abs(p.y) < .95 && Math.abs(p.z) < 1)
      .map(p => [(p.x+1)*rect.width/2, (1-p.y)*rect.height/2])
    const samples = projected.filter(([x,y]) => document.elementFromPoint(rect.left+x,rect.top+y) === canvas)
    return { modelPoints: points.length, renderedInstances, projectedPoints: projected.length,
      unobscuredPoints: samples.length, occluders: [...new Set(projected.map(([x,y])=>{const e=document.elementFromPoint(rect.left+x,rect.top+y);return e?.id||e?.className||e?.tagName}))], samples, width: rect.width, height: rect.height, canvasLeft: rect.left, canvasTop: rect.top,
      features: (t.store.getState().currentDesign?.feature_log ?? []).map(f => f.op_kind),
      camera: t.camera.position.toArray(), target: t.controls.target.toArray(),
      placementFailure: t.scene.userData.placementIntegrityFailure ?? null }
  })
  const screenshot = await page.locator('#canvas').screenshot()
  const measured = await page.evaluate(async ({ data, evidence }) => {
    const img = new Image(); img.src = data; await img.decode()
    const c = document.createElement('canvas'); c.width=img.width; c.height=img.height
    const ctx=c.getContext('2d'); ctx.drawImage(img,0,0)
    const bytes=ctx.getImageData(0,0,c.width,c.height).data
    const bg=Array.from(bytes.slice(0,3)), supported=new Set(), red=new Set()
    for (const [sx,sy] of evidence.samples) for(let dy=-4;dy<=4;dy++) for(let dx=-4;dx<=4;dx++) {
      const x=Math.round(sx*c.width/evidence.width)+dx,y=Math.round(sy*c.height/evidence.height)+dy
      if(x<0||y<0||x>=c.width||y>=c.height) continue
      const i=(y*c.width+x)*4, [r,g,b]=bytes.slice(i,i+3)
      if(Math.max(Math.abs(r-bg[0]),Math.abs(g-bg[1]),Math.abs(b-bg[2]))>35) supported.add(i)
    }
    // Additive markers can saturate white at the atom center. Inspect the halo
    // within the projected model's bounds, not UI legend or toolbar pixels.
    if(evidence.samples.length) {
      const xs=evidence.samples.map(p=>p[0]*c.width/evidence.width),ys=evidence.samples.map(p=>p[1]*c.height/evidence.height)
      for(let y=Math.max(0,Math.floor(Math.min(...ys)-32));y<Math.min(c.height,Math.ceil(Math.max(...ys)+32));y++)
        for(let x=Math.max(0,Math.floor(Math.min(...xs)-32));x<Math.min(c.width,Math.ceil(Math.max(...xs)+32));x++) {
          const i=(y*c.width+x)*4,[r,g,b]=bytes.slice(i,i+3)
          if(r>100 && r>g*1.5 && r>b*1.5) red.add(i)
        }
    }
    const { classifyViewport }=await import('/src/app/viewport_evidence.js')
    const counts={...evidence,supportedPixels:supported.size,redPixels:red.size}
    return {...counts,status:classifyViewport(counts)}
  }, { data: `data:image/png;base64,${screenshot.toString('base64')}`, evidence })
  return { ...measured, screenshot }
}
