const REDACTED = '[REDACTED]'

export class SecretValue {
  readonly #value: string

  constructor(value: string) {
    this.#value = value
  }

  reveal(): string {
    return this.#value
  }

  toString(): string {
    return REDACTED
  }

  toJSON(): string {
    return REDACTED
  }
}

export interface SafeClientConfig {
  readonly apiBaseUrl: string
  readonly authToken: SecretValue | null
  toJSON(): { apiBaseUrl: string; authToken: string | null }
}

export function createSafeConfig(options: {
  apiBaseUrl?: string
  authToken?: string | null
}): SafeClientConfig {
  const apiBaseUrl = options.apiBaseUrl ?? '/api'
  const authToken = options.authToken ? new SecretValue(options.authToken) : null

  return {
    apiBaseUrl,
    authToken,
    toJSON() {
      return {
        apiBaseUrl,
        authToken: authToken ? authToken.toJSON() : null,
      }
    },
  }
}

export function redactSecrets(
  text: string,
  secrets: ReadonlyArray<string | SecretValue | null | undefined>,
): string {
  let masked = text
  for (const item of secrets) {
    if (!item) continue
    const raw = item instanceof SecretValue ? item.reveal() : item
    if (raw) {
      masked = masked.split(raw).join(REDACTED)
    }
  }
  return masked
}
