<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import {
  clearSelection,
  createInitialPlanetState,
  focusLocation,
  resetPlanetView,
  selectCluster,
  type PlanetViewState,
} from '../application/planetState'
import { CEMETERY_SITES } from '../domain/cities'
import {
  clusterCemeteries,
  computeFramingDistance,
  zoomDistanceToThreshold,
} from '../domain/clustering'
import type { CemeterySite, GeoPoint, PlanetCluster } from '../domain/types'
import {
  createPlanetScene,
  type PlanetSceneController,
  type ProjectedCluster,
} from '../infrastructure/planetScene'

const emit = defineEmits<{
  'enter-cemetery': [site: CemeterySite]
}>()

interface CityQuickJump {
  readonly city: string
  readonly target: GeoPoint
  readonly focusDistance: number
}

const INITIAL_DISTANCE = 3.2
const MIN_DISTANCE = 1.00032
const MAX_DISTANCE = 5.5

function buildCityQuickJumps(): readonly CityQuickJump[] {
  const byCity = new Map<string, GeoPoint[]>()
  for (const site of CEMETERY_SITES) {
    const list = byCity.get(site.city) ?? []
    list.push({ lat: site.lat, lon: site.lon })
    byCity.set(site.city, list)
  }
  return Array.from(byCity.entries()).map(([city, points]) => ({
    city,
    target: {
      lat: points.reduce((sum, p) => sum + p.lat, 0) / points.length,
      lon: points.reduce((sum, p) => sum + p.lon, 0) / points.length,
    },
    focusDistance: computeFramingDistance(points, MIN_DISTANCE, MAX_DISTANCE),
  }))
}

const cityQuickJumps = buildCityQuickJumps()
const canvasHost = ref<HTMLElement | null>(null)
const viewState = ref<PlanetViewState>(createInitialPlanetState())
const projectedMarkers = ref<readonly ProjectedCluster[]>([])
let sceneController: PlanetSceneController | null = null
let cachedThreshold = -1
let cachedClusters: readonly PlanetCluster[] = []

const visibleClusterBadges = computed(() =>
  projectedMarkers.value.filter((item) => item.visible && item.cluster.count > 1),
)
const visibleSinglePins = computed(() =>
  projectedMarkers.value.filter((item) => item.visible && item.cluster.count === 1),
)

function updateProjectedMarkers(distance: number): void {
  if (!sceneController) return
  const threshold = zoomDistanceToThreshold(distance, MIN_DISTANCE, MAX_DISTANCE)
  if (cachedClusters.length === 0 || Math.abs(threshold - cachedThreshold) > 1e-7) {
    cachedThreshold = threshold
    cachedClusters = clusterCemeteries(CEMETERY_SITES, threshold)
  }
  projectedMarkers.value = sceneController.projectClusters(cachedClusters)
}

function applyFlyToState(nextState: PlanetViewState): void {
  viewState.value = nextState
  if (nextState.flyToTarget) {
    sceneController?.flyTo(
      nextState.flyToTarget.lat,
      nextState.flyToTarget.lon,
      nextState.flyToTarget.distance,
    )
  }
}

function handleResize(): void {
  sceneController?.resize()
}

function handleReset(): void {
  applyFlyToState(resetPlanetView(INITIAL_DISTANCE))
}

function handleCityJump(item: CityQuickJump): void {
  applyFlyToState(focusLocation(viewState.value, item.target, item.focusDistance))
}

function handleMarkerClick(cluster: PlanetCluster): void {
  const currentDistance = sceneController?.getCameraDistance() ?? INITIAL_DISTANCE
  applyFlyToState(
    selectCluster(viewState.value, cluster, currentDistance, MIN_DISTANCE, MAX_DISTANCE),
  )
}

function handleCloseCard(): void {
  viewState.value = clearSelection(viewState.value)
}

function handleEnterCemetery(): void {
  if (viewState.value.selectedSite) {
    emit('enter-cemetery', viewState.value.selectedSite)
  }
}

