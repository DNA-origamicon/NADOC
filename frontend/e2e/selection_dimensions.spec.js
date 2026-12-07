import {test, expect} from '@playwright/test'
import {withHistoryFixture} from './helpers/deformation_history.js'

// The isolated history launcher owns workspace/cache/profile/output cleanup;
// withHistoryFixture closes the recorded fixture document in finally.
test('selection dimensions: D saves nearest/farthest and modifier drilling stays at bases', async ({page,request}) => {
  await withHistoryFixture({page,request}, 'bend', async () => {
    await page.evaluate(() => {
      const api = window.__nadocTest
      const strands = api.store.getState().currentDesign.strands.slice(0,2)
      api.selectRefsForTest(strands.map(s => ({kind:'strand',id:s.id})))
    })
    await page.keyboard.press('d')
    await expect(page.locator('.dimensions-row')).toHaveCount(2)
    await expect(page.locator('.dimensions-row__name')).toHaveText(['Farthest bases','Nearest bases'])
    const checkLayout = async () => {
      const rows = await page.evaluate(() => {
        const { scene, camera, renderer } = window.__NADOC_DBG__
        const height = renderer.domElement.getBoundingClientRect().height
        return scene.children.filter(root => root.userData.isDimension && root.visible).map(root => {
          const sprite = root.children.find(child => child.isSprite)
          const center = sprite.position.clone().project(camera)
          const rail = root.children.find(child => child.isLineSegments)
          const p = sprite.position.clone().fromBufferAttribute(rail.geometry.attributes.position, 1).project(camera)
          return { y: (1-center.y)*height/2, rail: (1-p.y)*height/2 }
        }).sort((a,b)=>a.y-b.y)
      })
      expect(rows).toHaveLength(2)
      expect(rows[1].y - 14).toBeGreaterThan(rows[0].rail + 4)
    }
    await checkLayout()
    await page.evaluate(() => {
      const { camera, controls } = window.__NADOC_DBG__
      camera.position.multiplyScalar(1.2)
      controls.update()
      controls.dispatchEvent({type:'change'})
    })
    await checkLayout()

    // Exercise real middle-button panning, inspecting every intermediate pose.
    const view = await page.evaluate(() => {
      const r = window.__NADOC_DBG__.renderer.domElement.getBoundingClientRect()
      return { x: r.x + r.width * 0.55, y: r.y + r.height * 0.6 }
    })
    await page.mouse.move(view.x, view.y)
    await page.mouse.down({ button: 'middle' })
    try {
      for (let step = 1; step <= 5; step++) {
        await page.mouse.move(view.x + step * 35, view.y - step * 22)
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
        const errors = await page.evaluate(async () => {
          const { scene, camera, renderer, THREE, store } = window.__NADOC_DBG__
          const { width, height } = renderer.domElement.getBoundingClientRect()
          const project = p => { const q = p.clone().project(camera); return { x: (q.x+1)*width/2, y: (1-q.y)*height/2 } }
          const saved = store.getState().currentDesign.dimensions
          return scene.children.filter(root => root.userData.isDimension && root.visible).map(root => {
            const positions = root.children.find(child => child.isLineSegments).geometry.attributes.position
            const a = new THREE.Vector3().fromBufferAttribute(positions, 0)
            const b = new THREE.Vector3().fromBufferAttribute(positions, 5)
            const label = project(root.children.find(child => child.isSprite).position)
            const anchorError = Math.min(...saved.map(item => Math.max(a.distanceTo(new THREE.Vector3(...item.a)), b.distanceTo(new THREE.Vector3(...item.b)))))
            return { anchorError, labelError: Math.abs(label.x - (project(a).x + project(b).x)/2) }
          })
        })
        expect(errors).toHaveLength(2)
        for (const error of errors) {
          expect(error.anchorError).toBeLessThan(0.0001)
          expect(error.labelError).toBeLessThan(0.1)
        }
      }
    } finally { await page.mouse.up({ button: 'middle' }) }
    await page.keyboard.press('Escape')
    await page.evaluate(() => window.__nadocTest.selectRefsForTest([]))
    await page.keyboard.press('f')
    const points = await page.evaluate(() => window.__nadocTest.getBackboneBeadScreenPositions(80))
    expect(points.length).toBeGreaterThan(1)
    let first
    for (const point of points) {
      await page.evaluate(() => window.__nadocTest.selectRefsForTest([]))
      await page.mouse.click(point.x,point.y)
      await page.mouse.click(point.x,point.y)
      const refs = await page.evaluate(() => window.__nadocTest.store.getState().selection.items)
      if (refs.length===1 && refs[0].kind==='base') { first=point; break }
    }
    expect(first).toBeTruthy()
    await page.keyboard.down('Control')
    try {
      for (const point of points.filter(p => Math.hypot(p.x-first.x,p.y-first.y)>8)) {
        await page.mouse.click(point.x,point.y)
        const refs = await page.evaluate(() => window.__nadocTest.store.getState().selection.items)
        expect(refs.every(r=>r.kind==='base')).toBe(true)
        if (refs.length===2) break
      }
    } finally { await page.keyboard.up('Control') }
    await expect.poll(()=>page.evaluate(()=>window.__nadocTest.store.getState().selection.items.length)).toBe(2)
    await page.keyboard.press('d')
    await expect(page.locator('.dimensions-row')).toHaveCount(3)
  })
})

