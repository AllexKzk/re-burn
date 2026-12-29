<script setup lang="ts">
import { FastArrowRight, IconoirProvider, NavArrowDown, NavArrowRight, SendDiagonal } from '@iconoir/vue'
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import tombManagerAvatar from '../assets/tomb-manager-avatar.jpg'

type VisibilityCircle = 'public' | 'family' | 'friends' | 'colleagues'
type ChatStep =
  | 'full_name'
  | 'birth_info'
  | 'telegram_import'
  | 'will_text'
  | 'death_approvers'
  | 'role_usernames'
  | 'done'

interface ApproverLink {
  label: string
  url: string
}

interface ChatMessage {
  id: number
  sender: 'manager' | 'user'
  text: string
  displayedText: string
  isTyping?: boolean
  instructions?: string[]
  links?: ApproverLink[]
}

interface QueuedImport {
  id: number
  file: File
  partnerName: string
  partnerStatus: string
  visibility: VisibilityCircle
}

interface OnboardingRecord {
  persona_id: string
  full_name: string
  birth_date_city: string | null
  has_will?: boolean
  death_approver_count?: number
  role_usernames?: {
    family: string[]
    friends: string[]
    colleagues: string[]
  }
  completed: boolean
}

const props = defineProps<{
  open: boolean
  personaId: string
  plotLabel: string
}>()

const emit = defineEmits<{
  close: []
  completed: []
}>()

const PARTNER_STATUS_OPTIONS = [
  'Партнёр / Супруг(а)',
  'Родственник',
  'Друг',
  'Коллега',
  'Знакомый',
  'Другое',
]

const VISIBILITY_OPTIONS: Array<{ value: VisibilityCircle; label: string }> = [
  { value: 'public', label: 'Публичная (доступна всем)' },
  { value: 'family', label: 'Семейная (роль: Семья)' },
  { value: 'friends', label: 'Дружеская (роль: Друзья)' },
  { value: 'colleagues', label: 'Рабочая (роль: Коллеги)' },
]

const messages = ref<ChatMessage[]>([])
const step = ref<ChatStep>('full_name')
const textInput = ref('')
const inputError = ref('')
const saving = ref(false)

const fullName = ref('')
const birthDateCity = ref<string | null>(null)
const willText = ref<string | null>(null)
const approverLabels = ref<string[]>([''])
const copiedLinkUrl = ref<string | null>(null)
const familyUsernames = ref('')
const friendsUsernames = ref('')
const colleaguesUsernames = ref('')
const hasExistingChunks = ref(false)

const feedRef = ref<HTMLElement | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)

// Overlay settings modal state
const importModalOpen = ref(false)
const queuedImports = ref<QueuedImport[]>([])
const importError = ref('')
const importing = ref(false)
const importProgressText = ref('')
const openDropdown = ref<{ id: number; field: 'status' | 'visibility' } | null>(null)

function toggleDropdown(id: number, field: 'status' | 'visibility') {
  if (importing.value) return
  if (openDropdown.value?.id === id && openDropdown.value.field === field) {
    openDropdown.value = null
  } else {
    openDropdown.value = { id, field }
  }
}

function isDropdownOpen(id: number, field: 'status' | 'visibility'): boolean {
  return openDropdown.value?.id === id && openDropdown.value.field === field
}

function getVisibilityLabel(value: VisibilityCircle): string {
  return VISIBILITY_OPTIONS.find((opt) => opt.value === value)?.label ?? value
}

function selectPartnerStatus(item: QueuedImport, status: string) {
  item.partnerStatus = status
  openDropdown.value = null
}

function selectVisibility(item: QueuedImport, visibility: VisibilityCircle) {
  item.visibility = visibility
  openDropdown.value = null
}

let nextMsgId = 1
let nextImportId = 1
let activeTypeTimer: ReturnType<typeof setInterval> | null = null
const typingQueue: number[] = []

function clearTypingTimer() {
  if (activeTypeTimer !== null) {
    clearInterval(activeTypeTimer)
    activeTypeTimer = null
  }
}

function finishMessageTyping(msgId: number) {
  const msg = messages.value.find((m) => m.id === msgId)
  if (msg) {
    msg.displayedText = msg.text
    msg.isTyping = false
  }
}

function flushAllTyping() {
  clearTypingTimer()
  typingQueue.length = 0
  for (const msg of messages.value) {
    if (msg.isTyping || msg.displayedText !== msg.text) {
      msg.displayedText = msg.text
      msg.isTyping = false
    }
  }
}

function startNextQueuedTyping() {
  if (activeTypeTimer !== null || typingQueue.length === 0) return
  const targetId = typingQueue[0]
  const msg = messages.value.find((m) => m.id === targetId)
  if (!msg) {
    typingQueue.shift()
    startNextQueuedTyping()
    return
  }

  msg.isTyping = true
  activeTypeTimer = setInterval(() => {
    const current = messages.value.find((m) => m.id === targetId)
    if (!current) {
      clearTypingTimer()
      typingQueue.shift()
      startNextQueuedTyping()
      return
    }
    const nextLen = Math.min(current.text.length, current.displayedText.length + 2)
    current.displayedText = current.text.slice(0, nextLen)
    void scrollToBottom()

    if (nextLen >= current.text.length) {
      current.isTyping = false
      clearTypingTimer()
      typingQueue.shift()
      startNextQueuedTyping()
    }
  }, 16)
}

