import { describe, expect, it } from 'vitest'
import { correlateReadiness } from '../../e2e/attachment_readiness_evidence.js'

const timing={pickerOpenedEpochMs:1000,selectionStartedEpochMs:1001,completedEpochMs:2000,
  browserClock:{start:{wallUnixMs:1000,monotonicEpochMs:1000},end:{wallUnixMs:2000,monotonicEpochMs:2000}}}
const rows=[{kind:'ready',processId:7,sendCompletedUnixMs:900},
  {kind:'prepared',processId:7,nanoparticleId:'np',sendStartedUnixMs:1400,sendCompletedUnixMs:1400.1,geometryPrepared:true}]

describe('native worker readiness evidence',()=>{
  it('reports residual preparation after an immediate pick without subtracting it from completion',()=>{
    const result=correlateReadiness(rows,timing,'np')
    expect(result.remainingWarmupAfterSelectionMs).toBeCloseTo(399.1)
    expect(result.pickerToWorkerPreparedMs).toBeCloseTo(400.1)
    expect(result.importsMarker).toBe(rows[0])
    expect(result.crossClock.estimatedResolutionUncertaintyMs).toBeGreaterThanOrEqual(1)
    expect(timing.completedEpochMs-timing.selectionStartedEpochMs).toBe(999)
  })
  it('retains negative signed readiness relative to a prepared selection',()=>{
    const result=correlateReadiness(rows,{...timing,selectionStartedEpochMs:1500},'np')
    expect(result.workerPreparedRelativeToSelectionMs).toBeCloseTo(-99.9)
    expect(result.remainingWarmupAfterSelectionMs).toBe(0)
  })
  it('rejects absent or ambiguous markers instead of inferring readiness from completion',()=>{
    expect(()=>correlateReadiness(rows,timing,'another')).toThrow('found 0')
    expect(()=>correlateReadiness([...rows,rows[1]],timing,'np')).toThrow('found 2')
  })
})
