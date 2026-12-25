import { angularDistance, latLonToCartesian } from './coordinates'
import type { CemeterySite, GeoPoint, PlanetCluster } from './types'

const MAX_CLUSTER_THRESHOLD_RAD = 0.52
const CLUSTER_FRAME_FOV_RATIO = 0.42
const DEFAULT_PLANET_RADIUS = 1
const RAD_TO_DEG = 180 / Math.PI

/**
 * Map a camera zoom distance to an angular clustering threshold in radians.
 * Closer distances produce smaller thresholds (splitting clusters into individual sites).
 */
export function zoomDistanceToThreshold(distance: number, minDist: number, maxDist: number): number {
  if (maxDist <= minDist) {
    return 0
  }
  const t = Math.min(1, Math.max(0, (distance - minDist) / (maxDist - minDist)))
  return t * t * MAX_CLUSTER_THRESHOLD_RAD
}

function maxPairwiseAngularDistance(sites: readonly GeoPoint[]): number {
  let maxSpan = 0
  for (let i = 0; i < sites.length; i++) {
    for (let j = i + 1; j < sites.length; j++) {
      const dist = angularDistance(sites[i], sites[j])
      if (dist > maxSpan) {
        maxSpan = dist
      }
    }
  }
  return maxSpan
}

/**
 * Compute the camera distance that frames a set of sites (such as a city's cemeteries)
 * comfortably inside the viewport while separating its spots.
 */
export function computeFramingDistance(
  sites: readonly GeoPoint[],
  minDist: number,
  maxDist: number,
  planetRadius = DEFAULT_PLANET_RADIUS,
): number {
  if (sites.length <= 1) {
    return minDist
  }
  const spanRad = maxPairwiseAngularDistance(sites)
  if (spanRad <= 0) {
    return minDist
  }
  const desired = planetRadius + spanRad / CLUSTER_FRAME_FOV_RATIO
  return Math.min(maxDist, Math.max(minDist, desired))
}

/**
 * Compute the target camera distance when clicking a multi-site cluster so that:
 * 1. The camera always zooms closer than `currentDistance` (clamped to `[minDist, maxDist]`).
 * 2. The cluster is guaranteed to transition to its next level of detail (splitting into
 *    at least 2 sub-clusters or individual spots) with clear screen separation.
 */
export function computeNextDetailDistance(
  sites: readonly CemeterySite[],
  currentDistance: number,
  minDist: number,
  maxDist: number,
  planetRadius = DEFAULT_PLANET_RADIUS,
): number {
  if (sites.length <= 1 || currentDistance <= minDist || maxDist <= minDist) {
    return minDist
  }

  let target = computeFramingDistance(sites, minDist, maxDist, planetRadius)
  const currentAltitude = Math.max(0, currentDistance - planetRadius)
  const steppedCloser = planetRadius + currentAltitude * 0.55
  if (target >= currentDistance * 0.98) {
    target = Math.max(minDist, steppedCloser)
  }

  const fullSplitCount = clusterCemeteries(sites, 0).length
  if (fullSplitCount >= 2) {
    const splitsAt = (dist: number): boolean =>
      clusterCemeteries(sites, zoomDistanceToThreshold(dist, minDist, maxDist)).length >= 2

    if (!splitsAt(target)) {
      let low = minDist
      let high = target
      for (let i = 0; i < 20; i++) {
        const mid = (low + high) * 0.5
        if (splitsAt(mid)) {
          low = mid
        } else {
          high = mid
        }
      }
      const splitAltitude = Math.max(0, low - planetRadius)
      target = Math.max(minDist, planetRadius + splitAltitude * 0.75)
    }
  }

  return Math.min(maxDist, Math.max(minDist, target))
}

function computeSphericalCentroid(sites: readonly CemeterySite[]): GeoPoint {
  let sumX = 0
  let sumY = 0
  let sumZ = 0
  for (const site of sites) {
    const vec = latLonToCartesian(site.lat, site.lon, 1)
    sumX += vec.x
    sumY += vec.y
    sumZ += vec.z
  }

  const norm = Math.hypot(sumX, sumY, sumZ)
  if (norm < 1e-12) {
    return { lat: sites[0].lat, lon: sites[0].lon }
  }

  const clampedY = Math.min(1, Math.max(-1, sumY / norm))
  return {
    lat: Math.asin(clampedY) * RAD_TO_DEG,
    lon: Math.atan2(sumX, sumZ) * RAD_TO_DEG,
  }
}

function findNearestClusterIndex(
  site: CemeterySite,
  centroids: readonly GeoPoint[],
  thresholdRad: number,
): number {
  let bestIdx = -1
  let bestDist = thresholdRad

  for (let i = 0; i < centroids.length; i++) {
    const dist = angularDistance(site, centroids[i])
    if (dist <= bestDist) {
      bestDist = dist
      bestIdx = i
    }
  }

  return bestIdx
}

/**
 * Deterministically group cemetery sites whose angular distance is within `thresholdRad`.
 */
export function clusterCemeteries(
  sites: readonly CemeterySite[],
  thresholdRad: number,
): PlanetCluster[] {
  if (sites.length === 0) {
    return []
  }

  const sorted = [...sites].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))
  const groups: CemeterySite[][] = []
  const centroids: GeoPoint[] = []

  for (const site of sorted) {
    const targetIdx = thresholdRad > 0 ? findNearestClusterIndex(site, centroids, thresholdRad) : -1
    if (targetIdx === -1) {
      groups.push([site])
      centroids.push({ lat: site.lat, lon: site.lon })
    } else {
      groups[targetIdx].push(site)
      centroids[targetIdx] = computeSphericalCentroid(groups[targetIdx])
    }
  }

  return groups.map((group, idx) => ({
    id: group.length === 1 ? group[0].id : `cluster-${group.map((s) => s.id).join('+')}`,
    centroid: centroids[idx],
    count: group.length,
    sites: group,
  }))
}