function addMessage(
  sender: 'manager' | 'user',
  text: string,
  instructions?: string[],
  links?: ApproverLink[],
) {
  const id = nextMsgId++
  if (sender === 'user') {
    flushAllTyping()
    messages.value.push({ id, sender, text, displayedText: text, isTyping: false, instructions, links })
    void scrollToBottom()
    return
  }
  messages.value.push({ id, sender, text, displayedText: '', isTyping: true, instructions, links })
  typingQueue.push(id)
  startNextQueuedTyping()
  void scrollToBottom()
}

onBeforeUnmount(() => {
  clearTypingTimer()
  typingQueue.length = 0
})

async function scrollToBottom() {
  await nextTick()
  if (feedRef.value) {
    feedRef.value.scrollTop = feedRef.value.scrollHeight
  }
}

function resetConversation() {
  clearTypingTimer()
  typingQueue.length = 0
  messages.value = []
  textInput.value = ''
  inputError.value = ''
  importModalOpen.value = false
  queuedImports.value = []
  importError.value = ''
  importProgressText.value = ''
  approverLabels.value = ['']
  copiedLinkUrl.value = null
  familyUsernames.value = ''
  friendsUsernames.value = ''
  colleaguesUsernames.value = ''
}

function startFreshFlow() {
  step.value = 'full_name'
  fullName.value = ''
  birthDateCity.value = null
  willText.value = null
  addMessage(
    'manager',
    `Доброго времени суток. Благодарю за приобретение участка ${props.plotLabel} — весьма благоразумное вложение в собственную вечность. Будьте любезны указать ваше полное ФИО: без этой формальности мы, увы, не сможем приступить к оформлению.`,
  )
}

function resumeExistingFlow(record: OnboardingRecord) {
  fullName.value = record.full_name
  birthDateCity.value = record.birth_date_city
  if (record.role_usernames) {
    familyUsernames.value = record.role_usernames.family.join(', ')
    friendsUsernames.value = record.role_usernames.friends.join(', ')
    colleaguesUsernames.value = record.role_usernames.colleagues.join(', ')
  }
  if (!record.birth_date_city) {
    step.value = 'birth_info'
    addMessage(
      'manager',
      `С возвращением, ${record.full_name}. Приятно видеть, что вы решили уделить должное внимание деталям участка ${props.plotLabel}.`,
    )
    askBirthInfo()
  } else if (!hasExistingChunks.value) {
    step.value = 'telegram_import'
    addMessage(
      'manager',
      `С возвращением, ${record.full_name}. Базовые формальности уже улажены — полагаю, вы созрели для импорта переписок из Telegram?`,
    )
    askTelegramImport()
  } else if (!record.has_will) {
    step.value = 'will_text'
    addMessage('manager', `С возвращением, ${record.full_name}. Продолжим с завещания.`)
    askWill()
  } else if (!record.death_approver_count) {
    step.value = 'death_approvers'
    addMessage('manager', `С возвращением, ${record.full_name}. Осталось назначить доверенных лиц.`)
    askDeathApprovers()
  } else {
    step.value = 'role_usernames'
    addMessage('manager', `С возвращением, ${record.full_name}. Уточним круг допущенных лиц.`)
    askRoleUsernames()
  }
}

function askBirthInfo() {
  addMessage(
    'manager',
    'Первый деликатный вопрос (необязательный): соблаговолите указать дату и город вашего рождения — скажем, «14 мая 1990, Санкт-Петербург». Если, конечно, вы не предпочитаете окутывать своё происхождение тайной.',
  )
}

function askTelegramImport() {
  addMessage(
    'manager',
    'Второй вопрос (необязательный), но наиболее показательный: импорт переписок из Telegram. Без живой речи цифровой образ звучит, простите за прямоту, как дежурный некролог. Порядок действий элементарен:',
    [
      'Откройте Telegram Desktop на компьютере.',
      'Перейдите в нужный чат → нажмите «⋮» → «Экспорт истории чата» (либо Настройки → Продвинутые → Экспорт данных Telegram).',
      'В формате экспорта непременно выберите JSON (файл result.json).',
      'Нажмите кнопку ниже и передайте мне полученный файл.',
    ],
  )
}

function askWill() {
  addMessage(
    'manager',
    'Вопрос третий (необязательный): Завещание. Оно будет запечатано в цифровом сейфе и раскрыто исключительно после подтверждения вашей смерти. Что прикажете передать потомкам?',
  )
}

function askDeathApprovers() {
  addMessage(
    'manager',
    'Вопрос четвёртый (необязательный): кто осмелится засвидетельствовать ваш уход? Я могу сгенерировать персональные ссылки максимум для трёх доверенных лиц, от которых должен прийти апрув о смерти.',
  )
}

function askRoleUsernames() {
  addMessage(
    'manager',
    'И последний штрих (необязательный): укажите Telegram @username для ролей — родственников, друзей и коллег (через запятую). Так нам не придётся утомлять себя рассылкой приглашений всему свету.',
  )
}

async function initModal() {
  resetConversation()
  try {
    const [onboardingRes, statusRes] = await Promise.all([
      fetch(`/personas/${encodeURIComponent(props.personaId)}/onboarding`),
      fetch(`/personas/${encodeURIComponent(props.personaId)}`),
    ])
    if (statusRes.ok) {
      const statusData = (await statusRes.json()) as { chunk_count?: number }
      hasExistingChunks.value = (statusData.chunk_count ?? 0) > 0
    }
    if (onboardingRes.ok) {
      const data = (await onboardingRes.json()) as { onboarding?: OnboardingRecord | null }
      if (data.onboarding?.full_name) {
        resumeExistingFlow(data.onboarding)
        return
      }
    }
  } catch {
    // Fallback to fresh scripted flow when offline/mocked
  }
  startFreshFlow()
}

