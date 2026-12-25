<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { streamPersonaChat, type ChatHistoryTurn, type PersonaChatStreamEvent } from '../personas/chatStream'

interface PersistedChatMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  cited_fact_ids: string[]
  tool_calls_made: string[]
  insufficient_evidence: boolean
  created_at: string
}

const props = defineProps<{
  personaId: string
  plotLabel: string
  requireAuth?: boolean
}>()

const chatOpen = ref(false)
const messageInput = ref('')
const streaming = ref(false)
const statusText = ref('')
const replyText = ref('')
const toolCalls = ref<string[]>([])
const citedFactIds = ref<string[]>([])
const insufficientEvidence = ref(false)
const chatError = ref('')
const chatHistory = ref<ChatHistoryTurn[]>([])
const persistedMessages = ref<PersistedChatMessage[]>([])
const feedRef = ref<HTMLElement | null>(null)
const judgeLabels = ref<Record<number, { verdict: 'PASS' | 'FAIL'; notes: string }>>({})
const activeFailNoteId = ref<number | null>(null)
const failNoteDraft = ref('')
const savingJudgeId = ref<number | null>(null)
const activeChunkPreview = ref<{ msgId: number; factId: string } | null>(null)
const chunkCache = ref<Record<string, { content: string; visibility: string }>>({})
const loadingChunkId = ref<string | null>(null)
const chunkError = ref('')

const indexedCount = ref(0)
const personaTone = ref<string | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)
const selectedFile = ref<File | null>(null)
const visibility = ref<'public' | 'family' | 'friends' | 'colleagues'>('public')
const appendMode = ref(false)
const uploading = ref(false)
const clearing = ref(false)
const uploadStatus = ref('')
const uploadError = ref('')

let activeController: AbortController | null = null

function formatChipId(factId: string): string {
  if (factId.length <= 14) return factId
  return `${factId.slice(0, 10)}…${factId.slice(-3)}`
}

async function scrollFeedToBottom() {
  await nextTick()
  if (feedRef.value) {
    feedRef.value.scrollTop = feedRef.value.scrollHeight
  }
}

function resetChatState() {
  activeController?.abort()
  activeController = null
  streaming.value = false
  statusText.value = ''
  replyText.value = ''
  toolCalls.value = []
  citedFactIds.value = []
  insufficientEvidence.value = false
  chatError.value = ''
}

async function loadPersonaStatus(personaId: string) {
  uploadStatus.value = ''
  uploadError.value = ''
  try {
    const [statusRes, historyRes] = await Promise.all([
      fetch(`/personas/${encodeURIComponent(personaId)}`),
      fetch(`/personas/${encodeURIComponent(personaId)}/chat/messages`),
    ])
    if (statusRes.ok) {
      const data = (await statusRes.json()) as {
        chunk_count: number
        profile: { tone: string } | null
      }
      indexedCount.value = data.chunk_count
      personaTone.value = data.profile?.tone ?? null
    }
    if (historyRes.ok) {
      const hData = (await historyRes.json()) as { messages?: PersistedChatMessage[] }
      if (Array.isArray(hData.messages)) {
        persistedMessages.value = hData.messages
        chatHistory.value = hData.messages.slice(-12).map((m) => ({
          role: m.role,
          content: m.content,
        }))
      }
    }
  } catch {
    // Ignore status lookup failures in offline tests
  }
}

async function clearChatHistory() {
  try {
    const res = await fetch(`/personas/${encodeURIComponent(props.personaId)}/chat/messages`, {
      method: 'DELETE',
    })
    if (!res.ok) return
    persistedMessages.value = []
    chatHistory.value = []
    judgeLabels.value = {}
    activeFailNoteId.value = null
    failNoteDraft.value = ''
    resetChatState()
  } catch {
    // Ignore offline errors
  }
}

function findPrecedingQuery(index: number): string {
  for (let i = index - 1; i >= 0; i -= 1) {
    const candidate = persistedMessages.value[i]
    if (candidate?.role === 'user') return candidate.content
  }
  return persistedMessages.value[index]?.content ?? ''
}