onMounted(() => {
  if (!canvasHost.value) return
  sceneController = createPlanetScene(canvasHost.value, {
    initialDistance: INITIAL_DISTANCE,
    minDistance: MIN_DISTANCE,
    maxDistance: MAX_DISTANCE,
    onFrame: updateProjectedMarkers,
  })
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
    class="planet-viewport"
    aria-label="3D Cemetery Planet"
  >
    <div
      ref="canvasHost"
      class="planet-canvas-host"
      data-planet-canvas
    />

    <div
      class="marker-layer"
      aria-label="Cemetery markers"
    >
      <button
        v-for="item in visibleClusterBadges"
        :key="item.cluster.id"
        type="button"
        class="cluster-badge"
        data-cluster-badge
        :style="{ left: `${item.x}px`, top: `${item.y}px` }"
        :aria-label="`Cluster of ${item.cluster.count} cemeteries`"
        @click="handleMarkerClick(item.cluster)"
      >
        {{ item.cluster.count }}
      </button>

      <button
        v-for="item in visibleSinglePins"
        :key="item.cluster.id"
        type="button"
        class="cemetery-pin"
        :class="{ selected: viewState.selectedSite?.id === item.cluster.sites[0]?.id }"
        data-cemetery-pin
        :style="{ left: `${item.x}px`, top: `${item.y}px` }"
        :aria-label="`${item.cluster.sites[0]?.name} — ${item.cluster.sites[0]?.city}`"
        :title="item.cluster.sites[0]?.name"
        @click="handleMarkerClick(item.cluster)"
      >
        <span class="pin-dot" />
        <span class="pin-label">{{ item.cluster.sites[0]?.name }}</span>
      </button>
    </div>

    <aside
      v-if="viewState.selectedSite"
      class="cemetery-card"
      data-cemetery-card
      aria-label="Selected cemetery"
    >
      <div class="card-header">
        <span class="card-city">{{ viewState.selectedSite.city }}</span>
        <button
          type="button"
          class="card-close"
          data-close-card
          aria-label="Close cemetery preview"
          @click="handleCloseCard"
        >
          ×
        </button>
      </div>
      <h2>{{ viewState.selectedSite.name }}</h2>
      <p class="card-coords">
        {{ viewState.selectedSite.lat.toFixed(2) }}°, {{ viewState.selectedSite.lon.toFixed(2) }}°
      </p>
      <button
        type="button"
        class="card-enter-btn"
        data-enter-cemetery
        @click="handleEnterCemetery"
      >
        Enter Cemetery (Stage 2)
      </button>
    </aside>

    <header class="planet-hud-top">
      <div class="planet-brand">
        <span class="planet-eyebrow">STAGE 1 · GLOBAL ATLAS</span>
        <h1>RE:BURN <span>Planet</span></h1>
      </div>
      <button
        type="button"
        class="hud-reset-btn"
        data-reset-view
        @click="handleReset"
      >
        Reset View
      </button>
    </header>

    <nav
      class="city-pills"
      aria-label="Quick-jump cities"
    >
      <button
        v-for="item in cityQuickJumps"
        :key="item.city"
        type="button"
        class="city-pill"
        data-city-pill
        @click="handleCityJump(item)"
      >
        {{ item.city }}
      </button>
    </nav>
  </section>
</template>

<style scoped>
.planet-viewport {
  position: relative;
  width: 100%;
  height: 100vh;
  min-height: 540px;
  overflow: hidden;
  background: #0b1116;
  color: #f3e8dc;
  font-family: Arial, sans-serif;
}

.planet-canvas-host {
  position: absolute;
  inset: 0;
}

.planet-hud-top {
  position: absolute;
  top: 20px;
  left: 24px;
  right: 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  pointer-events: none;
  z-index: 20;
}

.planet-brand {
  pointer-events: auto;
  background: rgba(16, 26, 34, 0.72);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(129, 230, 217, 0.25);
  border-radius: 14px;
  padding: 10px 16px;
}

.planet-eyebrow {
  display: block;
  font-size: 10px;
  letter-spacing: 0.16em;
  color: #81e6d9;
  font-weight: 700;
}

.planet-brand h1 {
  margin: 4px 0 0;
  font: normal 20px/1.1 Georgia, serif;
  color: #f3e8dc;
}

.planet-brand h1 span {
  color: #f6ad9e;
}

.hud-reset-btn {
  pointer-events: auto;
  border: 1px solid rgba(243, 232, 220, 0.28);
  background: rgba(16, 26, 34, 0.78);
  color: #f3e8dc;
  border-radius: 999px;
  padding: 9px 16px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.06em;
  cursor: pointer;
}

.hud-reset-btn:hover {
  border-color: #81e6d9;
  color: #81e6d9;
}

.city-pills {
  position: absolute;
  bottom: 24px;
  left: 50%;
  transform: translateX(-50%);
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  max-width: calc(100% - 48px);
  z-index: 20;
}

.city-pill {
  border: 1px solid rgba(129, 230, 217, 0.28);
  background: rgba(16, 26, 34, 0.78);
  backdrop-filter: blur(8px);
  color: #e6f2ef;
  border-radius: 999px;
  padding: 7px 14px;
  font-size: 12px;
  cursor: pointer;
}

.city-pill:hover {
  border-color: #f6ad9e;
  color: #f6ad9e;
}

.marker-layer {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 10;
}

.cluster-badge,
.cemetery-pin {
  position: absolute;
  transform: translate(-50%, -50%);
  pointer-events: auto;
  cursor: pointer;
}

.cluster-badge {
  min-width: 32px;
  height: 32px;
  border-radius: 999px;
  border: 2px solid #f3e8dc;
  background: rgba(246, 173, 158, 0.92);
  color: #101a22;
  font-size: 12px;
  font-weight: 700;
  padding: 0 8px;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.35);
}

.cemetery-pin {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 1px solid rgba(129, 230, 217, 0.45);
  background: rgba(16, 26, 34, 0.85);
  color: #f3e8dc;
  border-radius: 999px;
  padding: 4px 10px 4px 6px;
  font-size: 11px;
  white-space: nowrap;
}

.cemetery-pin.selected {
  border-color: #f6ad9e;
  color: #f6ad9e;
}

.pin-dot {
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: #81e6d9;
}

.cemetery-pin.selected .pin-dot {
  background: #f6ad9e;
}

.cemetery-card {
  position: absolute;
  right: 24px;
  bottom: 76px;
  width: 280px;
  background: rgba(16, 26, 34, 0.88);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(246, 173, 158, 0.4);
  border-radius: 16px;
  padding: 18px;
  z-index: 25;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-city {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: #81e6d9;
}

.card-close {
  border: 0;
  background: transparent;
  color: #a9b8be;
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
}

.cemetery-card h2 {
  margin: 8px 0 4px;
  font: normal 18px/1.25 Georgia, serif;
  color: #f3e8dc;
}

.card-coords {
  margin: 0 0 14px;
  font-size: 12px;
  color: #9eb3ba;
}

.card-enter-btn {
  width: 100%;
  border: 0;
  border-radius: 10px;
  background: #f6ad9e;
  color: #101a22;
  padding: 10px 14px;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}
</style>