watch(
  () => [props.open, props.personaId] as const,
  ([isOpen]) => {
    if (isOpen) {
      void initModal()
    }
  },
  { immediate: true },
)

function parseUsernameList(raw: string): string[] {
  return raw
    .split(/[\s,;]+/)
    .map((item) => item.trim().replace(/^@+/, ''))
    .filter(Boolean)
    .map((item) => `@${item}`)
}

async function persistOnboarding(
  completed: boolean,
  options?: { includeRoles?: boolean },
): Promise<boolean> {
  saving.value = true
  inputError.value = ''
  try {
    const body: Record<string, unknown> = {
      full_name: fullName.value,
      birth_date_city: birthDateCity.value,
      completed,
    }
    if (willText.value !== null) {
      body.will_text = willText.value
    }
    if (options?.includeRoles) {
      body.role_usernames = {
        family: parseUsernameList(familyUsernames.value),
        friends: parseUsernameList(friendsUsernames.value),
        colleagues: parseUsernameList(colleaguesUsernames.value),
      }
    }
    const res = await fetch(`/personas/${encodeURIComponent(props.personaId)}/onboarding`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    if (!res.ok) {
      const errBody = (await res.json().catch(() => ({}))) as { detail?: string }
      inputError.value = typeof errBody.detail === 'string' ? errBody.detail : 'Не удалось сохранить данные.'
      return false
    }
    return true
  } catch {
    inputError.value = 'Ошибка сети при сохранении данных.'
    return false
  } finally {
    saving.value = false
  }
}

async function submitTextStep() {
  const cleaned = textInput.value.trim()
  if (step.value === 'full_name') {
    if (!cleaned) {
      inputError.value = 'Пожалуйста, введите ФИО — это обязательное поле.'
      return
    }
    fullName.value = cleaned
    const ok = await persistOnboarding(false)
    if (!ok) return
    addMessage('user', cleaned)
    textInput.value = ''
    addMessage(
      'manager',
      `Превосходно, ${cleaned}. Имя зафиксировано в реестре. Разумеется, вы вольны ограничиться сухим минимумом, но приличествующий вашему положению мемориал требует штрихов — чтобы будущие собеседники не довольствовались домыслами. При желании можете пропустить эти любезности и вернуться позже.`,
    )
    step.value = 'birth_info'
    askBirthInfo()
    return
  }

  if (step.value === 'birth_info') {
    if (!cleaned) {
      inputError.value = 'Укажите дату и город рождения либо воспользуйтесь кнопкой «Пропустить вопрос».'
      return
    }
    birthDateCity.value = cleaned
    const ok = await persistOnboarding(false)
    if (!ok) return
    addMessage('user', cleaned)
    textInput.value = ''
    addMessage('manager', 'Весьма примечательно. Записано с должным почтением.')
    step.value = 'telegram_import'
    askTelegramImport()
    return
  }

  if (step.value === 'will_text') {
    if (!cleaned) {
      inputError.value = 'Введите текст завещания либо нажмите «Пропустить вопрос».'
      return
    }
    willText.value = cleaned
    const ok = await persistOnboarding(false)
    if (!ok) return
    addMessage('user', 'Завещание передано и запечатано.')
    textInput.value = ''
    addMessage('manager', 'Принято и запечатано. До подтверждения кончины содержимое останется строжайшей тайной.')
    step.value = 'death_approvers'
    askDeathApprovers()
  }
}

function addApproverField() {
  if (approverLabels.value.length < 3) {
    approverLabels.value.push('')
  }
}

function removeApproverField(idx: number) {
  if (approverLabels.value.length > 1) {
    approverLabels.value.splice(idx, 1)
  }
}

async function generateApproverLinks() {
  const cleanedLabels = approverLabels.value
    .map((label, idx) => label.trim() || `Доверенное лицо ${idx + 1}`)
    .slice(0, 3)

  saving.value = true
  inputError.value = ''
  try {
    const res = await fetch(`/personas/${encodeURIComponent(props.personaId)}/onboarding/approvers`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ labels: cleanedLabels }),
    })
    if (!res.ok) {
      const errBody = (await res.json().catch(() => ({}))) as { detail?: string }
      inputError.value = typeof errBody.detail === 'string' ? errBody.detail : 'Не удалось сгенерировать ссылки.'
      return
    }
    const data = (await res.json()) as { links: ApproverLink[] }
    addMessage('user', `Сгенерированы персональные ссылки (${data.links.length})`)
    addMessage(
      'manager',
      'Персональные ссылки для подтверждения смерти готовы. Передайте их выбранным лицам:',
      undefined,
      data.links,
    )
    step.value = 'role_usernames'
    askRoleUsernames()
  } catch {
    inputError.value = 'Ошибка сети при генерации ссылок.'
  } finally {
    saving.value = false
  }
}

async function copyApproverLink(url: string) {
  copiedLinkUrl.value = url
  try {
    await navigator.clipboard?.writeText(url)
  } catch {
    // Clipboard API may be unavailable in headless tests
  }
}

async function submitRoleUsernames() {
  const family = parseUsernameList(familyUsernames.value)
  const friends = parseUsernameList(friendsUsernames.value)
  const colleagues = parseUsernameList(colleaguesUsernames.value)
  if (!family.length && !friends.length && !colleagues.length) {
    inputError.value = 'Укажите хотя бы один @username или нажмите «Пропустить вопрос».'
    return
  }
  const ok = await persistOnboarding(true, { includeRoles: true })
  if (!ok) return
  addMessage(
    'user',
    `Назначены роли — Родственники: ${family.length}, Друзья: ${friends.length}, Коллеги: ${colleagues.length}`,
  )
  step.value = 'done'
  addMessage(
    'manager',
    'Превосходно. Все круги доступа распределены, приглашения не понадобятся. Ваш цифровой мемориал оформлен с безупречным вкусом. Честь имею.',
  )
  emit('completed')
}

