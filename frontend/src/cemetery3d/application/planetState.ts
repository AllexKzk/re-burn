import { computeNextDetailDistance } from '../domain/clustering'
import { angularDistance } from '../domain/coordinates'
import type { CemeterySite, GeoPoint, PlanetCluster } from '../domain/types'

/** Camera fly-to destination on the planet surface at a target zoom distance. */
export interface FlyToTarget extends GeoPoint {
  readonly distance: number
}

/** Pure UI/camera state for the 3D planet view. */
export interface PlanetViewState {
  readonly selectedSite: CemeterySite | null
  readonly hoveredClusterId: string | null
  readonly flyToTarget: FlyToTarget | null
}

/** Altitude threshold at which thickening cloud wisps begin appearing during descent into a cemetery. */
export const CLOUD_VEIL_START_DISTANCE = 1.0015
/** Altitude threshold at or below which zooming into a cemetery dives through the clouds into Stage 2. */
export const AUTO_DIVE_DISTANCE = 1.00085
/** Maximum angular offset (radians) from camera ground point to a cemetery for auto-dive. */
export const AUTO_DIVE_MAX_ANGLE_RAD = 0.015

/** Create the default planet view state with no active selection or transition. */
export function createInitialPlanetState(): PlanetViewState {
  return {
    selectedSite: null,
    hoveredClusterId: null,
    flyToTarget: null,
  }
}

/**
 * Select a single cemetery site and fly the camera to `focusDistance`.
 */
export function selectSite(
  state: PlanetViewState,
  site: CemeterySite,
  focusDistance: number,
): PlanetViewState {
  return {
    ...state,
    selectedSite: site,
    flyToTarget: {
      lat: site.lat,
      lon: site.lon,
      distance: focusDistance,
    },
  }
}

/**
 * Fly the camera to an arbitrary geographic target and clear any selected cemetery.
 */
export function focusLocation(
  state: PlanetViewState,
  target: GeoPoint,
  distance: number,
): PlanetViewState {
  return {
    ...state,
    selectedSite: null,
    flyToTarget: {
      lat: target.lat,
      lon: target.lon,
      distance,
    },
  }
}

const DEFAULT_MAX_DISTANCE = 5.5

/**
 * Handle clicking a cluster marker: single-site clusters select the cemetery,
 * while multi-site clusters zoom in far enough to transition to the next level of detail.
 */
export function selectCluster(
  state: PlanetViewState,
  cluster: PlanetCluster,
  currentDistance: number,
  minDistance: number,
  maxDistance = DEFAULT_MAX_DISTANCE,
): PlanetViewState {
  if (cluster.count === 1 && cluster.sites.length > 0) {
    return selectSite(state, cluster.sites[0], minDistance)
  }

  const nextDistance = computeNextDetailDistance(
    cluster.sites,
    currentDistance,
    minDistance,
    maxDistance,
  )
  return focusLocation(state, cluster.centroid, nextDistance)
}

/**
 * Compute smooth [0, 1] atmospheric cloud-wisp density as the camera descends toward a city.
 */
export function computeCloudVeilOpacity(
  distance: number,
  startDistance = CLOUD_VEIL_START_DISTANCE,
  fullDistance = AUTO_DIVE_DISTANCE,
): number {
  if (distance >= startDistance) return 0
  if (distance <= fullDistance || startDistance <= fullDistance) return 1
  const t = (startDistance - distance) / (startDistance - fullDistance)
  return t * t * (3 - 2 * t)
}

/**
 * Find the closest cemetery beneath the camera when zooming past the cloud-dive threshold.
 */
export function findAutoDiveCemetery(
  sites: readonly CemeterySite[],
  cameraGeo: GeoPoint,
  distance: number,
  diveDistance = AUTO_DIVE_DISTANCE,
  maxAngleRad = AUTO_DIVE_MAX_ANGLE_RAD,
): CemeterySite | null {
  if (distance > diveDistance || sites.length === 0) {
    return null
  }
  let bestSite: CemeterySite | null = null
  let bestAngle = maxAngleRad
  for (const site of sites) {
    const angle = angularDistance(cameraGeo, site)
    if (angle <= bestAngle) {
      bestAngle = angle
      bestSite = site
    }
  }
  return bestSite
}

/** Update the currently hovered cluster id without changing selection or camera target. */
export function setHoveredCluster(
  state: PlanetViewState,
  clusterId: string | null,
): PlanetViewState {
  return {
    ...state,
    hoveredClusterId: clusterId,
  }
}

/** Clear the currently selected cemetery site while preserving the camera target. */
export function clearSelection(state: PlanetViewState): PlanetViewState {
  return {
    ...state,
    selectedSite: null,
  }
}

/** Reset selection, hover, and fly the camera back to the default overview target. */
export function resetPlanetView(
  defaultDistance: number,
  defaultCenter: GeoPoint = { lat: 0, lon: 0 },
): PlanetViewState {
  return {
    selectedSite: null,
    hoveredClusterId: null,
    flyToTarget: {
      lat: defaultCenter.lat,
      lon: defaultCenter.lon,
      distance: defaultDistance,
    },
  }
}
