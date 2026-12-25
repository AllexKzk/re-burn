import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import {
  buildCemeteryLayout,
  computePlotValuationHeat,
  sampleSanctuaryElevation,
  type CemeteryLayout3D,
  type MonumentKind,
  type PlotPlacement3D,
  type StoneTone,
} from '../domain/cemeteryLayout'
import type { CemeteryPlot, PlotCoord } from '../domain/types'

export interface CemeterySceneOptions {
  readonly siteId?: string
  readonly descendFromClouds?: boolean
  readonly autoStart?: boolean
  readonly onSelectPlot?: (coord: PlotCoord) => void
  readonly onHoverPlot?: (coord: PlotCoord | null) => void
  readonly onFrame?: () => void
}

export interface ProjectedPlotAnchor extends PlotCoord {
  readonly px: number
  readonly py: number
  readonly visible: boolean
  readonly monumentKind: MonumentKind
}

export interface CemeterySceneController {
  readonly layout: CemeteryLayout3D
  setValuationState(
    plots: readonly CemeteryPlot[],
    selected: PlotCoord | null,
    hovered?: PlotCoord | null,
  ): void
  focusPlot(coord: PlotCoord | null): void
  resetCamera(): void
  projectPlots(): ProjectedPlotAnchor[]
  resize(width?: number, height?: number): void
  step(deltaSeconds?: number): void
  dispose(): void
}

interface PlotVisualNode {
  readonly placement: PlotPlacement3D
  readonly anchorWorld: THREE.Vector3
  readonly auraMesh: THREE.Mesh
  readonly auraMat: THREE.MeshStandardMaterial
  readonly beaconMesh: THREE.Mesh
  readonly hitMesh: THREE.Mesh
}

const BACKGROUND_COLOR = 0x0c1513
const REST_CAMERA_POS = new THREE.Vector3(0, 17.5, 24.5)
const CLOUD_ENTRY_CAMERA_POS = new THREE.Vector3(0, 33.0, 34.0)

const STONE_COLORS: Record<StoneTone, number> = {
  granite: 0x8f9997,
  marble: 0xd6ddd8,
  slate: 0x67797d,
  travertine: 0xc8beaa,
}

const COLOR_HEAT_LOW = new THREE.Color(0x3a7d73)
const COLOR_HEAT_MID = new THREE.Color(0x7ac797)
const COLOR_HEAT_HIGH = new THREE.Color(0xe5bd6b)
const COLOR_SELECTED = new THREE.Color(0xf6ad9e)
const COLOR_HOVERED = new THREE.Color(0x81e6d9)

