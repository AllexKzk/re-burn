<script setup lang="ts">
import { ref } from 'vue'
import { useAuth } from './auth/useAuth'
import CemeteryView from './cemetery3d/components/CemeteryView.vue'
import PlanetView from './cemetery3d/components/PlanetView.vue'
import type { CemeteryPlot, CemeterySite } from './cemetery3d/domain/types'
import TelegramAuthBar from './components/TelegramAuthBar.vue'
import TombManagerModal from './components/TombManagerModal.vue'

type ViewMode = 'planet' | 'grid'

const activeView = ref<ViewMode>('planet')
const activeCemetery = ref<CemeterySite | null>(null)
const plots = ref<CemeteryPlot[]>([])
const selected = ref<CemeteryPlot | null>(null)
const loading = ref(true)
const saving = ref(false)
const error = ref('')

const cloudDiveKey = ref(0)
const cloudDiveCaption = ref('')
const enteredViaClouds = ref(false)
const managerOpen = ref(false)
const personaRefreshKey = ref(0)
const { currentUser } = useAuth()

function triggerCloudTransition(caption: string) {
  cloudDiveCaption.value = caption
  cloudDiveKey.value += 1
}

function switchView(mode: ViewMode, withClouds = false) {
  if (withClouds && activeView.value !== mode) {
    const label =
      mode === 'grid'
        ? activeCemetery.value
          ? `${activeCemetery.value.city.toUpperCase()} · ${activeCemetery.value.name.toUpperCase()}`
          : 'DESCENDING INTO SANCTUARY'
        : 'ASCENDING TO ORBIT'
    triggerCloudTransition(label)
  }
  enteredViaClouds.value = withClouds
  activeView.value = mode
  if (mode === 'grid' && plots.value.length === 0) {
    void loadGrid()
  }
}

function handleEnterCemetery(site: CemeterySite) {
  activeCemetery.value = site
  selected.value = null
  error.value = ''
  switchView('grid', true)
}

function handleBackToPlanet() {
  switchView('planet', true)
}

async function handleSelectMyPlot(plot: { x: number; y: number; price: number }) {
  if (activeView.value !== 'grid') {
    activeView.value = 'grid'
    enteredViaClouds.value = false
  }
  if (!plots.value.length) {
    await loadGrid()
  }
  selected.value =
    plots.value.find((p) => p.x === plot.x && p.y === plot.y) ?? {
      ...plot,
      owner_user_id: currentUser.value?.id ?? null,
    }
  error.value = ''
}

async function loadGrid() {
  loading.value = true
  error.value = ''
  try {
    const response = await fetch('/cemetery')
    if (!response.ok) throw new Error('Unable to load the cemetery. Please try again.')
    plots.value = (await response.json()).plots
  } catch {
    error.value = 'Unable to load the cemetery. Please try again.'
  } finally {
    loading.value = false
  }
}

function selectPlot(plot: CemeteryPlot) {
  selected.value = plot
  error.value = ''
}

async function savePrice(rawPrice: string) {
  if (!selected.value) return
  const wasOwned = Boolean(
    currentUser.value && selected.value.owner_user_id === currentUser.value.id,
  )
  const amount = Number(rawPrice)
  const minPrice = Math.max(1, selected.value.price)
  if (!rawPrice || !Number.isFinite(amount) || amount < minPrice) {
    error.value = `Enter a valid price of at least $${minPrice.toFixed(2)}.`
    return
  }
  saving.value = true
  error.value = ''
  try {
    const response = await fetch('/cemetery/plots', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ x: selected.value.x, y: selected.value.y, price: amount }),
    })
    if (!response.ok) {
      const errBody =
        typeof response.json === 'function'
          ? ((await response.json().catch(() => ({}))) as { detail?: string })
          : {}
      throw new Error(typeof errBody.detail === 'string' ? errBody.detail : 'Unable to update the price.')
    }
    const data = (await response.json()) as { plots: CemeteryPlot[]; balance?: number }
    plots.value = data.plots
    if (typeof data.balance === 'number' && currentUser.value) {
      currentUser.value = { ...currentUser.value, balance: data.balance }
    }
    selected.value =
      plots.value.find(
        (plot) => plot.x === selected.value?.x && plot.y === selected.value?.y,
      ) ?? null
    if (!wasOwned && currentUser.value && selected.value) {
      managerOpen.value = true
    }
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'Unable to update the price. Please try again.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="app-shell">
    <header class="header">
      <span class="brand">RE:BURN <span class="brand-mark">✳</span></span>
      <span
        class="header-location"
        data-header-location
      >
        {{ activeCemetery ? `${activeCemetery.city.toUpperCase()} · ${activeCemetery.name.toUpperCase()}` : 'GLOBAL SANCTUARY' }}
      </span>
      <TelegramAuthBar @select-plot="handleSelectMyPlot" />
    </header>

    <div class="stage-host">
      <PlanetView
        v-if="activeView === 'planet'"
        @enter-cemetery="handleEnterCemetery"
      />

      <CemeteryView
        v-else
        :site="activeCemetery"
        :plots="plots"
        :selected="selected"
        :loading="loading"
        :saving="saving"
        :error="error"
        :entered-via-clouds="enteredViaClouds"
        :persona-refresh-key="personaRefreshKey"
        @select-plot="selectPlot"
        @save-price="savePrice"
        @open-manager="managerOpen = true"
        @retry="loadGrid"
        @back-to-planet="handleBackToPlanet"
      />

      <TombManagerModal
        v-if="selected"
        :open="managerOpen"
        :persona-id="`plot-${selected.x}-${selected.y}`"
        :plot-label="`${selected.x + 1} / ${selected.y + 1}`"
        @close="managerOpen = false; void loadGrid()"
        @completed="personaRefreshKey += 1; void loadGrid()"
      />

      <div
        v-if="cloudDiveKey > 0"
        :key="cloudDiveKey"
        class="cloud-transition"
        data-cloud-transition
        aria-hidden="true"
      >
        <div class="cloud-bank cloud-bank-a" />
        <div class="cloud-bank cloud-bank-b" />
        <div class="cloud-bank cloud-bank-c" />
        <span class="cloud-caption">{{ cloudDiveCaption }}</span>
      </div>
    </div>
  </div>
