<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useAuth } from '../../auth/useAuth'
import PersonaChatDrawer from '../../components/PersonaChatDrawer.vue'
import { formatMonumentKind, type MonumentKind } from '../domain/cemeteryLayout'
import type { CemeteryPlot, CemeterySite, PlotCoord } from '../domain/types'
import {
  createCemeteryScene,
  type CemeterySceneController,
  type ProjectedPlotAnchor,
} from '../infrastructure/cemeteryScene'

const props = defineProps<{
  site: CemeterySite | null
  plots: readonly CemeteryPlot[]
  selected: CemeteryPlot | null
  loading: boolean
  saving: boolean
  error: string
  enteredViaClouds?: boolean
  personaRefreshKey?: number
}>()

const emit = defineEmits<{
  'select-plot': [plot: CemeteryPlot]
  'save-price': [rawPrice: string]
  'open-manager': []
  retry: []
  'back-to-planet': []
}>()

const priceFormat = new Intl.NumberFormat('en-US', {
  useGrouping: false,
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

function formatPrice(value: number): string {
  return priceFormat.format(value)
}

function formatPlotTag(plot: CemeteryPlot): string {
  if (plot.owner_user_id != null && plot.owner_full_name) {
    return plot.owner_full_name
  }
  return `$${formatPrice(plot.price)}`
}

const canvasHost = ref<HTMLElement | null>(null)
const priceInput = ref('')
const hoveredCoord = ref<PlotCoord | null>(null)
const anchorByKey = ref<Record<string, ProjectedPlotAnchor>>({})
const authGateWidget = ref<HTMLElement | null>(null)
const { currentUser, telegramEnabled, botUsername, mountTelegramWidget } = useAuth()
let sceneController: CemeterySceneController | null = null

function refreshProjectedAnchors(): void {
  if (!sceneController) return
  const map: Record<string, ProjectedPlotAnchor> = {}
  for (const item of sceneController.projectPlots()) {
    map[`${item.x}:${item.y}`] = item
  }
  anchorByKey.value = map
}

function syncValuationVisuals(): void {
  if (!sceneController) return
  sceneController.setValuationState(
    props.plots,
    props.selected ? { x: props.selected.x, y: props.selected.y } : null,
    hoveredCoord.value,
  )
}

function mountScene(): void {
  sceneController?.dispose()
  sceneController = null
  if (!canvasHost.value) return

  sceneController = createCemeteryScene(canvasHost.value, {
    siteId: props.site?.id ?? 'default-sanctuary',
    descendFromClouds: props.enteredViaClouds ?? false,
    onSelectPlot: (coord) => {
      const match = props.plots.find((p) => p.x === coord.x && p.y === coord.y)
      if (match && !props.saving) {
        handleSelectPlot(match)
      }
    },
    onHoverPlot: (coord) => {
      hoveredCoord.value = coord
      syncValuationVisuals()
    },
    onFrame: refreshProjectedAnchors,
  })
  syncValuationVisuals()
  refreshProjectedAnchors()
}

function handleSelectPlot(plot: CemeteryPlot): void {
  priceInput.value = ''
  emit('select-plot', plot)
  sceneController?.focusPlot({ x: plot.x, y: plot.y })
}

function handleTagHover(coord: PlotCoord | null): void {
  hoveredCoord.value = coord
  syncValuationVisuals()
}

function handleSubmit(): void {
  if (!currentUser.value) return
  emit('save-price', priceInput.value)
}

watch([() => props.selected, currentUser, telegramEnabled, botUsername], async ([sel, user, enabled, bot]) => {
  if (sel && !user && enabled && bot) {
    await nextTick()
    mountTelegramWidget(authGateWidget.value, bot)
  }
})

function handleResetCamera(): void {
  sceneController?.resetCamera()
}

function handleResize(): void {
  sceneController?.resize()
  refreshProjectedAnchors()
}

const selectedMonumentLabel = computed(() => {
  if (!props.selected) return ''
  const anchor = anchorByKey.value[`${props.selected.x}:${props.selected.y}`]
  const kind: MonumentKind = anchor?.monumentKind ?? 'arch'
  return formatMonumentKind(kind)
})

const isPlotOwned = computed(() =>
  Boolean(
    props.selected &&
      currentUser.value &&
      props.selected.owner_user_id === currentUser.value.id,
  ),
)

watch(
  () => props.site?.id,
  () => {
    mountScene()
  },
)

watch(
  () => [props.plots, props.selected] as const,
  ([, nextSelected], [, prevSelected]) => {
    if (
      nextSelected &&
      prevSelected &&
      nextSelected.x === prevSelected.x &&
      nextSelected.y === prevSelected.y &&
      nextSelected.price !== prevSelected.price
    ) {
      priceInput.value = ''
    }
    syncValuationVisuals()
    refreshProjectedAnchors()
  },
)

onMounted(() => {
  mountScene()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  sceneController?.dispose()
  sceneController = null
})
</script>

<template>
  <section
    class="cemetery-viewport"
    aria-label="3D Cemetery Sanctuary"
  >
    <div
      ref="canvasHost"
      class="cemetery-canvas-host"
      data-cemetery-canvas
    />

    <div
      v-if="!loading && plots.length"
      class="plot-tag-layer"
      aria-label="Cemetery plots"
    >
      <button
        v-for="plot in plots"
        :key="`${plot.x}-${plot.y}`"
        type="button"
        class="plot-tag"
        :class="{
          selected: selected?.x === plot.x && selected?.y === plot.y,
          hovered: hoveredCoord?.x === plot.x && hoveredCoord?.y === plot.y,
          offscreen: anchorByKey[`${plot.x}:${plot.y}`]?.visible === false,
        }"
        :style="{
          left: `${anchorByKey[`${plot.x}:${plot.y}`]?.px ?? 120 + plot.x * 90}px`,
          top: `${anchorByKey[`${plot.x}:${plot.y}`]?.py ?? 140 + plot.y * 70}px`,
        }"
        :aria-label="`Plot ${plot.x + 1}, ${plot.y + 1}: ${formatPlotTag(plot)}`"
        :title="formatPlotTag(plot)"
        :aria-pressed="selected?.x === plot.x && selected?.y === plot.y"
        :disabled="saving"
        data-plot
        @mouseenter="handleTagHover({ x: plot.x, y: plot.y })"
        @mouseleave="handleTagHover(null)"
        @click="handleSelectPlot(plot)"
      >
        {{ formatPlotTag(plot) }}
      </button>
    </div>

    <header class="sanctuary-hud-top">
      <div class="sanctuary-title-card">
        <span class="sanctuary-eyebrow">
          {{ site ? `STAGE 2 · ${site.city.toUpperCase()}` : 'STAGE 2 · FREE-STYLE SANCTUARY' }}
        </span>
        <h1>{{ site ? site.name : 'Memorial Sanctuary' }}</h1>
        <p class="sanctuary-hint">
          Drag to orbit · Scroll to zoom · Click any 3D monument to set its value
        </p>
      </div>

      <div class="sanctuary-actions">
        <button
          type="button"
          class="hud-action-btn"
          data-reset-camera
          @click="handleResetCamera"
        >
          Reset Camera
        </button>
        <button
          type="button"
          class="hud-action-btn primary"
          data-back-to-planet
          @click="emit('back-to-planet')"
        >
          ↑ Ascend to Planet
        </button>
      </div>
    </header>

    <div
      v-if="loading"
      class="center-status-card"
    >
      <p
        class="status"
        role="status"
      >
        Loading cemetery…
      </p>
    </div>

    <div
      v-else-if="!plots.length"
      class="center-status-card"
    >
      <p
        v-if="error"
        class="error"
        role="alert"
      >
        {{ error }}
      </p>
      <button
        type="button"
        class="retry"
        @click="emit('retry')"
      >
        Try again
      </button>
    </div>

    <aside
      class="editor"
      aria-label="Plot valuation details"
    >
      <div class="editor-head">
        <p class="eyebrow">
          PLOT DETAILS
        </p>
        <span class="plot-count">25 MEMORIALS</span>
      </div>
      <h2>Make your mark<span class="accent">.</span></h2>

      <template v-if="selected">
        <p class="editor-copy">
          Set a price for this monument to see how nearby memorials respond in 3D.
        </p>
        <div class="detail-row">
          <span>Selected plot</span><strong>{{ selected.x + 1 }} / {{ selected.y + 1 }}</strong>
        </div>
        <div class="detail-row">
          <span>Current value</span><strong>${{ formatPrice(selected.price) }}</strong>
        </div>
        <div class="detail-row">
          <span>Architecture</span><strong>{{ selectedMonumentLabel }}</strong>
        </div>

        <div
          v-if="!currentUser"
          class="auth-gate"
          data-auth-gate
        >
          <p class="auth-gate-title">
            Telegram authorization required
          </p>
          <p class="auth-gate-copy">
            Sign in with Telegram before buying this plot or uploading chat data.
          </p>
          <div
            v-if="telegramEnabled"
            ref="authGateWidget"
            class="tg-gate-slot"
          />
          <p
            v-else
            class="auth-gate-hint"
          >
            Configure TELEGRAM_BOT_TOKEN &amp; TELEGRAM_BOT_USERNAME to enable Telegram sign-in.
          </p>
        </div>

        <template v-if="currentUser">
          <template v-if="!isPlotOwned">
            <form
              novalidate
              @submit.prevent="handleSubmit"
            >
              <label for="price">YOUR PRICE <span>USD</span></label>
              <div class="input-wrap">
                <span>$</span>
                <input
                  id="price"
                  v-model="priceInput"
                  type="number"
                  :min="selected.price"
                  step="any"
                  :placeholder="formatPrice(selected.price)"
                  :disabled="saving"
                >
              </div>
              <p class="hint">
                Minimum price is ${{ formatPrice(selected.price) }}
              </p>
              <button
                class="save"
                type="submit"
                :disabled="saving"
              >
                {{ saving ? 'Processing…' : 'Buy plot' }} <span>↗</span>
              </button>
            </form>
            <p class="note">
              Aura rings and neighboring monument values reflect the spatial influence of every price across the sanctuary.
            </p>
            <div
              class="purchase-gate"
              data-purchase-gate
            >
              <p class="purchase-gate-title">
                Plot not owned yet
              </p>
              <p class="purchase-gate-copy">
                Buy this plot using your balance (${{ currentUser.balance.toFixed(2) }}) to unlock Persona Chat and upload your archive.
              </p>
            </div>
          </template>
          <template v-else>
            <div
              class="detail-row"
              data-plot-owned
            >
              <span>Ownership</span><strong>Owned by you</strong>
            </div>
            <button
              type="button"
              class="hud-action-btn"
              data-open-manager
              style="width: 100%; margin-bottom: 10px;"
              @click="emit('open-manager')"
            >
              Менеджер по продаже гробниц
            </button>
            <PersonaChatDrawer
              :key="`${selected.x}-${selected.y}-${personaRefreshKey ?? 0}`"
              :persona-id="`plot-${selected.x}-${selected.y}`"
              :plot-label="`${selected.x + 1} / ${selected.y + 1}`"
            />
          </template>
        </template>
      </template>

      <p
        v-else
        class="editor-copy"
      >
        Select any 3D monument or floating price tag in the sanctuary to inspect and update its valuation.
      </p>

      <p
        v-if="error && plots.length"
        class="error"
        role="alert"
      >
        {{ error }}
      </p>
    </aside>
  </section>
