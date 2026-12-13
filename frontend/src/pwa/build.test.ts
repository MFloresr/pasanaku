import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'

/** Builds the app for real into a temporary folder and checks what makes it an installable PWA. */
describe('PWA build', () => {
  let out = ''
  const read = (file: string) => readFileSync(join(out, file), 'utf-8')

  beforeAll(() => {
    out = mkdtempSync(join(tmpdir(), 'pasanaku-pwa-'))
    const env = { ...process.env }
    delete env.VITEST // the PWA plugin is skipped in unit tests, but this build must include it
    execFileSync(process.execPath, ['node_modules/vite/bin/vite.js', 'build', '--outDir', out, '--emptyOutDir', '--logLevel', 'error'], { env, stdio: 'pipe' })
  }, 120_000)

  afterAll(() => rmSync(out, { recursive: true, force: true }))

  it('generates the manifest with the data needed to install', () => {
    const manifest = JSON.parse(read('manifest.webmanifest'))
    expect(manifest).toMatchObject({ name: 'Pasanaku', short_name: 'Pasanaku', display: 'standalone', start_url: '/', lang: 'es' })
    expect(manifest.description).toBeTruthy()
    expect(manifest.theme_color).toMatch(/^#/)
    expect(manifest.background_color).toMatch(/^#/)
    const sizes = manifest.icons.map((i: { sizes: string; purpose: string }) => `${i.sizes}:${i.purpose}`)
    expect(sizes).toEqual(expect.arrayContaining(['192x192:any', '512x512:any', '512x512:maskable']))
    for (const icon of manifest.icons) expect(existsSync(join(out, icon.src))).toBe(true)
  })

  it('links the manifest from the page', () => {
    expect(read('index.html')).toContain('rel="manifest" href="/manifest.webmanifest"')
  })

  it('generates the service worker, which precaches the offline page and the static assets', () => {
    expect(existsSync(join(out, 'sw.js'))).toBe(true)
    const worker = read('sw.js')
    expect(worker).toContain('offline.html')
    expect(worker).toMatch(/assets\/[\w-]+\.js/)
    expect(worker).toContain('/api/') // the rule that sends API calls straight to the network
    expect(existsSync(join(out, 'offline.html'))).toBe(true)
  })

  it('ships the image for link previews without precaching it', () => {
    const image = read('index.html').match(/property="og:image" content="https:\/\/[^/]+\/([^"]+)"/)?.[1]
    expect(image).toBe('og-image.png')
    expect(existsSync(join(out, image!))).toBe(true)
    expect(read('sw.js')).not.toContain('og-image')
  })

  it('never precaches the page itself or anything from the API', () => {
    const urls = [...read('sw.js').matchAll(/"?url"?\s*:\s*[`"']([^`"']+)[`"']/g)].map((m) => m[1])
    expect(urls.length).toBeGreaterThan(5)
    expect(urls).not.toContain('index.html')
    expect(urls.some((u) => u.includes('api'))).toBe(false)
  })
})
