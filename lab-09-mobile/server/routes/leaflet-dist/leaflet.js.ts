import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

// Sirve el UMD de leaflet desde node_modules en runtime.
// Esto evita que Vite lo procese (OOM + named export issues con leaflet-src.esm.js).
export default defineEventHandler((event) => {
  setHeader(event, 'content-type', 'application/javascript; charset=utf-8')
  return readFileSync(resolve(process.cwd(), 'node_modules/leaflet/dist/leaflet.js'), 'utf-8')
})
