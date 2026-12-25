import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { CEMETERY_SITES } from '../domain/cities'
import { CONTINENT_POLYGONS, type ContinentPolygon, type LandmassKind } from '../domain/continents'
import { latLonToCartesian } from '../domain/coordinates'
import {
  buildCityMicroEnvironment,
  buildPlanetMacroRelief,
  computeCityDetailReveal,
  type BuildingPalette,
  type CityBuilding,
  type LakeFeature,
  type MountainFeature,
  type RiverFeature,
  type SanctuaryHaloFeature,
  type TreeFeature,
  type TreeShade,
} from '../domain/environment'
import type { GeoPoint, PlanetCluster } from '../domain/types'

export interface PlanetSceneOptions {
  readonly planetRadius?: number
  readonly initialDistance?: number
  readonly initialCenter?: GeoPoint
  readonly minDistance?: number
  readonly maxDistance?: number
  readonly autoStart?: boolean
  readonly onFrame?: (distance: number) => void
}

export interface ProjectedCluster {
  readonly cluster: PlanetCluster
  readonly x: number
  readonly y: number
  readonly visible: boolean
}

export interface PlanetSceneController {
  flyTo(lat: number, lon: number, targetDistance: number): void
  projectClusters(clusters: readonly PlanetCluster[]): ProjectedCluster[]
  getCameraDistance(): number
  getCameraGeoPoint(): GeoPoint
  resize(width?: number, height?: number): void
  step(deltaSeconds?: number): void
  dispose(): void
}

interface GeometryBuffers {
  readonly positions: Float32Array
  readonly colors: Float32Array
  readonly indices?: Uint32Array
}

interface IndexedMeshAccumulator {
  readonly positions: number[]
  readonly colors: number[]
  readonly indices: number[]
}

interface TangentBasis {
  readonly up: THREE.Vector3
  readonly east: THREE.Vector3
  readonly north: THREE.Vector3
}

const DEFAULT_PLANET_RADIUS = 1
const DEFAULT_INITIAL_DISTANCE = 3.2
const DEFAULT_MIN_DISTANCE = 1.00032
const DEFAULT_MAX_DISTANCE = 5.5
const BACKGROUND_COLOR = 0x0b1116
const OCEAN_RADIUS_RATIO = 0.994
const SKIRT_RADIUS_RATIO = 0.991
const GRADED_EDGE_THRESHOLDS_DEG: readonly number[] = [48, 24, 12, 7.5, 4.2, 1.8, 0.9, 0.45, 0.3]
const CITY_TUCKED_SCALE = 0.9991
const RAD_TO_DEG = 180 / Math.PI

const scratchEdge1 = new THREE.Vector3()
const scratchEdge2 = new THREE.Vector3()
const scratchNormal = new THREE.Vector3()
const scratchFromDir = new THREE.Vector3()
const scratchToDir = new THREE.Vector3()
const scratchWorldVec = new THREE.Vector3()
const scratchFullQuat = new THREE.Quaternion()
const scratchStepQuat = new THREE.Quaternion()

const MOUNTAIN_JITTER: readonly number[] = [1.0, 0.86, 1.08, 0.9, 1.04]
const LAKE_JITTER: readonly number[] = [1.0, 0.89, 1.05, 0.92, 1.03, 0.87, 1.04, 0.94]

let cachedUnitContinents: GeometryBuffers | null = null
let cachedUnitMacroTerrain: GeometryBuffers | null = null
let cachedUnitCityDetails: GeometryBuffers | null = null

function buildCityCenterList(): readonly GeoPoint[] {
  const byCity = new Map<string, GeoPoint[]>()
  for (const site of CEMETERY_SITES) {
    const group = byCity.get(site.city) ?? []
    group.push(site)
    byCity.set(site.city, group)
  }
  return Array.from(byCity.values()).map((pts) => ({
    lat: pts.reduce((s, p) => s + p.lat, 0) / pts.length,
    lon: pts.reduce((s, p) => s + p.lon, 0) / pts.length,
  }))
}

const CITY_CENTERS = buildCityCenterList()

/**
 * Pure function of an undirected edge's midpoint: refines the sphere surface to 0.3 deg
 * around Moscow, Minsk, and Rome so 3D buildings sit flush on the land while remaining
 * 100% conforming (every shared edge evaluates identically for both adjacent triangles).
 */
function targetEdgeLimitForMidpoint(midLat: number, midLon: number): number {
  let minDegSq = Infinity
  for (let i = 0; i < CITY_CENTERS.length; i++) {
    const dLat = CITY_CENTERS[i].lat - midLat
    const dLon = CITY_CENTERS[i].lon - midLon
    const dSq = dLat * dLat + dLon * dLon
    if (dSq < minDegSq) minDegSq = dSq
  }
  if (minDegSq <= 0.3 * 0.3) return 0.3
  if (minDegSq <= 0.75 * 0.75) return 0.9
  if (minDegSq <= 1.6 * 1.6) return 1.8
  return 4.2
}

function createStarfield(starCount: number, minRadius: number, maxRadius: number): THREE.Points {
  const positions = new Float32Array(starCount * 3)
  for (let i = 0; i < starCount; i++) {
    const theta = Math.random() * Math.PI * 2
    const phi = Math.acos(2 * Math.random() - 1)
    const r = minRadius + Math.random() * (maxRadius - minRadius)
    positions[i * 3] = r * Math.sin(phi) * Math.cos(theta)
    positions[i * 3 + 1] = r * Math.sin(phi) * Math.sin(theta)
    positions[i * 3 + 2] = r * Math.cos(phi)
  }

  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  const material = new THREE.PointsMaterial({
    color: 0xf7f1e3,
    size: 0.06,
    transparent: true,
    opacity: 0.75,
  })
  return new THREE.Points(geometry, material)
}

function computeSignedRingArea2D(ring: readonly GeoPoint[]): number {
  let area = 0
  const n = ring.length
  for (let i = 0; i < n; i++) {
    const cur = ring[i]
    const next = ring[(i + 1) % n]
    area += cur.lon * next.lat - next.lon * cur.lat
  }
  return area * 0.5
}

function ensureCounterClockwiseRing(ring: readonly GeoPoint[]): GeoPoint[] {
  return computeSignedRingArea2D(ring) >= 0 ? [...ring] : [...ring].reverse()
}

function makeEdgeKey(a: number, b: number): string {
  return a < b ? `${a}:${b}` : `${b}:${a}`
}

function edgeLengthDeg(verts: readonly GeoPoint[], i: number, j: number): number {
  return Math.hypot(verts[j].lon - verts[i].lon, verts[j].lat - verts[i].lat)
}

function collectBoundaryChain(
  u: number,
  v: number,
  splitHistory: ReadonlyMap<string, number>,
  out: number[],
): void {
  const mid = splitHistory.get(makeEdgeKey(u, v))
  if (mid === undefined) {
    out.push(u)
    return
  }
  collectBoundaryChain(u, mid, splitHistory, out)
  collectBoundaryChain(mid, v, splitHistory, out)
}

