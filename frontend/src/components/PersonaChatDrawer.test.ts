// @vitest-environment jsdom
import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, test, vi } from 'vitest'
import PersonaChatDrawer from './PersonaChatDrawer.vue'

function makeSseResponse(frames: string[]): Response {
  const encoder = new TextEncoder()
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const frame of frames) {
        controller.enqueue(encoder.encode(frame))
      }
      controller.close()
    },
  })
  return new Response(stream, {
    status: 200,
    headers: { 'Content-Type': 'text/event-stream' },
  })
}

let cleanup: (() => void) | undefined

afterEach(() => {
  cleanup?.()
  cleanup = undefined
  vi.unstubAllGlobals()
})

async function mountDrawer(personaId = 'plot-0-0', plotLabel = '1 / 1') {
  const element = document.createElement('div')
  document.body.append(element)
  const app = createApp(PersonaChatDrawer, { personaId, plotLabel })
  app.mount(element)
  cleanup = () => {
    app.unmount()
    element.remove()
  }
  await nextTick()
  return element
}

describe('PersonaChatDrawer', () => {
  test('streams status, tool calls, reply text, and cited facts on submit', async () => {
    const mockFetch = vi.fn().mockImplementation(async (input: string) => {
      if (input.endsWith('/chat/stream')) {
        return makeSseResponse([
          'data: {"type":"status","status":"thinking"}\n\n',
          'data: {"type":"tool_call","tool":"search_persona_memory"}\n\n',
          'data: {"type":"delta","delta":"I loved "}\n\n',
          'data: {"type":"delta","delta":"gardening."}\n\n',
          'data: {"type":"done","reply":{"text":"I loved gardening.","cited_fact_ids":["fact-7"],"tool_calls_made":["search_persona_memory"]}}\n\n',
        ])
      }
      return {
        ok: true,
        json: async () => ({ chunk_count: 2, profile: { tone: 'warm' } }),
      }
    })
    vi.stubGlobal('fetch', mockFetch)

    const element = await mountDrawer('plot-0-0', '1 / 1')
    ;(element.querySelector('[data-open-chat]') as HTMLButtonElement).click()
    await nextTick()
    const input = document.body.querySelector('[data-chat-input]') as HTMLInputElement
    const form = document.body.querySelector('[data-chat-form]') as HTMLFormElement

    input.value = 'What did you enjoy?'
    input.dispatchEvent(new Event('input'))
    form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))

    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()

    expect(mockFetch).toHaveBeenCalledWith(
      '/personas/plot-0-0/chat/stream',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ user_message: 'What did you enjoy?' }),
      }),
    )
    expect(document.body.querySelector('[data-chat-reply]')?.textContent).toContain('I loved gardening.')
    expect(document.body.querySelector('[data-chat-tools]')?.textContent).toContain('search_persona_memory')
    expect(document.body.querySelector('[data-chat-citations]')?.textContent).toContain('#fact-7')
    expect(element.querySelector('[data-persona-status]')?.textContent).toContain('2 chunks indexed')
  })

  test('loads and displays chunk contents when clicking a cited chunk chip', async () => {
    const mockFetch = vi.fn().mockImplementation(async (input: string) => {
      if (input.endsWith('/chat/stream')) {
        return makeSseResponse([
          'data: {"type":"done","reply":{"text":"I loved gardening.","cited_fact_ids":["fact-7"],"tool_calls_made":[]}}\n\n',
        ])
      }
      if (input.endsWith('/chunks/fact-7')) {
        return {
          ok: true,
          json: async () => ({
            persona_id: 'plot-0-0',
            fact_id: 'fact-7',
            content: '[2026-01-01] Elena: I spent all Sunday gardening.',
            visibility: 'public',
          }),
        }
      }
      return {
        ok: true,
        json: async () => ({ chunk_count: 1, profile: { tone: 'warm' } }),
      }
    })
    vi.stubGlobal('fetch', mockFetch)

    const element = await mountDrawer('plot-0-0', '1 / 1')
    ;(element.querySelector('[data-open-chat]') as HTMLButtonElement).click()
    await nextTick()
    const input = document.body.querySelector('[data-chat-input]') as HTMLInputElement
    const form = document.body.querySelector('[data-chat-form]') as HTMLFormElement

    input.value = 'What did you enjoy?'
    input.dispatchEvent(new Event('input'))
    form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))

    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()

    const chip = document.body.querySelector('[data-chat-citations]') as HTMLButtonElement
    chip.click()
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()

    expect(mockFetch).toHaveBeenCalledWith('/personas/plot-0-0/chunks/fact-7')
    expect(document.body.querySelector('[data-chunk-preview]')?.textContent).toContain(
      '[2026-01-01] Elena: I spent all Sunday gardening.',
    )
  })

  test('displays streamed error events in an alert', async () => {
    const mockFetch = vi.fn().mockImplementation(async (input: string) => {
      if (input.endsWith('/chat/stream')) {
        return makeSseResponse(['data: {"type":"error","detail":"Persona unavailable"}\n\n'])
      }
      return { ok: true, json: async () => ({ chunk_count: 0, profile: null }) }
    })
    vi.stubGlobal('fetch', mockFetch)

    const element = await mountDrawer('plot-2-1', '3 / 2')
    ;(element.querySelector('[data-open-chat]') as HTMLButtonElement).click()
    await nextTick()
    const input = document.body.querySelector('[data-chat-input]') as HTMLInputElement
    const form = document.body.querySelector('[data-chat-form]') as HTMLFormElement

    input.value = 'Hello?'
    input.dispatchEvent(new Event('input'))
    form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))

    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()

    expect(document.body.querySelector('[role="alert"]')?.textContent).toContain('Persona unavailable')
  })

  test('uploads Telegram archive JSON and updates indexed status', async () => {
    const mockFetch = vi.fn().mockImplementation(async (input: string, init?: RequestInit) => {
      if (input.endsWith('/archive') && init?.method === 'POST') {
        return {
          ok: true,
          json: async () => ({
            indexed_chunks: 4,
            total_chunks: 4,
            profile: { tone: 'reflective' },
          }),
        }
      }
      return { ok: true, json: async () => ({ chunk_count: 0, profile: null }) }
    })
    vi.stubGlobal('fetch', mockFetch)

    const element = await mountDrawer('plot-1-1', '2 / 2')
    ;(element.querySelector('[data-open-chat]') as HTMLButtonElement).click()
    await nextTick()
    const fileInput = document.body.querySelector('[data-archive-input]') as HTMLInputElement
    const file = new File(['{"messages": []}'], 'result.json', { type: 'application/json' })
    Object.defineProperty(fileInput, 'files', { value: [file] })
    fileInput.dispatchEvent(new Event('change'))
    await nextTick()

    const archiveForm = document.body.querySelector('[data-archive-form]') as HTMLFormElement
    archiveForm.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))

    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()

    expect(mockFetch).toHaveBeenCalledWith(
      '/personas/plot-1-1/archive',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(document.body.querySelector('[data-upload-status]')?.textContent).toContain('Indexed 4 new (4 total, tone: reflective).')
  })
})
