import { AxiosError, type AxiosResponse } from 'axios'
import { describe, expect, it } from 'vitest'
import { blobErrorMessage, filenameFromDisposition } from './download'

describe('filenameFromDisposition', () => {
  it('reads the name the server chose', () => {
    expect(filenameFromDisposition('attachment; filename="pasanaku-oficina-2026-10-21.csv"', 'x.csv')).toBe('pasanaku-oficina-2026-10-21.csv')
    expect(filenameFromDisposition("attachment; filename*=UTF-8''pasanaku%20caf%C3%A9.pdf", 'x.pdf')).toBe('pasanaku café.pdf')
  })
  it('falls back when there is no header', () => {
    expect(filenameFromDisposition(undefined, 'pasanaku-historial.csv')).toBe('pasanaku-historial.csv')
    expect(filenameFromDisposition('attachment', 'f.pdf')).toBe('f.pdf')
  })
  it('never accepts a path from the server', () => {
    expect(filenameFromDisposition('attachment; filename="../../etc/passwd"', 'f.csv')).toBe('passwd')
  })
})

describe('blobErrorMessage', () => {
  const failure = (status: number, body: string) =>
    new AxiosError('fail', 'ERR_BAD_REQUEST', undefined, undefined, {
      status,
      data: new Blob([body], { type: 'application/json' }),
    } as AxiosResponse)

  it('reads the API message out of a blob', async () => {
    expect(await blobErrorMessage(failure(400, '{"from":["Usa el formato AAAA-MM-DD."],"code":"validation_error"}'))).toBe('Usa el formato AAAA-MM-DD.')
    expect(await blobErrorMessage(failure(429, '{"detail":"Demasiadas peticiones."}'))).toBe('Demasiadas peticiones.')
  })
  it('uses the generic message when the body is not JSON', async () => {
    expect(await blobErrorMessage(failure(500, 'boom'))).toMatch(/servidor/i)
  })
})
