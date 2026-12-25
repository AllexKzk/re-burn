import { CEMETERY_SITES } from './cities'
import { isPointOnLand } from './continents'
import { angularDistance } from './coordinates'
import type { CemeterySite, GeoPoint } from './types'

export type TreeShade = 'deep' | 'pine' | 'lush'
export type BuildingKind =
  | 'lowrise'
  | 'midrise'
  | 'tower'
  | 'stalinist-spire'
  | 'dome'
  | 'amphitheater'
  | 'diamond'
  | 'pyramid'
export type BuildingPalette = 'stone' | 'slate' | 'terracotta' | 'glass' | 'brick' | 'gold'

export interface MountainFeature extends GeoPoint {
  readonly radiusRad: number
  readonly heightRatio: number
  readonly snowCap: boolean
  readonly rotationRad: number
}

export interface LakeFeature extends GeoPoint {
  readonly radiusEastRad: number
  readonly radiusNorthRad: number
  readonly rotationRad: number
}

export interface TreeFeature extends GeoPoint {
  readonly radiusRad: number
  readonly heightRatio: number
  readonly shade: TreeShade
  readonly rotationRad: number
}

export interface RiverPoint extends GeoPoint {
  readonly widthRad: number
}

export interface RiverFeature {
  readonly id: string
  readonly name: string
  readonly points: readonly RiverPoint[]
}

export interface SanctuaryHaloFeature extends GeoPoint {
  readonly siteId: string
  readonly city: string
  readonly radiusRad: number
}

export interface CityBuilding extends GeoPoint {
  readonly city: string
  readonly kind: BuildingKind
  readonly palette: BuildingPalette
  readonly widthRad: number
  readonly depthRad: number
  readonly heightRatio: number
  readonly rotationRad: number
  readonly isLandmark?: boolean
}

export interface PlanetMacroRelief {
  readonly mountains: readonly MountainFeature[]
  readonly lakes: readonly LakeFeature[]
  readonly forests: readonly TreeFeature[]
  readonly rivers: readonly RiverFeature[]
  readonly halos: readonly SanctuaryHaloFeature[]
}

export interface CityMicroEnvironment {
  readonly buildings: readonly CityBuilding[]
  readonly trees: readonly TreeFeature[]
  readonly lakes: readonly LakeFeature[]
}

/** Camera distance threshold below which city-scale 3D objects begin emerging. */
export const CITY_DETAIL_MAX_DISTANCE = 1.08
/** Camera distance at or below which city-scale 3D objects reach 100% height. */
export const CITY_DETAIL_FULL_DISTANCE = 1.016

/** Minimum angular clearance from any cemetery site for each micro feature type. */
export const BUILDING_SANCTUARY_RAD = 0.000095
export const TREE_SANCTUARY_RAD = 0.000048
export const LAKE_SANCTUARY_RAD = 0.00014

const MACRO_CITY_BUFFER_RAD = 0.045
const RIVER_SITE_CLEARANCE_RAD = 0.00013
const RAD_TO_DEG = 180 / Math.PI