function refineTriangulationConformingly(
  verts: GeoPoint[],
  initialTris: ReadonlyArray<readonly [number, number, number]>,
  thresholdsDeg: readonly number[],
): {
  readonly tris: Array<readonly [number, number, number]>
  readonly splitHistory: ReadonlyMap<string, number>
} {
  let tris: Array<readonly [number, number, number]> = [...initialTris]
  const splitHistory = new Map<string, number>()

  for (const passCapDeg of thresholdsDeg) {
    const splitMidpoints = new Map<string, number>()

    const considerEdge = (u: number, v: number): void => {
      const key = makeEdgeKey(u, v)
      if (splitMidpoints.has(key)) return
      const midLat = (verts[u].lat + verts[v].lat) * 0.5
      const midLon = (verts[u].lon + verts[v].lon) * 0.5
      const effectiveLimit = Math.max(passCapDeg, targetEdgeLimitForMidpoint(midLat, midLon))
      if (edgeLengthDeg(verts, u, v) > effectiveLimit) {
        const midIdx = verts.length
        verts.push({ lat: midLat, lon: midLon })
        splitMidpoints.set(key, midIdx)
        splitHistory.set(key, midIdx)
      }
    }

    for (const [i0, i1, i2] of tris) {
      considerEdge(i0, i1)
      considerEdge(i1, i2)
      considerEdge(i2, i0)
    }

    if (splitMidpoints.size === 0) {
      continue
    }

    const nextTris: Array<readonly [number, number, number]> = []
    for (const [i0, i1, i2] of tris) {
      const m01 = splitMidpoints.get(makeEdgeKey(i0, i1))
      const m12 = splitMidpoints.get(makeEdgeKey(i1, i2))
      const m20 = splitMidpoints.get(makeEdgeKey(i2, i0))
      const splitCount = (m01 !== undefined ? 1 : 0) + (m12 !== undefined ? 1 : 0) + (m20 !== undefined ? 1 : 0)

      if (splitCount === 0) {
        nextTris.push([i0, i1, i2])
      } else if (splitCount === 3 && m01 !== undefined && m12 !== undefined && m20 !== undefined) {
        nextTris.push([i0, m01, m20], [m01, i1, m12], [m20, m12, i2], [m01, m12, m20])
      } else if (splitCount === 1) {
        const [a, b, c, m] =
          m01 !== undefined
            ? [i0, i1, i2, m01]
            : m12 !== undefined
              ? [i1, i2, i0, m12]
              : [i2, i0, i1, m20!]
        nextTris.push([a, m, c], [m, b, c])
      } else {
        const [a, b, c, mAB, mBC] =
          m01 === undefined
            ? [i1, i2, i0, m12!, m20!]
            : m12 === undefined
              ? [i2, i0, i1, m20!, m01]
              : [i0, i1, i2, m01, m12]

        nextTris.push([mAB, b, mBC])
        if (edgeLengthDeg(verts, a, mBC) <= edgeLengthDeg(verts, c, mAB)) {
          nextTris.push([a, mAB, mBC], [a, mBC, c])
        } else {
          nextTris.push([a, mAB, c], [mAB, mBC, c])
        }
      }
    }

    tris = nextTris
  }

  return { tris, splitHistory }
}

const COLOR_TROPIC = new THREE.Color(0x5aa87d)
const COLOR_SUBTROPIC = new THREE.Color(0x78b884)
const COLOR_TEMPERATE = new THREE.Color(0x6eb68b)
const COLOR_BOREAL = new THREE.Color(0x93bea2)
const COLOR_ICE_TOP = new THREE.Color(0xdbe9ea)
const COLOR_ICE_SKIRT = new THREE.Color(0xa9c3c8)
const COLOR_LAND_SKIRT = new THREE.Color(0x41745c)

function landColorForLatitude(lat: number, kind: LandmassKind, isCoastSkirt: boolean): THREE.Color {
  if (kind === 'ice') {
    return isCoastSkirt ? COLOR_ICE_SKIRT : COLOR_ICE_TOP
  }
  if (isCoastSkirt) {
    return COLOR_LAND_SKIRT
  }

  const absLat = Math.abs(lat)
  const out = new THREE.Color()
  if (absLat <= 18) {
    return out.lerpColors(COLOR_TROPIC, COLOR_SUBTROPIC, absLat / 18)
  }
  if (absLat <= 42) {
    return out.lerpColors(COLOR_SUBTROPIC, COLOR_TEMPERATE, (absLat - 18) / 24)
  }
  if (absLat <= 66) {
    return out.lerpColors(COLOR_TEMPERATE, COLOR_BOREAL, (absLat - 42) / 24)
  }
  return COLOR_BOREAL
}

function buffersToGeometry(buffers: GeometryBuffers, radiusScale: number): THREE.BufferGeometry {
  const scaledPositions =
    radiusScale === 1
      ? new Float32Array(buffers.positions)
      : Float32Array.from(buffers.positions, (v) => v * radiusScale)
  const colorsCopy = new Float32Array(buffers.colors)

  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(scaledPositions, 3))
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colorsCopy, 3))
  if (buffers.indices) {
    geometry.setIndex(new THREE.Uint32BufferAttribute(new Uint32Array(buffers.indices), 1))
  }
  geometry.computeVertexNormals()
  return geometry
}

function addIndexedVertex(
  acc: IndexedMeshAccumulator,
  v: THREE.Vector3,
  color: THREE.Color,
): number {
  const idx = acc.positions.length / 3
  acc.positions.push(v.x, v.y, v.z)
  acc.colors.push(color.r, color.g, color.b)
  return idx
}

function addOrientedIndexedTriangle(
  acc: IndexedMeshAccumulator,
  i0: number,
  i1: number,
  i2: number,
  p0: THREE.Vector3,
  p1: THREE.Vector3,
  p2: THREE.Vector3,
  outwardRef: THREE.Vector3,
): void {
  scratchEdge1.subVectors(p1, p0)
  scratchEdge2.subVectors(p2, p0)
  scratchNormal.crossVectors(scratchEdge1, scratchEdge2)
  if (scratchNormal.dot(outwardRef) >= 0) {
    acc.indices.push(i0, i1, i2)
  } else {
    acc.indices.push(i0, i2, i1)
  }
}

function buildUnitContinentsBuffers(
  polygons: readonly ContinentPolygon[] = CONTINENT_POLYGONS,
): GeometryBuffers {
  const acc: IndexedMeshAccumulator = { positions: [], colors: [], indices: [] }

  for (const poly of polygons) {
    const ccwRing = ensureCounterClockwiseRing(poly.ring)
    const rawRingCount = ccwRing.length
    const verts: GeoPoint[] = [...ccwRing]
    const contour2d = ccwRing.map((pt) => new THREE.Vector2(pt.lon, pt.lat))
    const rawTris = THREE.ShapeUtils.triangulateShape(contour2d, []).map(
      ([a, b, c]) => [a, b, c] as const,
    )
    const { tris: refinedTris, splitHistory } = refineTriangulationConformingly(
      verts,
      rawTris,
      GRADED_EDGE_THRESHOLDS_DEG,
    )

    const spherePts: THREE.Vector3[] = []
    const topVertIndices: number[] = []
    for (const pt of verts) {
      const c = latLonToCartesian(pt.lat, pt.lon, 1)
      const vec = new THREE.Vector3(c.x, c.y, c.z)
      spherePts.push(vec)
      topVertIndices.push(addIndexedVertex(acc, vec, landColorForLatitude(pt.lat, poly.kind, false)))
    }

    for (const [i0, i1, i2] of refinedTris) {
      const p0 = spherePts[i0]
      const p1 = spherePts[i1]
      const p2 = spherePts[i2]
      addOrientedIndexedTriangle(
        acc,
        topVertIndices[i0],
        topVertIndices[i1],
        topVertIndices[i2],
        p0,
        p1,
        p2,
        p0,
      )
    }

    const boundaryVertOrder: number[] = []
    for (let i = 0; i < rawRingCount; i++) {
      collectBoundaryChain(i, (i + 1) % rawRingCount, splitHistory, boundaryVertOrder)
    }

    const boundaryCount = boundaryVertOrder.length
    const skirtColor = landColorForLatitude(0, poly.kind, true)
    const skirtTopIdx: number[] = []
    const skirtBotIdx: number[] = []
    const skirtBotPts: THREE.Vector3[] = []

    for (let i = 0; i < boundaryCount; i++) {
      const vIdx = boundaryVertOrder[i]
      const g = verts[vIdx]
      const bVec = latLonToCartesian(g.lat, g.lon, SKIRT_RADIUS_RATIO)
      const botPt = new THREE.Vector3(bVec.x, bVec.y, bVec.z)
      skirtBotPts.push(botPt)
      skirtTopIdx.push(addIndexedVertex(acc, spherePts[vIdx], skirtColor))
      skirtBotIdx.push(addIndexedVertex(acc, botPt, skirtColor))
    }

    for (let i = 0; i < boundaryCount; i++) {
      const next = (i + 1) % boundaryCount
      const top0 = spherePts[boundaryVertOrder[i]]
      const top1 = spherePts[boundaryVertOrder[next]]
      const bot0 = skirtBotPts[i]
      const bot1 = skirtBotPts[next]

      const inward = new THREE.Vector3().subVectors(bot0, top0)
      const along = new THREE.Vector3().subVectors(top1, top0)
      const oceanNormal = new THREE.Vector3().crossVectors(inward, along)
      if (oceanNormal.lengthSq() > 1e-16) {
        addOrientedIndexedTriangle(
          acc,
          skirtTopIdx[i],
          skirtBotIdx[i],
          skirtTopIdx[next],
          top0,
          bot0,
          top1,
          oceanNormal,
        )
        addOrientedIndexedTriangle(
          acc,
          skirtTopIdx[next],
          skirtBotIdx[i],
          skirtBotIdx[next],
          top1,
          bot0,
          bot1,
          oceanNormal,
        )
      }
    }
  }

  return {
    positions: new Float32Array(acc.positions),
    colors: new Float32Array(acc.colors),
    indices: new Uint32Array(acc.indices),
  }
}

