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
  const middleware = (req: { url?: string }, res: { setHeader: (k: string, v: string) => void; statusCode: number; end: () => void }, next: () => void) => {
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
    res.setHeader('Content-Type', MIME[extname(file).toLowerCase()] ?? 'application/octet-stream')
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
