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
    const mockFetch = vi.fn().mockResolvedValue(
      makeSseResponse([
        'data: {"type":"status","status":"thinking"}\n\n',
        'data: {"type":"tool_call","tool":"search_persona_memory"}\n\n',
        'data: {"type":"delta","delta":"I loved "}\n\n',
        'data: {"type":"delta","delta":"gardening."}\n\n',
        'data: {"type":"done","reply":{"text":"I loved gardening.","cited_fact_ids":["fact-7"],"tool_calls_made":["search_persona_memory"]}}\n\n',
      ]),
    )
    vi.stubGlobal('fetch', mockFetch)

    const element = await mountDrawer('plot-0-0', '1 / 1')
    const input = element.querySelector('[data-chat-input]') as HTMLInputElement
    const form = element.querySelector('[data-chat-form]') as HTMLFormElement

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
    expect(element.querySelector('[data-chat-reply]')?.textContent).toContain('I loved gardening.')
    expect(element.querySelector('[data-chat-tools]')?.textContent).toContain('search_persona_memory')
    expect(element.querySelector('[data-chat-citations]')?.textContent).toContain('fact-7')
  })

  test('displays streamed error events in an alert', async () => {
    const mockFetch = vi.fn().mockResolvedValue(
      makeSseResponse(['data: {"type":"error","detail":"Persona unavailable"}\n\n']),
    )
    vi.stubGlobal('fetch', mockFetch)

    const element = await mountDrawer('plot-2-1', '3 / 2')
    const input = element.querySelector('[data-chat-input]') as HTMLInputElement
    const form = element.querySelector('[data-chat-form]') as HTMLFormElement

    input.value = 'Hello?'
    input.dispatchEvent(new Event('input'))
    form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))

    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()

    expect(element.querySelector('[role="alert"]')?.textContent).toContain('Persona unavailable')
  })
})