function buildTangentBasis(lat: number, lon: number): TangentBasis {
  const c = latLonToCartesian(lat, lon, 1)
  const up = new THREE.Vector3(c.x, c.y, c.z).normalize()
  const rawEast = new THREE.Vector3(up.z, 0, -up.x)
  const east = rawEast.lengthSq() > 1e-10 ? rawEast.normalize() : new THREE.Vector3(1, 0, 0)
  const north = new THREE.Vector3().crossVectors(up, east).normalize()
  return { up, east, north }
}

function tangentOffsetOnSphere(
  basis: TangentBasis,
  eastRad: number,
  northRad: number,
  radius: number,
): THREE.Vector3 {
  return new THREE.Vector3()
    .copy(basis.up)
    .addScaledVector(basis.east, eastRad)
    .addScaledVector(basis.north, northRad)
    .normalize()
    .multiplyScalar(radius)
}

const COLOR_ROCK_SNOW = new THREE.Color(0x6f7b7a)
const COLOR_ROCK_DRY = new THREE.Color(0x7b8876)
const COLOR_SNOW = new THREE.Color(0xedf4f5)
const COLOR_LAKE_SURFACE = new THREE.Color(0x339dc0)
const COLOR_LAKE_RIM = new THREE.Color(0x236f8a)
const COLOR_RIVER_CENTER = new THREE.Color(0x39afd1)
const COLOR_RIVER_BANK = new THREE.Color(0x217796)
const COLOR_HALO_INNER = new THREE.Color(0xf6ad9e)
const COLOR_HALO_OUTER = new THREE.Color(0x81e6d9)
const COLOR_GOLD_CROWN = new THREE.Color(0xebd078)
const COLOR_ARENA_BOWL = new THREE.Color(0x4b6a58)

const TREE_COLORS: Record<TreeShade, THREE.Color> = {
  deep: new THREE.Color(0x2d6d51),
  pine: new THREE.Color(0x3a7f5d),
  lush: new THREE.Color(0x4b9468),
}

const BUILDING_COLORS: Record<BuildingPalette, { readonly wall: THREE.Color; readonly roof: THREE.Color }> = {
  stone: { wall: new THREE.Color(0xc2b8a8), roof: new THREE.Color(0xe3d9c8) },
  slate: { wall: new THREE.Color(0x6b8290), roof: new THREE.Color(0x93acb9) },
  terracotta: { wall: new THREE.Color(0xc89a78), roof: new THREE.Color(0xb8624a) },
  glass: { wall: new THREE.Color(0x4b92a6), roof: new THREE.Color(0x8be0e8) },
  brick: { wall: new THREE.Color(0xa65548), roof: new THREE.Color(0xc97664) },
  gold: { wall: new THREE.Color(0xd9cfbe), roof: new THREE.Color(0xebd078) },
}

function appendBoxPrismOnSphere(
  acc: IndexedMeshAccumulator,
  basis: TangentBasis,
  halfW: number,
  halfD: number,
  cosR: number,
  sinR: number,
  baseRadius: number,
  topRadius: number,
  wallColor: THREE.Color,
  roofColor: THREE.Color,
  pitchedApexRadius?: number,
): void {
  const localCorners: ReadonlyArray<readonly [number, number]> = [
    [-halfW, -halfD],
    [halfW, -halfD],
    [halfW, halfD],
    [-halfW, halfD],
  ]

  const basePts: THREE.Vector3[] = []
  const roofPts: THREE.Vector3[] = []
  for (const [lx, ly] of localCorners) {
    const eastRad = lx * cosR - ly * sinR
    const northRad = lx * sinR + ly * cosR
    basePts.push(tangentOffsetOnSphere(basis, eastRad, northRad, baseRadius))
    roofPts.push(tangentOffsetOnSphere(basis, eastRad, northRad, topRadius))
  }

  const wallBaseIdx = basePts.map((v) => addIndexedVertex(acc, v, wallColor))
  const wallTopIdx = roofPts.map((v) => addIndexedVertex(acc, v, wallColor))
  const roofIdx = roofPts.map((v) => addIndexedVertex(acc, v, roofColor))
  const centerRoof = basis.up.clone().multiplyScalar(topRadius)

  for (let i = 0; i < 4; i++) {
    const next = (i + 1) % 4
    const wallNormal = new THREE.Vector3()
      .addVectors(roofPts[i], roofPts[next])
      .multiplyScalar(0.5)
      .sub(centerRoof)
    addOrientedIndexedTriangle(
      acc,
      wallBaseIdx[i],
      wallBaseIdx[next],
      wallTopIdx[next],
      basePts[i],
      basePts[next],
      roofPts[next],
      wallNormal,
    )
    addOrientedIndexedTriangle(
      acc,
      wallBaseIdx[i],
      wallTopIdx[next],
      wallTopIdx[i],
      basePts[i],
      roofPts[next],
      roofPts[i],
      wallNormal,
    )
  }

  if (pitchedApexRadius !== undefined) {
    const apex = basis.up.clone().multiplyScalar(pitchedApexRadius)
    const apexIdx = addIndexedVertex(acc, apex, roofColor)
    for (let i = 0; i < 4; i++) {
      const next = (i + 1) % 4
      const crownRef = new THREE.Vector3()
        .addVectors(roofPts[i], roofPts[next])
        .multiplyScalar(0.5)
        .sub(centerRoof)
        .addScaledVector(basis.up, 0.5)
      addOrientedIndexedTriangle(
        acc,
        roofIdx[i],
        roofIdx[next],
        apexIdx,
        roofPts[i],
        roofPts[next],
        apex,
        crownRef,
      )
    }
  } else {
    addOrientedIndexedTriangle(acc, roofIdx[0], roofIdx[1], roofIdx[2], roofPts[0], roofPts[1], roofPts[2], basis.up)
    addOrientedIndexedTriangle(acc, roofIdx[0], roofIdx[2], roofIdx[3], roofPts[0], roofPts[2], roofPts[3], basis.up)
  }
}