async function submitJudgeLabel(
  msg: PersistedChatMessage,
  index: number,
  verdict: 'PASS' | 'FAIL',
  notes = '',
) {
  savingJudgeId.value = msg.id
  try {
    const response = await fetch(
      `/personas/${encodeURIComponent(props.personaId)}/chat/messages/${msg.id}/judge-label`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: findPrecedingQuery(index),
          answer: msg.content,
          cited_fact_ids: msg.cited_fact_ids,
          expected_abstain: msg.insufficient_evidence,
          human_verdict: verdict,
          notes,
        }),
      },
    )
    if (!response.ok) return
    judgeLabels.value = {
      ...judgeLabels.value,
      [msg.id]: { verdict, notes: notes.trim() },
    }
    if (activeFailNoteId.value === msg.id) {
      activeFailNoteId.value = null
      failNoteDraft.value = ''
    }
  } catch {
    // Ignore offline errors
  } finally {
    savingJudgeId.value = null
  }
}

function openFailNote(msgId: number) {
  activeFailNoteId.value = activeFailNoteId.value === msgId ? null : msgId
  failNoteDraft.value = judgeLabels.value[msgId]?.notes ?? ''
}

async function toggleChunkPreview(msgId: number, factId: string) {
  if (activeChunkPreview.value?.msgId === msgId && activeChunkPreview.value.factId === factId) {
    activeChunkPreview.value = null
    chunkError.value = ''
    return
  }
  activeChunkPreview.value = { msgId, factId }
  chunkError.value = ''
  if (chunkCache.value[factId]) return
  loadingChunkId.value = factId
  try {
    const response = await fetch(
      `/personas/${encodeURIComponent(props.personaId)}/chunks/${encodeURIComponent(factId)}`,
    )
    if (!response.ok) {
      chunkError.value = 'Unable to load chunk contents.'
      return
    }
    const data = (await response.json()) as { content: string; visibility: string }
    chunkCache.value = {
      ...chunkCache.value,
      [factId]: { content: data.content, visibility: data.visibility },
    }
  } catch {
    chunkError.value = 'Unable to load chunk contents.'
  } finally {
    if (loadingChunkId.value === factId) {
      loadingChunkId.value = null
    }
  }
}

watch(
  () => props.personaId,
  (nextId) => {
    messageInput.value = ''
    chatHistory.value = []
    persistedMessages.value = []
    chatOpen.value = false
    selectedFile.value = null
    activeChunkPreview.value = null
    chunkCache.value = {}
    loadingChunkId.value = null
    chunkError.value = ''
    resetChatState()
    void loadPersonaStatus(nextId)
  },
  { immediate: true },
)

watch(chatOpen, (open) => {
  if (open) {
    void scrollFeedToBottom()
  }
})

onBeforeUnmount(() => {
  activeController?.abort()
})

function handleStreamEvent(event: PersonaChatStreamEvent) {
  switch (event.type) {
    case 'status':
      statusText.value = event.status
      break
    case 'tool_call':
      if (!toolCalls.value.includes(event.tool)) {
        toolCalls.value = [...toolCalls.value, event.tool]
      }
      break
    case 'delta':
      replyText.value += event.delta
      void scrollFeedToBottom()
      break
    case 'done':
      replyText.value = event.reply.text
      citedFactIds.value = event.reply.cited_fact_ids
      toolCalls.value = event.reply.tool_calls_made
      insufficientEvidence.value = Boolean(event.reply.insufficient_evidence)
      statusText.value = ''
      break
    case 'error':
      chatError.value = event.detail
      statusText.value = ''
      break
  }
}

function triggerAttachFile() {
  if (uploading.value || props.requireAuth) return
  fileInputRef.value?.click()
}

function onFileChange(event: Event) {
  const target = event.target as HTMLInputElement
  selectedFile.value = target.files?.[0] ?? null
  uploadError.value = ''
  uploadStatus.value = ''
}

async function uploadArchive() {
  if (props.requireAuth) {
    uploadError.value = 'Sign in with Telegram before uploading an archive.'
    return
  }
  if (!selectedFile.value) {
    uploadError.value = 'Select a Telegram Desktop result.json file first.'
    return
  }
  uploading.value = true
  uploadError.value = ''
  uploadStatus.value = ''
  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value)
    formData.append('visibility', visibility.value)
    formData.append('append', String(appendMode.value))
    const response = await fetch(`/personas/${encodeURIComponent(props.personaId)}/archive`, {
      method: 'POST',
      body: formData,
    })
    if (!response.ok) {
      const errBody = (await response.json().catch(() => ({}))) as { detail?: string }
      throw new Error(errBody.detail || 'Archive upload failed.')
    }
    const result = (await response.json()) as {
      indexed_chunks: number
      total_chunks: number
      profile: { tone: string }
    }
    indexedCount.value = result.total_chunks
    personaTone.value = result.profile.tone
    uploadStatus.value = `Indexed ${result.indexed_chunks} new (${result.total_chunks} total, tone: ${result.profile.tone}).`
    selectedFile.value = null
    if (fileInputRef.value) fileInputRef.value.value = ''
  } catch (err) {
    uploadError.value = err instanceof Error ? err.message : 'Archive upload failed.'
  } finally {
    uploading.value = false
  }
}