async function skipCurrentQuestion() {
  inputError.value = ''
  textInput.value = ''
  addMessage('user', 'Пропустить вопрос')
  if (step.value === 'birth_info') {
    addMessage('manager', 'Как угодно. Не смею настаивать.')
    step.value = 'telegram_import'
    askTelegramImport()
  } else if (step.value === 'telegram_import') {
    addMessage('manager', 'Что ж, обойдёмся без архивов — пока что.')
    step.value = 'will_text'
    askWill()
  } else if (step.value === 'will_text') {
    addMessage('manager', 'Загадочность вам к лицу. Перейдём к вопросу о доверенных лицах.')
    step.value = 'death_approvers'
    askDeathApprovers()
  } else if (step.value === 'death_approvers') {
    addMessage('manager', 'Весьма беспечно, но решение за вами.')
    step.value = 'role_usernames'
    askRoleUsernames()
  } else if (step.value === 'role_usernames') {
    await persistOnboarding(true)
    step.value = 'done'
    addMessage(
      'manager',
      'Весьма сдержанно. Впрочем, двери моего кабинета всегда открыты — вернётесь, когда сочтёте нужным завершить начатое.',
    )
  }
}

async function skipAllRemaining() {
  inputError.value = ''
  textInput.value = ''
  addMessage('user', 'Пропустить всё остальное')
  await persistOnboarding(false)
  step.value = 'done'
  addMessage(
    'manager',
    'Разумеется, ваше время бесценно. Базовые сведения учтены; когда изволите дополнить анкету — буду рад оказать содействие.',
  )
}

function triggerFilePicker() {
  importError.value = ''
  fileInputRef.value?.click()
}

function onFileSelected(event: Event) {
  const target = event.target as HTMLInputElement
  const files = target.files ? Array.from(target.files) : []
  if (!files.length) return

  for (const file of files) {
    queuedImports.value.push({
      id: nextImportId++,
      file,
      partnerName: '',
      partnerStatus: PARTNER_STATUS_OPTIONS[0],
      visibility: 'public',
    })
  }
  target.value = ''
  importError.value = ''
  importModalOpen.value = true
}

function removeQueuedImport(id: number) {
  queuedImports.value = queuedImports.value.filter((item) => item.id !== id)
  if (queuedImports.value.length === 0) {
    importModalOpen.value = false
  }
}

function closeImportModal() {
  if (importing.value) return
  importModalOpen.value = false
  queuedImports.value = []
  importError.value = ''
}

async function submitQueuedImports() {
  if (!queuedImports.value.length) return
  const invalid = queuedImports.value.find((item) => !item.partnerName.trim())
  if (invalid) {
    importError.value = `Укажите имя собеседника для файла «${invalid.file.name}».`
    return
  }

  importing.value = true
  importError.value = ''
  let totalIndexed = 0

  try {
    for (let i = 0; i < queuedImports.value.length; i += 1) {
      const item = queuedImports.value[i]
      importProgressText.value = `Обработка ${i + 1} из ${queuedImports.value.length}: ${item.file.name}`
      const formData = new FormData()
      formData.append('file', item.file)
      formData.append('visibility', item.visibility)
      formData.append('append', String(hasExistingChunks.value || i > 0))
      formData.append('partner_name', item.partnerName.trim())
      formData.append('partner_status', item.partnerStatus.trim())

      const response = await fetch(`/personas/${encodeURIComponent(props.personaId)}/archive`, {
        method: 'POST',
        body: formData,
      })
      if (!response.ok) {
        const errBody = (await response.json().catch(() => ({}))) as { detail?: string }
        throw new Error(
          typeof errBody.detail === 'string'
            ? errBody.detail
            : `Не удалось обработать файл «${item.file.name}».`,
        )
      }
      const result = (await response.json()) as { indexed_chunks?: number }
      totalIndexed += result.indexed_chunks ?? 0
    }

    hasExistingChunks.value = true
    const summaryNames = queuedImports.value
      .map((item) => `${item.partnerName.trim()} (${item.partnerStatus}, ${item.visibility})`)
      .join(', ')
    const count = queuedImports.value.length

    importModalOpen.value = false
    queuedImports.value = []
    importProgressText.value = ''

    await persistOnboarding(false)
    addMessage('user', `Загружены переписки (${count}): ${summaryNames}`)
    addMessage(
      'manager',
      `Изумительно. Все переписки (${count}) приняты и обработаны (фрагментов: ${totalIndexed}). Теперь перейдём к заключительным деталям.`,
    )
    step.value = 'will_text'
    askWill()
    emit('completed')
  } catch (err) {
    importError.value = err instanceof Error ? err.message : 'Ошибка при загрузке переписок.'
  } finally {
    importing.value = false
    importProgressText.value = ''
  }
}

function handleClose() {
  if (saving.value || importing.value) return
  emit('close')
}
</script>