function appendBuildingGeometry(
  acc: IndexedMeshAccumulator,
  building: CityBuilding,
  baseRadius: number,
): void {
  const basis = buildTangentBasis(building.lat, building.lon)
  const hw = building.widthRad * 0.5
  const hd = building.depthRad * 0.5
  const cosR = Math.cos(building.rotationRad)
  const sinR = Math.sin(building.rotationRad)
  const { wall, roof } = BUILDING_COLORS[building.palette]

  if (building.kind === 'stalinist-spire') {
    // Stepped 2-tier pedestal + tall golden spire (Seven Sisters, Kremlin towers, Gates of Minsk)
    const tier1Top = 1 + building.heightRatio * 0.48
    const tier2Top = 1 + building.heightRatio * 0.78
    const spireApex = 1 + building.heightRatio * 1.24
    appendBoxPrismOnSphere(acc, basis, hw, hd, cosR, sinR, baseRadius, tier1Top, wall, roof)
    appendBoxPrismOnSphere(
      acc,
      basis,
      hw * 0.56,
      hd * 0.56,
      cosR,
      sinR,
      tier1Top - 0.00001,
      tier2Top,
      wall,
      COLOR_GOLD_CROWN,
      spireApex,
    )
    return
  }

  if (building.kind === 'dome') {
    // Octagonal rotunda drum + classical dome + lantern apex (St. Peter's, Pantheon, Cathedrals)
    const sides = 8
    const drumTopR = 1 + building.heightRatio * 0.52
    const domeShoulderR = 1 + building.heightRatio * 0.84
    const domeApexR = 1 + building.heightRatio * 1.08

    const baseRing: THREE.Vector3[] = []
    const drumRing: THREE.Vector3[] = []
    const shoulderRing: THREE.Vector3[] = []

    for (let i = 0; i < sides; i++) {
      const theta = (i / sides) * Math.PI * 2
      const lx = Math.cos(theta) * hw
      const ly = Math.sin(theta) * hd
      const e = lx * cosR - ly * sinR
      const n = lx * sinR + ly * cosR
      baseRing.push(tangentOffsetOnSphere(basis, e, n, baseRadius))
      drumRing.push(tangentOffsetOnSphere(basis, e, n, drumTopR))
      shoulderRing.push(tangentOffsetOnSphere(basis, e * 0.65, n * 0.65, domeShoulderR))
    }

    const apex = basis.up.clone().multiplyScalar(domeApexR)
    const centerDrum = basis.up.clone().multiplyScalar(drumTopR)
    const bIdx = baseRing.map((v) => addIndexedVertex(acc, v, wall))
    const dWallIdx = drumRing.map((v) => addIndexedVertex(acc, v, wall))
    const dRoofIdx = drumRing.map((v) => addIndexedVertex(acc, v, roof))
    const sIdx = shoulderRing.map((v) => addIndexedVertex(acc, v, roof))
    const apexIdx = addIndexedVertex(acc, apex, COLOR_GOLD_CROWN)

    for (let i = 0; i < sides; i++) {
      const next = (i + 1) % sides
      const outRef = new THREE.Vector3()
        .addVectors(drumRing[i], drumRing[next])
        .multiplyScalar(0.5)
        .sub(centerDrum)
      addOrientedIndexedTriangle(acc, bIdx[i], bIdx[next], dWallIdx[next], baseRing[i], baseRing[next], drumRing[next], outRef)
      addOrientedIndexedTriangle(acc, bIdx[i], dWallIdx[next], dWallIdx[i], baseRing[i], drumRing[next], drumRing[i], outRef)

      const domeRef = outRef.clone().addScaledVector(basis.up, 0.5)
      addOrientedIndexedTriangle(acc, dRoofIdx[i], dRoofIdx[next], sIdx[next], drumRing[i], drumRing[next], shoulderRing[next], domeRef)
      addOrientedIndexedTriangle(acc, dRoofIdx[i], sIdx[next], sIdx[i], drumRing[i], shoulderRing[next], shoulderRing[i], domeRef)
      addOrientedIndexedTriangle(acc, sIdx[i], sIdx[next], apexIdx, shoulderRing[i], shoulderRing[next], apex, basis.up)
    }
    return
  }

  if (building.kind === 'amphitheater') {
    // Elliptical stadium / Colosseum outer facade + sunken arena bowl
    const sides = 10
    const rimRadius = 1 + building.heightRatio
    const bowlRadius = 1 + building.heightRatio * 0.25
    const baseOuter: THREE.Vector3[] = []
    const topOuter: THREE.Vector3[] = []
    const topInner: THREE.Vector3[] = []

    for (let i = 0; i < sides; i++) {
      const theta = (i / sides) * Math.PI * 2
      const lx = Math.cos(theta) * hw
      const ly = Math.sin(theta) * hd
      const e = lx * cosR - ly * sinR
      const n = lx * sinR + ly * cosR
      baseOuter.push(tangentOffsetOnSphere(basis, e, n, baseRadius))
      topOuter.push(tangentOffsetOnSphere(basis, e, n, rimRadius))
      topInner.push(tangentOffsetOnSphere(basis, e * 0.56, n * 0.56, bowlRadius))
    }

    const arenaCenter = basis.up.clone().multiplyScalar(bowlRadius)
    const rimCenter = basis.up.clone().multiplyScalar(rimRadius)
    const boIdx = baseOuter.map((v) => addIndexedVertex(acc, v, wall))
    const toWallIdx = topOuter.map((v) => addIndexedVertex(acc, v, wall))
    const toRoofIdx = topOuter.map((v) => addIndexedVertex(acc, v, roof))
    const tiIdx = topInner.map((v) => addIndexedVertex(acc, v, COLOR_ARENA_BOWL))
    const centerIdx = addIndexedVertex(acc, arenaCenter, COLOR_ARENA_BOWL)

    for (let i = 0; i < sides; i++) {
      const next = (i + 1) % sides
      const outRef = new THREE.Vector3()
        .addVectors(topOuter[i], topOuter[next])
        .multiplyScalar(0.5)
        .sub(rimCenter)
      addOrientedIndexedTriangle(acc, boIdx[i], boIdx[next], toWallIdx[next], baseOuter[i], baseOuter[next], topOuter[next], outRef)
      addOrientedIndexedTriangle(acc, boIdx[i], toWallIdx[next], toWallIdx[i], baseOuter[i], topOuter[next], topOuter[i], outRef)
      addOrientedIndexedTriangle(acc, toRoofIdx[i], toRoofIdx[next], tiIdx[next], topOuter[i], topOuter[next], topInner[next], basis.up)
      addOrientedIndexedTriangle(acc, toRoofIdx[i], tiIdx[next], tiIdx[i], topOuter[i], topInner[next], topInner[i], basis.up)
      addOrientedIndexedTriangle(acc, centerIdx, tiIdx[i], tiIdx[next], arenaCenter, topInner[i], topInner[next], basis.up)
    }
    return
  }

  if (building.kind === 'diamond') {
    // Stepped stylobate + faceted glass rhombic crystal (Minsk National Library)
    const podiumTop = 1 + building.heightRatio * 0.24
    appendBoxPrismOnSphere(
      acc,
      basis,
      hw * 1.15,
      hd * 1.15,
      cosR,
      sinR,
      baseRadius,
      podiumTop,
      BUILDING_COLORS.stone.wall,
      BUILDING_COLORS.stone.roof,
    )

    const sides = 6
    const waistR = 1 + building.heightRatio * 0.68
    const topR = 1 + building.heightRatio * 1.05
    const botRing: THREE.Vector3[] = []
    const midRing: THREE.Vector3[] = []
    for (let i = 0; i < sides; i++) {
      const theta = building.rotationRad + (i / sides) * Math.PI * 2
      botRing.push(tangentOffsetOnSphere(basis, Math.cos(theta) * hw * 0.48, Math.sin(theta) * hd * 0.48, podiumTop))
      midRing.push(tangentOffsetOnSphere(basis, Math.cos(theta) * hw * 0.78, Math.sin(theta) * hd * 0.78, waistR))
    }
    const crown = basis.up.clone().multiplyScalar(topR)
    const waistCenter = basis.up.clone().multiplyScalar(waistR)
    const bIdx = botRing.map((v) => addIndexedVertex(acc, v, wall))
    const mIdx = midRing.map((v) => addIndexedVertex(acc, v, roof))
    const crownIdx = addIndexedVertex(acc, crown, roof)

    for (let i = 0; i < sides; i++) {
      const next = (i + 1) % sides
      const outRef = new THREE.Vector3()
        .addVectors(midRing[i], midRing[next])
        .multiplyScalar(0.5)
        .sub(waistCenter)
      addOrientedIndexedTriangle(acc, bIdx[i], bIdx[next], mIdx[next], botRing[i], botRing[next], midRing[next], outRef)
      addOrientedIndexedTriangle(acc, bIdx[i], mIdx[next], mIdx[i], botRing[i], midRing[next], midRing[i], outRef)
      addOrientedIndexedTriangle(acc, mIdx[i], mIdx[next], crownIdx, midRing[i], midRing[next], crown, basis.up)
    }
    return
  }

  if (building.kind === 'pyramid') {
    // 4-sided pyramid / obelisk (Pyramid of Cestius in Rome, Victory Square Obelisk in Minsk)
    const corners: ReadonlyArray<readonly [number, number]> = [
      [-hw, -hd],
      [hw, -hd],
      [hw, hd],
      [-hw, hd],
    ]
    const basePts = corners.map(([lx, ly]) =>
      tangentOffsetOnSphere(basis, lx * cosR - ly * sinR, lx * sinR + ly * cosR, baseRadius),
    )
    const apex = basis.up.clone().multiplyScalar(1 + building.heightRatio * 1.15)
    const bIdx = basePts.map((v) => addIndexedVertex(acc, v, wall))
    const apexIdx = addIndexedVertex(acc, apex, roof)
    for (let i = 0; i < 4; i++) {
      const next = (i + 1) % 4
      const faceRef = new THREE.Vector3()
        .addVectors(basePts[i], basePts[next])
        .multiplyScalar(0.5)
        .sub(basis.up.clone().multiplyScalar(baseRadius))
        .addScaledVector(basis.up, 0.45)
      addOrientedIndexedTriangle(acc, bIdx[i], bIdx[next], apexIdx, basePts[i], basePts[next], apex, faceRef)
    }
    return
  }

  const roofRadius = 1 + building.heightRatio
  const pitchedApex =
    building.kind === 'tower' ? 1 + building.heightRatio * 1.18 : undefined

  appendBoxPrismOnSphere(
    acc,
    basis,
    hw,
    hd,
    cosR,
    sinR,
    baseRadius,
    roofRadius,
    wall,
    roof,
    pitchedApex,
  )
}

