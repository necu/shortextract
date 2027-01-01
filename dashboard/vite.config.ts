import { createReadStream, existsSync, statSync } from 'node:fs'
import { extname, join, normalize, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

const EXTRACTS = normalize(fileURLToPath(new URL('../extracts', import.meta.url)))

const MIME: Record<string, string> = {
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.mp4': 'video/mp4',
  '.webm': 'video/webm',
  '.json': 'application/json; charset=utf-8',
  '.md': 'text/plain; charset=utf-8',
  '.srt': 'text/plain; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
  '.wav': 'audio/wav',
}

/** In dev, serve the real extracts/ folder so frame images, posters and videos load from /extracts/<id>/... */
function serveExtracts(): Plugin {
  type Req = { url?: string; headers?: Record<string, string | string[] | undefined> }
  type Res = {
    setHeader: (k: string, v: string) => void
    statusCode: number
    end: () => void
  }
  const middleware = (req: Req, res: Res, next: () => void) => {
    const url = (req.url ?? '').split('?')[0] ?? ''
    if (!url.startsWith('/extracts/')) return next()
    let rel = ''
    try {
      rel = decodeURIComponent(url.slice('/extracts/'.length))
    } catch {
      return next()
    }
    const file = normalize(join(EXTRACTS, rel))
    if (!file.startsWith(EXTRACTS + sep) || !existsSync(file) || !statSync(file).isFile()) {
      res.statusCode = 404
      res.end()
      return
    }
    const mime = MIME[extname(file).toLowerCase()] ?? 'application/octet-stream'
    const size = statSync(file).size
    const rangeHeader = req.headers?.range
    const range = Array.isArray(rangeHeader) ? rangeHeader[0] : rangeHeader
    const m = range ? /^bytes=(\d*)-(\d*)$/.exec(range.trim()) : null
    if (m && (m[1] !== '' || m[2] !== '')) {
      let start: number
      let end: number
      if (m[1] === '') {
        start = Math.max(0, size - Number(m[2]))
        end = size - 1
      } else {
        start = Number(m[1])
        end = m[2] ? Math.min(Number(m[2]), size - 1) : size - 1
      }
      if (start >= size || start > end) {
        res.statusCode = 416
        res.setHeader('Content-Range', `bytes */${size}`)
        res.end()
        return
      }
      res.statusCode = 206
      res.setHeader('Content-Type', mime)
      res.setHeader('Accept-Ranges', 'bytes')
      res.setHeader('Content-Range', `bytes ${start}-${end}/${size}`)
      res.setHeader('Content-Length', String(end - start + 1))
      createReadStream(file, { start, end }).pipe(res as unknown as NodeJS.WritableStream)
      return
    }
    res.setHeader('Content-Type', mime)
    res.setHeader('Accept-Ranges', 'bytes')
    res.setHeader('Content-Length', String(size))
    createReadStream(file).pipe(res as unknown as NodeJS.WritableStream)
  }
  return {
    name: 'shortextract-serve-extracts',
    configureServer(server) {
      server.middlewares.use(middleware)
    },
    configurePreviewServer(server) {
      server.middlewares.use(middleware)
    },
  }
}

export default defineConfig({
  plugins: [react(), tailwindcss(), serveExtracts()],
  server: { port: 5187, strictPort: false },
})
