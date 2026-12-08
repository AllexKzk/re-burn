import { describe, expect, it } from 'vitest'
import { createSafeConfig, redactSecrets, SecretValue } from '../src/core/config'

describe('safe client config', () => {
  it('masks SecretValue in toString and JSON.stringify', () => {
    const raw = 'secret-bearer-token-123'
    const secret = new SecretValue(raw)

    expect(String(secret)).toBe('[REDACTED]')
    expect(JSON.stringify(secret)).toBe('"[REDACTED]"')
    expect(secret.reveal()).toBe(raw)
  })

  it('masks secret fields in config.toJSON()', () => {
    const raw = 'secret-api-token-999'
    const config = createSafeConfig({
      apiBaseUrl: 'https://api.example.test',
      authToken: raw,
    })

    const serialized = JSON.stringify(config)
    expect(serialized).not.toContain(raw)
    expect(JSON.parse(serialized)).toEqual({
      apiBaseUrl: 'https://api.example.test',
      authToken: '[REDACTED]',
    })
  })

  it('redacts secret strings and SecretValue instances in logs', () => {
    const token = new SecretValue('tok-abc-123')
    const message = 'Request failed with tok-abc-123 and extra-secret-456'

    const masked = redactSecrets(message, [token, 'extra-secret-456', null, undefined, ''])
    expect(masked).toBe('Request failed with [REDACTED] and [REDACTED]')
  })
})
