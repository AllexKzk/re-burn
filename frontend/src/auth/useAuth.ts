import { ref } from 'vue'

export interface AuthUser {
  id: number
  telegram_id: number
  username: string | null
  first_name: string
  last_name: string | null
  photo_url: string | null
  balance: number
}

export interface TelegramLoginPayload {
  id: number
  first_name: string
  last_name?: string
  username?: string
  photo_url?: string
  auth_date: number
  hash: string
}

const currentUser = ref<AuthUser | null>(null)
const telegramEnabled = ref(false)
const botUsername = ref<string | null>(null)
const authError = ref('')
const authInitialized = ref(false)

export function mountTelegramWidget(container: HTMLElement | null, username: string): void {
  if (!container) return
  container.innerHTML = ''
  const win = window as unknown as Record<string, unknown>
  win.onTelegramAuth = (tgUser: TelegramLoginPayload) => {
    void handleTelegramAuth(tgUser)
  }
  const script = document.createElement('script')
  script.async = true
  script.src = 'https://telegram.org/js/telegram-widget.js?22'
  script.setAttribute('data-telegram-login', username)
  script.setAttribute('data-size', 'small')
  script.setAttribute('data-onauth', 'onTelegramAuth(user)')
  script.setAttribute('data-request-access', 'write')
  container.appendChild(script)
}

export async function handleTelegramAuth(payload: TelegramLoginPayload): Promise<boolean> {
  authError.value = ''
  try {
    const response = await fetch('/auth/telegram', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    if (!response.ok) {
      authError.value = 'Telegram sign-in failed.'
      return false
    }
    const data = (await response.json()) as { user: AuthUser }
    currentUser.value = data.user
    return true
  } catch {
    authError.value = 'Unable to reach auth service.'
    return false
  }
}

export async function loadAuthState(force = false): Promise<void> {
  if (authInitialized.value && !force) return
  authInitialized.value = true
  try {
    const meRes = await fetch('/auth/me')
    if (meRes.ok) {
      const data = (await meRes.json()) as { user: AuthUser }
      currentUser.value = data.user
      return
    }
  } catch {
    // Ignore unauthenticated check errors
  }
  try {
    const cfgRes = await fetch('/auth/config')
    if (!cfgRes.ok) return
    const cfg = (await cfgRes.json()) as { telegram_enabled: boolean; bot_username: string | null }
    telegramEnabled.value = cfg.telegram_enabled
    botUsername.value = cfg.bot_username
  } catch {
    // Ignore config errors when offline
  }
}

export async function logout(): Promise<void> {
  await fetch('/auth/logout', { method: 'POST' }).catch(() => undefined)
  currentUser.value = null
}

export function resetAuthStateForTests(): void {
  currentUser.value = null
  telegramEnabled.value = false
  botUsername.value = null
  authError.value = ''
  authInitialized.value = false
}

export function useAuth() {
  return {
    currentUser,
    telegramEnabled,
    botUsername,
    authError,
    loadAuthState,
    handleTelegramAuth,
    logout,
    mountTelegramWidget,
  }
}