test('selection dimensions: assembly instances use world bases and save both distances', async ({page,request}) => {
  await withHistoryFixture({page,request}, 'bend', async ({headers}) => {
    await page.evaluate(async () => {
      const api = await import('/src/api/client.js')
      const {store} = window.__nadocTest
      const design = store.getState().currentDesign
      if (!await api.createAssembly('__e2e__dimension-assembly')) throw new Error('Assembly creation failed')
      for (const [name,x] of [['A',0],['B',40]]) {
        if (!await api.addInstance({name:`__e2e__dimension-${name}`,source:{type:'inline',design},
          transform:{values:[1,0,0,x,0,1,0,0,0,0,1,0,0,0,0,1]}})) throw new Error('Instance creation failed')
      }
      await window.__nadocTest.enterAssemblyMode()
      store.setState({multiSelectedInstanceIds:store.getState().currentAssembly.instances.map(i=>i.id)})
    })
    await page.waitForFunction(() => {
      const {store,assemblyRenderer} = window.__NADOC_DBG__
      return store.getState().currentAssembly.instances.every(i=>assemblyRenderer.getInstanceBackboneEntries(i.id).nucleotides?.length)
    })
    await page.keyboard.press('d')
    await expect(page.locator('.dimensions-row')).toHaveCount(2)
    const distances = await page.evaluate(() => window.__nadocTest.dimensions.measurements().map(r=>r.distance))
    expect(distances[0]).toBeGreaterThan(distances[1])
    expect(distances[1]).toBeGreaterThan(0)
    expect(await page.evaluate(()=>window.__nadocTest.dimensions.endpoints())).toEqual([])
    await expect.poll(async () => page.evaluate(async () => {
      const api = await import('/src/api/client.js')
      const id = window.__nadocTest.store.getState().currentAssembly.id
      return (await api.getDimensions('assembly',id))?.dimensions?.length
    })).toBe(2)
    const proof = await request.post('http://127.0.0.1:8004/api/assembly/features/verification/jobs',{headers})
    expect(proof.status()).toBe(202)
    const url = `http://127.0.0.1:8004/api/assembly/features/verification/jobs/${(await proof.json()).job_id}`
    await expect.poll(async ()=>(await (await request.get(url,{headers})).json()).status).toBe('complete')
    const verification = (await (await request.get(url,{headers})).json()).result
    expect(verification, JSON.stringify(verification)).toMatchObject({status:'verified'})
  })
})

test('selection dimensions: size slider and linked list/viewport selection', async ({page,request}) => {
  await withHistoryFixture({page,request}, 'bend', async () => {
    await page.evaluate(() => {
      const api = window.__nadocTest
      api.selectRefsForTest(api.store.getState().currentDesign.strands.slice(0,2).map(s=>({kind:'strand',id:s.id})))
    })
    await page.keyboard.press('d')
    await expect(page.locator('.dimensions-row')).toHaveCount(2)
    await page.waitForTimeout(500)
    const ancestry = await page.locator('.dimensions-row__main').first().evaluate(el => {
      const result=[]; for (let node=el;node;node=node.parentElement) result.push({id:node.id,classes:node.className,hidden:node.hidden,display:getComputedStyle(node).display,height:node.getBoundingClientRect().height})
      return result
    })
    expect(await page.locator('.dimensions-row__main').first().isVisible(),JSON.stringify(ancestry)).toBe(true)
    await page.locator('.dimensions-row__main').first().click()
    await expect(page.locator('.dimensions-row--selected')).toHaveCount(1)
    expect(await page.evaluate(() => window.__NADOC_DBG__.scene.children.filter(r=>r.userData.dimensionSelected).length)).toBe(1)
    const labelWidth = () => page.evaluate(() => {
      const {scene,camera,renderer,THREE} = window.__NADOC_DBG__
      const sprite = scene.children.find(r=>r.userData.isDimension).children.find(c=>c.isSprite)
      const right = new THREE.Vector3(1,0,0).applyQuaternion(camera.quaternion).multiplyScalar(sprite.scale.x/2)
      return Math.abs(sprite.position.clone().add(right).project(camera).x-sprite.position.clone().sub(right).project(camera).x)*renderer.domElement.clientWidth/2
    })
    const before = await labelWidth()
    await page.locator('#dimensions-text-size').evaluate(input => { input.value='150'; input.dispatchEvent(new Event('input',{bubbles:true})) })
    await expect(page.locator('#dimensions-text-size-value')).toHaveText('150%')
    expect(await labelWidth()).toBeCloseTo(before*1.5,1)
    await page.locator('#dimensions-heading').click()
    await page.locator('#right-tab-toggle').click()
    const target = await page.evaluate(() => {
      const {scene,camera,renderer} = window.__NADOC_DBG__
      const root = scene.children.find(r=>r.userData.isDimension && !r.userData.dimensionSelected)
      const point = root.children.find(c=>c.isSprite).position.clone().project(camera)
      const rect = renderer.domElement.getBoundingClientRect()
      return {x:rect.x+(point.x+1)*rect.width/2,y:rect.y+(1-point.y)*rect.height/2}
    })
    await page.mouse.click(target.x,target.y)
    await expect(page.locator('#dimensions-body')).toBeVisible()
    await expect(page.locator('#dimensions-heading')).toHaveAttribute('aria-expanded','true')
    await expect(page.locator('.dimensions-row--selected .dimensions-row__name')).toHaveText('Nearest bases')
    expect(await page.evaluate(() => window.__NADOC_DBG__.scene.children.filter(r=>r.userData.dimensionSelected).map(r=>r.children.find(c=>c.isLineSegments).material.color.getHexString()))).toEqual(['ffd166'])
  })
})
