import { encodeVideo } from './encode_video.js'

// Existing compiled presentations continue to use WebM.
export function encodeWebM(options) { return encodeVideo({ ...options, format: 'webm' }) }