</template>

<style scoped>
.cemetery-viewport {
  position: relative;
  width: 100%;
  height: calc(100vh - 72px);
  min-height: 560px;
  overflow: hidden;
  background: #0c1513;
  color: #e4eadf;
}

.cemetery-canvas-host {
  position: absolute;
  inset: 0;
}

.plot-tag-layer {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 10;
}

.plot-tag {
  position: absolute;
  transform: translate(-50%, -100%);
  pointer-events: auto;
  max-width: 168px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  border: 1px solid rgba(129, 230, 217, 0.36);
  background: rgba(14, 25, 22, 0.82);
  backdrop-filter: blur(6px);
  color: #d8ece4;
  border-radius: 999px;
  padding: 3px 9px;
  font-size: 11px;
  font-weight: 700;
  cursor: pointer;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.36);
  transition: transform 0.14s ease, border-color 0.14s ease, background-color 0.14s ease;
}

.plot-tag:hover,
.plot-tag.hovered {
  border-color: #81e6d9;
  background: rgba(24, 44, 38, 0.94);
  transform: translate(-50%, -108%) scale(1.05);
  z-index: 14;
}

.plot-tag.selected {
  border: 2px solid #f6ad9e;
  background: rgba(54, 38, 34, 0.94);
  color: #fff3eb;
  transform: translate(-50%, -112%) scale(1.08);
  z-index: 16;
}

