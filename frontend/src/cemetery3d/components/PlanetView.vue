<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import {
  AUTO_DIVE_DISTANCE,
  clearSelection,
  computeCloudVeilOpacity,
  createInitialPlanetState,
  findAutoDiveCemetery,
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

const EUROPE_OVERVIEW_CENTER: GeoPoint = { lat: 48.5, lon: 25.0 }
const INITIAL_DISTANCE = 2.85
const MIN_DISTANCE = 1.00045
const SITE_PREVIEW_DISTANCE = 1.0020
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
    focusDistance: Math.max(
      SITE_PREVIEW_DISTANCE * 1.001,
      computeFramingDistance(points, MIN_DISTANCE, MAX_DISTANCE),
    ),
  }))
}

const cityQuickJumps = buildCityQuickJumps()
const canvasHost = ref<HTMLElement | null>(null)
const viewState = ref<PlanetViewState>(createInitialPlanetState())
const projectedMarkers = ref<readonly ProjectedCluster[]>([])
const cloudWispOpacity = ref(0)
let sceneController: PlanetSceneController | null = null
let cachedThreshold = -1
let cachedClusters: readonly PlanetCluster[] = []
let prevFrameDistance: number | null = null
let autoDiveTriggered = false

const visibleClusterBadges = computed(() =>
  projectedMarkers.value.filter((item) => item.visible && item.cluster.count > 1),
)
const visibleSinglePins = computed(() =>
  projectedMarkers.value.filter((item) => item.visible && item.cluster.count === 1),
)

function updateProjectedMarkers(distance: number): void {
  if (!sceneController) return
  cloudWispOpacity.value = computeCloudVeilOpacity(distance)

  const threshold = zoomDistanceToThreshold(distance, MIN_DISTANCE, MAX_DISTANCE)
  if (cachedClusters.length === 0 || Math.abs(threshold - cachedThreshold) > 1e-7) {
    cachedThreshold = threshold
    cachedClusters = clusterCemeteries(CEMETERY_SITES, threshold)
  }
  projectedMarkers.value = sceneController.projectClusters(cachedClusters)

  if (distance > AUTO_DIVE_DISTANCE * 1.0005) {
    autoDiveTriggered = false
  }

  const crossedIntoClouds =
    !autoDiveTriggered &&
    prevFrameDistance !== null &&
    prevFrameDistance > AUTO_DIVE_DISTANCE &&
    distance <= AUTO_DIVE_DISTANCE

  prevFrameDistance = distance

  if (crossedIntoClouds && typeof sceneController.getCameraGeoPoint === 'function') {
    const cameraGeo = sceneController.getCameraGeoPoint()
    const diveTarget =
      viewState.value.selectedSite ??
      findAutoDiveCemetery(CEMETERY_SITES, cameraGeo, distance, AUTO_DIVE_DISTANCE)
    if (diveTarget) {
      autoDiveTriggered = true
      emit('enter-cemetery', diveTarget)
    }
  }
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
  applyFlyToState(resetPlanetView(INITIAL_DISTANCE, EUROPE_OVERVIEW_CENTER))
}

function handleCityJump(item: CityQuickJump): void {
  applyFlyToState(focusLocation(viewState.value, item.target, item.focusDistance))
}

function handleMarkerClick(cluster: PlanetCluster): void {
  if (
    cluster.count === 1 &&
    cluster.sites[0] &&
    viewState.value.selectedSite?.id === cluster.sites[0].id
  ) {
    emit('enter-cemetery', cluster.sites[0])
    return
  }

  const currentDistance = sceneController?.getCameraDistance() ?? INITIAL_DISTANCE
  const targetMinDist = cluster.count === 1 ? SITE_PREVIEW_DISTANCE : MIN_DISTANCE
  applyFlyToState(
    selectCluster(viewState.value, cluster, currentDistance, targetMinDist, MAX_DISTANCE),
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
    initialCenter: EUROPE_OVERVIEW_CENTER,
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
      v-if="cloudWispOpacity > 0.01"
      class="altitude-clouds"
      data-altitude-clouds
      :style="{ opacity: cloudWispOpacity }"
      aria-hidden="true"
    >
      <div class="wisp wisp-left" />
      <div class="wisp wisp-right" />
      <div class="wisp wisp-core" />
    </div>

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
        {{ viewState.selectedSite.lat.toFixed(2) }}°, {{ viewState.selectedSite.lon.toFixed(2) }}° · Scroll in or dive below
      </p>
      <button
        type="button"
        class="card-enter-btn"
        data-enter-cemetery
        @click="handleEnterCemetery"
      >
        Dive into 3D Cemetery ↓
      </button>
    </aside>

    <header class="planet-hud-top">
      <div class="planet-brand">
        <span class="planet-eyebrow">STAGE 1 · MOSCOW · MINSK · ROME</span>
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
  height: calc(100vh - 72px);
  min-height: 560px;
  overflow: hidden;
  background: #0b1116;
  color: #f3e8dc;
  font-family: Arial, sans-serif;
}

.planet-canvas-host {
  position: absolute;
  inset: 0;
}

.altitude-clouds {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 15;
  overflow: hidden;
  transition: opacity 0.12s linear;
}

.wisp {
  position: absolute;
  border-radius: 50%;
  filter: blur(36px);
}

.wisp-left {
  inset: -15% 30% -10% -20%;
  background: radial-gradient(circle at 40% 50%, rgba(226, 238, 240, 0.72), rgba(182, 212, 216, 0.18) 62%, transparent 78%);
}

.wisp-right {
  inset: -10% -20% -15% 32%;
  background: radial-gradient(circle at 60% 52%, rgba(235, 242, 240, 0.72), rgba(173, 206, 208, 0.2) 62%, transparent 78%);
}

.wisp-core {
  inset: 10% 12%;
  background: radial-gradient(circle, rgba(242, 246, 245, 0.66), rgba(200, 222, 224, 0.22) 56%, transparent 76%);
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
  gap: 10px;
  max-width: calc(100% - 48px);
  z-index: 20;
}

.city-pill {
  border: 1px solid rgba(129, 230, 217, 0.34);
  background: rgba(16, 26, 34, 0.82);
  backdrop-filter: blur(8px);
  color: #e6f2ef;
  border-radius: 999px;
  padding: 8px 18px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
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
  min-width: 34px;
  height: 34px;
  border-radius: 999px;
  border: 2px solid #f3e8dc;
  background: rgba(246, 173, 158, 0.94);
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
  background: rgba(16, 26, 34, 0.86);
  color: #f3e8dc;
  border-radius: 999px;
  padding: 5px 11px 5px 7px;
  font-size: 11px;
  white-space: nowrap;
}

.cemetery-pin.selected {
  border-color: #f6ad9e;
  color: #f6ad9e;
  box-shadow: 0 0 16px rgba(246, 173, 158, 0.35);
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
  width: 288px;
  background: rgba(16, 26, 34, 0.9);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(246, 173, 158, 0.42);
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
