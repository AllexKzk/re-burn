import { describe, expect, test, vi } from 'vitest'
import { streamPersonaChat, type PersonaChatStreamEvent } from './chatStream'

function makeSseStream(chunks: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder()
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk))
      }
      controller.close()
    },
  })
}

describe('streamPersonaChat', () => {
  test('posts user_message and parses chunked status, tool_call, delta, and done SSE events', async () => {
    const events: PersonaChatStreamEvent[] = []
    const stream = makeSseStream([
      'data: {"type":"status","status":"thinking"}\n\ndata: {"type":"tool_call"',
      ',"tool":"search_persona_memory"}\n\n',
      'data: {"type":"delta","delta":"Hello "}\n\n',
      'data: {"type":"delta","delta":"world"}\n\n',
      'data: {"type":"done","reply":{"text":"Hello world","citations":[{"chunk_id":"fact-1","quote":"Tea at 5pm"}],"insufficient_evidence":false,"cited_fact_ids":["fact-1"],"tool_calls_made":["search_persona_memory"]}}\n\n',
    ])

    const mockFetch = vi.fn().mockResolvedValue(
      new Response(stream, {
        status: 200,
        headers: { 'Content-Type': 'text/event-stream' },
      }),
    )

    await streamPersonaChat({
      personaId: 'plot-0-0',
      userMessage: 'Tell me a memory',
      onEvent: (event) => events.push(event),
      fetchImpl: mockFetch,
    })

    expect(mockFetch).toHaveBeenCalledWith(
      '/personas/plot-0-0/chat/stream',
      expect.objectContaining({
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_message: 'Tell me a memory' }),
      }),
    )

    expect(events).toEqual([
      { type: 'status', status: 'thinking' },
      { type: 'tool_call', tool: 'search_persona_memory' },
      { type: 'delta', delta: 'Hello ' },
      { type: 'delta', delta: 'world' },
      {
        type: 'done',
        reply: {
          text: 'Hello world',
          citations: [{ chunk_id: 'fact-1', quote: 'Tea at 5pm' }],
          insufficient_evidence: false,
          cited_fact_ids: ['fact-1'],
          tool_calls_made: ['search_persona_memory'],
        },
      },
    ])
  })

  test('emits streamed error events and handles CRLF frames', async () => {
    const events: PersonaChatStreamEvent[] = []
    const stream = makeSseStream([
      'data: {"type":"status","status":"thinking"}\r\n\r\n',
      'data: {"type":"error","detail":"Upstream model unavailable"}',
    ])

    const mockFetch = vi.fn().mockResolvedValue(
      new Response(stream, {
        status: 200,
        headers: { 'Content-Type': 'text/event-stream' },
      }),
    )

    await streamPersonaChat({
      personaId: 'plot-1-2',
      userMessage: 'Hello',
      onEvent: (event) => events.push(event),
      fetchImpl: mockFetch,
    })

    expect(events).toEqual([
      { type: 'status', status: 'thinking' },
      { type: 'error', detail: 'Upstream model unavailable' },
    ])
  })

  test('throws on non-OK HTTP response and never parses body', async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: 'Validation error' }), { status: 422 }),
    )

    await expect(
      streamPersonaChat({
        personaId: 'plot-0-0',
        userMessage: 'Hello',
        onEvent: vi.fn(),
        fetchImpl: mockFetch,
      }),
    ).rejects.toThrow('Chat stream request failed (422).')
  })

  test('rejects blank userMessage or personaId without calling fetch', async () => {
    const mockFetch = vi.fn()

    await expect(
      streamPersonaChat({
        personaId: 'plot-0-0',
        userMessage: '   ',
        onEvent: vi.fn(),
        fetchImpl: mockFetch,
      }),
    ).rejects.toThrow('Message cannot be empty.')

    await expect(
      streamPersonaChat({
        personaId: '  ',
        userMessage: 'Hello',
        onEvent: vi.fn(),
        fetchImpl: mockFetch,
      }),
    ).rejects.toThrow('Persona ID is required.')

    expect(mockFetch).not.toHaveBeenCalled()
  })

  test('emits an error event when an SSE frame contains malformed JSON', async () => {
    const events: PersonaChatStreamEvent[] = []
    const stream = makeSseStream(['data: {not-valid-json}\n\n'])
    const mockFetch = vi.fn().mockResolvedValue(new Response(stream, { status: 200 }))

    await streamPersonaChat({
      personaId: 'plot-0-0',
      userMessage: 'Hello',
      onEvent: (event) => events.push(event),
      fetchImpl: mockFetch,
    })

    expect(events).toEqual([{ type: 'error', detail: 'Malformed stream event received.' }])
  })
})