function appendMountainGeometry(
  acc: IndexedMeshAccumulator,
  mtn: MountainFeature,
  baseRadius: number,
): void {
  const basis = buildTangentBasis(mtn.lat, mtn.lon)
  const apex = basis.up.clone().multiplyScalar(1 + mtn.heightRatio)
  const sides = MOUNTAIN_JITTER.length
  const baseRing: THREE.Vector3[] = []

  for (let i = 0; i < sides; i++) {
    const angle = mtn.rotationRad + (i / sides) * Math.PI * 2
    const r = mtn.radiusRad * MOUNTAIN_JITTER[i]
    baseRing.push(tangentOffsetOnSphere(basis, Math.cos(angle) * r, Math.sin(angle) * r, baseRadius))
  }

  const rockColor = mtn.snowCap ? COLOR_ROCK_SNOW : COLOR_ROCK_DRY

  if (mtn.snowCap) {
    const midRing = baseRing.map((b) => new THREE.Vector3().lerpVectors(b, apex, 0.58))
    const baseIdx = baseRing.map((b) => addIndexedVertex(acc, b, rockColor))
    const midRockIdx = midRing.map((m) => addIndexedVertex(acc, m, rockColor))
    const midSnowIdx = midRing.map((m) => addIndexedVertex(acc, m, COLOR_SNOW))
    const apexIdx = addIndexedVertex(acc, apex, COLOR_SNOW)

    for (let i = 0; i < sides; i++) {
      const next = (i + 1) % sides
      const faceRef = new THREE.Vector3()
        .addVectors(baseRing[i], baseRing[next])
        .multiplyScalar(0.5)
        .sub(basis.up.clone().multiplyScalar(baseRadius))
        .addScaledVector(basis.up, 0.5)

      addOrientedIndexedTriangle(
        acc,
        baseIdx[i],
        baseIdx[next],
        midRockIdx[next],
        baseRing[i],
        baseRing[next],
        midRing[next],
        faceRef,
      )
      addOrientedIndexedTriangle(
        acc,
        baseIdx[i],
        midRockIdx[next],
        midRockIdx[i],
        baseRing[i],
        midRing[next],
        midRing[i],
        faceRef,
      )
      addOrientedIndexedTriangle(
        acc,
        midSnowIdx[i],
        midSnowIdx[next],
        apexIdx,
        midRing[i],
        midRing[next],
        apex,
        faceRef,
      )
    }
  } else {
    const baseIdx = baseRing.map((b) => addIndexedVertex(acc, b, rockColor))
    const apexIdx = addIndexedVertex(acc, apex, rockColor)
    for (let i = 0; i < sides; i++) {
      const next = (i + 1) % sides
      const faceRef = new THREE.Vector3()
        .addVectors(baseRing[i], baseRing[next])
        .multiplyScalar(0.5)
        .sub(basis.up.clone().multiplyScalar(baseRadius))
        .addScaledVector(basis.up, 0.5)
      addOrientedIndexedTriangle(
        acc,
        baseIdx[i],
        baseIdx[next],
        apexIdx,
        baseRing[i],
        baseRing[next],
        apex,
        faceRef,
      )
    }
  }
}