<template>
  <Teleport to="body">
    <IconoirProvider :icon-props="{ width: '20', height: '20', 'stroke-width': '2' }">
      <div
        v-if="open"
        class="tm-backdrop"
        data-tomb-manager-modal
        role="dialog"
        aria-modal="true"
        aria-label="Чат с менеджером по продаже гробниц"
      >
        <div class="tm-modal">
          <header class="tm-header">
            <div class="tm-agent">
              <span
                class="tm-avatar"
                aria-hidden="true"
                data-tm-avatar
              >
                <img
                  :src="tombManagerAvatar"
                  alt=""
                  class="tm-avatar-img"
                >
              </span>
              <div>
                <h2 class="tm-title">
                  Менеджер по продаже гробниц
                </h2>
                <p class="tm-subtitle">
                  Отдел мемориального размещения · Участок {{ plotLabel }}
                </p>
              </div>
            </div>
            <button
              type="button"
              class="tm-close"
              data-tm-close
              aria-label="Закрыть окно менеджера"
              :disabled="saving || importing"
              @click="handleClose"
            >
              ✕
            </button>
          </header>

          <div
            ref="feedRef"
            class="tm-feed"
            data-tm-feed
          >
            <div
              v-for="msg in messages"
              :key="msg.id"
              class="tm-msg"
              :class="msg.sender === 'manager' ? 'tm-msg-manager' : 'tm-msg-user'"
            >
              <div
                class="tm-bubble"
                @click="msg.isTyping && finishMessageTyping(msg.id)"
              >
                <p class="tm-msg-text">
                  {{ msg.displayedText }}<span
                    v-if="msg.isTyping"
                    class="tm-cursor"
                    aria-hidden="true"
                  >▍</span>
                </p>
                <ol
                  v-if="msg.instructions?.length && !msg.isTyping"
                  class="tm-instructions"
                >
                  <li
                    v-for="(line, idx) in msg.instructions"
                    :key="idx"
                  >
                    {{ line }}
                  </li>
                </ol>
                <div
                  v-if="msg.links?.length && !msg.isTyping"
                  class="tm-links-list"
                  data-tm-approver-links
                >
                  <div
                    v-for="link in msg.links"
                    :key="link.url"
                    class="tm-link-item"
                  >
                    <div class="tm-link-meta">
                      <span class="tm-link-label">{{ link.label }}</span>
                      <code class="tm-link-url">{{ link.url }}</code>
                    </div>
                    <button
                      type="button"
                      class="tm-btn tm-btn-secondary tm-link-copy"
                      @click="copyApproverLink(link.url)"
                    >
                      {{ copiedLinkUrl === link.url ? 'Скопировано' : 'Копировать' }}
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <footer class="tm-footer">
            <p
              v-if="inputError"
              class="tm-error"
              role="alert"
            >
              {{ inputError }}
            </p>

            <form
              v-if="step === 'full_name' || step === 'birth_info' || step === 'will_text'"
              class="tm-form"
              @submit.prevent="submitTextStep"
            >
              <input
                v-model="textInput"
                type="text"
                class="tm-input"
                data-tm-input
                :placeholder="
                  step === 'full_name'
                    ? 'Введите ваше ФИО (обязательно)...'
                    : step === 'birth_info'
                      ? 'Например: 14 мая 1990, Санкт-Петербург'
                      : 'Текст вашего завещания (будет запечатано)...'
                "
                :disabled="saving"
              >
              <button
                type="submit"
                class="tm-btn tm-btn-primary tm-icon-btn"
                data-tm-submit
                aria-label="Отправить"
                title="Отправить"
                :disabled="saving"
              >
                <SendDiagonal
                  width="20"
                  height="20"
                  stroke-width="2"
                  aria-hidden="true"
                />
              </button>
              <button
                v-if="step !== 'full_name'"
                type="button"
                class="tm-btn tm-btn-ghost tm-icon-btn"
                data-tm-skip-question
                aria-label="Пропустить вопрос"
                title="Пропустить вопрос"
                :disabled="saving"
                @click="skipCurrentQuestion"
              >
                <NavArrowRight
                  width="20"
                  height="20"
                  stroke-width="2"
                  aria-hidden="true"
                />
              </button>
              <button
                v-if="step !== 'full_name'"
                type="button"
                class="tm-btn tm-btn-ghost tm-icon-btn"
                data-tm-skip-all
                aria-label="Пропустить всё остальное"
                title="Пропустить всё остальное"
                :disabled="saving"
                @click="skipAllRemaining"
              >
                <FastArrowRight
                  width="20"
                  height="20"
                  stroke-width="2"
                  aria-hidden="true"
                />
              </button>
            </form>

            <div
              v-if="step === 'telegram_import'"
              class="tm-import-row"
            >
              <button
                type="button"
                class="tm-btn tm-btn-primary tm-import-main-btn"
                data-tm-choose-file
                @click="triggerFilePicker"
              >
                Выбрать переписку из Telegram (.json)
              </button>
              <button
                type="button"
                class="tm-btn tm-btn-ghost tm-icon-btn"
                data-tm-skip-question
                aria-label="Пропустить вопрос"
                title="Пропустить вопрос"
                @click="skipCurrentQuestion"
              >
                <NavArrowRight
                  width="20"
                  height="20"
                  stroke-width="2"
                  aria-hidden="true"
                />
              </button>
              <button
                type="button"
                class="tm-btn tm-btn-ghost tm-icon-btn"
                data-tm-skip-all
                aria-label="Пропустить всё остальное"
                title="Пропустить всё остальное"
                @click="skipAllRemaining"
              >
                <FastArrowRight
                  width="20"
                  height="20"
                  stroke-width="2"
                  aria-hidden="true"
                />
              </button>
            </div>

            <div
              v-if="step === 'death_approvers'"
              class="tm-step-stack"
              data-tm-approvers-step
            >
              <div
                v-for="(label, idx) in approverLabels"
                :key="idx"
                class="tm-approver-row"
              >
                <input
                  v-model="approverLabels[idx]"
                  type="text"
                  class="tm-input"
                  data-tm-approver-input
                  :placeholder="`Доверенное лицо ${idx + 1} (имя или роль)`"
                  :disabled="saving"
                >
                <button
                  v-if="approverLabels.length > 1"
                  type="button"
                  class="tm-btn tm-btn-ghost tm-icon-btn"
                  aria-label="Удалить лицо"
                  :disabled="saving"
                  @click="removeApproverField(idx)"
                >
                  ✕
                </button>
              </div>
              <div class="tm-import-row">
                <button
                  v-if="approverLabels.length < 3"
                  type="button"
                  class="tm-btn tm-btn-secondary"
                  data-tm-add-approver
                  :disabled="saving"
                  @click="addApproverField"
                >
                  + Лицо ({{ approverLabels.length }}/3)
                </button>
                <button
                  type="button"
                  class="tm-btn tm-btn-primary tm-import-main-btn"
                  data-tm-generate-links
                  :disabled="saving"
                  @click="generateApproverLinks"
                >
                  {{ saving ? 'Генерация…' : 'Сгенерировать ссылки' }}
                </button>
                <button
                  type="button"
                  class="tm-btn tm-btn-ghost tm-icon-btn"
                  data-tm-skip-question
                  aria-label="Пропустить вопрос"
                  title="Пропустить вопрос"
                  :disabled="saving"
                  @click="skipCurrentQuestion"
                >
                  <NavArrowRight
                    width="20"
                    height="20"
                    stroke-width="2"
                    aria-hidden="true"
                  />
                </button>
                <button
                  type="button"
                  class="tm-btn tm-btn-ghost tm-icon-btn"
                  data-tm-skip-all
                  aria-label="Пропустить всё остальное"
                  title="Пропустить всё остальное"
                  :disabled="saving"
                  @click="skipAllRemaining"
                >
                  <FastArrowRight
                    width="20"
                    height="20"
                    stroke-width="2"
                    aria-hidden="true"
                  />
                </button>
              </div>
            </div>

            <form
              v-if="step === 'role_usernames'"
              class="tm-step-stack"
              data-tm-roles-step
              @submit.prevent="submitRoleUsernames"
            >
              <input
                v-model="familyUsernames"
                type="text"
                class="tm-input tm-field-input"
                data-tm-role-family
                placeholder="Родственники: @username1, @username2"
                :disabled="saving"
              >
              <input
                v-model="friendsUsernames"
                type="text"
                class="tm-input tm-field-input"
                data-tm-role-friends
                placeholder="Друзья: @username3, @username4"
                :disabled="saving"
              >
              <div class="tm-form">
                <input
                  v-model="colleaguesUsernames"
                  type="text"
                  class="tm-input"
                  data-tm-role-colleagues
                  placeholder="Коллеги: @username5, @username6"
                  :disabled="saving"
                >
                <button
                  type="submit"
                  class="tm-btn tm-btn-primary tm-icon-btn"
                  data-tm-submit
                  aria-label="Отправить"
                  title="Отправить"
                  :disabled="saving"
                >
                  <SendDiagonal
                    width="20"
                    height="20"
                    stroke-width="2"
                    aria-hidden="true"
                  />
                </button>
                <button
                  type="button"
                  class="tm-btn tm-btn-ghost tm-icon-btn"
                  data-tm-skip-question
                  aria-label="Пропустить вопрос"
                  title="Пропустить вопрос"
                  :disabled="saving"
                  @click="skipCurrentQuestion"
                >
                  <NavArrowRight
                    width="20"
                    height="20"
                    stroke-width="2"
                    aria-hidden="true"
                  />
                </button>
                <button
                  type="button"
                  class="tm-btn tm-btn-ghost tm-icon-btn"
                  data-tm-skip-all
                  aria-label="Пропустить всё остальное"
                  title="Пропустить всё остальное"
                  :disabled="saving"
                  @click="skipAllRemaining"
                >
                  <FastArrowRight
                    width="20"
                    height="20"
                    stroke-width="2"
                    aria-hidden="true"
                  />
                </button>
              </div>
            </form>

            <div
              v-if="step === 'done'"
              class="tm-done-row"
            >
              <button
                type="button"
                class="tm-btn tm-btn-primary"
                data-tm-finish
                @click="handleClose"
              >
                Закрыть
              </button>
            </div>

            <input
              ref="fileInputRef"
              type="file"
              accept=".json,application/json"
              class="tm-hidden-file"
              data-tm-file-input
              @change="onFileSelected"
            >
          </footer>
        </div>

        <!-- Overlay settings modal on top of the manager chat -->
        <div
          v-if="importModalOpen"
          class="tm-overlay-backdrop"
          data-tm-import-settings-modal
          role="dialog"
          aria-modal="true"
          aria-label="Настройки импорта переписок"
          @click="openDropdown = null"
        >
          <div
            class="tm-overlay-modal"
            @click.stop="openDropdown = null"
          >
            <header class="tm-header">
              <div>
                <h3 class="tm-title">
                  Настройки импорта переписок
                </h3>
                <p class="tm-subtitle">
                  Укажите детали для каждой выбранной переписки
                </p>
              </div>
              <button
                type="button"
                class="tm-close"
                data-tm-import-close
                aria-label="Закрыть настройки импорта"
                :disabled="importing"
                @click="closeImportModal"
              >
                ✕
              </button>
            </header>

            <div class="tm-overlay-body">
              <div
                v-for="(item, idx) in queuedImports"
                :key="item.id"
                class="tm-import-card"
                data-tm-import-card
              >
                <div class="tm-card-head">
                  <span class="tm-file-name">{{ idx + 1 }}. {{ item.file.name }}</span>
                  <button
                    type="button"
                    class="tm-remove-btn"
                    :disabled="importing"
                    @click="removeQueuedImport(item.id)"
                  >
                    Удалить
                  </button>
                </div>

                <label class="tm-field">
                  <span>Имя собеседника</span>
                  <input
                    v-model="item.partnerName"
                    type="text"
                    class="tm-input tm-field-input"
                    data-tm-partner-name
                    placeholder="Введите имя..."
                    :disabled="importing"
                  >
                </label>

                <div class="tm-field">
                  <span>Статус партнёра</span>
                  <div
                    class="tm-select"
                    @click.stop
                  >
                    <button
                      type="button"
                      class="tm-select-trigger"
                      data-tm-partner-status
                      :aria-expanded="isDropdownOpen(item.id, 'status')"
                      :disabled="importing"
                      @click="toggleDropdown(item.id, 'status')"
                    >
                      <span>{{ item.partnerStatus }}</span>
                      <NavArrowDown
                        width="18"
                        height="18"
                        stroke-width="2"
                        class="tm-select-chevron"
                        :class="{ open: isDropdownOpen(item.id, 'status') }"
                        aria-hidden="true"
                      />
                    </button>
                    <div
                      v-if="isDropdownOpen(item.id, 'status')"
                      class="tm-select-menu"
                      role="listbox"
                    >
                      <button
                        v-for="opt in PARTNER_STATUS_OPTIONS"
                        :key="opt"
                        type="button"
                        role="option"
                        class="tm-select-option"
                        :class="{ selected: item.partnerStatus === opt }"
                        :aria-selected="item.partnerStatus === opt"
                        @click="selectPartnerStatus(item, opt)"
                      >
                        {{ opt }}
                      </button>
                    </div>
                  </div>
                </div>

                <div class="tm-field">
                  <span>Насколько личная (под какую роль доступна)</span>
                  <div
                    class="tm-select"
                    @click.stop
                  >
                    <button
                      type="button"
                      class="tm-select-trigger"
                      data-tm-partner-visibility
                      :aria-expanded="isDropdownOpen(item.id, 'visibility')"
                      :disabled="importing"
                      @click="toggleDropdown(item.id, 'visibility')"
                    >
                      <span>{{ getVisibilityLabel(item.visibility) }}</span>
                      <NavArrowDown
                        width="18"
                        height="18"
                        stroke-width="2"
                        class="tm-select-chevron"
                        :class="{ open: isDropdownOpen(item.id, 'visibility') }"
                        aria-hidden="true"
                      />
                    </button>
                    <div
                      v-if="isDropdownOpen(item.id, 'visibility')"
                      class="tm-select-menu"
                      role="listbox"
                    >
                      <button
                        v-for="vis in VISIBILITY_OPTIONS"
                        :key="vis.value"
                        type="button"
                        role="option"
                        class="tm-select-option"
                        :class="{ selected: item.visibility === vis.value }"
                        :aria-selected="item.visibility === vis.value"
                        @click="selectVisibility(item, vis.value)"
                      >
                        {{ vis.label }}
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              <button
                type="button"
                class="tm-btn tm-btn-secondary"
                data-tm-add-another
                :disabled="importing"
                @click="triggerFilePicker"
              >
                + Выбрать ещё переписку
              </button>

              <p
                v-if="importProgressText"
                class="tm-progress"
              >
                {{ importProgressText }}
              </p>
              <p
                v-if="importError"
                class="tm-error"
                role="alert"
              >
                {{ importError }}
              </p>
            </div>

            <footer class="tm-overlay-footer">
              <button
                type="button"
                class="tm-btn tm-btn-primary tm-btn-full"
                data-tm-submit-imports
                :disabled="importing || queuedImports.length === 0"
                @click="submitQueuedImports"
              >
                {{
                  importing
                    ? 'Отправка и обработка…'
                    : `Отправить на обработку (${queuedImports.length})`
                }}
              </button>
            </footer>
          </div>
        </div>
      </div>
    </IconoirProvider>
  </Teleport>
