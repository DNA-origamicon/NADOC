/** Off-main-thread package asset encoding (SHA-256 + shuffle + gzip).
 *  Produces exactly what `encodeAsset` produces inline. */
import {encodeAsset} from './dedicated_package_codec.js'

self.onmessage = async ({data: {id, bytes, text}}) => {
  try {
    const {stored, encoding} = await encodeAsset(new Uint8Array(bytes), {text})
    const out = stored.byteOffset === 0 && stored.byteLength === stored.buffer.byteLength ? stored.buffer : stored.slice().buffer
    self.postMessage({id, stored: out, encoding}, [out])
  } catch (error) {
    self.postMessage({id, error: error?.message ?? String(error)})
  }
}