function hashSeed(input: string): number {
  let h = 2166136261
  for (let i = 0; i < input.length; i++) {
    h ^= input.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return h >>> 0
}

function createPrng(seedStr: string): () => number {
  let state = hashSeed(seedStr) || 1
  return () => {
    state ^= state << 13
    state ^= state >>> 17
    state ^= state << 5
    return (state >>> 0) / 4294967296
  }
}

function offsetGeoPoint(origin: GeoPoint, eastRad: number, northRad: number): GeoPoint {
  const cosLat = Math.max(0.15, Math.cos((origin.lat * Math.PI) / 180))
  const lat = Math.max(-85, Math.min(85, origin.lat + northRad * RAD_TO_DEG))
  let lon = origin.lon + (eastRad / cosLat) * RAD_TO_DEG
  if (lon > 180) lon -= 360
  if (lon < -180) lon += 360
  return { lat, lon }
}

function isFootprintOnLand(center: GeoPoint, radiusRad: number): boolean {
  if (!isPointOnLand(center)) {
    return false
  }
  if (radiusRad <= 0) {
    return true
  }
  const offsets: ReadonlyArray<readonly [number, number]> = [
    [radiusRad, 0],
    [-radiusRad, 0],
    [0, radiusRad],
    [0, -radiusRad],
  ]
  return offsets.every(([e, n]) => isPointOnLand(offsetGeoPoint(center, e, n)))
}

function isFarFromSites(point: GeoPoint, sites: readonly CemeterySite[], minRad: number): boolean {
  return sites.every((site) => angularDistance(point, site) >= minRad)
}

/**
 * Compute a smooth [0, 1] reveal factor for city-scale 3D architecture as the camera zooms in.
 */
export function computeCityDetailReveal(
  distance: number,
  fullDistance = CITY_DETAIL_FULL_DISTANCE,
  maxDistance = CITY_DETAIL_MAX_DISTANCE,
): number {
  if (distance >= maxDistance) return 0
  if (distance <= fullDistance || maxDistance <= fullDistance) return 1
  const t = (maxDistance - distance) / (maxDistance - fullDistance)
  return t * t * (3 - 2 * t)
}

interface MountainRangeSeed {
  readonly id: string
  readonly points: ReadonlyArray<readonly [number, number]>
  readonly radiusRad: number
  readonly heightRatio: number
  readonly snowCap: boolean
}

const MACRO_MOUNTAIN_SEEDS: readonly MountainRangeSeed[] = [
  {
    id: 'rockies',
    points: [
      [56.5, -122.0], [52.2, -117.5], [48.5, -114.0], [44.2, -110.2],
      [40.0, -106.0], [36.5, -105.8], [43.5, -119.5],
    ],
    radiusRad: 0.028,
    heightRatio: 0.025,
    snowCap: true,
  },
  {
    id: 'andes',
    points: [
      [4.5, -75.2], [-2.0, -78.2], [-9.5, -77.0], [-15.5, -71.5],
      [-22.5, -67.8], [-29.5, -69.5], [-35.5, -70.2], [-42.0, -72.0],
    ],
    radiusRad: 0.026,
    heightRatio: 0.027,
    snowCap: true,
  },
  {
    id: 'alps-pyrenees-carpathians',
    points: [
      [46.2, 7.6], [46.6, 10.2], [47.0, 12.8], [42.6, 0.6],
      [47.4, 24.8], [45.6, 25.4],
    ],
    radiusRad: 0.021,
    heightRatio: 0.022,
    snowCap: true,
  },
  {
    id: 'scandinavia-urals-caucasus',
    points: [
      [61.8, 8.2], [65.2, 13.8], [63.5, 59.2], [58.5, 59.0],
      [54.0, 58.2], [43.1, 43.2], [42.2, 46.0],
    ],
    radiusRad: 0.023,
    heightRatio: 0.02,
    snowCap: true,
  },
  {
    id: 'himalayas-tibet',
    points: [
      [35.2, 76.5], [32.0, 79.5], [29.2, 84.0], [28.2, 88.2],
      [29.0, 93.5], [33.5, 88.0], [35.5, 94.0], [38.0, 86.0],
    ],
    radiusRad: 0.032,
    heightRatio: 0.032,
    snowCap: true,
  },
  {
    id: 'africa-highlands',
    points: [
      [31.8, -5.5], [33.0, -2.0], [8.5, 38.8], [-1.0, 36.8],
      [-3.1, 37.3], [-29.2, 28.8],
    ],
    radiusRad: 0.024,
    heightRatio: 0.021,
    snowCap: false,
  },
  {
    id: 'east-asia-australia',
    points: [
      [56.0, 158.8], [47.0, 136.5], [27.5, 101.5],
      [-29.5, 151.0], [-36.2, 148.2], [-43.6, 170.2],
    ],
    radiusRad: 0.022,
    heightRatio: 0.019,
    snowCap: false,
  },
]

const MACRO_LAKE_SEEDS: ReadonlyArray<{
  readonly lat: number
  readonly lon: number
  readonly eastDeg: number
  readonly northDeg: number
  readonly rot: number
}> = [
  { lat: 47.7, lon: -87.8, eastDeg: 2.3, northDeg: 1.1, rot: -0.2 },
  { lat: 44.2, lon: -82.8, eastDeg: 1.5, northDeg: 2.0, rot: 0.25 },
  { lat: 65.8, lon: -120.5, eastDeg: 1.8, northDeg: 1.1, rot: 0.3 },
  { lat: 61.6, lon: -114.2, eastDeg: 1.9, northDeg: 0.9, rot: -0.35 },
  { lat: -15.9, lon: -69.3, eastDeg: 0.9, northDeg: 0.7, rot: -0.5 },
  { lat: 60.8, lon: 31.4, eastDeg: 0.9, northDeg: 1.1, rot: 0.1 },
  { lat: 42.2, lon: 50.6, eastDeg: 1.7, northDeg: 3.6, rot: -0.15 },
  { lat: 46.2, lon: 75.5, eastDeg: 2.1, northDeg: 0.8, rot: 0.25 },
  { lat: 53.6, lon: 108.2, eastDeg: 0.8, northDeg: 2.4, rot: 0.55 },
  { lat: -1.3, lon: 32.9, eastDeg: 1.4, northDeg: 1.5, rot: 0.05 },
  { lat: -6.4, lon: 29.6, eastDeg: 0.6, northDeg: 2.2, rot: -0.2 },
]

const MACRO_FOREST_PATCHES: ReadonlyArray<{
  readonly id: string
  readonly lat: number
  readonly lon: number
  readonly spreadDeg: number
  readonly count: number
  readonly shade: TreeShade
}> = [
  { id: 'amazon-west', lat: -4.5, lon: -66.0, spreadDeg: 5.5, count: 16, shade: 'lush' },
  { id: 'amazon-east', lat: -6.5, lon: -55.5, spreadDeg: 5.0, count: 14, shade: 'lush' },
  { id: 'congo', lat: 0.5, lon: 21.5, spreadDeg: 4.8, count: 14, shade: 'lush' },
  { id: 'canada-taiga', lat: 55.5, lon: -104.0, spreadDeg: 5.5, count: 14, shade: 'pine' },
  { id: 'pacific-nw', lat: 50.5, lon: -122.0, spreadDeg: 2.8, count: 8, shade: 'deep' },
  { id: 'europe-forest', lat: 50.2, lon: 19.2, spreadDeg: 2.6, count: 10, shade: 'deep' },
  { id: 'belarus-polesie', lat: 52.2, lon: 24.5, spreadDeg: 1.4, count: 7, shade: 'pine' },
  { id: 'nordic-taiga', lat: 62.5, lon: 26.5, spreadDeg: 2.8, count: 9, shade: 'pine' },
  { id: 'russian-north', lat: 59.5, lon: 43.5, spreadDeg: 3.2, count: 10, shade: 'pine' },
  { id: 'siberia-west', lat: 60.5, lon: 74.0, spreadDeg: 6.0, count: 14, shade: 'pine' },
  { id: 'siberia-east', lat: 60.0, lon: 118.0, spreadDeg: 6.0, count: 14, shade: 'pine' },
  { id: 'south-china', lat: 27.5, lon: 112.5, spreadDeg: 3.2, count: 10, shade: 'lush' },
  { id: 'australia-east', lat: -32.5, lon: 149.2, spreadDeg: 2.2, count: 7, shade: 'deep' },
]

interface RiverSeed {
  readonly id: string
  readonly name: string
  readonly waypoints: ReadonlyArray<readonly [number, number, number]>
  readonly chaikinPasses: number
}

const RIVER_SEEDS: readonly RiverSeed[] = [
  // Authentic Moskva River S-loops (Presnya -> Kievsky -> Luzhniki/Novodevichy bend -> Kremlin -> Taganka -> Volga)
  {
    id: 'moskva-volga',
    name: 'Moskva & Volga',
    chaikinPasses: 2,
    waypoints: [
      [55.805, 37.405, 0.00010],
      [55.772, 37.475, 0.00010],
      [55.752, 37.530, 0.00011],
      [55.747, 37.568, 0.00011],
      [55.713, 37.542, 0.00011],
      [55.712, 37.576, 0.00011],
      [55.746, 37.606, 0.00012],
      [55.748, 37.632, 0.00012],
      [55.728, 37.654, 0.00013],
      [55.694, 37.668, 0.00015],
      [55.642, 37.745, 0.00022],
      [55.45, 38.15, 0.00055],
      [55.12, 38.85, 0.0011],
      [54.92, 41.35, 0.0018],
      [56.18, 43.95, 0.0026],
      [55.75, 49.15, 0.0033],
      [53.25, 49.55, 0.0038],
      [51.45, 46.05, 0.0041],
      [48.75, 44.65, 0.0044],
      [46.65, 47.65, 0.0048],
    ],
  },
  {
    id: 'upper-volga',
    name: 'Upper Volga',
    chaikinPasses: 2,
    waypoints: [
      [57.25, 33.15, 0.0011],
      [56.85, 35.92, 0.0015],
      [57.62, 39.88, 0.0020],
      [57.42, 42.15, 0.0023],
      [56.18, 43.95, 0.0026],
    ],
  },
  // Authentic Svislach corridor through Minsk (Drozdy -> Komsomolskoye -> Trinity Suburb -> Gorky Park -> Dnieper)
  {
    id: 'svislach-dnieper',
    name: 'Svislach & Dnieper',
    chaikinPasses: 2,
    waypoints: [
      [53.972, 27.465, 0.00009],
      [53.936, 27.516, 0.00010],
      [53.916, 27.548, 0.00011],
      [53.908, 27.556, 0.00011],
      [53.901, 27.571, 0.00010],
      [53.884, 27.586, 0.00011],
      [53.852, 27.622, 0.00016],
      [53.55, 28.15, 0.00065],
      [52.95, 29.25, 0.0014],
      [52.15, 30.45, 0.0023],
      [50.45, 30.55, 0.0031],
      [49.15, 33.15, 0.0036],
      [48.35, 35.05, 0.0040],
      [47.15, 33.35, 0.0042],
    ],
  },
  // Authentic Tiber meanders through Rome (Prima Porta -> Ponte Milvio -> Castel Sant'Angelo -> Tiber Island -> Testaccio)
  {
    id: 'tiber',
    name: 'Tiber',
    chaikinPasses: 2,
    waypoints: [
      [43.65, 12.18, 0.0011],
      [43.05, 12.38, 0.0013],
      [42.45, 12.46, 0.0011],
      [42.10, 12.49, 0.00038],
      [41.995, 12.482, 0.00014],
      [41.942, 12.470, 0.00012],
      [41.918, 12.469, 0.00011],
      [41.902, 12.466, 0.00011],
      [41.894, 12.470, 0.00011],
      [41.889, 12.478, 0.00011],
      [41.877, 12.466, 0.00012],
      [41.842, 12.442, 0.00018],
      [41.785, 12.355, 0.00038],
    ],
  },
  {
    id: 'danube',
    name: 'Danube',
    chaikinPasses: 2,
    waypoints: [
      [48.05, 8.65, 0.0014],
      [48.55, 13.45, 0.0020],
      [48.15, 16.85, 0.0025],
      [47.45, 19.05, 0.0029],
      [45.25, 19.85, 0.0033],
      [44.45, 22.65, 0.0036],
      [43.95, 25.95, 0.0039],
      [45.15, 28.15, 0.0043],
    ],
  },
  {
    id: 'rhine',
    name: 'Rhine',
    chaikinPasses: 2,
    waypoints: [
      [46.75, 8.85, 0.0013],
      [47.65, 7.65, 0.0018],
      [49.45, 8.42, 0.0022],
      [50.85, 7.05, 0.0026],
      [51.82, 5.95, 0.0030],
    ],
  },
  {
    id: 'ob-irtysh',
    name: 'Ob-Irtysh',
    chaikinPasses: 2,
    waypoints: [
      [49.5, 82.5, 0.0016],
      [53.5, 75.8, 0.0024],
      [57.8, 69.2, 0.0032],
      [61.2, 69.0, 0.0039],
      [65.5, 66.2, 0.0046],
    ],
  },
  {
    id: 'lena',
    name: 'Lena',
    chaikinPasses: 2,
    waypoints: [
      [54.8, 106.5, 0.0016],
      [58.5, 113.8, 0.0024],
      [61.2, 127.5, 0.0034],
      [65.5, 126.2, 0.0041],
      [70.2, 127.0, 0.0048],
    ],
  },
  {
    id: 'yangtze',
    name: 'Yangtze',
    chaikinPasses: 2,
    waypoints: [
      [33.2, 95.5, 0.0016],
      [28.5, 102.2, 0.0024],
      [29.6, 107.5, 0.0031],
      [30.5, 113.8, 0.0038],
      [31.8, 119.2, 0.0044],
    ],
  },
  {
    id: 'nile',
    name: 'Nile',
    chaikinPasses: 2,
    waypoints: [
      [1.2, 32.4, 0.0018],
      [7.5, 31.4, 0.0024],
      [15.6, 32.5, 0.0030],
      [20.2, 30.8, 0.0034],
      [25.8, 32.6, 0.0038],
      [29.8, 31.2, 0.0042],
    ],
  },
  {
    id: 'congo',
    name: 'Congo',
    chaikinPasses: 2,
    waypoints: [
      [-8.5, 26.5, 0.0018],
      [-2.0, 25.8, 0.0026],
      [1.8, 21.5, 0.0034],
      [-1.5, 17.2, 0.0040],
      [-4.6, 14.5, 0.0045],
    ],
  },
  {
    id: 'amazon',
    name: 'Amazon',
    chaikinPasses: 2,
    waypoints: [
      [-10.5, -75.0, 0.0020],
      [-4.5, -73.2, 0.0028],
      [-3.4, -66.5, 0.0038],
      [-3.1, -60.0, 0.0046],
      [-2.1, -54.5, 0.0053],
      [-1.4, -50.8, 0.0058],
    ],
  },
  {
    id: 'mississippi',
    name: 'Mississippi',
    chaikinPasses: 2,
    waypoints: [
      [46.5, -94.2, 0.0015],
      [42.2, -90.8, 0.0022],
      [38.6, -90.2, 0.0030],
      [34.5, -90.8, 0.0037],
      [30.5, -91.2, 0.0043],
    ],
  },
]

function smoothRiverWaypoints(
  waypoints: ReadonlyArray<readonly [number, number, number]>,
  passes: number,
): RiverPoint[] {
  let pts: RiverPoint[] = waypoints.map(([lat, lon, widthRad]) => ({ lat, lon, widthRad }))
  for (let p = 0; p < passes; p++) {
    if (pts.length < 2) break
    const next: RiverPoint[] = [pts[0]]
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i]
      const b = pts[i + 1]
      next.push({
        lat: a.lat * 0.75 + b.lat * 0.25,
        lon: a.lon * 0.75 + b.lon * 0.25,
        widthRad: a.widthRad * 0.75 + b.widthRad * 0.25,
      })
      next.push({
        lat: a.lat * 0.25 + b.lat * 0.75,
        lon: a.lon * 0.25 + b.lon * 0.75,
        widthRad: a.widthRad * 0.25 + b.widthRad * 0.75,
      })
    }
    next.push(pts[pts.length - 1])
    pts = next
  }
  return pts
}

