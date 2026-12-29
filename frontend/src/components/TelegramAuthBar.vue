<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useAuth } from '../auth/useAuth'

interface OwnedPlot {
  x: number
  y: number
  price: number
  owner_full_name?: string | null
}

const emit = defineEmits<{
  'select-plot': [plot: OwnedPlot]
}>()

const {
  currentUser,
  telegramEnabled,
  botUsername,
  authError,
  loadAuthState,
  logout,
  mountTelegramWidget,
} = useAuth()

const menuOpen = ref(false)
const widgetContainer = ref<HTMLElement | null>(null)
const myPlots = ref<OwnedPlot[]>([])
const loadingPlots = ref(false)

async function loadMyPlots() {
  if (!currentUser.value) {
    myPlots.value = []
    return
  }
  loadingPlots.value = true
  try {
    const response = await fetch('/cemetery/my-plots')
    if (!response.ok) return
    const data = (await response.json()) as { plots: OwnedPlot[] }
    myPlots.value = data.plots
  } catch {
    // Ignore offline errors
  } finally {
    loadingPlots.value = false
  }
}

function toggleMenu() {
  menuOpen.value = !menuOpen.value
  if (menuOpen.value && currentUser.value) {
    void loadMyPlots()
  }
}

function handleSelectPlot(plot: OwnedPlot) {
  menuOpen.value = false
  emit('select-plot', plot)
}

async function handleLogout() {
  await logout()
  menuOpen.value = false
}

watch([menuOpen, currentUser, telegramEnabled, botUsername], async ([open, user, enabled, bot]) => {
  if (open && !user && enabled && bot) {
    await nextTick()
    mountTelegramWidget(widgetContainer.value, bot)
  }
})

onMounted(() => {
  void loadAuthState()
})

onBeforeUnmount(() => {
  const win = window as unknown as Record<string, unknown>
  delete win.onTelegramAuth
})
</script>

<template>
  <div
    class="tg-profile"
    data-tg-auth
  >
    <span
      v-if="currentUser"
      class="profile-balance"
      data-user-balance
    >
      ${{ currentUser.balance.toFixed(2) }}
    </span>
    <button
      type="button"
      class="profile-btn"
      :class="{ authenticated: Boolean(currentUser) }"
      :aria-expanded="menuOpen"
      aria-label="Profile"
      data-profile-button
      @click="toggleMenu"
    >
      <img
        v-if="currentUser?.photo_url"
        :src="currentUser.photo_url"
        :alt="currentUser.first_name"
        class="profile-avatar"
      >
      <svg
        v-else
        class="profile-icon"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="1.75"
        aria-hidden="true"
      >
        <circle
          cx="12"
          cy="8"
          r="4"
        />
        <path d="M4 20c0-3.866 3.582-7 8-7s8 3.134 8 7" />
      </svg>
    </button>

    <div
      v-if="menuOpen"
      class="profile-menu"
      data-profile-menu
    >
      <template v-if="currentUser">
        <p class="profile-name">
          {{ currentUser.first_name }}
          <span
            v-if="currentUser.username"
            class="profile-handle"
          >@{{ currentUser.username }}</span>
        </p>
        <div
          class="profile-plots"
          data-profile-plots
        >
          <p class="profile-plots-title">
            My plots
          </p>
          <p
            v-if="loadingPlots"
            class="profile-plots-empty"
          >
            Loading…
          </p>
          <p
            v-else-if="!myPlots.length"
            class="profile-plots-empty"
          >
            No plots owned yet
          </p>
          <ul
            v-else
            class="profile-plots-list"
          >
            <li
              v-for="plot in myPlots"
              :key="`${plot.x}-${plot.y}`"
            >
              <button
                type="button"
                class="profile-plot-btn"
                data-profile-plot-item
                @click="handleSelectPlot(plot)"
              >
                <span>Plot {{ plot.x + 1 }} / {{ plot.y + 1 }}</span>
                <span>{{ plot.owner_full_name || `$${plot.price.toFixed(2)}` }}</span>
              </button>
            </li>
          </ul>
        </div>
        <button
          type="button"
          class="profile-logout"
          data-logout-button
          @click="handleLogout"
        >
          Sign out
        </button>
      </template>
      <template v-else>
        <p class="profile-hint">
          Telegram Auth
        </p>
        <div
          v-if="telegramEnabled"
          ref="widgetContainer"
          class="tg-widget-slot"
        />
        <p
          v-else
          class="profile-unconfigured"
        >
          Set TELEGRAM_BOT_TOKEN &amp; TELEGRAM_BOT_USERNAME in .env
        </p>
      </template>
      <p
        v-if="authError"
        class="profile-error"
        role="alert"
      >
        {{ authError }}
      </p>
    </div>
  </div>
</template>

<style scoped>
.tg-profile {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
}
.profile-balance {
  font-size: 12px;
  font-weight: 700;
  color: #cfb46f;
  background: rgba(207, 180, 111, 0.12);
  border: 1px solid rgba(207, 180, 111, 0.35);
  border-radius: 999px;
  padding: 4px 10px;
}
.profile-btn {
  width: 36px;
  height: 36px;
  border-radius: 999px;
  border: 1px solid #3c4b3e;
  background: #14221b;
  color: #c7d6c8;
  display: grid;
  place-items: center;
  padding: 0;
  cursor: pointer;
}
.profile-btn.authenticated {
  border-color: #38b2ac;
  color: #e4eadf;
}
.profile-icon {
  width: 18px;
  height: 18px;
}
.profile-avatar {
  width: 100%;
  height: 100%;
  border-radius: 999px;
  object-fit: cover;
}
.profile-menu {
  position: absolute;
  top: calc(100% + 10px);
  right: 0;
  min-width: 220px;
  padding: 12px 14px;
  border-radius: 12px;
  border: 1px solid #354239;
  background: rgba(14, 24, 19, 0.96);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
  z-index: 40;
}
.profile-name {
  margin: 0 0 10px;
  font-size: 13px;
  color: #e4eadf;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.profile-handle {
  font-size: 11px;
  color: #8fa394;
}
.profile-plots {
  margin: 0 0 10px;
  padding: 8px 0;
  border-top: 1px solid #2d4035;
  border-bottom: 1px solid #2d4035;
}
.profile-plots-title {
  margin: 0 0 6px;
  font-size: 11px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #8fa394;
}
.profile-plots-empty {
  margin: 0;
  font-size: 12px;
  color: #9aab9c;
}
.profile-plots-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: 140px;
  overflow-y: auto;
}
.profile-plot-btn {
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: rgba(20, 34, 27, 0.8);
  border: 1px solid #354239;
  border-radius: 6px;
  color: #e4eadf;
  padding: 5px 8px;
  font-size: 12px;
  cursor: pointer;
}
.profile-plot-btn:hover {
  border-color: #cfb46f;
}
.profile-logout {
  width: 100%;
  background: transparent;
  border: 1px solid #3c4b3e;
  color: #c7d6c8;
  border-radius: 8px;
  padding: 6px 10px;
  font-size: 12px;
  cursor: pointer;
}
.profile-hint {
  margin: 0 0 8px;
  font-size: 11px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #8fa394;
}
.profile-unconfigured {
  margin: 0;
  font-size: 11px;
  line-height: 1.4;
  color: #9aab9c;
}
.profile-error {
  margin: 8px 0 0;
  font-size: 12px;
  color: #e58e7b;
}
</style>
