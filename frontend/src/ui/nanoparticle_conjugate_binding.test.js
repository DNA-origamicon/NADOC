import { expect, it, vi } from 'vitest'
import { applyConjugateHandle, conjugateTargetLength } from './nanoparticle_conjugate_binding.js'

function setup(sequence = null) {
  const target = {id:'target',sequence,sub_domains:[{length_bp:4}]}
  const design = {id:'design',overhangs:[target]}
  const store = {getState:()=>({currentDesign:design})}
  const api = {patchOverhang:vi.fn(async(id,patch)=>{Object.assign(target,patch);return {design}}),
    putNanoparticleConjugation:vi.fn().mockResolvedValue({strand_ids:['handle']}),
    attachNanoparticleToOverhang:vi.fn().mockResolvedValue({design})}
  return {api,store,target,designId:'design',nanoparticleId:'gold',spec:{sequence:'AAGC',count:1}}
}
it('uses actual overhang domain length ahead of stale sequence metadata',()=>{
  expect(conjugateTargetLength({strands:[{domains:[{overhang_id:'o',start_bp:3,end_bp:12}]}]}, {id:'o',sequence:'A'.repeat(16)})).toBe(10)
})
it('assigns the complementary target sequence before creating and attaching the one handle',async()=>{
  const args=setup()
  args.api.putNanoparticleConjugation.mockImplementation(async()=>{
    expect(args.target.sequence).toBe('GCTT');return {strand_ids:['handle']}
  })
  await applyConjugateHandle(args)
  expect(args.api.patchOverhang).toHaveBeenCalledWith('target',{sequence:'GCTT'})
  expect(args.api.attachNanoparticleToOverhang).toHaveBeenCalledWith('gold','target',{strand_id:'handle'})
})
it('keeps standalone generation independent of overhangs',async()=>{
  const args=setup();await applyConjugateHandle({...args,target:null})
  expect(args.api.patchOverhang).not.toHaveBeenCalled()
  expect(args.api.attachNanoparticleToOverhang).not.toHaveBeenCalled()
})
it('does not rewrite a matching target sequence',async()=>{
  const args=setup('GCTT');await applyConjugateHandle(args)
  expect(args.api.patchOverhang).not.toHaveBeenCalled()
  expect(args.api.attachNanoparticleToOverhang).toHaveBeenCalled()
})
it.each(['AAAA','GCTTAA'])('refuses an existing conflicting target sequence %s',async sequence=>{
  const args=setup(sequence)
  await expect(applyConjugateHandle(args)).rejects.toThrow(/sequence changed/)
  expect(args.api.putNanoparticleConjugation).not.toHaveBeenCalled()
})
it('stops on failed target sequence assignment',async()=>{
  const args=setup();args.api.patchOverhang.mockResolvedValue(null)
  await expect(applyConjugateHandle(args)).rejects.toThrow(/not created/)
  expect(args.api.putNanoparticleConjugation).not.toHaveBeenCalled()
})
it('reports attachment failure instead of accepting an unbound strand',async()=>{
  const args=setup();args.api.attachNanoparticleToOverhang.mockResolvedValue(null)
  await expect(applyConjugateHandle(args)).rejects.toThrow(/not bound/)
})
it('refuses a different document and mismatched handle length before mutation',async()=>{
  const args=setup()
  await expect(applyConjugateHandle({...args,designId:'other'})).rejects.toThrow(/Design changed/)
  await expect(applyConjugateHandle({...args,spec:{sequence:'AC',count:1}})).rejects.toThrow(/length/)
  expect(args.api.patchOverhang).not.toHaveBeenCalled()
})