function buildOnLandRivers(sites: readonly CemeterySite[]): RiverFeature[] {
  const rivers: RiverFeature[] = []
  for (const seed of RIVER_SEEDS) {
    const smoothed = smoothRiverWaypoints(seed.waypoints, seed.chaikinPasses)
    let currentReach: RiverPoint[] = []
    let reachIndex = 0
    for (const pt of smoothed) {
      if (isPointOnLand(pt) && isFarFromSites(pt, sites, RIVER_SITE_CLEARANCE_RAD)) {
        currentReach.push(pt)
      } else {
        if (currentReach.length >= 2) {
          rivers.push({
            id: reachIndex === 0 ? seed.id : `${seed.id}-${reachIndex}`,
            name: seed.name,
            points: currentReach,
          })
          reachIndex++
        }
        currentReach = []
      }
    }
    if (currentReach.length >= 2) {
      rivers.push({
        id: reachIndex === 0 ? seed.id : `${seed.id}-${reachIndex}`,
        name: seed.name,
        points: currentReach,
      })
    }
  }
  return rivers
}

/**
 * Build deterministic macro-scale planetary terrain (mountain ranges, major lakes,
 * forest biomes, winding rivers, and sanctuary ground halos).
 */
export function buildPlanetMacroRelief(
  sites: readonly CemeterySite[] = CEMETERY_SITES,
): PlanetMacroRelief {
  const mountains: MountainFeature[] = []
  for (const range of MACRO_MOUNTAIN_SEEDS) {
    const rand = createPrng(`macro-mtn-${range.id}`)
    for (const [lat, lon] of range.points) {
      const center = { lat, lon }
      if (!isPointOnLand(center) || !isFarFromSites(center, sites, MACRO_CITY_BUFFER_RAD)) {
        continue
      }
      mountains.push({
        lat,
        lon,
        radiusRad: range.radiusRad * (0.85 + rand() * 0.3),
        heightRatio: range.heightRatio * (0.85 + rand() * 0.3),
        snowCap: range.snowCap,
        rotationRad: rand() * Math.PI * 2,
      })

      const subPt = offsetGeoPoint(
        center,
        (rand() - 0.5) * range.radiusRad * 2.2,
        (rand() - 0.5) * range.radiusRad * 2.2,
      )
      if (isPointOnLand(subPt) && isFarFromSites(subPt, sites, MACRO_CITY_BUFFER_RAD)) {
        mountains.push({
          lat: subPt.lat,
          lon: subPt.lon,
          radiusRad: range.radiusRad * (0.55 + rand() * 0.2),
          heightRatio: range.heightRatio * (0.5 + rand() * 0.2),
          snowCap: false,
          rotationRad: rand() * Math.PI * 2,
        })
      }
    }
  }

  const lakes: LakeFeature[] = []
  for (const seed of MACRO_LAKE_SEEDS) {
    const pt = { lat: seed.lat, lon: seed.lon }
    if (!isPointOnLand(pt) || !isFarFromSites(pt, sites, MACRO_CITY_BUFFER_RAD)) {
      continue
    }
    lakes.push({
      lat: seed.lat,
      lon: seed.lon,
      radiusEastRad: (seed.eastDeg * Math.PI) / 180,
      radiusNorthRad: (seed.northDeg * Math.PI) / 180,
      rotationRad: seed.rot,
    })
  }

  const forests: TreeFeature[] = []
  for (const patch of MACRO_FOREST_PATCHES) {
    const rand = createPrng(`macro-forest-${patch.id}`)
    for (let i = 0; i < patch.count * 2 && forests.length < 220; i++) {
      const candidate: GeoPoint = {
        lat: patch.lat + (rand() - 0.5) * 2 * patch.spreadDeg,
        lon: patch.lon + (rand() - 0.5) * 2 * patch.spreadDeg,
      }
      if (
        !isPointOnLand(candidate) ||
        !isFarFromSites(candidate, sites, MACRO_CITY_BUFFER_RAD) ||
        lakes.some((lk) => angularDistance(candidate, lk) < Math.max(lk.radiusEastRad, lk.radiusNorthRad) * 1.3) ||
        mountains.some((m) => angularDistance(candidate, m) < m.radiusRad * 0.9)
      ) {
        continue
      }
      forests.push({
        lat: candidate.lat,
        lon: candidate.lon,
        radiusRad: 0.0085 + rand() * 0.0045,
        heightRatio: 0.0095 + rand() * 0.006,
        shade: patch.shade,
        rotationRad: rand() * Math.PI * 2,
      })
      if (forests.filter((f) => Math.abs(f.lat - patch.lat) <= patch.spreadDeg).length >= patch.count) {
        break
      }
    }
  }

  const rivers = buildOnLandRivers(sites)

  const halos: SanctuaryHaloFeature[] = sites
    .filter((site) => isPointOnLand(site))
    .map((site) => ({
      siteId: site.id,
      city: site.city,
      lat: site.lat,
      lon: site.lon,
      radiusRad: 0.000085,
    }))

  return { mountains, lakes, forests, rivers, halos }
}

