import { describe, expect, it } from 'vitest'
import { keyToBytes } from './usePush'

describe('keyToBytes', () => {
  it('turns the server key (base64url, no padding) into the bytes the browser wants', () => {
    // 65 bytes like a real uncompressed P-256 key: 0x04 followed by 64 bytes
    const original = Uint8Array.from([4, ...Array.from({ length: 64 }, (_, i) => (i * 7 + 3) % 256)])
    const text = btoa(String.fromCharCode(...original)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
    const bytes = keyToBytes(text)
    expect(bytes.length).toBe(65)
    expect([...bytes]).toEqual([...original])
  })
})
