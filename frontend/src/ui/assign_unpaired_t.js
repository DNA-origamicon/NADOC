export function initUnpairedT({ getDesign, assign, showToast, showConfirm }) {
  const button = document.getElementById('menu-seq-assign-unpaired-t')
  button?.addEventListener('click', async () => {
    const design = getDesign()
    if (!design) return showToast('No design loaded.', { severity: 'error' })
    const confirmed = await showConfirm({
      title: 'Assign T to all unpaired DNA',
      message: 'Replace all unpaired bases with T, including existing sequences in unpaired overhangs, loops, extensions and junctions? Paired bases will stay unchanged.',
      confirmLabel: 'Assign T',
    })
    if (!confirmed) return
    if (design.id !== getDesign()?.id) return showToast('Design changed. Please reopen the command.', { severity: 'error' })
    button.disabled = true
    try {
      const result = await assign()
      if (!result) throw new Error('Could not assign T to unpaired DNA.')
      showToast(result.changed_nt ? `Assigned T at ${result.changed_nt} unpaired positions.` : 'No unpaired bases needed updating.')
    } catch (error) {
      showToast(error.message, { severity: 'error' })
    } finally {
      button.disabled = false
    }
  })
}