interface LocalPoint2D {
  readonly e: number
  readonly n: number
}

interface LocalRiverSegment2D {
  readonly ax: number
  readonly ay: number
  readonly bx: number
  readonly by: number
  readonly halfWidth: number
}

interface LandmarkSeed {
  readonly city: string
  readonly lat: number
  readonly lon: number
  readonly kind: BuildingKind
  readonly palette: BuildingPalette
  readonly widthRad: number
  readonly depthRad: number
  readonly heightRatio: number
  readonly rotationRad: number
}

const CITY_ANCHORS: Record<string, GeoPoint> = {
  Moscow: { lat: 55.7520, lon: 37.6175 }, // Kremlin
  Minsk: { lat: 53.9022, lon: 27.5618 }, // October Square / Independence Ave
  Rome: { lat: 41.8956, lon: 12.4823 }, // Piazza Venezia / Centro Storico
}

const REAL_CITY_LAKES: ReadonlyArray<{
  readonly city: string
  readonly lat: number
  readonly lon: number
  readonly radiusEastRad: number
  readonly radiusNorthRad: number
  readonly rotationRad: number
}> = [
  // Minsk: Komsomolskoye Lake & Drozdy Reservoir along the Svislach water-green corridor
  { city: 'Minsk', lat: 53.9235, lon: 27.5335, radiusEastRad: 0.00012, radiusNorthRad: 0.00019, rotationRad: -0.55 },
  { city: 'Minsk', lat: 53.9515, lon: 27.4855, radiusEastRad: 0.00016, radiusNorthRad: 0.00011, rotationRad: -0.4 },
  // Moscow: Tsaritsyno / Borisov Ponds & Ostankino Pond
  { city: 'Moscow', lat: 55.8215, lon: 37.6065, radiusEastRad: 0.00011, radiusNorthRad: 0.00007, rotationRad: 0.1 },
  // Rome: Villa Borghese Laghetto & EUR Lake
  { city: 'Rome', lat: 41.9155, lon: 12.4852, radiusEastRad: 0.00007, radiusNorthRad: 0.00006, rotationRad: 0.2 },
]