</template>

<style scoped>
.tm-backdrop {
  position: fixed;
  inset: 0;
  z-index: 90;
  background: rgba(6, 11, 10, 0.78);
  backdrop-filter: blur(6px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
}

.tm-modal {
  width: min(560px, 100%);
  max-height: min(680px, 90vh);
  background: #0f1b18;
  border: 1px solid #2b4238;
  border-radius: 14px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.65);
  color: #e4eadf;
}

.tm-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 18px;
  background: #0c1513;
  border-bottom: 1px solid #24362e;
}

.tm-agent {
  display: flex;
  align-items: center;
  gap: 12px;
}

.tm-avatar {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background: #0b1512;
  border: 1px solid #cfb46f;
  display: grid;
  place-items: center;
  overflow: hidden;
  flex-shrink: 0;
}

.tm-avatar-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.tm-cursor {
  display: inline-block;
  margin-left: 2px;
  color: #cfb46f;
  animation: tm-blink 0.8s steps(2, start) infinite;
}

@keyframes tm-blink {
  to {
    visibility: hidden;
  }
}

.tm-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: #f2f5ef;
}

.tm-subtitle {
  margin: 2px 0 0;
  font-size: 12px;
  color: #9caca0;
}

.tm-close {
  background: transparent;
  border: 1px solid #2a3e35;
  color: #b7c5ba;
  width: 32px;
  height: 32px;
  border-radius: 8px;
  cursor: pointer;
}