async function clearArchive() {
  if (props.requireAuth) return
  clearing.value = true
  uploadError.value = ''
  uploadStatus.value = ''
  try {
    const response = await fetch(`/personas/${encodeURIComponent(props.personaId)}/archive`, {
      method: 'DELETE',
    })
    if (!response.ok) {
      throw new Error('Failed to clear archive.')
    }
    indexedCount.value = 0
    personaTone.value = null
    uploadStatus.value = 'Archive cleared.'
  } catch (err) {
    uploadError.value = err instanceof Error ? err.message : 'Failed to clear archive.'
  } finally {
    clearing.value = false
  }
}

async function sendMessage() {
  const trimmed = messageInput.value.trim()
  if (!trimmed) {
    chatError.value = 'Enter a message to ask this persona.'
    return
  }

  resetChatState()
  streaming.value = true
  const controller = new AbortController()
  activeController = controller
  const priorHistory = [...chatHistory.value]

  const pendingUserMsg: PersistedChatMessage = {
    id: Date.now(),
    role: 'user',
    content: trimmed,
    cited_fact_ids: [],
    tool_calls_made: [],
    insufficient_evidence: false,
    created_at: new Date().toISOString(),
  }
  persistedMessages.value = [...persistedMessages.value, pendingUserMsg]
  messageInput.value = ''
  void scrollFeedToBottom()

  try {
    await streamPersonaChat({
      personaId: props.personaId,
      userMessage: trimmed,
      history: priorHistory,
      signal: controller.signal,
      onEvent: handleStreamEvent,
    })
    if (replyText.value) {
      chatHistory.value = [
        ...priorHistory,
        { role: 'user' as const, content: trimmed },
        { role: 'assistant' as const, content: replyText.value },
      ].slice(-12)
      persistedMessages.value = [
        ...persistedMessages.value,
        {
          id: Date.now() + 1,
          role: 'assistant',
          content: replyText.value,
          cited_fact_ids: [...citedFactIds.value],
          tool_calls_made: [...toolCalls.value],
          insufficient_evidence: insufficientEvidence.value,
          created_at: new Date().toISOString(),
        },
      ]
      replyText.value = ''
      citedFactIds.value = []
      toolCalls.value = []
      insufficientEvidence.value = false
      void scrollFeedToBottom()
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') return
    chatError.value = err instanceof Error ? err.message : 'Unable to stream persona reply.'
  } finally {
    if (activeController === controller) {
      activeController = null
    }
    streaming.value = false
  }
}
</script>

<template>
  <section
    class="chat-drawer"
    aria-label="Persona chat"
  >
    <div class="drawer-head">
      <p class="eyebrow">
        PERSONA CHAT · {{ plotLabel }}
      </p>
      <button
        v-if="indexedCount > 0"
        type="button"
        class="clear-btn"
        :disabled="clearing || uploading || Boolean(requireAuth)"
        data-clear-archive
        @click="clearArchive"
      >
        {{ clearing ? 'Clearing…' : 'Clear bio' }}
      </button>
    </div>

    <p
      class="chat-meta"
      data-persona-status
    >
      Archive: {{ indexedCount }} chunks indexed<template v-if="personaTone">
        · tone: {{ personaTone }}
      </template>
    </p>

    <button
      type="button"
      class="save open-chat-btn"
      data-open-chat
      @click="chatOpen = true"
    >
      <span>Open Messenger ({{ persistedMessages.length }})</span>
      <span>↗</span>
    </button>

    <Teleport to="body">
      <div
        v-if="chatOpen"
        class="messenger-backdrop"
        data-chat-modal
        @click.self="chatOpen = false"
      >
        <div
          class="messenger-window"
          role="dialog"
          aria-label="Persona messenger"
        >
          <header class="messenger-header">
            <div>
              <p class="eyebrow">
                PERSONA MESSENGER · PLOT {{ plotLabel }}
              </p>
              <h3>{{ personaTone ? personaTone : 'Digital Memorial Persona' }}</h3>
              <p class="messenger-sub">
                {{ indexedCount }} bio chunks indexed
              </p>
            </div>
            <div class="messenger-actions">
              <button
                v-if="persistedMessages.length"
                type="button"
                class="clear-btn"
                data-clear-history
                @click="clearChatHistory"
              >
                Clear chat
              </button>
              <button
                type="button"
                class="clear-btn"
                data-close-chat
                @click="chatOpen = false"
              >
                Close
              </button>
            </div>
          </header>

          <div
            ref="feedRef"
            class="messenger-feed"
            data-chat-feed
          >
            <p
              v-if="!persistedMessages.length && !streaming"
              class="feed-empty"
            >
              Attach a Telegram Desktop <code>result.json</code> below or start asking questions.
            </p>

            <div
              v-for="(msg, msgIdx) in persistedMessages"
              :key="msg.id"
              class="bubble-row"
              :class="msg.role"
            >
              <div
                class="bubble"
                :class="msg.role"
                :data-chat-bubble="msg.role"
              >
                <p
                  class="bubble-text"
                  :data-chat-reply="msg.role === 'assistant' ? true : undefined"
                >
                  {{ msg.content }}
                </p>
                <div
                  v-if="msg.role === 'assistant' && (msg.cited_fact_ids.length || msg.tool_calls_made.length || msg.insufficient_evidence)"
                  class="chip-row"
                >
                  <span
                    v-if="msg.insufficient_evidence"
                    class="fact-chip abstain"
                    data-chat-abstain
                  >
                    insufficient_evidence
                  </span>
                  <span
                    v-for="tool in msg.tool_calls_made"
                    :key="`t-${tool}`"
                    class="fact-chip tool"
                    data-chat-tools
                  >
                    {{ tool }}
                  </span>
                  <button
                    v-for="factId in msg.cited_fact_ids"
                    :key="factId"
                    type="button"
                    class="fact-chip fact-chip-btn"
                    :class="{ active: activeChunkPreview?.msgId === msg.id && activeChunkPreview.factId === factId }"
                    :title="factId"
                    data-chat-citations
                    @click="toggleChunkPreview(msg.id, factId)"
                  >
                    #{{ formatChipId(factId) }}
                  </button>
                </div>
                <div
                  v-if="msg.role === 'assistant' && activeChunkPreview?.msgId === msg.id"
                  class="chunk-preview"
                  data-chunk-preview
                >
                  <div class="chunk-preview-head">
                    <span>#{{ formatChipId(activeChunkPreview.factId) }}</span>
                    <span
                      v-if="chunkCache[activeChunkPreview.factId]"
                      class="chunk-preview-vis"
                    >
                      {{ chunkCache[activeChunkPreview.factId].visibility }}
                    </span>
                    <button
                      type="button"
                      class="chunk-preview-close"
                      aria-label="Close chunk preview"
                      @click="activeChunkPreview = null"
                    >
                      ×
                    </button>
                  </div>
                  <p
                    v-if="loadingChunkId === activeChunkPreview.factId"
                    class="chunk-preview-status"
                  >
                    Loading chunk…
                  </p>
                  <p
                    v-else-if="chunkError"
                    class="chunk-preview-error"
                    role="alert"
                  >
                    {{ chunkError }}
                  </p>
                  <pre
                    v-else-if="chunkCache[activeChunkPreview.factId]"
                    class="chunk-preview-body"
                  >{{ chunkCache[activeChunkPreview.factId].content }}</pre>
                </div>
                <div
                  v-if="msg.role === 'assistant'"
                  class="judge-bar"
                >
                  <button
                    type="button"
                    class="judge-btn pass"
                    :class="{ active: judgeLabels[msg.id]?.verdict === 'PASS' }"
                    :disabled="savingJudgeId === msg.id"
                    data-judge-pass
                    @click="submitJudgeLabel(msg, msgIdx, 'PASS')"
                  >
                    PASS
                  </button>
                  <button
                    type="button"
                    class="judge-btn fail"
                    :class="{ active: judgeLabels[msg.id]?.verdict === 'FAIL' }"
                    :disabled="savingJudgeId === msg.id"
                    data-judge-fail
                    @click="openFailNote(msg.id)"
                  >
                    FAIL
                  </button>
                  <span
                    v-if="judgeLabels[msg.id]"
                    class="judge-saved"
                    data-judge-saved
                  >
                    {{ judgeLabels[msg.id]?.verdict }}<template v-if="judgeLabels[msg.id]?.notes"> · {{ judgeLabels[msg.id]?.notes }}</template>
                  </span>
                </div>
                <form
                  v-if="msg.role === 'assistant' && activeFailNoteId === msg.id"
                  class="judge-note-form"
                  data-judge-note-form
                  @submit.prevent="submitJudgeLabel(msg, msgIdx, 'FAIL', failNoteDraft)"
                >
                  <input
                    v-model="failNoteDraft"
                    type="text"
                    placeholder="Reason for FAIL (optional)…"
                    data-judge-note-input
                  >
                  <button
                    type="submit"
                    class="judge-btn fail active"
                    :disabled="savingJudgeId === msg.id"
                  >
                    Save
                  </button>
                </form>
              </div>
            </div>

            <div
              v-if="streaming"
              class="bubble-row assistant"
            >
              <div class="bubble assistant">
                <p
                  v-if="statusText && !replyText"
                  class="bubble-status"
                  role="status"
                  data-chat-status
                >
                  {{ statusText }}…
                </p>
                <p
                  v-if="replyText"
                  class="bubble-text"
                  data-chat-reply
                >
                  {{ replyText }}
                </p>
                <div
                  v-if="toolCalls.length"
                  class="chip-row"
                >
                  <span
                    v-for="tool in toolCalls"
                    :key="`live-${tool}`"
                    class="fact-chip tool"
                    data-chat-tools
                  >
                    {{ tool }}
                  </span>
                </div>
              </div>
            </div>

            <p
              v-if="chatError"
              class="error"
              role="alert"
            >
              {{ chatError }}
            </p>
          </div>

          <footer class="messenger-footer">
            <form
              v-if="selectedFile"
              class="attach-bar"
              data-archive-form
              @submit.prevent="uploadArchive"
            >
              <span class="attach-filename">{{ selectedFile.name }}</span>
              <select
                v-model="visibility"
                aria-label="Visibility circle"
                :disabled="uploading || Boolean(requireAuth)"
              >
                <option value="public">
                  public
                </option>
                <option value="family">
                  family
                </option>
                <option value="friends">
                  friends
                </option>
                <option value="colleagues">
                  colleagues
                </option>
              </select>
              <label class="append-toggle">
                <input
                  v-model="appendMode"
                  type="checkbox"
                  :disabled="uploading || Boolean(requireAuth)"
                  data-append-checkbox
                >
                <span>Append</span>
              </label>
              <button
                class="save attach-upload-btn"
                type="submit"
                :disabled="uploading || Boolean(requireAuth)"
              >
                {{ uploading ? 'Indexing…' : 'Upload bio' }}
              </button>
              <button
                type="button"
                class="clear-btn"
                :disabled="uploading"
                @click="selectedFile = null"
              >
                ✕
              </button>
            </form>

            <p
              v-if="uploadStatus"
              class="upload-ok"
              role="status"
              data-upload-status
            >
              {{ uploadStatus }}
            </p>
            <p
              v-if="uploadError"
              class="error"
              role="alert"
            >
              {{ uploadError }}
            </p>

            <form
              class="composer-form"
              data-chat-form
              novalidate
              @submit.prevent="sendMessage"
            >
              <input
                ref="fileInputRef"
                class="hidden-file-input"
                data-archive-input
                type="file"
                accept=".json,application/json"
                :disabled="uploading || Boolean(requireAuth)"
                @change="onFileChange"
              >
              <div class="composer-wrap">
                <button
                  type="button"
                  class="attach-icon-btn"
                  title="Attach bio files (Telegram result.json)"
                  aria-label="Attach bio files"
                  :disabled="uploading || Boolean(requireAuth)"
                  data-attach-trigger
                  @click="triggerAttachFile"
                >
                  <svg
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.8"
                    aria-hidden="true"
                  >
                    <path d="M21.44 11.05l-8.49 8.49a5.5 5.5 0 01-7.78-7.78l8.49-8.49a3.5 3.5 0 014.95 4.95l-8.49 8.49a1.5 1.5 0 01-2.12-2.12l7.78-7.78" />
                  </svg>
                </button>
                <input
                  id="persona-message"
                  v-model="messageInput"
                  data-chat-input
                  type="text"
                  placeholder="Write a message…"
                  :disabled="streaming"
                >
                <button
                  class="send-btn"
                  type="submit"
                  :disabled="streaming"
                >
                  {{ streaming ? '…' : 'Send ↗' }}
                </button>
              </div>
            </form>
          </footer>
        </div>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.chat-drawer {
  border-top: 1px solid rgba(136, 158, 143, 0.25);
  margin-top: 22px;
  padding-top: 18px;
}
.drawer-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.eyebrow {
  margin: 0;
  font-size: 11px;
  letter-spacing: 0.14em;
  color: #8fa394;
}
.chat-meta {
  color: #9aab9c;
  font-size: 12px;
  line-height: 1.5;
  margin: 8px 0 12px;
}
.save {
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border: 0;
  border-radius: 8px;
  background: #cfb46f;
  color: #162119;
  padding: 10px 14px;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}
.save:disabled {
  opacity: 0.6;
  cursor: wait;
}
.clear-btn {
  background: transparent;
  border: 1px solid #556b59;
  border-radius: 6px;
  color: #c7d6c8;
  padding: 4px 10px;
  font-size: 11px;
  cursor: pointer;
}
.clear-btn:hover {
  border-color: #cfb46f;
}
.messenger-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(6, 12, 10, 0.78);
  display: grid;
  place-items: center;
  padding: 20px;
  z-index: 80;
}
.messenger-window {
  width: min(760px, 100%);
  height: min(84vh, 760px);
  display: flex;
  flex-direction: column;
  border-radius: 16px;
  border: 1px solid #354239;
  background: #0d1713;
  color: #e4eadf;
  box-shadow: 0 24px 72px rgba(0, 0, 0, 0.65);
  overflow: hidden;
}
.messenger-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid #24352c;
  background: #101d18;
}
.messenger-header h3 {
  margin: 4px 0 2px;
  font-size: 15px;
  font-weight: 600;
  color: #eef5ec;
}
.messenger-sub {
  margin: 0;
  font-size: 12px;
  color: #8fa394;
}
.messenger-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}
.messenger-feed {
  flex: 1 1 auto;
  overflow-y: auto;
  padding: 18px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.feed-empty {
  margin: auto;
  text-align: center;
  color: #8fa394;
  font-size: 13px;
  max-width: 380px;
  line-height: 1.5;
}
.bubble-row {
  display: flex;
  width: 100%;
}
.bubble-row.user {
  justify-content: flex-end;
}
.bubble-row.assistant {
  justify-content: flex-start;
}
.bubble {
  max-width: 78%;
  padding: 10px 14px;
  border-radius: 16px;
  font-size: 13.5px;
  line-height: 1.55;
}
.bubble.user {
  background: rgba(207, 180, 111, 0.18);
  border: 1px solid rgba(207, 180, 111, 0.4);
  border-bottom-right-radius: 4px;
  color: #f6f2e4;
}
.bubble.assistant {
  background: #15241e;
  border: 1px solid #2a3d33;
  border-bottom-left-radius: 4px;
  color: #e4eadf;
}
.bubble-text {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.bubble-status {
  margin: 0;
  font-size: 12px;
  color: #8fa394;
}
.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}
.fact-chip {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 11px;
  line-height: 1.4;
  background: rgba(56, 178, 172, 0.12);
  border: 1px solid rgba(56, 178, 172, 0.35);
  color: #8fd9d5;
}
.fact-chip-btn {
  cursor: pointer;
}
.fact-chip-btn:hover,
.fact-chip-btn.active {
  background: rgba(56, 178, 172, 0.24);
  border-color: #38b2ac;
  color: #d6f5f2;
}
.chunk-preview {
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 10px;
  background: #0d1814;
  border: 1px solid rgba(56, 178, 172, 0.32);
  font-size: 12px;
}
.chunk-preview-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
  color: #8fd9d5;
  font-weight: 600;
}
.chunk-preview-vis {
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #9aab9c;
}
.chunk-preview-close {
  margin-left: auto;
  border: none;
  background: transparent;
  color: #9aab9c;
  font-size: 15px;
  line-height: 1;
  cursor: pointer;
  padding: 0 2px;
}
.chunk-preview-body {
  margin: 0;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  font-family: inherit;
  font-size: 12px;
  line-height: 1.45;
  color: #dce6dc;
  max-height: 180px;
  overflow-y: auto;
}
.chunk-preview-status,
.chunk-preview-error {
  margin: 0;
  font-size: 12px;
  color: #9aab9c;
}
.chunk-preview-error {
  color: #ffc6aa;
}
.fact-chip.tool {
  background: rgba(207, 180, 111, 0.1);
  border-color: rgba(207, 180, 111, 0.32);
  color: #dfd09f;
}
.fact-chip.abstain {
  background: rgba(255, 198, 170, 0.12);
  border-color: rgba(255, 198, 170, 0.35);
  color: #ffc6aa;
}
.judge-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  padding-top: 6px;
  border-top: 1px solid rgba(136, 158, 143, 0.18);
}
.judge-btn {
  border: 1px solid #3c4b3e;
  background: transparent;
  color: #9aab9c;
  border-radius: 6px;
  padding: 2px 8px;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.06em;
  cursor: pointer;
}
.judge-btn.pass.active {
  border-color: #38b2ac;
  background: rgba(56, 178, 172, 0.18);
  color: #8fd9d5;
}
.judge-btn.fail.active {
  border-color: #e58e7b;
  background: rgba(229, 142, 123, 0.18);
  color: #ffc6aa;
}
.judge-saved {
  font-size: 11px;
  color: #9aab9c;
}
.judge-note-form {
  display: flex;
  gap: 6px;
  margin-top: 6px;
}
.judge-note-form input {
  flex: 1 1 auto;
  min-width: 0;
  border: 1px solid #556b59;
  background: rgba(11, 20, 16, 0.65);
  border-radius: 6px;
  color: #eef5ec;
  padding: 4px 8px;
  font-size: 11px;
}
.messenger-footer {
  padding: 12px 16px 14px;
  border-top: 1px solid #24352c;
  background: #101d18;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.attach-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 10px;
  border: 1px solid #354239;
  background: #15241e;
  font-size: 12px;
}
.attach-filename {
  color: #e4eadf;
  font-weight: 600;
  margin-right: auto;
}
.attach-bar select {
  border: 1px solid #556b59;
  background: #0d1713;
  border-radius: 6px;
  color: #eef5ec;
  padding: 4px 8px;
  font-size: 12px;
}
.append-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: #c7d6c8;
  cursor: pointer;
}
.attach-upload-btn {
  width: auto;
  padding: 5px 12px;
  font-size: 12px;
}
.hidden-file-input {
  display: none;
}
.composer-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  border: 1px solid #556b59;
  background: rgba(11, 20, 16, 0.75);
  border-radius: 12px;
  padding: 6px 8px;
}
.composer-wrap:focus-within {
  outline: 2px solid #d6bd7a;
}
.attach-icon-btn {
  width: 34px;
  height: 34px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: transparent;
  color: #9aab9c;
  display: grid;
  place-items: center;
  cursor: pointer;
  flex-shrink: 0;
}
.attach-icon-btn:hover {
  color: #cfb46f;
  border-color: #354239;
}
.attach-icon-btn svg {
  width: 18px;
  height: 18px;
}
.composer-wrap input[type='text'] {
  flex: 1 1 auto;
  min-width: 0;
  background: transparent;
  border: 0;
  outline: 0;
  color: #fff;
  font-size: 13.5px;
  padding: 6px 4px;
}
.composer-wrap input[type='text']::placeholder {
  color: #7c8e81;
}
.send-btn {
  border: 0;
  border-radius: 8px;
  background: #cfb46f;
  color: #162119;
  padding: 8px 14px;
  font-size: 12.5px;
  font-weight: 700;
  cursor: pointer;
  flex-shrink: 0;
}
.send-btn:disabled {
  opacity: 0.6;
  cursor: wait;
}
.upload-ok {
  margin: 0;
  font-size: 12px;
  color: #8fd9d5;
}
.error {
  margin: 0;
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid rgba(255, 198, 170, 0.35);
  background: rgba(229, 142, 123, 0.12);
  color: #ffc6aa;
  font-size: 12px;
  line-height: 1.45;
  overflow-wrap: anywhere;
}
</style>