const CITY_LANDMARK_SEEDS: readonly LandmarkSeed[] = [
  // === MOSCOW: Kremlin, Moscow-City Skyscrapers, Stalinist Seven Sisters, Luzhniki ===
  { city: 'Moscow', lat: 55.7520, lon: 37.6175, kind: 'dome', palette: 'gold', widthRad: 0.00011, depthRad: 0.00011, heightRatio: 0.00016, rotationRad: 0.2 },
  { city: 'Moscow', lat: 55.7534, lon: 37.6215, kind: 'stalinist-spire', palette: 'brick', widthRad: 0.00008, depthRad: 0.00008, heightRatio: 0.00018, rotationRad: 0.25 },
  { city: 'Moscow', lat: 55.7498, lon: 37.6132, kind: 'stalinist-spire', palette: 'brick', widthRad: 0.00008, depthRad: 0.00008, heightRatio: 0.00017, rotationRad: 0.15 },
  // Moscow-City (Presnya skyscraper cluster)
  { city: 'Moscow', lat: 55.7496, lon: 37.5378, kind: 'tower', palette: 'glass', widthRad: 0.000072, depthRad: 0.000072, heightRatio: 0.00028, rotationRad: 0.35 },
  { city: 'Moscow', lat: 55.7484, lon: 37.5396, kind: 'tower', palette: 'glass', widthRad: 0.000068, depthRad: 0.000068, heightRatio: 0.00026, rotationRad: 0.1 },
  { city: 'Moscow', lat: 55.7506, lon: 37.5408, kind: 'tower', palette: 'glass', widthRad: 0.000066, depthRad: 0.000066, heightRatio: 0.00024, rotationRad: 0.5 },
  { city: 'Moscow', lat: 55.7475, lon: 37.5365, kind: 'tower', palette: 'glass', widthRad: 0.000064, depthRad: 0.000064, heightRatio: 0.00022, rotationRad: 0.2 },
  { city: 'Moscow', lat: 55.7509, lon: 37.5356, kind: 'tower', palette: 'slate', widthRad: 0.000062, depthRad: 0.000062, heightRatio: 0.00021, rotationRad: 0.4 },
  // Stalinist Seven Sisters (MSU, Ukraina, MID, Kudrinskaya, Kotelnicheskaya, Leningradskaya)
  { city: 'Moscow', lat: 55.7029, lon: 37.5308, kind: 'stalinist-spire', palette: 'stone', widthRad: 0.00013, depthRad: 0.00011, heightRatio: 0.00025, rotationRad: 0.78 },
  { city: 'Moscow', lat: 55.7515, lon: 37.5656, kind: 'stalinist-spire', palette: 'stone', widthRad: 0.00010, depthRad: 0.00009, heightRatio: 0.00021, rotationRad: 0.3 },
  { city: 'Moscow', lat: 55.7462, lon: 37.5844, kind: 'stalinist-spire', palette: 'stone', widthRad: 0.00010, depthRad: 0.00009, heightRatio: 0.00019, rotationRad: 0.0 },
  { city: 'Moscow', lat: 55.7590, lon: 37.5809, kind: 'stalinist-spire', palette: 'stone', widthRad: 0.00010, depthRad: 0.00009, heightRatio: 0.00019, rotationRad: 0.15 },
  { city: 'Moscow', lat: 55.7471, lon: 37.6428, kind: 'stalinist-spire', palette: 'stone', widthRad: 0.00010, depthRad: 0.00009, heightRatio: 0.00020, rotationRad: -0.2 },
  { city: 'Moscow', lat: 55.7761, lon: 37.6515, kind: 'stalinist-spire', palette: 'stone', widthRad: 0.00009, depthRad: 0.00009, heightRatio: 0.00018, rotationRad: 0.4 },
  // Luzhniki Olympic Bowl (south of Novodevichy across the Moskva bend)
  { city: 'Moscow', lat: 55.7156, lon: 37.5538, kind: 'amphitheater', palette: 'stone', widthRad: 0.00015, depthRad: 0.00013, heightRatio: 0.00009, rotationRad: 0.65 },
  // Christ the Savior Cathedral
  { city: 'Moscow', lat: 55.7446, lon: 37.6055, kind: 'dome', palette: 'gold', widthRad: 0.00010, depthRad: 0.00010, heightRatio: 0.00015, rotationRad: 0 },

  // === MINSK: Gates of Minsk, Victory Square Obelisk, National Library Diamond, Minsk-Arena ===
  { city: 'Minsk', lat: 53.8906, lon: 27.5508, kind: 'stalinist-spire', palette: 'stone', widthRad: 0.000082, depthRad: 0.000082, heightRatio: 0.00018, rotationRad: 0.61 },
  { city: 'Minsk', lat: 53.8916, lon: 27.5532, kind: 'stalinist-spire', palette: 'stone', widthRad: 0.000082, depthRad: 0.000082, heightRatio: 0.00018, rotationRad: 0.61 },
  // Victory Square Obelisk
  { city: 'Minsk', lat: 53.9087, lon: 27.5753, kind: 'pyramid', palette: 'gold', widthRad: 0.000058, depthRad: 0.000058, heightRatio: 0.00020, rotationRad: 0.61 },
  // National Library of Belarus ("Diamond")
  { city: 'Minsk', lat: 53.9314, lon: 27.6461, kind: 'diamond', palette: 'glass', widthRad: 0.000125, depthRad: 0.000125, heightRatio: 0.00021, rotationRad: 0.61 },
  // Circus Dome & Minsk-Arena & Dinamo Stadium
  { city: 'Minsk', lat: 53.9046, lon: 27.5678, kind: 'dome', palette: 'stone', widthRad: 0.000095, depthRad: 0.000095, heightRatio: 0.00011, rotationRad: 0 },
  { city: 'Minsk', lat: 53.9362, lon: 27.4818, kind: 'amphitheater', palette: 'glass', widthRad: 0.00014, depthRad: 0.00013, heightRatio: 0.000095, rotationRad: 0.3 },
  { city: 'Minsk', lat: 53.8952, lon: 27.5602, kind: 'amphitheater', palette: 'stone', widthRad: 0.00013, depthRad: 0.00011, heightRatio: 0.000085, rotationRad: 0.5 },

  // === ROME: St. Peter's Dome, Colosseum, Pantheon, Castel Sant'Angelo, Vittoriano, Pyramid of Cestius ===
  { city: 'Rome', lat: 41.9022, lon: 12.4539, kind: 'dome', palette: 'stone', widthRad: 0.000145, depthRad: 0.000145, heightRatio: 0.00022, rotationRad: 0 },
  { city: 'Rome', lat: 41.8902, lon: 12.4922, kind: 'amphitheater', palette: 'stone', widthRad: 0.000155, depthRad: 0.000130, heightRatio: 0.000105, rotationRad: 0.35 },
  { city: 'Rome', lat: 41.8986, lon: 12.4769, kind: 'dome', palette: 'stone', widthRad: 0.000110, depthRad: 0.000110, heightRatio: 0.000105, rotationRad: 0 },
  { city: 'Rome', lat: 41.9031, lon: 12.4663, kind: 'dome', palette: 'brick', widthRad: 0.000105, depthRad: 0.000105, heightRatio: 0.000115, rotationRad: 0 },
  { city: 'Rome', lat: 41.8946, lon: 12.4832, kind: 'midrise', palette: 'stone', widthRad: 0.000125, depthRad: 0.000085, heightRatio: 0.000135, rotationRad: 0.12 },
  { city: 'Rome', lat: 41.8765, lon: 12.4878, kind: 'pyramid', palette: 'stone', widthRad: 0.000072, depthRad: 0.000072, heightRatio: 0.000125, rotationRad: 0.1 },
  { city: 'Rome', lat: 41.9338, lon: 12.4547, kind: 'amphitheater', palette: 'stone', widthRad: 0.00015, depthRad: 0.00012, heightRatio: 0.00009, rotationRad: -0.2 },
]

