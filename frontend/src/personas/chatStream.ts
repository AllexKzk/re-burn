export interface Citation {
  readonly chunk_id: string
  readonly quote: string
}

export interface PersonaReply {
  readonly text: string
  readonly citations?: readonly Citation[]
  readonly insufficient_evidence?: boolean
  readonly cited_fact_ids: string[]
  readonly tool_calls_made: string[]
}

export type PersonaChatStreamEvent =
  | { readonly type: 'status'; readonly status: string }
  | { readonly type: 'tool_call'; readonly tool: string }
  | { readonly type: 'delta'; readonly delta: string }
  | { readonly type: 'done'; readonly reply: PersonaReply }
  | { readonly type: 'error'; readonly detail: string }

export interface ChatHistoryTurn {
  readonly role: 'user' | 'assistant'
  readonly content: string
}

export interface StreamPersonaChatOptions {
  readonly personaId: string
  readonly userMessage: string
  readonly history?: readonly ChatHistoryTurn[]
  readonly onEvent: (event: PersonaChatStreamEvent) => void
  readonly signal?: AbortSignal
  readonly fetchImpl?: typeof fetch
}

function parseSseBlock(block: string): PersonaChatStreamEvent | null {
  const dataLines = block
    .split('\n')
    .filter((line) => line.startsWith('data:'))
    .map((line) => line.slice(5).trimStart())

  if (dataLines.length === 0) return null
  const raw = dataLines.join('\n')
  if (!raw) return null

  try {
    return JSON.parse(raw) as PersonaChatStreamEvent
  } catch {
    return { type: 'error', detail: 'Malformed stream event received.' }
  }
}

async function consumeSseBody(
  body: ReadableStream<Uint8Array>,
  onEvent: (event: PersonaChatStreamEvent) => void,
): Promise<void> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n')
    let boundary = buffer.indexOf('\n\n')
    while (boundary !== -1) {
      const block = buffer.slice(0, boundary)
      buffer = buffer.slice(boundary + 2)
      const event = parseSseBlock(block)
      if (event) onEvent(event)
      boundary = buffer.indexOf('\n\n')
    }
  }

  const trailing = parseSseBlock(buffer.trim())
  if (trailing) onEvent(trailing)
}

export async function streamPersonaChat(options: StreamPersonaChatOptions): Promise<void> {
  const personaId = options.personaId.trim()
  const userMessage = options.userMessage.trim()
  if (!personaId) throw new Error('Persona ID is required.')
  if (!userMessage) throw new Error('Message cannot be empty.')

  const fetchFn = options.fetchImpl ?? fetch
  const payload: Record<string, unknown> = { user_message: userMessage }
  if (options.history && options.history.length > 0) {
    payload.history = options.history.slice(-12)
  }
  const response = await fetchFn(`/personas/${encodeURIComponent(personaId)}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal: options.signal,
  })

  if (!response.ok || !response.body) {
    throw new Error(`Chat stream request failed (${response.status}).`)
  }

  await consumeSseBody(response.body, options.onEvent)
}
