// @vitest-environment jsdom
import * as THREE from 'three'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const mockState = vi.hoisted(() => {
  const renderer = {
    setSize: vi.fn(),
    setPixelRatio: vi.fn(),
    setClearColor: vi.fn(),
    render: vi.fn(),
    dispose: vi.fn(),
    domElement: document.createElement('canvas'),
  }
  const controlsInstance = {
    enableDamping: false,
    dampingFactor: 0,
    enablePan: true,
    minDistance: 0,
    maxDistance: Infinity,
    update: vi.fn(),
    dispose: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }
  return { renderer, controlsInstance }
})

vi.mock('three', async () => {
  const actual = await vi.importActual<typeof import('three')>('three')
  return {
    ...actual,
    WebGLRenderer: vi.fn(function () {
      return mockState.renderer
    }),
  }
})

vi.mock('three/examples/jsm/controls/OrbitControls.js', () => ({
  OrbitControls: vi.fn(function () {
    return mockState.controlsInstance
  }),
}))

import { createPlanetScene } from '../../src/cemetery3d/infrastructure/planetScene'

describe('planetScene', () => {
  let container: HTMLDivElement

  beforeEach(() => {
    vi.clearAllMocks()
    mockState.renderer.domElement = document.createElement('canvas')
    mockState.controlsInstance.enableDamping = false
    mockState.controlsInstance.enablePan = true
    mockState.controlsInstance.minDistance = 0
    mockState.controlsInstance.maxDistance = Infinity

    container = document.createElement('div')
    Object.defineProperty(container, 'clientWidth', { value: 800, configurable: true })
    Object.defineProperty(container, 'clientHeight', { value: 600, configurable: true })
    document.body.appendChild(container)
  })

  afterEach(() => {
    container.remove()
  })

  it('mounts the renderer canvas, configures OrbitControls bounds, and cleans up on dispose', () => {
    const scene = createPlanetScene(container, {
      minDistance: 1.5,
      maxDistance: 5.0,
      autoStart: false,
    })

    expect(container.contains(mockState.renderer.domElement)).toBe(true)
    expect(mockState.renderer.setSize).toHaveBeenCalledWith(800, 600)
    expect(mockState.controlsInstance.enableDamping).toBe(true)
    expect(mockState.controlsInstance.enablePan).toBe(false)
    expect(mockState.controlsInstance.minDistance).toBe(1.5)
    expect(mockState.controlsInstance.maxDistance).toBe(5.0)

    scene.dispose()

    expect(mockState.controlsInstance.dispose).toHaveBeenCalledTimes(1)
    expect(mockState.renderer.dispose).toHaveBeenCalledTimes(1)
    expect(container.contains(mockState.renderer.domElement)).toBe(false)
  })

  it('updates renderer size on resize', () => {
    const scene = createPlanetScene(container, { autoStart: false })
    scene.resize(1280, 720)

    expect(mockState.renderer.setSize).toHaveBeenLastCalledWith(1280, 720)
    scene.dispose()
  })

  it('smoothly flies the camera toward flyTo(lat, lon, targetDistance), reports getCameraGeoPoint, and cancels on user drag', () => {
    const scene = createPlanetScene(container, {
      initialDistance: 4.0,
      minDistance: 1.4,
      maxDistance: 6.0,
      autoStart: false,
    })

    expect(scene.getCameraDistance()).toBeCloseTo(4.0, 5)

    scene.flyTo(41.9, 12.5, 2.0)
    scene.step(0.1)
    const midDistance = scene.getCameraDistance()
    expect(midDistance).toBeLessThan(4.0)
    expect(midDistance).toBeGreaterThan(2.0)

    for (let i = 0; i < 45; i++) {
      scene.step(0.1)
    }
    expect(scene.getCameraDistance()).toBeCloseTo(2.0, 2)
    const geo = scene.getCameraGeoPoint()
    expect(geo.lat).toBeCloseTo(41.9, 1)
    expect(geo.lon).toBeCloseTo(12.5, 1)

    scene.flyTo(45, 0, 5.0)
    const startHandler = mockState.controlsInstance.addEventListener.mock.calls.find(
      ([event]) => event === 'start',
    )?.[1] as (() => void) | undefined
    expect(startHandler).toBeTypeOf('function')
    startHandler?.()

    const distanceAfterCancel = scene.getCameraDistance()
    scene.step(0.1)
    expect(scene.getCameraDistance()).toBeCloseTo(distanceAfterCancel, 5)

    scene.dispose()
  })

  it('projects clusters to 2D screen coordinates with hemisphere occlusion check', () => {
    const scene = createPlanetScene(container, {
      planetRadius: 1,
      initialDistance: 3.0,
      autoStart: false,
    })

    const frontCluster = {
      id: 'front',
      centroid: { lat: 0, lon: 0 },
      count: 1,
      sites: [{ id: 's1', name: 'Front', city: 'Test', lat: 0, lon: 0 }],
    }
    const backCluster = {
      id: 'back',
      centroid: { lat: 0, lon: 180 },
      count: 1,
      sites: [{ id: 's2', name: 'Back', city: 'Test', lat: 0, lon: 180 }],
    }
    const eastCluster = {
      id: 'east',
      centroid: { lat: 0, lon: 30 },
      count: 1,
      sites: [{ id: 's3', name: 'East', city: 'Test', lat: 0, lon: 30 }],
    }

    scene.step(0.016)
    const projected = scene.projectClusters([frontCluster, backCluster, eastCluster])

    expect(projected).toHaveLength(3)
    expect(projected[0].visible).toBe(true)
    expect(projected[0].x).toBeCloseTo(400, 1)
    expect(projected[0].y).toBeCloseTo(300, 1)

    expect(projected[1].visible).toBe(false)

    expect(projected[2].visible).toBe(true)
    expect(projected[2].x).toBeGreaterThan(400)
    expect(projected[2].y).toBeCloseTo(300, 1)

    scene.flyTo(0, 180, 3.0)
    for (let i = 0; i < 60; i++) {
      scene.step(0.1)
    }

    const flipped = scene.projectClusters([frontCluster, backCluster])
    expect(flipped[0].visible).toBe(false)
    expect(flipped[1].visible).toBe(true)
    expect(flipped[1].x).toBeCloseTo(400, 1)
    expect(flipped[1].y).toBeCloseTo(300, 1)

    scene.dispose()
  })

  it('clamps flyTo distance to bounds, invokes onFrame, and makes dispose idempotent', () => {
    const onFrame = vi.fn()
    const scene = createPlanetScene(container, {
      initialDistance: 3.0,
      minDistance: 1.5,
      maxDistance: 5.0,
      autoStart: false,
      onFrame,
    })

    scene.flyTo(0, 0, 50)
    for (let i = 0; i < 60; i++) {
      scene.step(0.1)
    }
    expect(scene.getCameraDistance()).toBeCloseTo(5.0, 2)
    expect(onFrame).toHaveBeenCalled()

    const renderCountBeforeDispose = mockState.renderer.render.mock.calls.length
    scene.dispose()
    scene.dispose()
    scene.step(0.1)

    expect(mockState.renderer.dispose).toHaveBeenCalledTimes(1)
    expect(mockState.controlsInstance.dispose).toHaveBeenCalledTimes(1)
    expect(mockState.renderer.render).toHaveBeenCalledTimes(renderCountBeforeDispose)
  })

  it('completes antipodal flyTo at 60fps without getting stuck and clamps resize(0, 0) to 1x1', () => {
    const scene = createPlanetScene(container, {
      planetRadius: 1,
      initialDistance: 3.0,
      autoStart: false,
    })

    const targetCluster = {
      id: 'antipodal',
      centroid: { lat: 0, lon: 180 },
      count: 1,
      sites: [{ id: 's-anti', name: 'Antipodal', city: 'Test', lat: 0, lon: 180 }],
    }

    scene.flyTo(0, 180, 3.0)
    for (let i = 0; i < 120; i++) {
      scene.step(1 / 60)
    }

    const projected = scene.projectClusters([targetCluster])
    expect(projected[0].visible).toBe(true)
    expect(projected[0].x).toBeCloseTo(400, 0)
    expect(projected[0].y).toBeCloseTo(300, 0)

    scene.resize(0, 0)
    expect(mockState.renderer.setSize).toHaveBeenLastCalledWith(1, 1)
    const afterResize = scene.projectClusters([targetCluster])
    expect(Number.isNaN(afterResize[0].x)).toBe(false)
    expect(Number.isNaN(afterResize[0].y)).toBe(false)

    scene.dispose()
  })

  it('renders indexed watertight continents, water, terrain with rivers, and reveals 3D city architecture at close zoom', () => {
    const scene = createPlanetScene(container, {
      initialDistance: 3.2,
      autoStart: false,
    })
    scene.step(0.016)

    const renderedScene = mockState.renderer.render.mock.calls[0]?.[0] as THREE.Scene | undefined
    expect(renderedScene).toBeInstanceOf(THREE.Scene)

    const waterMesh = renderedScene?.getObjectByName('planet-water') as THREE.Mesh | undefined
    const continentsMesh = renderedScene?.getObjectByName('planet-continents') as THREE.Mesh | undefined
    const terrainMesh = renderedScene?.getObjectByName('planet-terrain') as THREE.Mesh | undefined
    const cityDetailsMesh = renderedScene?.getObjectByName('planet-city-details') as THREE.Mesh | undefined

    expect(waterMesh).toBeInstanceOf(THREE.Mesh)
    expect(continentsMesh).toBeInstanceOf(THREE.Mesh)
    expect(terrainMesh).toBeInstanceOf(THREE.Mesh)
    expect(cityDetailsMesh).toBeInstanceOf(THREE.Mesh)

    expect(continentsMesh?.geometry.getIndex()).not.toBeNull()
    expect(terrainMesh?.geometry.getIndex()).not.toBeNull()
    expect(cityDetailsMesh?.geometry.getIndex()).not.toBeNull()
    expect(continentsMesh?.geometry.getAttribute('position').count).toBeGreaterThan(500)
    expect(terrainMesh?.geometry.getAttribute('position').count).toBeGreaterThan(500)
    expect(cityDetailsMesh?.geometry.getAttribute('position').count).toBeGreaterThan(1000)

    expect(cityDetailsMesh?.visible).toBe(false)

    // Fly into Moscow and verify 3D city architecture & landmarks emerge to full scale
    scene.flyTo(55.752, 37.617, 1.003)
    for (let i = 0; i < 90; i++) {
      scene.step(0.1)
    }
    expect(cityDetailsMesh?.visible).toBe(true)
    expect(cityDetailsMesh?.scale.x).toBeCloseTo(1, 5)

    scene.dispose()
  })

  it('zooms close enough to clearly separate the two closest cemetery spots on screen', () => {
    const scene = createPlanetScene(container, {
      planetRadius: 1,
      initialDistance: 2.85,
      autoStart: false,
    })

    const verano = {
      id: 'rome-verano',
      centroid: { lat: 41.9014, lon: 12.5233 },
      count: 1,
      sites: [{ id: 'rome-verano', name: 'Campo Verano', city: 'Rome', lat: 41.9014, lon: 12.5233 }],
    }
    const acattolico = {
      id: 'rome-acattolico',
      centroid: { lat: 41.8765, lon: 12.4795 },
      count: 1,
      sites: [{ id: 'rome-acattolico', name: 'Non-Catholic Cemetery', city: 'Rome', lat: 41.8765, lon: 12.4795 }],
    }

    const midLat = (verano.centroid.lat + acattolico.centroid.lat) * 0.5
    const midLon = (verano.centroid.lon + acattolico.centroid.lon) * 0.5
    scene.flyTo(midLat, midLon, 1.0018)
    for (let i = 0; i < 90; i++) {
      scene.step(0.1)
    }

    const [pA, pB] = scene.projectClusters([verano, acattolico])
    expect(pA.visible).toBe(true)
    expect(pB.visible).toBe(true)
    const pixelSeparation = Math.hypot(pB.x - pA.x, pB.y - pA.y)
    expect(pixelSeparation).toBeGreaterThan(100)

    scene.dispose()
  })
})
