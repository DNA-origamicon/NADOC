import { readFileSync } from 'node:fs'

// Worker time_ns and Chromium performance.timeOrigin use the same host's Unix
// epoch, but are different clocks. Retain both raw clocks and measured browser
// Date.now offsets rather than presenting their difference as sub-ms proof.
export function correlateReadiness(rows, timing, nanoparticleId) {
  const clock=timing.browserClock
  const offset=row=>row.wallUnixMs-row.monotonicEpochMs
  const offsets=[offset(clock.start),offset(clock.end)]
  const offsetMs=(offsets[0]+offsets[1])/2
  const uncertaintyMs=Math.max(1,...offsets.map(value=>Math.abs(value-offsetMs)+1))
  const pickerEpoch=timing.pickerOpenedEpochMs+offsetMs
  const endEpoch=timing.completedEpochMs+offsetMs
  const candidates=rows.filter(row=>['prepared','preparation-failed'].includes(row.kind)
    &&row.nanoparticleId===nanoparticleId&&row.sendCompletedUnixMs>=pickerEpoch-uncertaintyMs
    &&row.sendCompletedUnixMs<=endEpoch+uncertaintyMs)
  if(candidates.length!==1)throw new Error(`Expected one native worker preparation marker; found ${candidates.length}`)
  const marker=candidates[0]
  const imports=rows.filter(row=>row.kind==='ready'&&row.processId===marker.processId
    &&row.sendCompletedUnixMs<=marker.sendCompletedUnixMs).at(-1)??null
  const selectedEpoch=timing.selectionStartedEpochMs+offsetMs
  const remaining=marker.sendCompletedUnixMs-selectedEpoch
  return {marker,importsMarker:imports,
    sourcePrepared:marker.kind==='prepared',geometryPrepared:marker.geometryPrepared===true,
    pickerToWorkerPreparedMs:marker.sendCompletedUnixMs-pickerEpoch,
    workerPreparedRelativeToSelectionMs:remaining,remainingWarmupAfterSelectionMs:Math.max(0,remaining),
    crossClock:{basis:'Worker time_ns versus browser performance.timeOrigin + performance.now, corrected by browser Date.now observations on the same isolated host.',
      browserEpochOffsetMs:offsetMs,observedBrowserClockDriftMs:offsets[1]-offsets[0],
      estimatedResolutionUncertaintyMs:uncertaintyMs,
      limitation:'This estimates clock resolution/drift; it does not bound an unobserved system clock adjustment. Native draw timing remains entirely on the browser monotonic clock.'}}
}

export function readReadinessEvidence(file, timing, nanoparticleId) {
  if(!file)return null
  const rows=readFileSync(file,'utf8').split('\n').filter(Boolean).map(line=>JSON.parse(line))
  return correlateReadiness(rows,timing,nanoparticleId)
}
