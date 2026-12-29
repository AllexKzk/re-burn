// @vitest-environment jsdom
import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, test, vi } from 'vitest'
import TombManagerModal from './TombManagerModal.vue'

let cleanup: (() => void) | undefined

afterEach(() => {
  cleanup?.()
  cleanup = undefined
  document.body.innerHTML = ''
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

async function flush() {
  await nextTick()
  await vi.advanceTimersByTimeAsync(10_000)
  await nextTick()
}

async function mountModal(open = true) {
  vi.useFakeTimers()
  const host = document.createElement('div')
  document.body.append(host)
  const onClose = vi.fn()
  const onCompleted = vi.fn()
  const app = createApp(TombManagerModal, {
    open,
    personaId: 'plot-0-0',
    plotLabel: '1 / 1',
    onClose,
    onCompleted,
  })
  app.mount(host)
  cleanup = () => {
    app.unmount()
    host.remove()
  }
  await flush()
  return { onClose, onCompleted }
}

describe('TombManagerModal', () => {
  test('requires mandatory ФИО, supports skipping Q1, and opens overlay settings modal for multiple Telegram exports', async () => {
    const fetchMock = vi.fn().mockImplementation(async (input: string, init?: RequestInit) => {
      if (input.endsWith('/onboarding') && (!init || init.method === 'GET')) {
        return { ok: true, json: async () => ({ onboarding: null }) }
      }
      if (input.endsWith('/personas/plot-0-0')) {
        return { ok: true, json: async () => ({ chunk_count: 0 }) }
      }
      if (input.endsWith('/onboarding/approvers') && init?.method === 'POST') {
        const body = JSON.parse(String(init.body)) as { labels: string[] }
        return {
          ok: true,
          json: async () => ({
            links: body.labels.map((label, i) => ({
              label,
              url: `https://reburn.test/death-confirm/plot-0-0?token=tok-${i}`,
            })),
          }),
        }
      }
      if (input.endsWith('/onboarding') && init?.method === 'POST') {
        return { ok: true, json: async () => ({ onboarding: JSON.parse(String(init.body)) }) }
      }
      if (input.endsWith('/archive') && init?.method === 'POST') {
        return { ok: true, json: async () => ({ indexed_chunks: 4, total_chunks: 4 }) }
      }
      return { ok: false, json: async () => ({}) }
    })
    vi.stubGlobal('fetch', fetchMock)

    const { onCompleted } = await mountModal(true)

    expect(document.body.querySelector('[data-tm-avatar] img')).toBeTruthy()
    expect(document.body.textContent).not.toContain('Аркадий')

    // Mandatory ФИО check
    const form = document.body.querySelector('form') as HTMLFormElement
    form.dispatchEvent(new Event('submit', { cancelable: true }))
    await flush()
    expect(document.body.textContent).toContain('Пожалуйста, введите ФИО')

    // Submit valid ФИО
    const input = document.body.querySelector('[data-tm-input]') as HTMLInputElement
    input.value = 'Петров Алексей Сергеевич'
    input.dispatchEvent(new Event('input'))
    form.dispatchEvent(new Event('submit', { cancelable: true }))
    await flush()

    // Now on Q1: Дата и город рождения, with skip buttons
    expect(document.body.textContent).toContain('дату и город вашего рождения')
    const skipQ1 = document.body.querySelector('[data-tm-skip-question]') as HTMLButtonElement
    expect(skipQ1).toBeTruthy()
    expect(document.body.querySelector('[data-tm-skip-all]')).toBeTruthy()
    skipQ1.click()
    await flush()

    // Now on Q2: Telegram import instructions
    expect(document.body.textContent).toContain('Telegram Desktop')
    const fileInput = document.body.querySelector('[data-tm-file-input]') as HTMLInputElement
    const file1 = new File(['{"messages":[]}'], 'chat1.json', { type: 'application/json' })
    Object.defineProperty(fileInput, 'files', { value: [file1], configurable: true })
    fileInput.dispatchEvent(new Event('change'))
    await flush()

    // Overlay settings modal opens
    const overlay = document.body.querySelector('[data-tm-import-settings-modal]')
    expect(overlay).toBeTruthy()

    // Add a second conversation inside the overlay modal
    const file2 = new File(['{"messages":[]}'], 'chat2.json', { type: 'application/json' })
    Object.defineProperty(fileInput, 'files', { value: [file2], configurable: true })
    fileInput.dispatchEvent(new Event('change'))
    await flush()

    const cards = document.body.querySelectorAll('[data-tm-import-card]')
    expect(cards.length).toBe(2)

    const nameInputs = document.body.querySelectorAll('[data-tm-partner-name]') as NodeListOf<HTMLInputElement>
    nameInputs[0].value = 'Мария'
    nameInputs[0].dispatchEvent(new Event('input'))
    nameInputs[1].value = 'Дмитрий'
    nameInputs[1].dispatchEvent(new Event('input'))

    const statusTriggers = document.body.querySelectorAll('[data-tm-partner-status]') as NodeListOf<HTMLButtonElement>
    statusTriggers[0].click()
    await flush()
    const statusOpt0 = Array.from(document.body.querySelectorAll('.tm-select-option')).find(
      (el) => el.textContent?.trim() === 'Партнёр / Супруг(а)',
    ) as HTMLButtonElement
    statusOpt0.click()
    await flush()

    statusTriggers[1].click()
    await flush()
    const statusOpt1 = Array.from(document.body.querySelectorAll('.tm-select-option')).find(
      (el) => el.textContent?.trim() === 'Друг',
    ) as HTMLButtonElement
    statusOpt1.click()
    await flush()

    const visTriggers = document.body.querySelectorAll('[data-tm-partner-visibility]') as NodeListOf<HTMLButtonElement>
    visTriggers[0].click()
    await flush()
    const visOpt0 = Array.from(document.body.querySelectorAll('.tm-select-option')).find(
      (el) => el.textContent?.includes('Семейная'),
    ) as HTMLButtonElement
    visOpt0.click()
    await flush()

    visTriggers[1].click()
    await flush()
    const visOpt1 = Array.from(document.body.querySelectorAll('.tm-select-option')).find(
      (el) => el.textContent?.includes('Дружеская'),
    ) as HTMLButtonElement
    visOpt1.click()
    await flush()

    // Submit both with 1 button
    const submitAllBtn = document.body.querySelector('[data-tm-submit-imports]') as HTMLButtonElement
    submitAllBtn.click()
    await flush()

    const archiveCalls = fetchMock.mock.calls.filter(([url]) => String(url).endsWith('/archive'))
    expect(archiveCalls.length).toBe(2)
    expect(onCompleted).toHaveBeenCalledTimes(1)
    expect(document.body.querySelector('[data-tm-import-settings-modal]')).toBeNull()
    expect(document.body.textContent).toContain('Все переписки (2) приняты')
    expect(document.body.textContent).toContain('Завещание')

    // Step 3: Will
    const willInput = document.body.querySelector('[data-tm-input]') as HTMLInputElement
    willInput.value = 'Оставляю всё коту'
    willInput.dispatchEvent(new Event('input'))
    const willForm = document.body.querySelector('form') as HTMLFormElement
    willForm.dispatchEvent(new Event('submit', { cancelable: true }))
    await flush()
    expect(document.body.textContent).toContain('персональные ссылки максимум для трёх доверенных лиц')

    // Step 4: Death approver links (add up to 2 and generate)
    const addApproverBtn = document.body.querySelector('[data-tm-add-approver]') as HTMLButtonElement
    addApproverBtn.click()
    await flush()
    const approverInputs = document.body.querySelectorAll('[data-tm-approver-input]') as NodeListOf<HTMLInputElement>
    expect(approverInputs.length).toBe(2)
    approverInputs[0].value = 'Брат'
    approverInputs[0].dispatchEvent(new Event('input'))
    approverInputs[1].value = 'Подруга'
    approverInputs[1].dispatchEvent(new Event('input'))
    const genBtn = document.body.querySelector('[data-tm-generate-links]') as HTMLButtonElement
    genBtn.click()
    await flush()
    expect(document.body.querySelector('[data-tm-approver-links]')).toBeTruthy()
    expect(document.body.textContent).toContain('tok-0')
    expect(document.body.textContent).toContain('tok-1')

    // Step 5: Role usernames
    const famInput = document.body.querySelector('[data-tm-role-family]') as HTMLInputElement
    famInput.value = 'sis_tg, @bro_tg'
    famInput.dispatchEvent(new Event('input'))
    const rolesForm = document.body.querySelector('[data-tm-roles-step]') as HTMLFormElement
    rolesForm.dispatchEvent(new Event('submit', { cancelable: true }))
    await flush()
    expect(document.body.textContent).toContain('приглашения не понадобятся')
  })

  test('supports skipping all remaining optional questions', async () => {
    const fetchMock = vi.fn().mockImplementation(async (input: string, init?: RequestInit) => {
      if (input.endsWith('/onboarding') && (!init || init.method === 'GET')) {
        return {
          ok: true,
          json: async () => ({
            onboarding: {
              persona_id: 'plot-0-0',
              full_name: 'Иванова Анна',
              birth_date_city: null,
              completed: false,
            },
          }),
        }
      }
      if (input.endsWith('/personas/plot-0-0')) {
        return { ok: true, json: async () => ({ chunk_count: 0 }) }
      }
      return { ok: true, json: async () => ({ onboarding: {} }) }
    })
    vi.stubGlobal('fetch', fetchMock)

    await mountModal(true)
    expect(document.body.textContent).toContain('С возвращением, Иванова Анна')

    const skipAll = document.body.querySelector('[data-tm-skip-all]') as HTMLButtonElement
    skipAll.click()
    await flush()

    expect(document.body.textContent).toContain('когда изволите дополнить анкету')
    expect(document.body.querySelector('[data-tm-finish]')).toBeTruthy()
  })
})
