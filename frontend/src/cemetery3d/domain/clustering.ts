import { angularDistance, latLonToCartesian } from './coordinates'
import type { CemeterySite, GeoPoint, PlanetCluster } from './types'

const MAX_CLUSTER_THRESHOLD_RAD = 0.4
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
  return t * MAX_CLUSTER_THRESHOLD_RAD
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

  const sorted = [...sites].sort((a, b) => a.id.localeCompare(b.id))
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