function appendLakeGeometry(
  acc: IndexedMeshAccumulator,
  lake: LakeFeature,
  topRadius: number,
  bottomRadius: number,
): void {
  const basis = buildTangentBasis(lake.lat, lake.lon)
  const centerTop = basis.up.clone().multiplyScalar(topRadius)
  const sides = LAKE_JITTER.length
  const topRing: THREE.Vector3[] = []
  const botRing: THREE.Vector3[] = []
  const cosR = Math.cos(lake.rotationRad)
  const sinR = Math.sin(lake.rotationRad)

  for (let i = 0; i < sides; i++) {
    const theta = (i / sides) * Math.PI * 2
    const lx = Math.cos(theta) * lake.radiusEastRad * LAKE_JITTER[i]
    const ly = Math.sin(theta) * lake.radiusNorthRad * LAKE_JITTER[i]
    const eastRad = lx * cosR - ly * sinR
    const northRad = lx * sinR + ly * cosR
    topRing.push(tangentOffsetOnSphere(basis, eastRad, northRad, topRadius))
    botRing.push(tangentOffsetOnSphere(basis, eastRad, northRad, bottomRadius))
  }

  const centerIdx = addIndexedVertex(acc, centerTop, COLOR_LAKE_SURFACE)
  const topSurfIdx = topRing.map((v) => addIndexedVertex(acc, v, COLOR_LAKE_SURFACE))
  const topRimIdx = topRing.map((v) => addIndexedVertex(acc, v, COLOR_LAKE_RIM))
  const botRimIdx = botRing.map((v) => addIndexedVertex(acc, v, COLOR_LAKE_RIM))

  for (let i = 0; i < sides; i++) {
    const next = (i + 1) % sides
    addOrientedIndexedTriangle(
      acc,
      centerIdx,
      topSurfIdx[i],
      topSurfIdx[next],
      centerTop,
      topRing[i],
      topRing[next],
      basis.up,
    )
    const rimOut = new THREE.Vector3()
      .addVectors(topRing[i], topRing[next])
      .multiplyScalar(0.5)
      .sub(centerTop)
    addOrientedIndexedTriangle(
      acc,
      topRimIdx[i],
      botRimIdx[i],
      topRimIdx[next],
      topRing[i],
      botRing[i],
      topRing[next],
      rimOut,
    )
    addOrientedIndexedTriangle(
      acc,
      topRimIdx[next],
      botRimIdx[i],
      botRimIdx[next],
      topRing[next],
      botRing[i],
      botRing[next],
      rimOut,
    )
  }
}

function appendRiverGeometry(
  acc: IndexedMeshAccumulator,
  river: RiverFeature,
  surfaceRadius: number,
  bankBottomRadius: number,
): void {
  const pts = river.points
  if (pts.length < 2) return

  const centers = pts.map((p) => {
    const c = latLonToCartesian(p.lat, p.lon, 1)
    return new THREE.Vector3(c.x, c.y, c.z).normalize()
  })

  const leftTopPts: THREE.Vector3[] = []
  const midTopPts: THREE.Vector3[] = []
  const rightTopPts: THREE.Vector3[] = []
  const leftBotPts: THREE.Vector3[] = []
  const rightBotPts: THREE.Vector3[] = []

  const leftSurfIdx: number[] = []
  const midSurfIdx: number[] = []
  const rightSurfIdx: number[] = []
  const leftBankTopIdx: number[] = []
  const leftBankBotIdx: number[] = []
  const rightBankTopIdx: number[] = []
  const rightBankBotIdx: number[] = []

  for (let i = 0; i < pts.length; i++) {
    const up = centers[i]
    const prev = centers[Math.max(0, i - 1)]
    const next = centers[Math.min(pts.length - 1, i + 1)]
    const tangent = new THREE.Vector3().subVectors(next, prev)
    tangent.addScaledVector(up, -tangent.dot(up))
    if (tangent.lengthSq() < 1e-14) {
      tangent.set(up.z, 0, -up.x)
    }
    tangent.normalize()
    const lateral = new THREE.Vector3().crossVectors(up, tangent).normalize()

    const halfW = pts[i].widthRad * 0.5
    const lDir = new THREE.Vector3().copy(up).addScaledVector(lateral, halfW).normalize()
    const rDir = new THREE.Vector3().copy(up).addScaledVector(lateral, -halfW).normalize()

    const lTop = lDir.clone().multiplyScalar(surfaceRadius)
    const mTop = up.clone().multiplyScalar(surfaceRadius + 0.000012)
    const rTop = rDir.clone().multiplyScalar(surfaceRadius)
    const lBot = lDir.clone().multiplyScalar(bankBottomRadius)
    const rBot = rDir.clone().multiplyScalar(bankBottomRadius)

    leftTopPts.push(lTop)
    midTopPts.push(mTop)
    rightTopPts.push(rTop)
    leftBotPts.push(lBot)
    rightBotPts.push(rBot)

    leftSurfIdx.push(addIndexedVertex(acc, lTop, COLOR_RIVER_BANK))
    midSurfIdx.push(addIndexedVertex(acc, mTop, COLOR_RIVER_CENTER))
    rightSurfIdx.push(addIndexedVertex(acc, rTop, COLOR_RIVER_BANK))

    leftBankTopIdx.push(addIndexedVertex(acc, lTop, COLOR_RIVER_BANK))
    leftBankBotIdx.push(addIndexedVertex(acc, lBot, COLOR_RIVER_BANK))
    rightBankTopIdx.push(addIndexedVertex(acc, rTop, COLOR_RIVER_BANK))
    rightBankBotIdx.push(addIndexedVertex(acc, rBot, COLOR_RIVER_BANK))
  }

  for (let i = 0; i < pts.length - 1; i++) {
    const next = i + 1
    const up = centers[i]

    addOrientedIndexedTriangle(
      acc,
      leftSurfIdx[i],
      midSurfIdx[i],
      midSurfIdx[next],
      leftTopPts[i],
      midTopPts[i],
      midTopPts[next],
      up,
    )
    addOrientedIndexedTriangle(
      acc,
      leftSurfIdx[i],
      midSurfIdx[next],
      leftSurfIdx[next],
      leftTopPts[i],
      midTopPts[next],
      leftTopPts[next],
      up,
    )

    addOrientedIndexedTriangle(
      acc,
      midSurfIdx[i],
      rightSurfIdx[i],
      rightSurfIdx[next],
      midTopPts[i],
      rightTopPts[i],
      rightTopPts[next],
      up,
    )
    addOrientedIndexedTriangle(
      acc,
      midSurfIdx[i],
      rightSurfIdx[next],
      midSurfIdx[next],
      midTopPts[i],
      rightTopPts[next],
      midTopPts[next],
      up,
    )

    const leftOut = new THREE.Vector3().subVectors(leftTopPts[i], midTopPts[i])
    addOrientedIndexedTriangle(
      acc,
      leftBankTopIdx[i],
      leftBankBotIdx[i],
      leftBankTopIdx[next],
      leftTopPts[i],
      leftBotPts[i],
      leftTopPts[next],
      leftOut,
    )
    addOrientedIndexedTriangle(
      acc,
      leftBankTopIdx[next],
      leftBankBotIdx[i],
      leftBankBotIdx[next],
      leftTopPts[next],
      leftBotPts[i],
      leftBotPts[next],
      leftOut,
    )

    const rightOut = new THREE.Vector3().subVectors(rightTopPts[i], midTopPts[i])
    addOrientedIndexedTriangle(
      acc,
      rightBankTopIdx[i],
      rightBankBotIdx[i],
      rightBankTopIdx[next],
      rightTopPts[i],
      rightBotPts[i],
      rightTopPts[next],
      rightOut,
    )
    addOrientedIndexedTriangle(
      acc,
      rightBankTopIdx[next],
      rightBankBotIdx[i],
      rightBankBotIdx[next],
      rightTopPts[next],
      rightBotPts[i],
      rightBotPts[next],
      rightOut,
    )
  }
}

function appendSanctuaryHaloGeometry(
  acc: IndexedMeshAccumulator,
  halo: SanctuaryHaloFeature,
  surfaceRadius: number,
): void {
  const basis = buildTangentBasis(halo.lat, halo.lon)
  const center = basis.up.clone().multiplyScalar(surfaceRadius + 0.000012)
  const sides = 8
  const ring: THREE.Vector3[] = []

  for (let i = 0; i < sides; i++) {
    const theta = (i / sides) * Math.PI * 2
    ring.push(
      tangentOffsetOnSphere(
        basis,
        Math.cos(theta) * halo.radiusRad,
        Math.sin(theta) * halo.radiusRad,
        surfaceRadius,
      ),
    )
  }

  const centerIdx = addIndexedVertex(acc, center, COLOR_HALO_INNER)
  const ringIdx = ring.map((v) => addIndexedVertex(acc, v, COLOR_HALO_OUTER))
  for (let i = 0; i < sides; i++) {
    const next = (i + 1) % sides
    addOrientedIndexedTriangle(acc, centerIdx, ringIdx[i], ringIdx[next], center, ring[i], ring[next], basis.up)
  }
}