.plot-tag:focus-visible {
  outline: 3px solid #d6bd7a;
  outline-offset: 2px;
}

.plot-tag:disabled {
  cursor: wait;
}

.plot-tag.offscreen {
  opacity: 0;
  pointer-events: none;
}

.sanctuary-hud-top {
  position: absolute;
  top: 18px;
  left: 24px;
  right: 24px;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  pointer-events: none;
  z-index: 20;
}

.sanctuary-title-card {
  pointer-events: auto;
  background: rgba(16, 28, 24, 0.78);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(129, 230, 217, 0.24);
  border-radius: 14px;
  padding: 12px 18px;
  max-width: 440px;
}

.sanctuary-eyebrow {
  display: block;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: #81e6d9;
}

.sanctuary-title-card h1 {
  margin: 4px 0 4px;
  font: normal 22px/1.15 Georgia, serif;
  color: #f3e8dc;
}

.sanctuary-hint {
  margin: 0;
  font-size: 12px;
  color: #9cb0a5;
}

.sanctuary-actions {
  pointer-events: auto;
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.hud-action-btn {
  border: 1px solid rgba(243, 232, 220, 0.26);
  background: rgba(16, 28, 24, 0.82);
  backdrop-filter: blur(10px);
  color: #e8efe9;
  border-radius: 999px;
  padding: 9px 15px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
  cursor: pointer;
}

.hud-action-btn:hover {
  border-color: #81e6d9;
  color: #81e6d9;
}

.hud-action-btn.primary {
  border-color: rgba(246, 173, 158, 0.5);
  color: #f6ad9e;
}

.hud-action-btn.primary:hover {
  background: rgba(246, 173, 158, 0.16);
}

.center-status-card {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  background: rgba(16, 28, 24, 0.9);
  backdrop-filter: blur(12px);
  border: 1px solid #354a3d;
  border-radius: 14px;
  padding: 24px 30px;
  text-align: center;
  z-index: 25;
}

.status {
  margin: 0;
  color: #b7c8bc;
  font-size: 14px;
}

.editor {
  position: absolute;
  top: 98px;
  right: 24px;
  width: 316px;
  max-height: calc(100% - 120px);
  overflow-y: auto;
  background: rgba(18, 31, 25, 0.86);
  backdrop-filter: blur(14px);
  border: 1px solid rgba(129, 230, 217, 0.22);
  border-radius: 16px;
  padding: 22px;
  z-index: 22;
}

.editor-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.eyebrow,
.plot-count,
label {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.15em;
}

.eyebrow {
  margin: 0;
  color: #cfb46f;
}

.plot-count {
  color: #879c8d;
}

.editor h2 {
  font: normal 26px/1.15 Georgia, serif;
  margin: 0;
  color: #f3e8dc;
}

.accent {
  color: #cfb46f;
}

.editor-copy {
  color: #9fb0a4;
  font-size: 13px;
  line-height: 1.6;
  margin: 12px 0 18px;
}

.auth-gate {
  margin: 12px 0 16px;
  padding: 12px;
  border-radius: 10px;
  border: 1px solid #3c4b3e;
  background: rgba(20, 34, 27, 0.85);
}

.auth-gate-title {
  margin: 0 0 4px;
  font-size: 12px;
  font-weight: 700;
  color: #f7ca4d;
  letter-spacing: 0.04em;
}

.auth-gate-copy,
.auth-gate-hint {
  margin: 0 0 8px;
  font-size: 12px;
  line-height: 1.45;
  color: #c7d6c8;
}

.auth-gate-hint {
  margin-bottom: 0;
  color: #8fa394;
}

.purchase-gate {
  margin-top: 18px;
  padding: 12px;
  border-radius: 10px;
  border: 1px solid #3c4b3e;
  background: rgba(20, 34, 27, 0.85);
}

.purchase-gate-title {
  margin: 0 0 4px;
  font-size: 12px;
  font-weight: 700;
  color: #cfb46f;
}

.purchase-gate-copy {
  margin: 0;
  font-size: 12px;
  line-height: 1.45;
  color: #c7d6c8;
}

.detail-row {
  border-top: 1px solid rgba(136, 158, 143, 0.22);
  display: flex;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 0;
  font-size: 13px;
  color: #9aab9c;
}

.detail-row strong {
  min-width: 0;
  overflow-wrap: anywhere;
  text-align: right;
  color: #eef5ec;
}

form {
  margin-top: 16px;
}

label {
  display: flex;
  justify-content: space-between;
  color: #c8d5c5;
  margin-bottom: 8px;
}

label span {
  color: #819186;
}

.input-wrap {
  border: 1px solid #556b59;
  background: rgba(11, 20, 16, 0.55);
  border-radius: 8px;
  display: flex;
  align-items: center;
  padding: 0 12px;
  color: #a7b9a6;
}

.input-wrap input {
  background: transparent;
  border: 0;
  outline: 0;
  color: #fff;
  width: 100%;
  padding: 12px 8px;
}

.input-wrap:focus-within {
  outline: 2px solid #d6bd7a;
}

.hint,
.note {
  color: #91a396;
  font-size: 12px;
  line-height: 1.55;
}

.hint {
  margin: 8px 0 14px;
}

.save,
.retry {
  border: 0;
  border-radius: 8px;
  background: #cfb46f;
  color: #162119;
  padding: 12px 16px;
  font-weight: 700;
  cursor: pointer;
}

.save {
  width: 100%;
  display: flex;
  justify-content: space-between;
}

.save:disabled {
  opacity: 0.6;
  cursor: wait;
}

.note {
  border-top: 1px solid rgba(136, 158, 143, 0.22);
  margin-top: 18px;
  padding-top: 14px;
  margin-bottom: 0;
}

.error {
  margin: 12px 0 0;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid rgba(255, 198, 170, 0.35);
  background: rgba(229, 142, 123, 0.12);
  color: #ffc6aa;
  font-size: 12px;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

@media (max-width: 820px) {
  .editor {
    top: auto;
    bottom: 14px;
    left: 14px;
    right: 14px;
    width: auto;
    max-height: 46%;
  }
}
</style>
