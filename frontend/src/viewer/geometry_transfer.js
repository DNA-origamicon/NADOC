/** Private binary64 dictionaries. The mutable scene and the saved design never
 * own these arrays. A concurrent response always decodes against the dictionary
 * advertised by its own request, even if another tab switches parts. */
const fields = ['nucleotides_compact', 'straight_positions_by_helix', 'positions_by_helix']
const invalid = () => { throw new Error('Invalid incremental geometry response') }

function unpack(bucket, previous, budget) {
  const { width, copy, values } = bucket.pose_rows
  const count = bucket.bp?.length
  if (!Array.isArray(bucket.bp) || !count || (width !== 19 && width !== 27)
      || !(values instanceof Float64Array || Array.isArray(values))
      || (copy !== null && copy !== 'all' && !(Array.isArray(copy) && copy.length === count))
      || (copy !== null && previous?.width !== width)
      || (copy === 'all' && previous.data.length !== count * width)
      || (budget.remaining -= count * width) < 0) invalid()
  const data = copy === 'all' ? previous.data : new Float64Array(count * width)
  let cursor = 0
  if (copy === 'all') budget.reused += count
  else if (copy === null) {
    if (values.length !== data.length) invalid()
    data.set(values)
    cursor = values.length
  } else {
    for (let i = 0; i < count; ++i) {
      const index = copy[i]
      if (!Number.isSafeInteger(index) || index < -1 || (index + 1) * width > previous.data.length) invalid()
      const source = index < 0 ? values : previous.data
      const start = index < 0 ? cursor : index * width
      if (index < 0) cursor += width
      else budget.reused++
      for (let j = 0; j < width; ++j) data[i * width + j] = source[start + j]
    }
  }
  if (cursor !== values.length) invalid()
  if (Array.isArray(values)) {
    for (const value of values) if (!Number.isFinite(value)) invalid()
  }
  const bb = [], bs = [], bn = [], at = [], sp = [], sq = [], ap = [], rh = [], az = [], go = []
  for (let j = 0; j < data.length; j += width) {
    bb.push([data[j], data[j+1], data[j+2]])
    bs.push([data[j+3], data[j+4], data[j+5]])
    bn.push([data[j+6], data[j+7], data[j+8]])
    at.push([data[j+9], data[j+10], data[j+11]])
    sp.push([data[j+12], data[j+13], data[j+14]])
    sq.push([data[j+15], data[j+16], data[j+17], data[j+18]])
    if (width === 27) {
      ap.push([data[j+19], data[j+20], data[j+21]])
      rh.push([data[j+22], data[j+23], data[j+24]])
      az.push(data[j+25]); go.push(data[j+26])
    }
  }
  delete bucket.pose_rows
  Object.assign(bucket, { bb, bs, bn, at, sp, sq })
  if (width === 27) Object.assign(bucket, { ap, rh, az, go })
  return { data, width }
}

export function createGeometryTransfer() {
  const latest = new Map()
  let generation = 0
  return {
    clear() { generation++; latest.clear() },
    begin(doc, path) {
      const epoch = generation
      const slot = path.startsWith('/assembly/') ? 'assembly' : 'part'
      const snapshot = latest.get(slot)
      const base = snapshot?.doc === doc ? snapshot : null
      return {
        token: base?.token ?? 'v1',
        decode(payload) {
          const info = payload?.geometry_rows
          if (!info) return payload
          if (info.version !== 1 || !/^[0-9a-f]{32}$/.test(info.token)
              || (info.base !== null && (!base || info.base !== base.token))) invalid()
          const rows = new Map()
          const budget = { remaining: 24 * 1024 * 1024, reused: 0 }
          let count = 0
          for (const [source, part] of Object.entries(payload.sources ?? { '': payload })) {
            for (const field of fields) {
              for (const [hid, directions] of Object.entries(part?.[field] ?? {})) {
                for (const [direction, bucket] of Object.entries(directions)) {
                  if (!bucket.pose_rows) continue
                  const key = JSON.stringify([source, field, hid, direction])
                  const previous = info.base ? base.rows.get(key) : null
                  rows.set(key, unpack(bucket, previous, budget))
                  count += bucket.bp.length
                }
              }
            }
          }
          if (count !== info.count || budget.reused !== info.reused) invalid()
          if (generation === epoch) latest.set(slot, { doc, token: info.token, rows })
          delete payload.geometry_rows
          return payload
        },
      }
    },
  }
}