function appendTreeGeometry(
  acc: IndexedMeshAccumulator,
  tree: TreeFeature,
  baseRadius: number,
): void {
  const basis = buildTangentBasis(tree.lat, tree.lon)
  const apex = basis.up.clone().multiplyScalar(1 + tree.heightRatio)
  const sides = 5
  const ring: THREE.Vector3[] = []

  for (let i = 0; i < sides; i++) {
    const angle = tree.rotationRad + (i / sides) * Math.PI * 2
    ring.push(
      tangentOffsetOnSphere(
        basis,
        Math.cos(angle) * tree.radiusRad,
        Math.sin(angle) * tree.radiusRad,
        baseRadius,
      ),
    )
  }

  const color = TREE_COLORS[tree.shade]
  const ringIdx = ring.map((v) => addIndexedVertex(acc, v, color))
  const apexIdx = addIndexedVertex(acc, apex, color)

  for (let i = 0; i < sides; i++) {
    const next = (i + 1) % sides
    const faceRef = new THREE.Vector3()
      .addVectors(ring[i], ring[next])
      .multiplyScalar(0.5)
      .sub(basis.up.clone().multiplyScalar(baseRadius))
      .addScaledVector(basis.up, 0.35)
    addOrientedIndexedTriangle(acc, ringIdx[i], ringIdx[next], apexIdx, ring[i], ring[next], apex, faceRef)
  }
}

function buildUnitMacroTerrainBuffers(): GeometryBuffers {
  const relief = buildPlanetMacroRelief()
  const acc: IndexedMeshAccumulator = { positions: [], colors: [], indices: [] }

  for (const mtn of relief.mountains) {
    appendMountainGeometry(acc, mtn, 0.9985)
  }
  for (const lake of relief.lakes) {
    appendLakeGeometry(acc, lake, 1.00045, 0.9992)
  }
  for (const river of relief.rivers) {
    appendRiverGeometry(acc, river, 1.000045, 0.9992)
  }
  for (const halo of relief.halos) {
    appendSanctuaryHaloGeometry(acc, halo, 1.000035)
  }
  for (const tree of relief.forests) {
    appendTreeGeometry(acc, tree, 0.9988)
  }

  return {
    positions: new Float32Array(acc.positions),
    colors: new Float32Array(acc.colors),
    indices: new Uint32Array(acc.indices),
  }
}

function buildUnitCityDetailBuffers(): GeometryBuffers {
  const env = buildCityMicroEnvironment()
  const acc: IndexedMeshAccumulator = { positions: [], colors: [], indices: [] }

  for (const lake of env.lakes) {
    appendLakeGeometry(acc, lake, 1.000028, 0.99993)
  }
  for (const building of env.buildings) {
    appendBuildingGeometry(acc, building, 0.99995)
  }
  for (const tree of env.trees) {
    appendTreeGeometry(acc, tree, 0.99995)
  }

  return {
    positions: new Float32Array(acc.positions),
    colors: new Float32Array(acc.colors),
    indices: new Uint32Array(acc.indices),
  }
}

function updateCityDetailVisibility(
  cityDetailsMesh: THREE.Mesh,
  distance: number,
  planetRadius: number,
): void {
  const normalizedDistance = distance / Math.max(1e-6, planetRadius)
  const reveal = computeCityDetailReveal(normalizedDistance)
  cityDetailsMesh.visible = reveal > 0
  if (reveal > 0) {
    const scale = CITY_TUCKED_SCALE + (1 - CITY_TUCKED_SCALE) * reveal
    cityDetailsMesh.scale.setScalar(scale)
  }
}

function buildSceneObjects(planetRadius: number): {
  scene: THREE.Scene
  cityDetailsMesh: THREE.Mesh
  disposables: Array<{ dispose(): void }>
} {
  const scene = new THREE.Scene()
  scene.background = new THREE.Color(BACKGROUND_COLOR)

  const oceanGeo = new THREE.IcosahedronGeometry(planetRadius * OCEAN_RADIUS_RATIO, 4)
  const oceanMat = new THREE.MeshStandardMaterial({
    color: 0x1b5e7c,
    flatShading: true,
    roughness: 0.6,
    metalness: 0.12,
  })
  const oceanMesh = new THREE.Mesh(oceanGeo, oceanMat)
  oceanMesh.name = 'planet-water'
  scene.add(oceanMesh)

  cachedUnitContinents ??= buildUnitContinentsBuffers()
  const continentsGeo = buffersToGeometry(cachedUnitContinents, planetRadius)
  const continentsMat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    flatShading: true,
    roughness: 0.82,
    metalness: 0.04,
  })
  const continentsMesh = new THREE.Mesh(continentsGeo, continentsMat)
  continentsMesh.name = 'planet-continents'
  scene.add(continentsMesh)

  cachedUnitMacroTerrain ??= buildUnitMacroTerrainBuffers()
  const terrainGeo = buffersToGeometry(cachedUnitMacroTerrain, planetRadius)
  const terrainMat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    flatShading: true,
    roughness: 0.72,
    metalness: 0.06,
    polygonOffset: true,
    polygonOffsetFactor: -1,
    polygonOffsetUnits: -1,
  })
  const terrainMesh = new THREE.Mesh(terrainGeo, terrainMat)
  terrainMesh.name = 'planet-terrain'
  scene.add(terrainMesh)

  cachedUnitCityDetails ??= buildUnitCityDetailBuffers()
  const cityDetailsGeo = buffersToGeometry(cachedUnitCityDetails, planetRadius)
  const cityDetailsMat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    flatShading: true,
    roughness: 0.7,
    metalness: 0.1,
  })
  const cityDetailsMesh = new THREE.Mesh(cityDetailsGeo, cityDetailsMat)
  cityDetailsMesh.name = 'planet-city-details'
  cityDetailsMesh.visible = false
  scene.add(cityDetailsMesh)

  const stars = createStarfield(320, 8, 18)
  stars.name = 'planet-stars'
  scene.add(stars)

  const ambient = new THREE.HemisphereLight(0xf3e8dc, 0x162936, 0.95)
  const keyLight = new THREE.DirectionalLight(0xfff5e6, 1.15)
  keyLight.position.set(4, 3, 5)
  const rimLight = new THREE.DirectionalLight(0x81e6d9, 0.45)
  rimLight.position.set(-4, -2, -3)
  scene.add(ambient, keyLight, rimLight)

  return {
    scene,
    cityDetailsMesh,
    disposables: [
      oceanGeo,
      oceanMat,
      continentsGeo,
      continentsMat,
      terrainGeo,
      terrainMat,
      cityDetailsGeo,
      cityDetailsMat,
      stars.geometry,
      stars.material as THREE.Material,
    ],
  }
}

