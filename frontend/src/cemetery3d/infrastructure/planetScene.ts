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
  type TreeFeature,
  type TreeShade,
} from '../domain/environment'
import type { GeoPoint, PlanetCluster } from '../domain/types'

export interface PlanetSceneOptions {
  readonly planetRadius?: number
  readonly initialDistance?: number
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
const OCEAN_RADIUS_RATIO = 0.995
const SKIRT_RADIUS_RATIO = 0.992
const MAX_TRIANGLE_EDGE_DEG = 3.5
const CITY_PATCH_EDGE_DEG = 0.3
const CITY_PATCH_RADIUS_DEG = 0.45
const CITY_TUCKED_SCALE = 0.9989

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

function isSmallTriangleNearAnyCity(
  a: GeoPoint,
  b: GeoPoint,
  c: GeoPoint,
  maxEdge: number,
): boolean {
  const cLat = (a.lat + b.lat + c.lat) / 3
  const cLon = (a.lon + b.lon + c.lon) / 3
  const reach = CITY_PATCH_RADIUS_DEG + maxEdge * 0.65
  const reachSq = reach * reach

  for (let i = 0; i < CITY_CENTERS.length; i++) {
    const dLat = CITY_CENTERS[i].lat - cLat
    const dLon = CITY_CENTERS[i].lon - cLon
    if (dLat * dLat + dLon * dLon <= reachSq) {
      return true
    }
  }
  return false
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

function subdivideTriangle2D(
  a: GeoPoint,
  b: GeoPoint,
  c: GeoPoint,
  out: Array<readonly [GeoPoint, GeoPoint, GeoPoint]>,
  depth = 0,
): void {
  const ab = Math.hypot(b.lon - a.lon, b.lat - a.lat)
  const bc = Math.hypot(c.lon - b.lon, c.lat - b.lat)
  const ca = Math.hypot(a.lon - c.lon, a.lat - c.lat)
  const maxEdge = Math.max(ab, bc, ca)
  const nearCity = isSmallTriangleNearAnyCity(a, b, c, maxEdge)
  const edgeLimit = nearCity ? CITY_PATCH_EDGE_DEG : MAX_TRIANGLE_EDGE_DEG
  const maxDepth = nearCity ? 9 : 7

  if (maxEdge <= edgeLimit || depth >= maxDepth) {
    out.push([a, b, c])
    return
  }

  if (ab >= bc && ab >= ca) {
    const mid: GeoPoint = { lat: (a.lat + b.lat) * 0.5, lon: (a.lon + b.lon) * 0.5 }
    subdivideTriangle2D(a, mid, c, out, depth + 1)
    subdivideTriangle2D(mid, b, c, out, depth + 1)
  } else if (bc >= ab && bc >= ca) {
    const mid: GeoPoint = { lat: (b.lat + c.lat) * 0.5, lon: (b.lon + c.lon) * 0.5 }
    subdivideTriangle2D(a, b, mid, out, depth + 1)
    subdivideTriangle2D(a, mid, c, out, depth + 1)
  } else {
    const mid: GeoPoint = { lat: (c.lat + a.lat) * 0.5, lon: (c.lon + a.lon) * 0.5 }
    subdivideTriangle2D(a, b, mid, out, depth + 1)
    subdivideTriangle2D(mid, b, c, out, depth + 1)
  }
}

function landColorForLatitude(lat: number, kind: LandmassKind, isCoastSkirt: boolean): THREE.Color {
  if (kind === 'ice') {
    return new THREE.Color(isCoastSkirt ? 0xa9c3c8 : 0xdbe9ea)
  }
  if (isCoastSkirt) {
    return new THREE.Color(0x41745c)
  }

  const absLat = Math.abs(lat)
  if (absLat > 62) {
    return new THREE.Color(0x96bfa3)
  }
  if (absLat > 36) {
    return new THREE.Color(0x6eb68b)
  }
  if (absLat > 16) {
    return new THREE.Color(0x7eb884)
  }
  return new THREE.Color(0x5aa87d)
}

function pushOutwardSphericalTriangle(
  positions: number[],
  colors: number[],
  p0: THREE.Vector3,
  p1: THREE.Vector3,
  p2: THREE.Vector3,
  outwardRef: THREE.Vector3,
  color: THREE.Color,
): void {
  scratchEdge1.subVectors(p1, p0)
  scratchEdge2.subVectors(p2, p0)
  scratchNormal.crossVectors(scratchEdge1, scratchEdge2)

  const [v1, v2] = scratchNormal.dot(outwardRef) >= 0 ? [p1, p2] : [p2, p1]
  positions.push(p0.x, p0.y, p0.z, v1.x, v1.y, v1.z, v2.x, v2.y, v2.z)
  colors.push(
    color.r,
    color.g,
    color.b,
    color.r,
    color.g,
    color.b,
    color.r,
    color.g,
    color.b,
  )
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

function buildUnitContinentsBuffers(
  polygons: readonly ContinentPolygon[] = CONTINENT_POLYGONS,
): GeometryBuffers {
  const positions: number[] = []
  const colors: number[] = []

  for (const poly of polygons) {
    const ccwRing = ensureCounterClockwiseRing(poly.ring)
    const contour2d = ccwRing.map((pt) => new THREE.Vector2(pt.lon, pt.lat))
    const indices = THREE.ShapeUtils.triangulateShape(contour2d, [])

    const subdivided: Array<readonly [GeoPoint, GeoPoint, GeoPoint]> = []
    for (const [i0, i1, i2] of indices) {
      subdivideTriangle2D(ccwRing[i0], ccwRing[i1], ccwRing[i2], subdivided)
    }

    for (const [a, b, c] of subdivided) {
      const va = latLonToCartesian(a.lat, a.lon, 1)
      const vb = latLonToCartesian(b.lat, b.lon, 1)
      const vc = latLonToCartesian(c.lat, c.lon, 1)
      const p0 = new THREE.Vector3(va.x, va.y, va.z)
      const p1 = new THREE.Vector3(vb.x, vb.y, vb.z)
      const p2 = new THREE.Vector3(vc.x, vc.y, vc.z)
      const meanLat = (a.lat + b.lat + c.lat) / 3
      const color = landColorForLatitude(meanLat, poly.kind, false)
      pushOutwardSphericalTriangle(positions, colors, p0, p1, p2, p0, color)
    }

    const n = ccwRing.length
    for (let i = 0; i < n; i++) {
      const start = ccwRing[i]
      const end = ccwRing[(i + 1) % n]
      const edgeLen = Math.hypot(end.lon - start.lon, end.lat - start.lat)
      const nearCity = isSmallTriangleNearAnyCity(start, end, start, edgeLen)
      const stepDeg = nearCity ? CITY_PATCH_EDGE_DEG : MAX_TRIANGLE_EDGE_DEG
      const steps = Math.max(1, Math.ceil(edgeLen / stepDeg))
      const skirtColor = landColorForLatitude((start.lat + end.lat) * 0.5, poly.kind, true)

      for (let s = 0; s < steps; s++) {
        const t0 = s / steps
        const t1 = (s + 1) / steps
        const g0: GeoPoint = {
          lat: start.lat + (end.lat - start.lat) * t0,
          lon: start.lon + (end.lon - start.lon) * t0,
        }
        const g1: GeoPoint = {
          lat: start.lat + (end.lat - start.lat) * t1,
          lon: start.lon + (end.lon - start.lon) * t1,
        }

        const t0Vec = latLonToCartesian(g0.lat, g0.lon, 1)
        const t1Vec = latLonToCartesian(g1.lat, g1.lon, 1)
        const b0Vec = latLonToCartesian(g0.lat, g0.lon, SKIRT_RADIUS_RATIO)
        const b1Vec = latLonToCartesian(g1.lat, g1.lon, SKIRT_RADIUS_RATIO)

        const top0 = new THREE.Vector3(t0Vec.x, t0Vec.y, t0Vec.z)
        const top1 = new THREE.Vector3(t1Vec.x, t1Vec.y, t1Vec.z)
        const bot0 = new THREE.Vector3(b0Vec.x, b0Vec.y, b0Vec.z)
        const bot1 = new THREE.Vector3(b1Vec.x, b1Vec.y, b1Vec.z)

        const inward = new THREE.Vector3().subVectors(bot0, top0)
        const along = new THREE.Vector3().subVectors(top1, top0)
        const oceanNormal = new THREE.Vector3().crossVectors(inward, along)
        if (oceanNormal.lengthSq() > 1e-16) {
          pushOutwardSphericalTriangle(positions, colors, top0, bot0, top1, oceanNormal, skirtColor)
          pushOutwardSphericalTriangle(positions, colors, top1, bot0, bot1, oceanNormal, skirtColor)
        }
      }
    }
  }

  return {
    positions: new Float32Array(positions),
    colors: new Float32Array(colors),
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
const TREE_COLORS: Record<TreeShade, THREE.Color> = {
  deep: new THREE.Color(0x2d6d51),
  pine: new THREE.Color(0x3a7f5d),
  lush: new THREE.Color(0x4b9468),
}
const BUILDING_COLORS: Record<BuildingPalette, { readonly wall: THREE.Color; readonly roof: THREE.Color }> = {
  stone: { wall: new THREE.Color(0xb6aca0), roof: new THREE.Color(0xdcd2c5) },
  slate: { wall: new THREE.Color(0x68808f), roof: new THREE.Color(0x8fa8b7) },
  terracotta: { wall: new THREE.Color(0xb97e6b), roof: new THREE.Color(0xe1a592) },
  glass: { wall: new THREE.Color(0x649c98), roof: new THREE.Color(0x8ec8c3) },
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
  const roofRadius = 1 + building.heightRatio

  const localCorners: ReadonlyArray<readonly [number, number]> = [
    [-hw, -hd],
    [hw, -hd],
    [hw, hd],
    [-hw, hd],
  ]

  const basePts: THREE.Vector3[] = []
  const roofPts: THREE.Vector3[] = []
  for (const [lx, ly] of localCorners) {
    const eastRad = lx * cosR - ly * sinR
    const northRad = lx * sinR + ly * cosR
    basePts.push(tangentOffsetOnSphere(basis, eastRad, northRad, baseRadius))
    roofPts.push(tangentOffsetOnSphere(basis, eastRad, northRad, roofRadius))
  }

  const { wall, roof } = BUILDING_COLORS[building.palette]
  // Share the 8 wall corner vertices across all 4 walls (flatShading computes crisp per-face normals via dFdx/dFdy)
  const wallBaseIdx = basePts.map((v) => addIndexedVertex(acc, v, wall))
  const wallTopIdx = roofPts.map((v) => addIndexedVertex(acc, v, wall))
  const roofIdx = roofPts.map((v) => addIndexedVertex(acc, v, roof))
  const centerRoof = basis.up.clone().multiplyScalar(roofRadius)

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

  if (building.kind === 'tower') {
    const spireApex = basis.up.clone().multiplyScalar(1 + building.heightRatio * 1.24)
    const apexIdx = addIndexedVertex(acc, spireApex, roof)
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
        spireApex,
        crownRef,
      )
    }
  } else {
    addOrientedIndexedTriangle(
      acc,
      roofIdx[0],
      roofIdx[1],
      roofIdx[2],
      roofPts[0],
      roofPts[1],
      roofPts[2],
      basis.up,
    )
    addOrientedIndexedTriangle(
      acc,
      roofIdx[0],
      roofIdx[2],
      roofIdx[3],
      roofPts[0],
      roofPts[2],
      roofPts[3],
      basis.up,
    )
  }
}

function buildUnitMacroTerrainBuffers(): GeometryBuffers {
  const relief = buildPlanetMacroRelief()
  const acc: IndexedMeshAccumulator = { positions: [], colors: [], indices: [] }

  for (const mtn of relief.mountains) {
    appendMountainGeometry(acc, mtn, 0.9985)
  }
  for (const lake of relief.lakes) {
    appendLakeGeometry(acc, lake, 1.00065, 0.9992)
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
    appendLakeGeometry(acc, lake, 1.000022, 0.99994)
  }
  for (const hill of env.hills) {
    appendMountainGeometry(acc, hill, 0.99992)
  }
  for (const building of env.buildings) {
    appendBuildingGeometry(acc, building, 0.99994)
  }
  for (const tree of env.trees) {
    appendTreeGeometry(acc, tree, 0.99994)
  }

  return {
    positions: new Float32Array(acc.positions),
    colors: new Float32Array(acc.colors),
    indices: new Uint32Array(acc.indices),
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
    roughness: 0.78,
    metalness: 0.05,
  })
  const terrainMesh = new THREE.Mesh(terrainGeo, terrainMat)
  terrainMesh.name = 'planet-terrain'
  scene.add(terrainMesh)

  cachedUnitCityDetails ??= buildUnitCityDetailBuffers()
  const cityDetailsGeo = buffersToGeometry(cachedUnitCityDetails, planetRadius)
  const cityDetailsMat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    flatShading: true,
    roughness: 0.72,
    metalness: 0.08,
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
 * (continents, ocean, macro mountains/lakes/forests, and close-zoom city architecture).
 */
export function createPlanetScene(
  container: HTMLElement,
  options: PlanetSceneOptions = {},
): PlanetSceneController {
  const planetRadius = options.planetRadius ?? DEFAULT_PLANET_RADIUS
  const minDistance = options.minDistance ?? DEFAULT_MIN_DISTANCE
  const maxDistance = options.maxDistance ?? DEFAULT_MAX_DISTANCE
  const initialDistance = options.initialDistance ?? DEFAULT_INITIAL_DISTANCE

  const width = container.clientWidth || 1
  const height = container.clientHeight || 1
  let viewportWidth = width
  let viewportHeight = height

  const { scene, cityDetailsMesh, disposables } = buildSceneObjects(planetRadius)
  const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 50)
  camera.position.set(0, 0, initialDistance)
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
