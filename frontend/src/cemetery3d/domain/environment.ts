import { CEMETERY_SITES } from './cities'
import { isPointOnLand } from './continents'
import { angularDistance } from './coordinates'
import type { CemeterySite, GeoPoint } from './types'

export type TreeShade = 'deep' | 'pine' | 'lush'
export type BuildingKind = 'lowrise' | 'midrise' | 'tower'
export type BuildingPalette = 'stone' | 'slate' | 'terracotta' | 'glass'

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

export interface CityBuilding extends GeoPoint {
  readonly city: string
  readonly kind: BuildingKind
  readonly palette: BuildingPalette
  readonly widthRad: number
  readonly depthRad: number
  readonly heightRatio: number
  readonly rotationRad: number
}

export interface PlanetMacroRelief {
  readonly mountains: readonly MountainFeature[]
  readonly lakes: readonly LakeFeature[]
  readonly forests: readonly TreeFeature[]
}

export interface CityMicroEnvironment {
  readonly buildings: readonly CityBuilding[]
  readonly trees: readonly TreeFeature[]
  readonly lakes: readonly LakeFeature[]
  readonly hills: readonly MountainFeature[]
}

/** Camera distance threshold below which city-scale 3D objects begin emerging. */
export const CITY_DETAIL_MAX_DISTANCE = 1.05
/** Camera distance at or below which city-scale 3D objects reach 100% height. */
export const CITY_DETAIL_FULL_DISTANCE = 1.018

/** Minimum angular clearance from any cemetery site for each micro feature type. */
export const BUILDING_SANCTUARY_RAD = 0.000105
export const TREE_SANCTUARY_RAD = 0.000055
export const LAKE_SANCTUARY_RAD = 0.00015
export const HILL_SANCTUARY_RAD = 0.0014

const MACRO_CITY_BUFFER_RAD = 0.045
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
 * Compute a smooth [0, 1] reveal factor for city-scale objects as the camera zooms in.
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
    id: 'alps-pyrenees',
    points: [
      [46.2, 7.6], [46.6, 10.2], [47.0, 12.8], [42.6, 0.6],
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
  { lat: 47.7, lon: -87.8, eastDeg: 2.3, northDeg: 1.1, rot: -0.2 }, // Superior
  { lat: 44.2, lon: -82.8, eastDeg: 1.5, northDeg: 2.0, rot: 0.25 }, // Michigan-Huron
  { lat: 65.8, lon: -120.5, eastDeg: 1.8, northDeg: 1.1, rot: 0.3 }, // Great Bear
  { lat: 61.6, lon: -114.2, eastDeg: 1.9, northDeg: 0.9, rot: -0.35 }, // Great Slave
  { lat: -15.9, lon: -69.3, eastDeg: 0.9, northDeg: 0.7, rot: -0.5 }, // Titicaca
  { lat: 60.8, lon: 31.4, eastDeg: 0.9, northDeg: 1.1, rot: 0.1 }, // Ladoga
  { lat: 42.2, lon: 50.6, eastDeg: 1.7, northDeg: 3.6, rot: -0.15 }, // Caspian
  { lat: 46.2, lon: 75.5, eastDeg: 2.1, northDeg: 0.8, rot: 0.25 }, // Balkhash
  { lat: 53.6, lon: 108.2, eastDeg: 0.8, northDeg: 2.4, rot: 0.55 }, // Baikal
  { lat: -1.3, lon: 32.9, eastDeg: 1.4, northDeg: 1.5, rot: 0.05 }, // Victoria
  { lat: -6.4, lon: 29.6, eastDeg: 0.6, northDeg: 2.2, rot: -0.2 }, // Tanganyika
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
  { id: 'europe-forest', lat: 49.5, lon: 19.5, spreadDeg: 3.0, count: 10, shade: 'deep' },
  { id: 'nordic-taiga', lat: 62.5, lon: 26.5, spreadDeg: 2.8, count: 9, shade: 'pine' },
  { id: 'siberia-west', lat: 60.5, lon: 74.0, spreadDeg: 6.0, count: 14, shade: 'pine' },
  { id: 'siberia-east', lat: 60.0, lon: 118.0, spreadDeg: 6.0, count: 14, shade: 'pine' },
  { id: 'south-china', lat: 27.5, lon: 112.5, spreadDeg: 3.2, count: 10, shade: 'lush' },
  { id: 'australia-east', lat: -32.5, lon: 149.2, spreadDeg: 2.2, count: 7, shade: 'deep' },
]

