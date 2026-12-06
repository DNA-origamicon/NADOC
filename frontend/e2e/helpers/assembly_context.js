export async function enterAssemblyContext(page, { measure = false } = {}) {
  await page.locator('[data-instance-id]:visible').first().click({ button: 'right' })
  const action = page.getByText('Edit in assembly context…', { exact: true })
  if (measure) await action.evaluate(element => { window.__contextStart = performance.now(); element.click() })
  else await action.click()
}