function hashPhase(seedId: string): number {
  let h = 2166136261
  for (let i = 0; i < seedId.length; i++) {
    h ^= seedId.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return ((h >>> 0) % 628) / 100
}

function buildSanctuaryIslandGeometry(islandRadius: number, seedPhase: number): THREE.BufferGeometry {
  const rings = 9
  const segs = 32
  const positions: number[] = []
  const colors: number[] = []
  const indices: number[] = []

  const centerColor = new THREE.Color(0x284536)
  const rimColor = new THREE.Color(0x182b22)
  const cliffTopColor = new THREE.Color(0x2c3834)
  const cliffBotColor = new THREE.Color(0x111a18)

  // Center vertex (index 0)
  const centerY = sampleSanctuaryElevation(0, 0, seedPhase)
  positions.push(0, centerY, 0)
  colors.push(centerColor.r, centerColor.g, centerColor.b)

  for (let rIdx = 1; rIdx <= rings; rIdx++) {
    const t = rIdx / rings
    const r = islandRadius * t
    const ringCol = new THREE.Color().lerpColors(centerColor, rimColor, t * t)
    for (let s = 0; s < segs; s++) {
      const theta = (s / segs) * Math.PI * 2
      const jitter = rIdx === rings ? 1 + Math.sin(theta * 5 + seedPhase) * 0.035 : 1
      const wx = Math.cos(theta) * r * jitter
      const wz = Math.sin(theta) * r * jitter
      const wy = sampleSanctuaryElevation(wx, wz, seedPhase)
      positions.push(wx, wy, wz)
      colors.push(ringCol.r, ringCol.g, ringCol.b)
    }
  }

  // Inner fan around center
  for (let s = 0; s < segs; s++) {
    const next = (s + 1) % segs
    indices.push(0, 1 + next, 1 + s)
  }

  // Concentric turf rings
  for (let rIdx = 1; rIdx < rings; rIdx++) {
    const innerBase = 1 + (rIdx - 1) * segs
    const outerBase = 1 + rIdx * segs
    for (let s = 0; s < segs; s++) {
      const next = (s + 1) % segs
      indices.push(innerBase + s, innerBase + next, outerBase + next)
      indices.push(innerBase + s, outerBase + next, outerBase + s)
    }
  }

  // Sculpted basalt diorama cliff underside
  const outerRingOffset = 1 + (rings - 1) * segs
  const cliffTopBase = positions.length / 3
  for (let s = 0; s < segs; s++) {
    const src = (outerRingOffset + s) * 3
    positions.push(positions[src], positions[src + 1], positions[src + 2])
    colors.push(cliffTopColor.r, cliffTopColor.g, cliffTopColor.b)
  }
  const cliffBotBase = positions.length / 3
  for (let s = 0; s < segs; s++) {
    const src = (outerRingOffset + s) * 3
    positions.push(positions[src] * 0.86, -2.5, positions[src + 2] * 0.86)
    colors.push(cliffBotColor.r, cliffBotColor.g, cliffBotColor.b)
  }
  const bottomApexIdx = positions.length / 3
  positions.push(0, -3.2, 0)
  colors.push(cliffBotColor.r, cliffBotColor.g, cliffBotColor.b)

  for (let s = 0; s < segs; s++) {
    const next = (s + 1) % segs
    indices.push(cliffTopBase + s, cliffTopBase + next, cliffBotBase + next)
    indices.push(cliffTopBase + s, cliffBotBase + next, cliffBotBase + s)
    indices.push(cliffBotBase + s, cliffBotBase + next, bottomApexIdx)
  }

  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
  geo.setIndex(indices)
  geo.computeVertexNormals()
  return geo
}

function buildMonumentGroup(
  placement: PlotPlacement3D,
  stoneMat: THREE.Material,
  curbMat: THREE.Material,
  mossBedMat: THREE.Material,
  disposables: Array<{ dispose(): void }>,
): { group: THREE.Group; topHeight: number } {
  const group = new THREE.Group()
  const scale = placement.monumentScale

  // Stone grave curb + mossy bed
  const curbGeo = new THREE.BoxGeometry(1.72, 0.2, 2.15)
  const curb = new THREE.Mesh(curbGeo, curbMat)
  curb.position.y = 0.1
  group.add(curb)

  const bedGeo = new THREE.BoxGeometry(1.36, 0.24, 1.78)
  const bed = new THREE.Mesh(bedGeo, mossBedMat)
  bed.position.y = 0.12
  group.add(bed)
  disposables.push(curbGeo, bedGeo)

  let topHeight = 1.6 * scale

  if (placement.monumentKind === 'obelisk') {
    const plinthGeo = new THREE.BoxGeometry(0.84, 0.34, 0.84)
    const shaftGeo = new THREE.CylinderGeometry(0.18, 0.34, 1.95 * scale, 4)
    const tipGeo = new THREE.ConeGeometry(0.25, 0.42, 4)
    const plinth = new THREE.Mesh(plinthGeo, stoneMat)
    plinth.position.set(0, 0.32, -0.45)
    const shaft = new THREE.Mesh(shaftGeo, stoneMat)
    shaft.rotation.y = Math.PI * 0.25
    shaft.position.set(0, 0.48 + 0.975 * scale, -0.45)
    const tip = new THREE.Mesh(tipGeo, stoneMat)
    tip.rotation.y = Math.PI * 0.25
    tip.position.set(0, 0.48 + 1.95 * scale + 0.21, -0.45)
    group.add(plinth, shaft, tip)
    disposables.push(plinthGeo, shaftGeo, tipGeo)
    topHeight = 0.55 + 1.95 * scale + 0.42
  } else if (placement.monumentKind === 'monolith') {
    const slabGeo = new THREE.BoxGeometry(0.95, 1.75 * scale, 0.24)
    const slab = new THREE.Mesh(slabGeo, stoneMat)
    slab.position.set(0, 0.2 + 0.875 * scale, -0.52)
    group.add(slab)
    disposables.push(slabGeo)
    topHeight = 0.25 + 1.75 * scale
  } else if (placement.monumentKind === 'cross') {
    const baseGeo = new THREE.BoxGeometry(0.76, 0.3, 0.56)
    const vertGeo = new THREE.BoxGeometry(0.22, 1.75 * scale, 0.2)
    const armGeo = new THREE.BoxGeometry(0.88, 0.2, 0.2)
    const base = new THREE.Mesh(baseGeo, stoneMat)
    base.position.set(0, 0.3, -0.48)
    const vert = new THREE.Mesh(vertGeo, stoneMat)
    vert.position.set(0, 0.45 + 0.875 * scale, -0.48)
    const arm = new THREE.Mesh(armGeo, stoneMat)
    arm.position.set(0, 0.45 + 1.28 * scale, -0.48)
    group.add(base, vert, arm)
    disposables.push(baseGeo, vertGeo, armGeo)
    topHeight = 0.5 + 1.75 * scale
  } else if (placement.monumentKind === 'chapel') {
    const bodyGeo = new THREE.BoxGeometry(1.02, 1.35 * scale, 0.68)
    const roofGeo = new THREE.ConeGeometry(0.76, 0.62, 4)
    const body = new THREE.Mesh(bodyGeo, stoneMat)
    body.position.set(0, 0.2 + 0.675 * scale, -0.42)
    const roof = new THREE.Mesh(roofGeo, stoneMat)
    roof.rotation.y = Math.PI * 0.25
    roof.position.set(0, 0.2 + 1.35 * scale + 0.31, -0.42)
    group.add(body, roof)
    disposables.push(bodyGeo, roofGeo)
    topHeight = 0.25 + 1.35 * scale + 0.62
  } else {
    // Classic rounded memorial arch headstone
    const tabletGeo = new THREE.BoxGeometry(0.92, 1.18 * scale, 0.22)
    const crownGeo = new THREE.CylinderGeometry(0.46, 0.46, 0.22, 10)
    const tablet = new THREE.Mesh(tabletGeo, stoneMat)
    tablet.position.set(0, 0.2 + 0.59 * scale, -0.52)
    const crown = new THREE.Mesh(crownGeo, stoneMat)
    crown.rotation.x = Math.PI * 0.5
    crown.position.set(0, 0.2 + 1.18 * scale, -0.52)
    group.add(tablet, crown)
    disposables.push(tabletGeo, crownGeo)
    topHeight = 0.25 + 1.18 * scale + 0.46
  }

  return { group, topHeight }
}

/**
 * Create and mount the Stage 2 free-style 3D Cemetery scene with 25 interactive monuments,
 * dynamic valuation aura rings, trees, lanterns, wrought-iron perimeter fence, and raycast selection.
 */
export function createCemeteryScene(
  container: HTMLElement,
  options: CemeterySceneOptions = {},
): CemeterySceneController {
  const siteId = options.siteId ?? 'default-sanctuary'
  const layout = buildCemeteryLayout(siteId)
  const seedPhase = hashPhase(siteId)

  let viewportWidth = Math.max(1, container.clientWidth || 1)
  let viewportHeight = Math.max(1, container.clientHeight || 1)

  const scene = new THREE.Scene()
  scene.background = new THREE.Color(BACKGROUND_COLOR)
  scene.fog = new THREE.FogExp2(BACKGROUND_COLOR, 0.0135)

  const disposables: Array<{ dispose(): void }> = []

  // 1. Sculpted floating sanctuary island
  const islandGeo = buildSanctuaryIslandGeometry(layout.islandRadius, seedPhase)
  const islandMat = new THREE.MeshStandardMaterial({
    vertexColors: true,
    flatShading: true,
    roughness: 0.88,
    metalness: 0.04,
  })
  const islandMesh = new THREE.Mesh(islandGeo, islandMat)
  islandMesh.name = 'cemetery-island'
  scene.add(islandMesh)
  disposables.push(islandGeo, islandMat)

  // 2. Winding stone walkway pavers & central eternal-flame shrine pedestal
  const paverMat = new THREE.MeshStandardMaterial({
    color: 0x4b5954,
    flatShading: true,
    roughness: 0.85,
  })
  const paverGeo = new THREE.CylinderGeometry(1, 1.06, 0.12, 6)
  disposables.push(paverMat, paverGeo)

  for (const stone of layout.pathStones) {
    const paver = new THREE.Mesh(paverGeo, paverMat)
    paver.position.set(stone.worldX, stone.groundY + 0.04, stone.worldZ)
    paver.scale.set(stone.radiusX, 1, stone.radiusZ)
    paver.rotation.y = stone.rotationY
    scene.add(paver)
  }

  // 3. Trees (cypress, pine, willow)
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x45372d, flatShading: true, roughness: 0.9 })
  const treeMats = {
    cypress: new THREE.MeshStandardMaterial({ color: 0x26543d, flatShading: true, roughness: 0.82 }),
    pine: new THREE.MeshStandardMaterial({ color: 0x2f684c, flatShading: true, roughness: 0.82 }),
    willow: new THREE.MeshStandardMaterial({ color: 0x427a57, flatShading: true, roughness: 0.82 }),
  }
  const trunkGeo = new THREE.CylinderGeometry(0.12, 0.2, 1.0, 5)
  const coneGeo = new THREE.ConeGeometry(1, 1, 6)
  const crownGeo = new THREE.IcosahedronGeometry(1, 0)
  disposables.push(trunkMat, treeMats.cypress, treeMats.pine, treeMats.willow, trunkGeo, coneGeo, crownGeo)

  for (const tree of layout.trees) {
    const treeGroup = new THREE.Group()
    treeGroup.position.set(tree.worldX, tree.groundY, tree.worldZ)
    treeGroup.rotation.y = tree.rotationY

    const trunk = new THREE.Mesh(trunkGeo, trunkMat)
    trunk.position.y = 0.45
    treeGroup.add(trunk)

    if (tree.kind === 'cypress') {
      const spire = new THREE.Mesh(coneGeo, treeMats.cypress)
      spire.scale.set(tree.radius, tree.height, tree.radius)
      spire.position.y = 0.55 + tree.height * 0.5
      treeGroup.add(spire)
    } else if (tree.kind === 'pine') {
      const lower = new THREE.Mesh(coneGeo, treeMats.pine)
      lower.scale.set(tree.radius, tree.height * 0.62, tree.radius)
      lower.position.y = 0.65 + tree.height * 0.31
      const upper = new THREE.Mesh(coneGeo, treeMats.pine)
      upper.scale.set(tree.radius * 0.74, tree.height * 0.55, tree.radius * 0.74)
      upper.position.y = 0.65 + tree.height * 0.66
      treeGroup.add(lower, upper)
    } else {
      const canopy = new THREE.Mesh(crownGeo, treeMats.willow)
      canopy.scale.set(tree.radius, tree.height * 0.52, tree.radius)
      canopy.position.y = 0.85 + tree.height * 0.38
      treeGroup.add(canopy)
    }
    scene.add(treeGroup)
  }

  // 4. Glowing warm memorial lanterns
  const ironMat = new THREE.MeshStandardMaterial({
    color: 0x2a3330,
    flatShading: true,
    roughness: 0.55,
    metalness: 0.45,
  })
  const lampGlowMat = new THREE.MeshStandardMaterial({
    color: 0xffdf9e,
    emissive: 0xf0b85a,
    emissiveIntensity: 1.3,
    roughness: 0.25,
  })
  const lampPostGeo = new THREE.CylinderGeometry(0.06, 0.09, 1, 5)
  const lampBulbGeo = new THREE.OctahedronGeometry(0.22, 0)
  disposables.push(ironMat, lampGlowMat, lampPostGeo, lampBulbGeo)

  for (const lantern of layout.lanterns) {
    const post = new THREE.Mesh(lampPostGeo, ironMat)
    post.scale.set(1, lantern.height, 1)
    post.position.set(lantern.worldX, lantern.groundY + lantern.height * 0.5, lantern.worldZ)
    const bulb = new THREE.Mesh(lampBulbGeo, lampGlowMat)
    bulb.position.set(lantern.worldX, lantern.groundY + lantern.height + 0.14, lantern.worldZ)
    scene.add(post, bulb)
  }

  // 5. Perimeter stone & wrought-iron fence pillars
  const pillarStoneMat = new THREE.MeshStandardMaterial({
    color: 0x5d6964,
    flatShading: true,
    roughness: 0.84,
  })
  const pillarGeo = new THREE.BoxGeometry(0.52, 1.65, 0.52)
  const gatePillarGeo = new THREE.BoxGeometry(0.78, 2.75, 0.78)
  disposables.push(pillarStoneMat, pillarGeo, gatePillarGeo)

  for (const fp of layout.fencePillars) {
    const mesh = new THREE.Mesh(fp.isGatePost ? gatePillarGeo : pillarGeo, pillarStoneMat)
    const h = fp.isGatePost ? 2.75 : 1.65
    mesh.position.set(fp.worldX, fp.groundY + h * 0.5 - 0.1, fp.worldZ)
    mesh.rotation.y = fp.rotationY
    scene.add(mesh)
  }

  // 6. The 25 interactive 3D memorial plots
  const stoneMaterials: Record<StoneTone, THREE.MeshStandardMaterial> = {
    granite: new THREE.MeshStandardMaterial({ color: STONE_COLORS.granite, flatShading: true, roughness: 0.76 }),
    marble: new THREE.MeshStandardMaterial({ color: STONE_COLORS.marble, flatShading: true, roughness: 0.68 }),
    slate: new THREE.MeshStandardMaterial({ color: STONE_COLORS.slate, flatShading: true, roughness: 0.78 }),
    travertine: new THREE.MeshStandardMaterial({ color: STONE_COLORS.travertine, flatShading: true, roughness: 0.74 }),
  }
  const curbMat = new THREE.MeshStandardMaterial({ color: 0x52615b, flatShading: true, roughness: 0.84 })
  const mossBedMat = new THREE.MeshStandardMaterial({ color: 0x2f533f, flatShading: true, roughness: 0.9 })
  const beaconMat = new THREE.MeshStandardMaterial({
    color: 0xfbe3b5,
    emissive: 0xf6ad9e,
    emissiveIntensity: 1.1,
    flatShading: true,
    roughness: 0.25,
  })
  const auraGeo = new THREE.CylinderGeometry(1.32, 1.44, 0.14, 8)
  const beaconGeo = new THREE.OctahedronGeometry(0.24, 0)
  const hitGeo = new THREE.BoxGeometry(2.15, 3.2, 2.55)
  const hitMat = new THREE.MeshBasicMaterial({ visible: false })
  disposables.push(
    stoneMaterials.granite,
    stoneMaterials.marble,
    stoneMaterials.slate,
    stoneMaterials.travertine,
    curbMat,
    mossBedMat,
    beaconMat,
    auraGeo,
    beaconGeo,
    hitGeo,
    hitMat,
  )

  const plotNodes: PlotVisualNode[] = []
  const hitMeshes: THREE.Mesh[] = []

  for (const placement of layout.plots) {
    const plotRoot = new THREE.Group()
    plotRoot.position.set(placement.worldX, placement.groundY, placement.worldZ)
    plotRoot.rotation.y = placement.rotationY

    const auraMat = new THREE.MeshStandardMaterial({
      color: COLOR_HEAT_LOW.clone(),
      emissive: COLOR_HEAT_LOW.clone(),
      emissiveIntensity: 0.35,
      flatShading: true,
      roughness: 0.45,
      metalness: 0.15,
    })
    disposables.push(auraMat)

    const auraMesh = new THREE.Mesh(auraGeo, auraMat)
    auraMesh.position.y = 0.05
    plotRoot.add(auraMesh)

    const { group: monumentGroup, topHeight } = buildMonumentGroup(
      placement,
      stoneMaterials[placement.stoneTone],
      curbMat,
      mossBedMat,
      disposables,
    )
    plotRoot.add(monumentGroup)

    const beaconMesh = new THREE.Mesh(beaconGeo, beaconMat)
    beaconMesh.position.set(0, topHeight + 0.45, -0.45)
    beaconMesh.visible = false
    plotRoot.add(beaconMesh)

    const hitMesh = new THREE.Mesh(hitGeo, hitMat)
    hitMesh.position.y = 1.35
    hitMesh.userData.plotCoord = { x: placement.x, y: placement.y } satisfies PlotCoord
    plotRoot.add(hitMesh)
    hitMeshes.push(hitMesh)

    scene.add(plotRoot)

    plotNodes.push({
      placement,
      anchorWorld: new THREE.Vector3(
        placement.worldX,
        placement.groundY + topHeight + 0.55,
        placement.worldZ,
      ),
      auraMesh,
      auraMat,
      beaconMesh,
      hitMesh,
    })
  }

  // 7. Atmospheric twilight lighting
  const hemiLight = new THREE.HemisphereLight(0xdcebe4, 0x15221d, 0.95)
  const moonLight = new THREE.DirectionalLight(0xf5ead6, 1.15)
  moonLight.position.set(16, 26, 18)
  const rimLight = new THREE.DirectionalLight(0x81e6d9, 0.48)
  rimLight.position.set(-18, 12, -16)
  const shrineWarmLight = new THREE.PointLight(0xf3ba6d, 18, 26, 1.4)
  shrineWarmLight.position.set(0, 3.8, 0)
  scene.add(hemiLight, moonLight, rimLight, shrineWarmLight)

  // 8. Camera, Renderer & Controls
  const camera = new THREE.PerspectiveCamera(42, viewportWidth / viewportHeight, 0.2, 140)
  const startPos = options.descendFromClouds ? CLOUD_ENTRY_CAMERA_POS : REST_CAMERA_POS
  camera.position.copy(startPos)
  camera.lookAt(0, 0.4, 0)
  camera.updateMatrixWorld()

  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
  renderer.setSize(viewportWidth, viewportHeight)
  renderer.setClearColor(BACKGROUND_COLOR, 1)
  container.appendChild(renderer.domElement)

  const controls = new OrbitControls(camera, renderer.domElement)
  controls.enableDamping = true
  controls.dampingFactor = 0.08
  controls.enablePan = true
  controls.screenSpacePanning = false
  controls.minDistance = 8
  controls.maxDistance = 46
  controls.maxPolarAngle = Math.PI * 0.46
  controls.target.set(0, 0.4, 0)

  let glideCameraTo: THREE.Vector3 | null = options.descendFromClouds ? REST_CAMERA_POS.clone() : null
  let glideTargetTo: THREE.Vector3 | null = null
  let isDirty = true

  const cancelCameraGlide = (): void => {
    glideCameraTo = null
    glideTargetTo = null
  }
  const markDirty = (): void => {
    isDirty = true
  }
  controls.addEventListener('start', cancelCameraGlide)
  controls.addEventListener('change', markDirty)

  // 9. Raycasting for 3D monument hover & click selection
  const raycaster = new THREE.Raycaster()
  const pointerNdc = new THREE.Vector2()
  let downClientX = 0
  let downClientY = 0
  let hoveredKey = ''

  const pickPlotAtClientPos = (clientX: number, clientY: number): PlotCoord | null => {
    const rect = renderer.domElement.getBoundingClientRect()
    const w = rect.width || viewportWidth
    const h = rect.height || viewportHeight
    if (w <= 0 || h <= 0) return null
    pointerNdc.x = ((clientX - rect.left) / w) * 2 - 1
    pointerNdc.y = -((clientY - rect.top) / h) * 2 + 1
    raycaster.setFromCamera(pointerNdc, camera)
    const hits = raycaster.intersectObjects(hitMeshes, false)
    if (hits.length === 0) return null
    return (hits[0].object.userData.plotCoord as PlotCoord | undefined) ?? null
  }

  const onPointerDown = (ev: PointerEvent): void => {
    downClientX = ev.clientX
    downClientY = ev.clientY
  }

  const onPointerMove = (ev: PointerEvent): void => {
    const picked = pickPlotAtClientPos(ev.clientX, ev.clientY)
    const nextKey = picked ? `${picked.x}:${picked.y}` : ''
    if (nextKey !== hoveredKey) {
      hoveredKey = nextKey
      renderer.domElement.style.cursor = picked ? 'pointer' : 'grab'
      options.onHoverPlot?.(picked)
    }
  }

  const onPointerUp = (ev: PointerEvent): void => {
    if (Math.hypot(ev.clientX - downClientX, ev.clientY - downClientY) > 6) {
      return
    }
    const picked = pickPlotAtClientPos(ev.clientX, ev.clientY)
    if (picked) {
      options.onSelectPlot?.(picked)
    }
  }

  renderer.domElement.addEventListener('pointerdown', onPointerDown)
  renderer.domElement.addEventListener('pointermove', onPointerMove)
  renderer.domElement.addEventListener('pointerup', onPointerUp)

  let latestPlots: readonly CemeteryPlot[] = []
  let latestSelected: PlotCoord | null = null
  let latestHovered: PlotCoord | null = null

  const applyValuationVisuals = (): void => {
    const priceByKey = new Map<string, number>()
    const allPrices: number[] = []
    for (const p of latestPlots) {
      priceByKey.set(`${p.x}:${p.y}`, p.price)
      allPrices.push(p.price)
    }

    const tempCol = new THREE.Color()
    for (const node of plotNodes) {
      const { x, y } = node.placement
      const price = priceByKey.get(`${x}:${y}`) ?? 1
      const heat = computePlotValuationHeat(price, allPrices)
      const isSelected = latestSelected?.x === x && latestSelected?.y === y
      const isHovered = latestHovered?.x === x && latestHovered?.y === y

      if (heat <= 0.5) {
        tempCol.lerpColors(COLOR_HEAT_LOW, COLOR_HEAT_MID, heat * 2)
      } else {
        tempCol.lerpColors(COLOR_HEAT_MID, COLOR_HEAT_HIGH, (heat - 0.5) * 2)
      }

      if (isSelected) {
        node.auraMat.color.copy(COLOR_SELECTED)
        node.auraMat.emissive.copy(COLOR_SELECTED)
        node.auraMat.emissiveIntensity = 0.85
        node.auraMesh.scale.set(1.12, 1.55 + heat * 0.9, 1.12)
      } else if (isHovered) {
        node.auraMat.color.copy(COLOR_HOVERED)
        node.auraMat.emissive.copy(COLOR_HOVERED)
        node.auraMat.emissiveIntensity = 0.65
        node.auraMesh.scale.set(1.06, 1.25 + heat * 0.8, 1.06)
      } else {
        node.auraMat.color.copy(tempCol)
        node.auraMat.emissive.copy(tempCol)
        node.auraMat.emissiveIntensity = 0.28 + heat * 0.52
        node.auraMesh.scale.set(1, 1 + heat * 1.1, 1)
      }

      node.beaconMesh.visible = isSelected
    }
    isDirty = true
  }

  let rafId: number | null = null
  let lastTimestamp: number | null = null
  let disposed = false
  const lastCamPos = new THREE.Vector3(Infinity, Infinity, Infinity)
  const lastTargetPos = new THREE.Vector3(Infinity, Infinity, Infinity)
  const scratchProj = new THREE.Vector3()

  const step = (deltaSeconds = 1 / 60): void => {
    if (disposed) return
    const alpha = 1 - Math.exp(-5.5 * Math.max(0.001, deltaSeconds))

    if (glideCameraTo) {
      camera.position.lerp(glideCameraTo, alpha)
      if (camera.position.distanceTo(glideCameraTo) < 0.03) {
        camera.position.copy(glideCameraTo)
        glideCameraTo = null
      }
      isDirty = true
    }

    if (glideTargetTo) {
      controls.target.lerp(glideTargetTo, alpha)
      if (controls.target.distanceTo(glideTargetTo) < 0.02) {
        controls.target.copy(glideTargetTo)
        glideTargetTo = null
      }
      isDirty = true
    }

    const controlsChanged = Boolean(controls.update())
    const camMoved =
      camera.position.distanceToSquared(lastCamPos) > 1e-10 ||
      controls.target.distanceToSquared(lastTargetPos) > 1e-10

    if (!isDirty && !controlsChanged && !camMoved) {
      return
    }

    isDirty = false
    lastCamPos.copy(camera.position)
    lastTargetPos.copy(controls.target)
    camera.updateMatrixWorld()
    renderer.render(scene, camera)
    options.onFrame?.()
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
    layout,
    setValuationState(plots, selected, hovered = null) {
      latestPlots = plots
      latestSelected = selected
      latestHovered = hovered
      applyValuationVisuals()
    },
    focusPlot(coord) {
      if (!coord) {
        glideTargetTo = new THREE.Vector3(0, 0.4, 0)
        isDirty = true
        return
      }
      const found = plotNodes.find(
        (n) => n.placement.x === coord.x && n.placement.y === coord.y,
      )
      if (found) {
        glideTargetTo = new THREE.Vector3(
          found.placement.worldX * 0.45,
          found.placement.groundY + 0.5,
          found.placement.worldZ * 0.45,
        )
        isDirty = true
      }
    },
    resetCamera() {
      glideCameraTo = REST_CAMERA_POS.clone()
      glideTargetTo = new THREE.Vector3(0, 0.4, 0)
      isDirty = true
    },
    projectPlots() {
      camera.updateMatrixWorld()
      return plotNodes.map((node) => {
        scratchProj.copy(node.anchorWorld).project(camera)
        const visible = scratchProj.z >= -1 && scratchProj.z <= 1
        return {
          x: node.placement.x,
          y: node.placement.y,
          px: (scratchProj.x * 0.5 + 0.5) * viewportWidth,
          py: (-scratchProj.y * 0.5 + 0.5) * viewportHeight,
          visible,
          monumentKind: node.placement.monumentKind,
        }
      })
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
      renderer.domElement.removeEventListener('pointerdown', onPointerDown)
      renderer.domElement.removeEventListener('pointermove', onPointerMove)
      renderer.domElement.removeEventListener('pointerup', onPointerUp)
      controls.removeEventListener('start', cancelCameraGlide)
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
