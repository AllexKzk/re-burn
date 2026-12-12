<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { streamPersonaChat, type PersonaChatStreamEvent } from '../personas/chatStream'

const props = defineProps<{
  personaId: string
  plotLabel: string
}>()

const messageInput = ref('')
const streaming = ref(false)
const statusText = ref('')
const replyText = ref('')
const toolCalls = ref<string[]>([])
const citedFactIds = ref<string[]>([])
const chatError = ref('')

let activeController: AbortController | null = null

function resetChatState() {
  activeController?.abort()
  activeController = null
  streaming.value = false
  statusText.value = ''
  replyText.value = ''
  toolCalls.value = []
  citedFactIds.value = []
  chatError.value = ''
}

watch(() => props.personaId, () => {
  messageInput.value = ''
  resetChatState()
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
      break
    case 'done':
      replyText.value = event.reply.text
      citedFactIds.value = event.reply.cited_fact_ids
      toolCalls.value = event.reply.tool_calls_made
      statusText.value = ''
      break
    case 'error':
      chatError.value = event.detail
      statusText.value = ''
      break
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

  try {
    await streamPersonaChat({
      personaId: props.personaId,
      userMessage: trimmed,
      signal: controller.signal,
      onEvent: handleStreamEvent,
    })
    messageInput.value = ''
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
    <p class="eyebrow">
      PERSONA CHAT · {{ plotLabel }}
    </p>
    <form
      data-chat-form
      novalidate
      @submit.prevent="sendMessage"
    >
      <label for="persona-message">ASK THE PERSONA <span>SSE</span></label>
      <div class="input-wrap">
        <input
          id="persona-message"
          v-model="messageInput"
          data-chat-input
          type="text"
          placeholder="Ask about a memory…"
          :disabled="streaming"
        >
      </div>
      <button
        class="save chat-submit"
        type="submit"
        :disabled="streaming"
      >
        {{ streaming ? 'Streaming…' : 'Ask persona' }} <span>↗</span>
      </button>
    </form>

    <p
      v-if="statusText"
      class="chat-status"
      role="status"
      data-chat-status
    >
      Status: {{ statusText }}
    </p>

    <p
      v-if="toolCalls.length"
      class="chat-meta"
      data-chat-tools
    >
      Tools: {{ toolCalls.join(', ') }}
    </p>

    <p
      v-if="replyText"
      class="chat-reply"
      data-chat-reply
    >
      {{ replyText }}
    </p>

    <p
      v-if="citedFactIds.length"
      class="chat-meta"
      data-chat-citations
    >
      Cited facts: {{ citedFactIds.join(', ') }}
    </p>

    <p
      v-if="chatError"
      class="error"
      role="alert"
    >
      {{ chatError }}
    </p>
  </section>
</template>

<style scoped>
.chat-drawer {
  border-top: 1px solid #3c4b3e;
  margin-top: 24px;
  padding-top: 20px;
}
.chat-submit {
  margin-top: 12px;
}
.chat-status,
.chat-meta {
  color: #9aab9c;
  font-size: 12px;
  line-height: 1.5;
  margin: 12px 0 0;
}
.chat-reply {
  color: #e4eadf;
  font-size: 14px;
  line-height: 1.6;
  margin: 14px 0 0;
  white-space: pre-wrap;
}
</style>
