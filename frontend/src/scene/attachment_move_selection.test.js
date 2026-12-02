import { expect, it } from 'vitest'
import { attachmentMoveSelection } from './attachment_move_selection.js'

it.each(['protein','nanoparticle'])('keeps %s and automatically selected conjugates in one attachment session', kind => {
  const owner={kind,id:'owner'}, strand={kind:'strand',id:'dna'}
  const state={currentDesign:{strands:[{id:'dna'}],protein_attachments:[{id:'owner',binder_strand_id:'dna'}],
    nanoparticle_conjugations:[{nanoparticle_id:'owner',surface_strands:[{strand_id:'dna'}]}]},
    selection:{items:[owner,strand],primary:owner}}
  expect(attachmentMoveSelection(state)).toEqual(owner)
  state.selection.items.push({kind:'strand',id:'other'})
  expect(attachmentMoveSelection(state)).toBeNull()
  state.selection={items:[strand],primary:strand}
  expect(attachmentMoveSelection(state)).toBeNull()
})
