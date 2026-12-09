import { test, expect } from '@playwright/test'

// Read-only editor hosts. No designs, jobs, downloads or application settings
// are persisted. The modal is transient DOM; browser context teardown removes
// it. Standard global teardown removes isolated Vite bridge credentials.
for (const host of ['/', '/cadnano-editor.html']) {
  test(`Original styling with shared chevrons in ${host}`, async ({ page }, testInfo) => {
    test.setTimeout(60000)
    await page.goto(host)
    await page.waitForFunction(() => !!document.querySelector('link[href*="components.css"]')?.sheet)
    await page.evaluate(async () => {
      const { createPanelSection } = await import('/src/ui/primitives/panel_section.js')
      const { createModal } = await import('/src/ui/primitives/modal.js')
      await import('/src/ui/tool_sections.js')
      const modal = createModal({ title: 'UI style check' })
      const section = createPanelSection({ title: 'Advanced', collapsible: true })
      section.root.id = 'style-check-section'
      section.body.innerHTML = '<details open><summary>Solver settings</summary><div>Tolerance · 0.01</div></details>'
      section.body.insertAdjacentHTML('beforeend', '<fieldset class="tool-section"><legend>Reference</legend><div>Origin · Selection</div></fieldset><button type="button" class="wizard-preset is-selected">Explicit solvent</button><div class="ox-card"><div class="ox-card__header">Nested controls</div><div class="ox-card__body">Existing card styling</div></div>')
      modal.body.append(section.root)
      modal.open()
    })
    await expect.poll(() => page.locator('#style-check-section').evaluate(el => getComputedStyle(el.closest('.modal')).transform)).toBe('none')
    const section = page.locator('#style-check-section')
    const header = section.locator('.panel-section__header')
    for (const width of [1400, 650]) {
      await page.setViewportSize({ width, height: 900 })
      await expect(section).toBeVisible()
      const metrics = await section.evaluate(el => {
        const s = getComputedStyle(el), h = el.querySelector('.panel-section__header')
        return { radius: s.borderRadius, border: s.borderTopWidth, image: s.backgroundImage,
          font: getComputedStyle(h).fontSize, height: h.getBoundingClientRect().height,
          chevron: h.querySelector('.panel-section__chevron').tagName.toLowerCase(), casing: getComputedStyle(h).textTransform, overflow: el.scrollWidth > el.clientWidth }
      })
      expect(metrics).toMatchObject({ radius: '0px', border: '0px', image: 'none', font: '13px', chevron: 'svg', casing: 'none', overflow: false })
      expect(metrics.height).toBeGreaterThanOrEqual(32)
      expect(await section.locator('fieldset').evaluate(el => getComputedStyle(el).borderRadius)).toBe('3px')
      expect(await section.locator('.ox-card').evaluate(el => getComputedStyle(el).borderTopWidth)).toBe('1px')
      expect(await section.locator('.wizard-preset').evaluate(el => getComputedStyle(el, '::after').content)).toBe('none')
      if (process.env.NADOC_UI_STYLE_REVIEW) {
        const path = testInfo.outputPath(`style-${width}.png`)
        await page.locator('.modal__overlay').last().screenshot({ path })
        console.log(`Style review: ${path}`)
      }
    }
    await header.click()
    await expect(section).toHaveClass(/panel-section--collapsed/)
    await expect(section.locator('.panel-section__body')).toBeHidden()
    await header.click()
    await expect(section).not.toHaveClass(/panel-section--collapsed/)
    const summary = section.locator('summary')
    await summary.press('Enter')
    await expect(section.locator('details')).not.toHaveAttribute('open')
    await summary.press('Enter')
    await expect(section.locator('details')).toHaveAttribute('open')
    expect(await summary.evaluate(el => getComputedStyle(el, '::before').maskImage)).toContain('data:image/svg+xml')
    // Optional human review window; configured output is always cleaned by the
    // artifact reporter, including after failures and timeouts.
    if (process.env.NADOC_UI_STYLE_REVIEW) await page.waitForTimeout(15000)
  })
}