/**
 * Build deterministic macro-scale planetary terrain (mountain ranges, major lakes, forest biomes).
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

      // Add a smaller companion foothill beside each major peak for natural range silhouette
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

  return { mountains, lakes, forests }
}

const BUILDING_PALETTES: readonly BuildingPalette[] = ['stone', 'slate', 'terracotta', 'glass']
const TREE_SHADES: readonly TreeShade[] = ['deep', 'pine', 'lush']

interface LocalPoint2D {
  readonly e: number
  readonly n: number
}

function toLocalTangent2D(origin: GeoPoint, target: GeoPoint, cosLat: number): LocalPoint2D {
  return {
    e: ((target.lon - origin.lon) * Math.PI * cosLat) / 180,
    n: ((target.lat - origin.lat) * Math.PI) / 180,
  }
}

/**
 * Build deterministic close-zoom city architecture (dense low-poly urban blocks, avenues, & towers)
 * and surrounding local terrain (lakes/ponds, wooded parks, hills) around every cemetery city.
 */
export function buildCityMicroEnvironment(
  sites: readonly CemeterySite[] = CEMETERY_SITES,
): CityMicroEnvironment {
  const byCity = new Map<string, CemeterySite[]>()
  for (const site of sites) {
    const group = byCity.get(site.city) ?? []
    group.push(site)
    byCity.set(site.city, group)
  }

  const buildings: CityBuilding[] = []
  const trees: TreeFeature[] = []
  const lakes: LakeFeature[] = []
  const hills: MountainFeature[] = []

  for (const [city, citySites] of byCity.entries()) {
    const rand = createPrng(`city-env-${city}`)
    const cityCenter: GeoPoint = {
      lat: citySites.reduce((s, p) => s + p.lat, 0) / citySites.length,
      lon: citySites.reduce((s, p) => s + p.lon, 0) / citySites.length,
    }
    const cosCenterLat = Math.max(0.15, Math.cos((cityCenter.lat * Math.PI) / 180))
    const gridAngle = (rand() - 0.5) * 0.75
    const cosG = Math.cos(gridAngle)
    const sinG = Math.sin(gridAngle)

    const cityLakes: LakeFeature[] = []
    const cityHills: MountainFeature[] = []

    // 1. Local lakes / ponds near the spots and city parklands
    for (let attempt = 0; attempt < 24 && cityLakes.length < 3; attempt++) {
      const anchor = attempt % 2 === 0 ? citySites[attempt % citySites.length] : cityCenter
      const angle = rand() * Math.PI * 2
      const dist = 0.00028 + rand() * 0.00085
      const candidate = offsetGeoPoint(anchor, Math.cos(angle) * dist, Math.sin(angle) * dist)
      const rEast = 0.00011 + rand() * 0.00014
      const rNorth = 0.00008 + rand() * 0.00012
      const maxR = Math.max(rEast, rNorth)

      if (
        !isFootprintOnLand(candidate, maxR * 1.2) ||
        !isFarFromSites(candidate, citySites, LAKE_SANCTUARY_RAD + maxR) ||
        cityLakes.some((lk) => angularDistance(candidate, lk) < maxR + Math.max(lk.radiusEastRad, lk.radiusNorthRad) + 0.00015)
      ) {
        continue
      }

      const lake: LakeFeature = {
        lat: candidate.lat,
        lon: candidate.lon,
        radiusEastRad: rEast,
        radiusNorthRad: rNorth,
        rotationRad: rand() * Math.PI,
      }
      cityLakes.push(lake)
      lakes.push(lake)
    }

    // 2. Local hills / mountains framing the city outskirts
    for (let attempt = 0; attempt < 36 && cityHills.length < 4; attempt++) {
      const angle = (attempt / 6) * Math.PI * 2 + rand() * 0.5
      const dist = 0.0018 + rand() * 0.0018
      const candidate = offsetGeoPoint(cityCenter, Math.cos(angle) * dist, Math.sin(angle) * dist)
      const radiusRad = 0.00038 + rand() * 0.00032

      if (
        !isFootprintOnLand(candidate, radiusRad) ||
        !isFarFromSites(candidate, citySites, HILL_SANCTUARY_RAD) ||
        cityLakes.some((lk) => angularDistance(candidate, lk) < radiusRad + Math.max(lk.radiusEastRad, lk.radiusNorthRad)) ||
        cityHills.some((h) => angularDistance(candidate, h) < (radiusRad + h.radiusRad) * 0.85)
      ) {
        continue
      }

      const heightRatio = 0.00036 + rand() * 0.00044
      const hill: MountainFeature = {
        lat: candidate.lat,
        lon: candidate.lon,
        radiusRad,
        heightRatio,
        snowCap: heightRatio > 0.00064,
        rotationRad: rand() * Math.PI * 2,
      }
      cityHills.push(hill)
      hills.push(hill)
    }

    // Precompute fast 2D local tangent positions relative to cityCenter for O(1) distance checks
    const sites2D = citySites.map((s) => toLocalTangent2D(cityCenter, s, cosCenterLat))
    const lakes2D = cityLakes.map((lk) => ({
      ...toLocalTangent2D(cityCenter, lk, cosCenterLat),
      r: Math.max(lk.radiusEastRad, lk.radiusNorthRad) * 1.15,
    }))
    const hills2D = cityHills.map((h) => ({
      ...toLocalTangent2D(cityCenter, h, cosCenterLat),
      r: h.radiusRad * 0.95,
    }))

    // Build urban density hubs: downtown center, corridor midpoints, and cemetery neighborhoods
    const downtownHubs2D: LocalPoint2D[] = [{ e: 0, n: 0 }]
    for (const s2d of sites2D) {
      const distToCenter = Math.hypot(s2d.e, s2d.n)
      if (distToCenter > 0.00055) {
        downtownHubs2D.push({ e: s2d.e * 0.5, n: s2d.n * 0.5 })
      } else {
        downtownHubs2D.push({
          e: s2d.e + (rand() - 0.5) * 0.0005,
          n: s2d.n + (rand() - 0.5) * 0.0005,
        })
      }
    }
    const allUrbanHubs2D: readonly LocalPoint2D[] = [...sites2D, ...downtownHubs2D]

    const isClear2D = (e: number, n: number, siteClearance: number, envPad: number): boolean => {
      for (let i = 0; i < sites2D.length; i++) {
        if (Math.hypot(e - sites2D[i].e, n - sites2D[i].n) < siteClearance) {
          return false
        }
      }
      for (let i = 0; i < lakes2D.length; i++) {
        if (Math.hypot(e - lakes2D[i].e, n - lakes2D[i].n) < lakes2D[i].r + envPad) {
          return false
        }
      }
      for (let i = 0; i < hills2D.length; i++) {
        if (Math.hypot(e - hills2D[i].e, n - hills2D[i].n) < hills2D[i].r + envPad) {
          return false
        }
      }
      return true
    }

    // 3. Dense rotated street-grid urban blocks around all hubs in the city
    const BLOCK_PITCH = 0.000102
    const URBAN_REACH = 0.00076
    let minU = Infinity
    let maxU = -Infinity
    let minV = Infinity
    let maxV = -Infinity

    for (const hub of allUrbanHubs2D) {
      const u = hub.e * cosG + hub.n * sinG
      const v = -hub.e * sinG + hub.n * cosG
      if (u - URBAN_REACH < minU) minU = u - URBAN_REACH
      if (u + URBAN_REACH > maxU) maxU = u + URBAN_REACH
      if (v - URBAN_REACH < minV) minV = v - URBAN_REACH
      if (v + URBAN_REACH > maxV) maxV = v + URBAN_REACH
    }

    const gxStart = Math.max(-24, Math.floor(minU / BLOCK_PITCH))
    const gxEnd = Math.min(24, Math.ceil(maxU / BLOCK_PITCH))
    const gyStart = Math.max(-24, Math.floor(minV / BLOCK_PITCH))
    const gyEnd = Math.min(24, Math.ceil(maxV / BLOCK_PITCH))

    const occupiedBlocks2D: Array<{ e: number; n: number; r: number }> = []

    for (let gx = gxStart; gx <= gxEnd; gx++) {
      const avenueGapU = gx % 4 === 0 ? 0.000012 : 0
      for (let gy = gyStart; gy <= gyEnd; gy++) {
        const avenueGapV = gy % 4 === 0 ? 0.000012 : 0
        const u = gx * BLOCK_PITCH + (rand() - 0.5) * 0.00001
        const v = gy * BLOCK_PITCH + (rand() - 0.5) * 0.00001
        const e = u * cosG - v * sinG
        const n = u * sinG + v * cosG

        let minHubDist = Infinity
        for (let i = 0; i < allUrbanHubs2D.length; i++) {
          const d = Math.hypot(e - allUrbanHubs2D[i].e, n - allUrbanHubs2D[i].n)
          if (d < minHubDist) minHubDist = d
        }
        if (minHubDist > URBAN_REACH) {
          continue
        }

        let minDowntownDist = Infinity
        for (let i = 0; i < downtownHubs2D.length; i++) {
          const d = Math.hypot(e - downtownHubs2D[i].e, n - downtownHubs2D[i].n)
          if (d < minDowntownDist) minDowntownDist = d
        }

        const radialT = Math.max(0, 1 - minHubDist / URBAN_REACH)
        const fillChance = minHubDist < 0.00048 ? 0.88 : radialT * 0.92
        if (rand() > fillChance) {
          continue
        }

        const isCore = minDowntownDist < 0.00042
        const canPlaceTower = isClear2D(e, n, 0.00023, 0)
        const roll = rand()
        const kind: BuildingKind =
          canPlaceTower && ((isCore && roll > 0.54) || roll > 0.85)
            ? 'tower'
            : isCore || roll > 0.32
              ? 'midrise'
              : 'lowrise'

        const maxSlotW = BLOCK_PITCH - 0.00002 - avenueGapU
        const maxSlotD = BLOCK_PITCH - 0.00002 - avenueGapV
        const splitCompound = kind !== 'tower' && radialT > 0.35 && rand() < 0.44

        const blockHalfDiag = BLOCK_PITCH * 0.56
        if (!isClear2D(e, n, BUILDING_SANCTUARY_RAD + blockHalfDiag + 0.00001, blockHalfDiag)) {
          continue
        }
        const blockGeo = offsetGeoPoint(cityCenter, e, n)
        if (!isFootprintOnLand(blockGeo, blockHalfDiag)) {
          continue
        }

        occupiedBlocks2D.push({ e, n, r: blockHalfDiag })

        if (splitCompound) {
          // Two closely massed side-by-side buildings inside one verified urban parcel
          const splitAlongU = rand() > 0.5
          const wingOffset = BLOCK_PITCH * 0.21
          for (let wIdx = 0; wIdx < 2; wIdx++) {
            const sign = wIdx === 0 ? -1 : 1
            const du = splitAlongU ? sign * wingOffset : 0
            const dv = splitAlongU ? 0 : sign * wingOffset
            const we = e + du * cosG - dv * sinG
            const wn = n + du * sinG + dv * cosG
            const wingPt = offsetGeoPoint(cityCenter, we, wn)
            const wingKind: BuildingKind = wIdx === 0 ? kind : 'lowrise'
            const widthRad = splitAlongU ? maxSlotW * 0.47 : maxSlotW * (0.8 + rand() * 0.16)
            const depthRad = splitAlongU ? maxSlotD * (0.8 + rand() * 0.16) : maxSlotD * 0.47
            const heightRatio =
              wingKind === 'midrise'
                ? 0.000095 + rand() * 0.000075
                : 0.00005 + rand() * 0.000042

            buildings.push({
              city,
              lat: wingPt.lat,
              lon: wingPt.lon,
              kind: wingKind,
              palette: BUILDING_PALETTES[Math.floor(rand() * BUILDING_PALETTES.length)],
              widthRad,
              depthRad,
              heightRatio,
              rotationRad: gridAngle + (rand() - 0.5) * 0.04,
            })
          }
        } else {
          const widthRad =
            kind === 'tower'
              ? maxSlotW * (0.58 + rand() * 0.22)
              : maxSlotW * (0.74 + rand() * 0.22)
          const depthRad =
            kind === 'tower'
              ? maxSlotD * (0.58 + rand() * 0.22)
              : maxSlotD * (0.74 + rand() * 0.22)
          const heightRatio =
            kind === 'tower'
              ? 0.000175 + rand() * 0.000075
              : kind === 'midrise'
                ? 0.00009 + rand() * 0.000072
                : 0.000048 + rand() * 0.000042

          buildings.push({
            city,
            lat: blockGeo.lat,
            lon: blockGeo.lon,
            kind,
            palette: BUILDING_PALETTES[Math.floor(rand() * BUILDING_PALETTES.length)],
            widthRad,
            depthRad,
            heightRatio,
            rotationRad: gridAngle + (rand() > 0.5 ? 0 : Math.PI * 0.5) + (rand() - 0.5) * 0.05,
          })
        }
      }
    }

    const overlapsAnyBlock2D = (e: number, n: number, pad: number): boolean => {
      for (let i = 0; i < occupiedBlocks2D.length; i++) {
        const b = occupiedBlocks2D[i]
        if (Math.hypot(e - b.e, n - b.n) < b.r + pad) {
          return true
        }
      }
      return false
    }

    // 4. Memorial park tree groves ringing each cemetery spot + wooded city parks
    for (let sIdx = 0; sIdx < citySites.length; sIdx++) {
      const s2d = sites2D[sIdx]
      let groveCount = 0
      for (let attempt = 0; attempt < 36 && groveCount < 10; attempt++) {
        const angle = (attempt / 10) * Math.PI * 2 + (rand() - 0.5) * 0.4
        const dist = TREE_SANCTUARY_RAD + 0.000008 + rand() * 0.000038
        const te = s2d.e + Math.cos(angle) * dist
        const tn = s2d.n + Math.sin(angle) * dist
        const radiusRad = 0.000022 + rand() * 0.000016

        if (
          !isClear2D(te, tn, TREE_SANCTUARY_RAD, radiusRad) ||
          overlapsAnyBlock2D(te, tn, radiusRad * 0.5)
        ) {
          continue
        }

        const candidate = offsetGeoPoint(cityCenter, te, tn)
        if (!isFootprintOnLand(candidate, radiusRad) || !isFarFromSites(candidate, citySites, TREE_SANCTUARY_RAD)) {
          continue
        }

        trees.push({
          lat: candidate.lat,
          lon: candidate.lon,
          radiusRad,
          heightRatio: 0.000048 + rand() * 0.000045,
          shade: TREE_SHADES[Math.floor(rand() * TREE_SHADES.length)],
          rotationRad: rand() * Math.PI * 2,
        })
        groveCount++
      }
    }

    // Extra park/foothill trees in open courtyards, lakeshores, and outskirts
    let parkTrees = 0
    for (let attempt = 0; attempt < 60 && parkTrees < 16; attempt++) {
      const anchor = allUrbanHubs2D[attempt % allUrbanHubs2D.length]
      const angle = rand() * Math.PI * 2
      const dist = 0.00018 + rand() * 0.0011
      const te = anchor.e + Math.cos(angle) * dist
      const tn = anchor.n + Math.sin(angle) * dist
      const radiusRad = 0.000028 + rand() * 0.000022

      if (
        !isClear2D(te, tn, TREE_SANCTUARY_RAD, radiusRad) ||
        overlapsAnyBlock2D(te, tn, radiusRad * 0.7)
      ) {
        continue
      }

      const candidate = offsetGeoPoint(cityCenter, te, tn)
      if (!isFootprintOnLand(candidate, radiusRad) || !isFarFromSites(candidate, citySites, TREE_SANCTUARY_RAD)) {
        continue
      }

      trees.push({
        lat: candidate.lat,
        lon: candidate.lon,
        radiusRad,
        heightRatio: 0.000055 + rand() * 0.000055,
        shade: TREE_SHADES[Math.floor(rand() * TREE_SHADES.length)],
        rotationRad: rand() * Math.PI * 2,
      })
      parkTrees++
    }
  }

  return { buildings, trees, lakes, hills }
}