function toLocalTangent2D(origin: GeoPoint, target: GeoPoint, cosLat: number): LocalPoint2D {
  return {
    e: ((target.lon - origin.lon) * Math.PI * cosLat) / 180,
    n: ((target.lat - origin.lat) * Math.PI) / 180,
  }
}

function pointToSegmentDist2D(
  px: number,
  py: number,
  ax: number,
  ay: number,
  bx: number,
  by: number,
): number {
  const vx = bx - ax
  const vy = by - ay
  const lenSq = vx * vx + vy * vy
  if (lenSq < 1e-16) {
    return Math.hypot(px - ax, py - ay)
  }
  const t = Math.min(1, Math.max(0, ((px - ax) * vx + (py - ay) * vy) / lenSq))
  return Math.hypot(px - (ax + t * vx), py - (ay + t * vy))
}

const TREE_SHADES: readonly TreeShade[] = ['deep', 'pine', 'lush']

/**
 * Build dense, real-world-inspired 3D urban architecture, signature landmarks, waterfronts,
 * and wooded sanctuary groves for Moscow (radial-ring), Minsk (axial grand avenues), and Rome (historic terracotta fabric).
 */
export function buildCityMicroEnvironment(
  sites: readonly CemeterySite[] = CEMETERY_SITES,
): CityMicroEnvironment {
  const rivers = buildOnLandRivers(sites)
  const byCity = new Map<string, CemeterySite[]>()
  for (const site of sites) {
    const group = byCity.get(site.city) ?? []
    group.push(site)
    byCity.set(site.city, group)
  }

  const buildings: CityBuilding[] = []
  const trees: TreeFeature[] = []
  const lakes: LakeFeature[] = []

  for (const [city, citySites] of byCity.entries()) {
    const rand = createPrng(`real-city-${city}`)
    const anchor = CITY_ANCHORS[city] ?? {
      lat: citySites.reduce((s, p) => s + p.lat, 0) / citySites.length,
      lon: citySites.reduce((s, p) => s + p.lon, 0) / citySites.length,
    }
    const cosLat = Math.max(0.15, Math.cos((anchor.lat * Math.PI) / 180))

    // 1. Real city lakes / reservoirs
    const cityLakes: LakeFeature[] = []
    for (const seed of REAL_CITY_LAKES) {
      if (seed.city !== city) continue
      const maxR = Math.max(seed.radiusEastRad, seed.radiusNorthRad)
      if (!isFootprintOnLand(seed, maxR) || !isFarFromSites(seed, citySites, LAKE_SANCTUARY_RAD)) {
        continue
      }
      const lk: LakeFeature = {
        lat: seed.lat,
        lon: seed.lon,
        radiusEastRad: seed.radiusEastRad,
        radiusNorthRad: seed.radiusNorthRad,
        rotationRad: seed.rotationRad,
      }
      cityLakes.push(lk)
      lakes.push(lk)
    }

    const sites2D = citySites.map((s) => toLocalTangent2D(anchor, s, cosLat))
    const lakes2D = cityLakes.map((lk) => ({
      ...toLocalTangent2D(anchor, lk, cosLat),
      r: Math.max(lk.radiusEastRad, lk.radiusNorthRad) * 1.15,
    }))

    // Extract nearby river segments in 2D tangent plane so buildings hug riverbanks without entering water
    const riverSegs2D: LocalRiverSegment2D[] = []
    for (const river of rivers) {
      for (let i = 0; i < river.points.length - 1; i++) {
        const pA = river.points[i]
        const pB = river.points[i + 1]
        if (angularDistance(pA, anchor) > 0.008 && angularDistance(pB, anchor) > 0.008) {
          continue
        }
        const a2 = toLocalTangent2D(anchor, pA, cosLat)
        const b2 = toLocalTangent2D(anchor, pB, cosLat)
        riverSegs2D.push({
          ax: a2.e,
          ay: a2.n,
          bx: b2.e,
          by: b2.n,
          halfWidth: Math.max(pA.widthRad, pB.widthRad) * 0.55,
        })
      }
    }

    const occupied2D: Array<{ e: number; n: number; r: number }> = []

    const canPlaceParcel2D = (
      e: number,
      n: number,
      halfDiag: number,
      siteClearance: number,
      checkOverlap = true,
    ): boolean => {
      for (let i = 0; i < sites2D.length; i++) {
        if (Math.hypot(e - sites2D[i].e, n - sites2D[i].n) < siteClearance + halfDiag) {
          return false
        }
      }
      for (let i = 0; i < lakes2D.length; i++) {
        if (Math.hypot(e - lakes2D[i].e, n - lakes2D[i].n) < lakes2D[i].r + halfDiag) {
          return false
        }
      }
      for (let i = 0; i < riverSegs2D.length; i++) {
        const seg = riverSegs2D[i]
        if (
          pointToSegmentDist2D(e, n, seg.ax, seg.ay, seg.bx, seg.by) <
          seg.halfWidth + halfDiag + 0.000014
        ) {
          return false
        }
      }
      if (checkOverlap) {
        for (let i = 0; i < occupied2D.length; i++) {
          const occ = occupied2D[i]
          if (Math.hypot(e - occ.e, n - occ.n) < (occ.r + halfDiag) * 0.68) {
            return false
          }
        }
      }
      return true
    }

    // 2. Place authentic iconic 3D landmarks first and reserve their plazas
    for (const lm of CITY_LANDMARK_SEEDS) {
      if (lm.city !== city) continue
      const lm2D = toLocalTangent2D(anchor, lm, cosLat)
      const halfDiag = Math.hypot(lm.widthRad, lm.depthRad) * 0.52
      if (
        !isFootprintOnLand(lm, halfDiag) ||
        !isFarFromSites(lm, citySites, BUILDING_SANCTUARY_RAD) ||
        !canPlaceParcel2D(lm2D.e, lm2D.n, halfDiag * 0.7, BUILDING_SANCTUARY_RAD, false)
      ) {
        continue
      }
      buildings.push({
        city,
        lat: lm.lat,
        lon: lm.lon,
        kind: lm.kind,
        palette: lm.palette,
        widthRad: lm.widthRad,
        depthRad: lm.depthRad,
        heightRatio: lm.heightRatio,
        rotationRad: lm.rotationRad,
        isLandmark: true,
      })
      occupied2D.push({ e: lm2D.e, n: lm2D.n, r: halfDiag * 1.18 })
    }

    // Urban density hubs: historic core + every cemetery neighborhood + connecting prospekt midpoints
    const urbanHubs2D: LocalPoint2D[] = [{ e: 0, n: 0 }]
    for (const s2 of sites2D) {
      urbanHubs2D.push(s2)
      urbanHubs2D.push({ e: s2.e * 0.5, n: s2.n * 0.5 })
      urbanHubs2D.push({ e: s2.e * 0.78, n: s2.n * 0.78 })
    }

    const nearestHubDist = (e: number, n: number): number => {
      let best = Infinity
      for (let i = 0; i < urbanHubs2D.length; i++) {
        const d = Math.hypot(e - urbanHubs2D[i].e, n - urbanHubs2D[i].n)
        if (d < best) best = d
      }
      return best
    }

    // 3. City-specific urban street morphology
    if (city === 'Moscow') {
      // Radial-Ring system centered on the Kremlin (Boulevard Ring, Garden Ring, TTK, & radial prospekts)
      const RADIAL_AVENUES: readonly number[] = [
        0.15, 0.72, 1.24, 1.78, 2.38, 2.86, -2.84, -2.35, -1.82, -1.25, -0.68, -0.22,
      ]
      const RING_STEP = 0.000088
      for (let rIdx = 2; rIdx <= 21; rIdx++) {
        const r = rIdx * RING_STEP
        // Open ring boulevards at Garden Ring (rIdx === 5) and Third Ring (rIdx === 10)
        const isRingBoulevard = rIdx === 5 || rIdx === 10
        if (isRingBoulevard) continue

        const arcStep = 0.000086
        const segCount = Math.max(12, Math.floor((2 * Math.PI * r) / arcStep))
        for (let s = 0; s < segCount; s++) {
          const theta = (s / segCount) * Math.PI * 2 + (rIdx % 2) * (Math.PI / segCount) - Math.PI
          const onRadialProspekt = RADIAL_AVENUES.some((av) => {
            let diff = Math.abs(theta - av)
            if (diff > Math.PI) diff = 2 * Math.PI - diff
            return diff * r < 0.000026
          })
          if (onRadialProspekt) continue

          const e = Math.cos(theta) * r + (rand() - 0.5) * 0.000007
          const n = Math.sin(theta) * r + (rand() - 0.5) * 0.000007
          const hubDist = nearestHubDist(e, n)
          const coreReach = r < 0.00135 ? 0.96 : Math.max(0, 1 - hubDist / 0.00105) * 0.92
          if (rand() > coreReach) continue

          const widthRad = 0.000064 + rand() * 0.000022
          const depthRad = 0.000052 + rand() * 0.000020
          const halfDiag = Math.hypot(widthRad, depthRad) * 0.52
          if (!canPlaceParcel2D(e, n, halfDiag, BUILDING_SANCTUARY_RAD)) continue

          const geo = offsetGeoPoint(anchor, e, n)
          if (!isFootprintOnLand(geo, halfDiag) || !isFarFromSites(geo, citySites, BUILDING_SANCTUARY_RAD)) {
            continue
          }

          const insideGardenRing = r < 0.00048
          const insideTTK = r < 0.00098
          const roll = rand()
          const kind: BuildingKind =
            !insideGardenRing && insideTTK && roll > 0.85
              ? 'tower'
              : insideGardenRing || roll > 0.22
                ? 'midrise'
                : 'lowrise'
          const palette: BuildingPalette = insideGardenRing
            ? roll > 0.55
              ? 'terracotta'
              : roll > 0.22
                ? 'stone'
                : 'brick'
            : roll > 0.74
              ? 'glass'
              : roll > 0.36
                ? 'stone'
                : 'slate'
          const heightRatio =
            kind === 'tower'
              ? 0.000145 + rand() * 0.000065
              : kind === 'midrise'
                ? 0.000082 + rand() * 0.000058
                : 0.000046 + rand() * 0.000034

          buildings.push({
            city,
            lat: geo.lat,
            lon: geo.lon,
            kind,
            palette,
            widthRad,
            depthRad,
            heightRatio,
            rotationRad: theta + Math.PI * 0.5 + (rand() - 0.5) * 0.06,
          })
          occupied2D.push({ e, n, r: halfDiag })
        }
      }
    } else if (city === 'Minsk') {
      // Grand axial grid aligned with Praspekt Nezalezhnastsi (~34 deg N of E => angle = 0.59 rad)
      const axisAngle = 0.59
      const cosA = Math.cos(axisAngle)
      const sinA = Math.sin(axisAngle)
      const PITCH = 0.000088

      for (let gx = -15; gx <= 21; gx++) {
        for (let gy = -13; gy <= 13; gy++) {
          // Carve the wide Independence Avenue central boulevard (gy === 0) & Pobediteley cross-axis (gx === -1)
          if (gy === 0 || gx === -1 || gx % 7 === 0 || gy % 6 === 0) continue

          const u = gx * PITCH + (rand() - 0.5) * 0.000008
          const v = gy * PITCH + (rand() - 0.5) * 0.000008
          const e = u * cosA - v * sinA
          const n = u * sinA + v * cosA

          const hubDist = nearestHubDist(e, n)
          const alongAvenue = Math.abs(gy) <= 4 && gx >= -8 && gx <= 20
          const fillChance = alongAvenue ? 0.95 : Math.max(0, 1 - hubDist / 0.00105) * 0.92
          if (rand() > fillChance) continue

          const isAvenueFacade = Math.abs(gy) === 1
          const widthRad = isAvenueFacade ? 0.000074 : 0.000060 + rand() * 0.000020
          const depthRad = isAvenueFacade ? 0.000052 : 0.000052 + rand() * 0.000020
          const halfDiag = Math.hypot(widthRad, depthRad) * 0.52
          if (!canPlaceParcel2D(e, n, halfDiag, BUILDING_SANCTUARY_RAD)) continue

          const geo = offsetGeoPoint(anchor, e, n)
          if (!isFootprintOnLand(geo, halfDiag) || !isFarFromSites(geo, citySites, BUILDING_SANCTUARY_RAD)) {
            continue
          }

          const roll = rand()
          const kind: BuildingKind =
            !isAvenueFacade && Math.abs(gx) > 5 && roll > 0.83
              ? 'tower'
              : isAvenueFacade || roll > 0.24
                ? 'midrise'
                : 'lowrise'
          const palette: BuildingPalette = isAvenueFacade
            ? roll > 0.45
              ? 'stone'
              : 'terracotta'
            : roll > 0.78
              ? 'glass'
              : roll > 0.4
                ? 'stone'
                : 'slate'
          const heightRatio =
            kind === 'tower'
              ? 0.000135 + rand() * 0.000055
              : isAvenueFacade
                ? 0.000095 + rand() * 0.000035
                : kind === 'midrise'
                  ? 0.000078 + rand() * 0.000048
                  : 0.000045 + rand() * 0.000032

          buildings.push({
            city,
            lat: geo.lat,
            lon: geo.lon,
            kind,
            palette,
            widthRad,
            depthRad,
            heightRatio,
            rotationRad: axisAngle + (isAvenueFacade || rand() > 0.45 ? 0 : Math.PI * 0.5),
          })
          occupied2D.push({ e, n, r: halfDiag })
        }
      }
    } else {
      // Rome: Dense warm terracotta & travertine historic blocks (Centro Storico, Prati, Testaccio, San Lorenzo, Flaminio)
      const borghese2D = toLocalTangent2D(anchor, { lat: 41.9142, lon: 12.4862 }, cosLat)
      const PITCH = 0.000082

      for (let gx = -14; gx <= 15; gx++) {
        for (let gy = -12; gy <= 22; gy++) {
          const eBase = gx * PITCH
          const nBase = gy * PITCH
          if ((gx === -1 && gy >= 0 && gy <= 5) || gx % 7 === 0 || gy % 7 === 0) continue
          if (Math.hypot(eBase - borghese2D.e, nBase - borghese2D.n) < 0.00016) continue

          const isPrati = gx < -3 && gy > 1 && gy < 10
          const jitterScale = isPrati ? 0.000004 : 0.000014
          const e = eBase + (rand() - 0.5) * jitterScale
          const n = nBase + (rand() - 0.5) * jitterScale

          const distCore = Math.hypot(e, n)
          const hubDist = nearestHubDist(e, n)
          const fillChance = distCore < 0.00082 ? 0.96 : Math.max(0, 1 - hubDist / 0.00096) * 0.92
          if (rand() > fillChance) continue

          const widthRad = 0.000058 + rand() * 0.000020
          const depthRad = 0.000054 + rand() * 0.000020
          const halfDiag = Math.hypot(widthRad, depthRad) * 0.52
          if (!canPlaceParcel2D(e, n, halfDiag, BUILDING_SANCTUARY_RAD)) continue

          const geo = offsetGeoPoint(anchor, e, n)
          if (!isFootprintOnLand(geo, halfDiag) || !isFarFromSites(geo, citySites, BUILDING_SANCTUARY_RAD)) {
            continue
          }

          const roll = rand()
          const kind: BuildingKind = roll > 0.32 ? 'midrise' : 'lowrise'
          const palette: BuildingPalette =
            roll > 0.42 ? 'terracotta' : roll > 0.14 ? 'stone' : 'brick'
          const heightRatio =
            kind === 'midrise'
              ? 0.000068 + rand() * 0.000042
              : 0.000044 + rand() * 0.000026
          const blockRot = isPrati ? 0.04 : (rand() - 0.5) * 0.44

          buildings.push({
            city,
            lat: geo.lat,
            lon: geo.lon,
            kind,
            palette,
            widthRad,
            depthRad,
            heightRatio,
            rotationRad: blockRot,
          })
          occupied2D.push({ e, n, r: halfDiag })
        }
      }
    }

    // 4. Lush wooded memorial park rings around each cemetery + famous city parks (Villa Borghese, Gorky Park, Victory Park)
    const parkCenters2D: LocalPoint2D[] = [...sites2D]
    if (city === 'Rome') {
      parkCenters2D.push(toLocalTangent2D(anchor, { lat: 41.9142, lon: 12.4862 }, cosLat))
    } else if (city === 'Moscow') {
      parkCenters2D.push(toLocalTangent2D(anchor, { lat: 55.7295, lon: 37.6015 }, cosLat))
      parkCenters2D.push(toLocalTangent2D(anchor, { lat: 55.7095, lon: 37.5425 }, cosLat))
    } else if (city === 'Minsk') {
      parkCenters2D.push(toLocalTangent2D(anchor, { lat: 53.9195, lon: 27.5415 }, cosLat))
      parkCenters2D.push(toLocalTangent2D(anchor, { lat: 53.9005, lon: 27.5745 }, cosLat))
    }

    for (let pIdx = 0; pIdx < parkCenters2D.length; pIdx++) {
      const center2D = parkCenters2D[pIdx]
      const isCemeteryGrove = pIdx < sites2D.length
      const targetTrees = isCemeteryGrove ? 12 : 16
      let placed = 0

      for (let attempt = 0; attempt < 48 && placed < targetTrees; attempt++) {
        const angle = (attempt / targetTrees) * Math.PI * 2 + (rand() - 0.5) * 0.45
        const dist = isCemeteryGrove
          ? TREE_SANCTUARY_RAD + 0.000008 + rand() * 0.000042
          : 0.00002 + rand() * 0.00014
        const te = center2D.e + Math.cos(angle) * dist
        const tn = center2D.n + Math.sin(angle) * dist
        const radiusRad = 0.000022 + rand() * 0.000016

        if (!canPlaceParcel2D(te, tn, radiusRad * 0.75, TREE_SANCTUARY_RAD)) {
          continue
        }
        const candidate = offsetGeoPoint(anchor, te, tn)
        if (!isFootprintOnLand(candidate, radiusRad) || !isFarFromSites(candidate, citySites, TREE_SANCTUARY_RAD)) {
          continue
        }

        trees.push({
          lat: candidate.lat,
          lon: candidate.lon,
          radiusRad,
          heightRatio: 0.000048 + rand() * 0.000046,
          shade: TREE_SHADES[Math.floor(rand() * TREE_SHADES.length)],
          rotationRad: rand() * Math.PI * 2,
        })
        occupied2D.push({ e: te, n: tn, r: radiusRad * 0.7 })
        placed++
      }
    }
  }

  return { buildings, trees, lakes }
}
