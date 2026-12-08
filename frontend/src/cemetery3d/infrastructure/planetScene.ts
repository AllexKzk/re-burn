import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { latLonToCartesian } from '../domain/coordinates'
import type { PlanetCluster } from '../domain/types'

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

const DEFAULT_PLANET_RADIUS = 1
const DEFAULT_INITIAL_DISTANCE = 3.2
const DEFAULT_MIN_DISTANCE = 1.45
const DEFAULT_MAX_DISTANCE = 5.5
const BACKGROUND_COLOR = 0x0b1116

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

function buildSceneObjects(planetRadius: number): {
  scene: THREE.Scene
  disposables: Array<{ dispose(): void }>
} {
  const scene = new THREE.Scene()
  scene.background = new THREE.Color(BACKGROUND_COLOR)

  const planetGeo = new THREE.IcosahedronGeometry(planetRadius, 2)
  const planetMat = new THREE.MeshStandardMaterial({
    color: 0x4fd1c5,
    flatShading: true,
    roughness: 0.85,
    metalness: 0.05,
  })
  scene.add(new THREE.Mesh(planetGeo, planetMat))

  const ringGeo = new THREE.RingGeometry(planetRadius * 1.42, planetRadius * 1.45, 96)
  const ringMat = new THREE.MeshBasicMaterial({
    color: 0xf3e8dc,
    side: THREE.DoubleSide,
    transparent: true,
    opacity: 0.35,
  })
  const ringMesh = new THREE.Mesh(ringGeo, ringMat)
  ringMesh.rotation.x = Math.PI * 0.42
  ringMesh.rotation.y = Math.PI * 0.1
  scene.add(ringMesh)

  const stars = createStarfield(320, 8, 18)
  scene.add(stars)

  const ambient = new THREE.HemisphereLight(0xf3e8dc, 0x1a2c38, 0.9)
  const keyLight = new THREE.DirectionalLight(0xfff5e6, 1.15)
  keyLight.position.set(4, 3, 5)
  const rimLight = new THREE.DirectionalLight(0x81e6d9, 0.45)
  rimLight.position.set(-4, -2, -3)
  scene.add(ambient, keyLight, rimLight)

  return {
    scene,
    disposables: [planetGeo, planetMat, ringGeo, ringMat, stars.geometry, stars.material as THREE.Material],
  }
}

function advanceCameraFlyTo(
  camera: THREE.PerspectiveCamera,
  flyTarget: THREE.Vector3,
  deltaSeconds: number,
): THREE.Vector3 | null {
  const alpha = 1 - Math.exp(-6 * Math.max(0.001, deltaSeconds))
  const currentDist = camera.position.length()
  const targetDist = flyTarget.length()
  const fromDir = camera.position.clone().normalize()
  const toDir = flyTarget.clone().normalize()
  const fullRotation = new THREE.Quaternion().setFromUnitVectors(fromDir, toDir)
  const stepRotation = new THREE.Quaternion().slerp(fullRotation, alpha)
  const nextDir = fromDir.applyQuaternion(stepRotation).normalize()
  const nextDist = THREE.MathUtils.lerp(currentDist, targetDist, alpha)
  camera.position.copy(nextDir.multiplyScalar(nextDist))

  if (camera.position.distanceTo(flyTarget) < 0.005) {
    camera.position.copy(flyTarget)
    return null
  }
  return flyTarget
}

/**
 * Create and mount the Three.js minimalist low-poly pastel planet scene.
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

  const { scene, disposables } = buildSceneObjects(planetRadius)
  const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 100)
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

  let flyTarget: THREE.Vector3 | null = null
  const cancelFlyTo = (): void => {
    flyTarget = null
  }
  controls.addEventListener('start', cancelFlyTo)

  let rafId: number | null = null
  let lastTimestamp: number | null = null
  let disposed = false

  const step = (deltaSeconds = 1 / 60): void => {
    if (disposed) return
    if (flyTarget) {
      flyTarget = advanceCameraFlyTo(camera, flyTarget, deltaSeconds)
    }
    camera.lookAt(0, 0, 0)
    controls.update()
    camera.updateMatrixWorld()
    renderer.render(scene, camera)
    options.onFrame?.(camera.position.length())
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
    },
    projectClusters(clusters) {
      camera.updateMatrixWorld()
      const cameraDir = camera.position.clone().normalize()
      return clusters.map((cluster) => {
        const pos = latLonToCartesian(cluster.centroid.lat, cluster.centroid.lon, planetRadius)
        const worldVec = new THREE.Vector3(pos.x, pos.y, pos.z)
        const facingCamera = worldVec.clone().normalize().dot(cameraDir) > 0
        const ndc = worldVec.project(camera)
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
    },
    step,
    dispose() {
      if (disposed) return
      disposed = true
      if (rafId !== null) {
        window.cancelAnimationFrame(rafId)
      }
      controls.removeEventListener('start', cancelFlyTo)
      controls.dispose()
      for (const item of disposables) {
        item.dispose()
      }
      renderer.dispose()
      renderer.domElement.remove()
    },
  }
}