</template>

<style>
:root {
  font-family: Arial, sans-serif;
  color: #e4eadf;
  background: #0b1116;
  font-synthesis: none;
}

* {
  box-sizing: border-box;
}

body {
  margin: 0;
  overflow: hidden;
}

button,
input {
  font: inherit;
}

.app-shell {
  display: flex;
  flex-direction: column;
  height: 100vh;
  width: 100vw;
  overflow: hidden;
}

.header {
  height: 72px;
  padding: 0 24px;
  background: #0d1614;
  border-bottom: 1px solid #263830;
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 16px;
  flex-shrink: 0;
  z-index: 40;
}

.header > :last-child {
  justify-self: end;
}

.header-location {
  font-size: 12px;
  letter-spacing: 0.14em;
  color: #9caca0;
  text-align: center;
}

.brand {
  font-weight: 700;
  letter-spacing: 0.12em;
  font-size: 18px;
}

.brand-mark {
  color: #cfb46f;
}

.toggle-btn:focus-visible {
  outline: 3px solid #d6bd7a;
  outline-offset: 2px;
}

.header-label {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.15em;
  color: #889b8d;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 320px;
}

.stage-host {
  position: relative;
  flex: 1;
  min-height: 0;
}

.cloud-transition {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 35;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  animation: cloudVeilFade 1.05s cubic-bezier(0.22, 0.61, 0.36, 1) forwards;
}

.cloud-bank {
  position: absolute;
  border-radius: 50%;
  filter: blur(30px);
}

.cloud-bank-a {
  inset: -25% -15%;
  background:
    radial-gradient(circle at 30% 42%, rgba(235, 244, 243, 0.96), rgba(190, 216, 218, 0.78) 46%, transparent 75%),
    radial-gradient(circle at 72% 58%, rgba(226, 239, 238, 0.94), rgba(168, 202, 204, 0.7) 48%, transparent 76%);
  animation: cloudPartLeft 1.05s cubic-bezier(0.22, 0.61, 0.36, 1) forwards;
}

.cloud-bank-b {
  inset: -20% -20%;
  background:
    radial-gradient(circle at 64% 38%, rgba(244, 248, 246, 0.95), rgba(182, 210, 212, 0.72) 50%, transparent 78%),
    radial-gradient(circle at 38% 66%, rgba(215, 232, 231, 0.9), rgba(145, 182, 184, 0.55) 52%, transparent 78%);
  animation: cloudPartRight 1.05s cubic-bezier(0.22, 0.61, 0.36, 1) forwards;
}

.cloud-bank-c {
  inset: -10%;
  background: radial-gradient(circle, rgba(236, 245, 244, 0.92), rgba(18, 32, 30, 0.35) 85%);
}

.cloud-caption {
  position: relative;
  z-index: 2;
  padding: 10px 22px;
  border-radius: 999px;
  background: rgba(14, 24, 24, 0.58);
  border: 1px solid rgba(255, 255, 255, 0.36);
  color: #f6f9f8;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.18em;
  box-shadow: 0 8px 28px rgba(0, 0, 0, 0.25);
}

@keyframes cloudVeilFade {
  0% {
    opacity: 0.98;
  }
  26% {
    opacity: 1;
  }
  100% {
    opacity: 0;
  }
}

@keyframes cloudPartLeft {
  0% {
    transform: scale(1) translate3d(0, 0, 0);
  }
  100% {
    transform: scale(1.42) translate3d(-14%, -8%, 0);
  }
}

@keyframes cloudPartRight {
  0% {
    transform: scale(1) translate3d(0, 0, 0);
  }
  100% {
    transform: scale(1.45) translate3d(14%, 9%, 0);
  }
}

@media (max-width: 640px) {
  .header-label {
    display: none;
  }
}
</style>