.tm-close:hover:not(:disabled) {
  border-color: #cfb46f;
  color: #ffffff;
}

.tm-feed {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.tm-msg {
  display: flex;
}

.tm-msg-manager {
  justify-content: flex-start;
}

.tm-msg-user {
  justify-content: flex-end;
}

.tm-bubble {
  max-width: 84%;
  padding: 10px 14px;
  border-radius: 12px;
  font-size: 14px;
  line-height: 1.45;
}

.tm-msg-manager .tm-bubble {
  background: #162621;
  border: 1px solid #293e36;
  color: #e4eadf;
}

.tm-msg-user .tm-bubble {
  background: #223b32;
  border: 1px solid #3c6556;
  color: #f4f8f3;
}

.tm-msg-text {
  margin: 0;
}

.tm-instructions {
  margin: 8px 0 0;
  padding-left: 18px;
  font-size: 13px;
  color: #c4d5cb;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.tm-footer {
  padding: 14px 16px;
  background: #0c1513;
  border-top: 1px solid #24362e;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tm-form {
  display: flex;
  align-items: center;
  gap: 8px;
}

.tm-icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  padding: 0;
  flex-shrink: 0;
}

.tm-icon-btn :deep(svg) {
  width: 20px;
  height: 20px;
  display: block;
  flex-shrink: 0;
}