function advanceCameraFlyTo(
  camera: THREE.PerspectiveCamera,
  flyTarget: THREE.Vector3,
  planetRadius: number,
  maxDistance: number,
  deltaSeconds: number,
): THREE.Vector3 | null {
  const alpha = 1 - Math.exp(-6 * Math.max(0.001, deltaSeconds))
  const currentDist = camera.position.length()
  const targetDist = flyTarget.length()
  scratchFromDir.copy(camera.position).normalize()
  scratchToDir.copy(flyTarget).normalize()
  scratchFullQuat.setFromUnitVectors(scratchFromDir, scratchToDir)
  scratchStepQuat.identity().slerp(scratchFullQuat, alpha)
  const nextDir = scratchFromDir.applyQuaternion(scratchStepQuat).normalize()

  const remainingDot = Math.min(1, Math.max(-1, nextDir.dot(scratchToDir)))
  const remainingAngle = Math.acos(remainingDot)
  const hopTargetDist = Math.max(
    targetDist,
    Math.min(maxDistance, planetRadius + remainingAngle * 0.35),
  )
  const nextDist = THREE.MathUtils.lerp(currentDist, hopTargetDist, alpha)
  camera.position.copy(nextDir.multiplyScalar(nextDist))

  const snapTolerance = Math.max(1e-5, Math.abs(targetDist - planetRadius) * 0.004)
  if (camera.position.distanceTo(flyTarget) < snapTolerance) {
    camera.position.copy(flyTarget)
    return null
  }
  return flyTarget
}

function updateDynamicCameraAndControls(
  camera: THREE.PerspectiveCamera,
  controls: OrbitControls,
  planetRadius: number,
): number {
  const dist = camera.position.length()
  const altitude = Math.max(0.0001, dist - planetRadius)

  const desiredNear = Math.max(0.00005, Math.min(0.2, altitude * 0.25))
  if (Math.abs(camera.near - desiredNear) / camera.near > 0.05) {
    camera.near = desiredNear
    camera.updateProjectionMatrix()
  }

  controls.rotateSpeed = Math.min(1.0, Math.max(0.0003, (altitude / planetRadius) * 0.45))
  controls.zoomSpeed = Math.min(1.2, Math.max(0.0004, (2.5 * altitude) / Math.max(planetRadius, dist)))
  return dist
}

/**
 * Create and mount the Three.js stylized Earth-like low-poly planet scene
 * (watertight continents, ocean, mountains, lakes, forests, winding 3D rivers,
 * and dense recognizable 3D city architecture for Moscow, Minsk, and Rome).
 */
export function createPlanetScene(
  container: HTMLElement,
  options: PlanetSceneOptions = {},
): PlanetSceneController {
  const planetRadius = options.planetRadius ?? DEFAULT_PLANET_RADIUS
  const minDistance = options.minDistance ?? DEFAULT_MIN_DISTANCE
  const maxDistance = options.maxDistance ?? DEFAULT_MAX_DISTANCE
  const initialDistance = options.initialDistance ?? DEFAULT_INITIAL_DISTANCE
  const initialCenter = options.initialCenter ?? { lat: 0, lon: 0 }

  const width = container.clientWidth || 1
  const height = container.clientHeight || 1
  let viewportWidth = width
  let viewportHeight = height

  const { scene, cityDetailsMesh, disposables } = buildSceneObjects(planetRadius)
  const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 50)
  const startVec = latLonToCartesian(initialCenter.lat, initialCenter.lon, initialDistance)
  camera.position.set(startVec.x, startVec.y, startVec.z)
  camera.lookAt(0, 0, 0)
  camera.updateMatrixWorld()

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
  renderer.setSize(width, height)
  renderer.setClearColor(BACKGROUND_COLOR, 1)
  container.appendChild(renderer.domElement)

  const controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true
  controls.dampingFactor = 0.08
  controls.enablePan = false
  controls.minDistance = minDistance
  controls.maxDistance = maxDistance
  const startDist = updateDynamicCameraAndControls(camera, controls, planetRadius)
  updateCityDetailVisibility(cityDetailsMesh, startDist, planetRadius)

  let flyTarget: THREE.Vector3 | null = null
  let isDirty = true
  const lastRenderedPos = new THREE.Vector3(Infinity, Infinity, Infinity)

  const cancelFlyTo = (): void => {
    flyTarget = null
  }
  const markDirty = (): void => {
    isDirty = true
  }
  controls.addEventListener('start', cancelFlyTo)
  controls.addEventListener('change', markDirty)

  let rafId: number | null = null
  let lastTimestamp: number | null = null
  let disposed = false

  const step = (deltaSeconds = 1 / 60): void => {
    if (disposed) return
    if (flyTarget) {
      flyTarget = advanceCameraFlyTo(camera, flyTarget, planetRadius, maxDistance, deltaSeconds)
      isDirty = true
    }
    camera.lookAt(0, 0, 0)
    const controlsChanged = Boolean(controls.update())
    const cameraMoved = camera.position.distanceToSquared(lastRenderedPos) > 1e-14

    if (!isDirty && !controlsChanged && !cameraMoved) {
      return
    }

    isDirty = false
    lastRenderedPos.copy(camera.position)
    const currentDist = updateDynamicCameraAndControls(camera, controls, planetRadius)
    updateCityDetailVisibility(cityDetailsMesh, currentDist, planetRadius)
    camera.updateMatrixWorld()
    renderer.render(scene, camera)
    options.onFrame?.(currentDist)
  }

  const loop = (timestamp: number): void => {
    if (disposed) return
    const deltaSeconds =
      lastTimestamp === null
        ? 1 / 60
        : Math.min(0.1, Math.max(0.001, (timestamp - lastTimestamp) / 1000))
    lastTimestamp = timestamp
    step(deltaSeconds)
    rafId = window.requestAnimationFrame(loop)
  }

  if (options.autoStart !== false) {
    rafId = window.requestAnimationFrame(loop)
  }

  return {
    flyTo(lat, lon, targetDistance) {
      const clampedDist = Math.min(maxDistance, Math.max(minDistance, targetDistance))
      const dest = latLonToCartesian(lat, lon, clampedDist)
      flyTarget = new THREE.Vector3(dest.x, dest.y, dest.z)
      isDirty = true
    },
    projectClusters(clusters) {
      camera.updateMatrixWorld()
      const horizonDotThreshold = planetRadius * planetRadius
      return clusters.map((cluster) => {
        const pos = latLonToCartesian(cluster.centroid.lat, cluster.centroid.lon, planetRadius)
        scratchWorldVec.set(pos.x, pos.y, pos.z)
        const facingCamera = scratchWorldVec.dot(camera.position) > horizonDotThreshold
        const ndc = scratchWorldVec.project(camera)
        const inDepthRange = ndc.z >= -1 && ndc.z <= 1
        return {
          cluster,
          x: (ndc.x * 0.5 + 0.5) * viewportWidth,
          y: (-ndc.y * 0.5 + 0.5) * viewportHeight,
          visible: facingCamera && inDepthRange,
        }
      })
    },
    getCameraDistance() {
      return camera.position.length()
    },
    getCameraGeoPoint() {
      const len = Math.max(1e-9, camera.position.length())
      const clampedY = Math.min(1, Math.max(-1, camera.position.y / len))
      return {
        lat: Math.asin(clampedY) * RAD_TO_DEG,
        lon: Math.atan2(camera.position.x, camera.position.z) * RAD_TO_DEG,
      }
    },
    resize(nextWidth, nextHeight) {
      if (disposed) return
      viewportWidth = Math.max(1, nextWidth ?? (container.clientWidth || 1))
      viewportHeight = Math.max(1, nextHeight ?? (container.clientHeight || 1))
      camera.aspect = viewportWidth / viewportHeight
      camera.updateProjectionMatrix()
      renderer.setSize(viewportWidth, viewportHeight)
      isDirty = true
    },
    step,
    dispose() {
      if (disposed) return
      disposed = true
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId)
      }
      controls.removeEventListener('start', cancelFlyTo)
      controls.removeEventListener('change', markDirty)
      controls.dispose()
      for (const item of disposables) {
        item.dispose()
      }
      renderer.dispose()
      renderer.domElement.remove()
    },
  }
}