.tm-import-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.tm-import-main-btn {
  flex: 1;
  height: 40px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.tm-step-stack {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.tm-approver-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.tm-links-list {
  margin-top: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.tm-link-item {
  background: #0c1513;
  border: 1px solid #2b4238;
  border-radius: 8px;
  padding: 8px 10px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.tm-link-meta {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.tm-link-label {
  font-size: 12px;
  font-weight: 700;
  color: #cfb46f;
}

.tm-link-url {
  font-size: 11px;
  color: #81e6d9;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tm-link-copy {
  padding: 6px 10px;
  font-size: 12px;
  flex-shrink: 0;
}

.tm-input {
  flex: 1;
  height: 40px;
  background: #12201c;
  border: 1px solid #2e453b;
  border-radius: 8px;
  padding: 0 12px;
  color: #f0f5ef;
  font-size: 14px;
}

.tm-input:focus {
  outline: none;
  border-color: #cfb46f;
}

.tm-btn {
  border-radius: 8px;
  padding: 9px 14px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  border: 1px solid transparent;
}

.tm-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.tm-btn-primary {
  background: #cfb46f;
  color: #0c1513;
}

.tm-btn-primary:hover:not(:disabled) {
  background: #dcc380;
}

.tm-btn-secondary {
  background: #182b25;
  border-color: #355044;
  color: #d8ece4;
}

.tm-btn-ghost {
  background: #14221d;
  border-color: #3a564a;
  color: #dce8e0;
}

.tm-btn-ghost:hover:not(:disabled) {
  border-color: #cfb46f;
  color: #ffffff;
}

.tm-btn-full {
  width: 100%;
}

.tm-skip-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.tm-import-actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tm-done-row {
  display: flex;
  justify-content: flex-end;
}

.tm-hidden-file {
  display: none;
}

.tm-error {
  margin: 0;
  font-size: 13px;
  color: #f38ba8;
}

.tm-progress {
  margin: 0;
  font-size: 13px;
  color: #81e6d9;
}

.tm-overlay-backdrop {
  position: fixed;
  inset: 0;
  z-index: 100;
  background: rgba(4, 8, 7, 0.72);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
}

.tm-overlay-modal {
  width: min(560px, 100%);
  max-height: min(660px, 88vh);
  background: #12201c;
  border: 1px solid #cfb46f;
  border-radius: 14px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  box-shadow: 0 28px 70px rgba(0, 0, 0, 0.75);
}

.tm-overlay-body {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.tm-import-card {
  background: #0d1714;
  border: 1px solid #293e36;
  border-radius: 10px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.tm-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.tm-file-name {
  font-size: 13px;
  font-weight: 700;
  color: #cfb46f;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.tm-remove-btn {
  background: transparent;
  border: none;
  color: #9caca0;
  font-size: 12px;
  cursor: pointer;
}

.tm-remove-btn:hover:not(:disabled) {
  color: #f38ba8;
}

.tm-field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12px;
  color: #b7c5ba;
}

.tm-field-input {
  flex: none;
  width: 100%;
  height: 42px;
}

.tm-select {
  position: relative;
  width: 100%;
}

.tm-select-trigger {
  width: 100%;
  height: 42px;
  background: #12201c;
  border: 1px solid #2e453b;
  border-radius: 8px;
  padding: 0 12px;
  color: #f0f5ef;
  font-size: 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  cursor: pointer;
  text-align: left;
}

.tm-select-trigger:focus {
  outline: none;
  border-color: #cfb46f;
}

.tm-select-trigger:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.tm-select-chevron {
  flex-shrink: 0;
  color: #9caca0;
  transition: transform 0.15s ease;
}

.tm-select-chevron.open {
  transform: rotate(180deg);
  color: #cfb46f;
}

.tm-select-menu {
  position: absolute;
  top: calc(100% + 4px);
  left: 0;
  right: 0;
  z-index: 30;
  background: #0c1513;
  border: 1px solid #cfb46f;
  border-radius: 8px;
  padding: 4px;
  display: flex;
  flex-direction: column;
  gap: 2px;
  box-shadow: 0 14px 32px rgba(0, 0, 0, 0.7);
}

.tm-select-option {
  width: 100%;
  background: transparent;
  border: none;
  border-radius: 6px;
  padding: 9px 10px;
  color: #e4eadf;
  font-size: 13px;
  text-align: left;
  cursor: pointer;
}

.tm-select-option:hover {
  background: #1a2d27;
}

.tm-select-option.selected {
  background: #223b32;
  color: #cfb46f;
  font-weight: 600;
}

.tm-overlay-footer {
  padding: 12px 16px;
  background: #0c1513;
  border-top: 1px solid #24362e;
}
</style>
