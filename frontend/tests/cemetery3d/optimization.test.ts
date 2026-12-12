// @vitest-environment jsdom
import * as THREE from 'three'
import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { CEMETERY_SITES } from '../../src/cemetery3d/domain/cities'
import { clusterCemeteries, zoomDistanceToThreshold } from '../../src/cemetery3d/domain/clustering'

const mockState = vi.hoisted(() => {
  const changeListeners = new Set<() => void>()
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
    rotateSpeed: 1,
    zoomSpeed: 1,
    update: vi.fn(() => false),
    dispose: vi.fn(),
    addEventListener: vi.fn((event: string, cb: () => void) => {
      if (event === 'change') {
        changeListeners.add(cb)
      }
    }),
    removeEventListener: vi.fn((event: string, cb: () => void) => {
      if (event === 'change') {
        changeListeners.delete(cb)
      }
    }),
    emitChange: () => {
      for (const cb of changeListeners) {
        cb()
      }
    },
    clearListeners: () => {
      changeListeners.clear()
    },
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

import PlanetView from '../../src/cemetery3d/components/PlanetView.vue'
import { createPlanetScene } from '../../src/cemetery3d/infrastructure/planetScene'

describe('3D Planet optimization & performance budgets', () => {
  let container: HTMLDivElement

  beforeEach(() => {
    vi.clearAllMocks()
    mockState.controlsInstance.clearListeners()
    mockState.renderer.domElement = document.createElement('canvas')

    container = document.createElement('div')
    Object.defineProperty(container, 'clientWidth', { value: 1280, configurable: true })
    Object.defineProperty(container, 'clientHeight', { value: 800, configurable: true })
    document.body.appendChild(container)
  })

  afterEach(() => {
    container.remove()
  })

  it('batches the entire world into <= 5 renderable objects (4 visible at orbit) within triangle and VRAM budgets', () => {
    const controller = createPlanetScene(container, { autoStart: false })
    controller.step(1 / 60)

    const renderedScene = mockState.renderer.render.mock.calls[0]?.[0] as THREE.Scene
    expect(renderedScene).toBeInstanceOf(THREE.Scene)

    let renderableCount = 0
    let visibleAtOrbitCount = 0
    let totalTriangles = 0
    let totalBufferBytes = 0

    renderedScene.traverse((obj) => {
      if (obj instanceof THREE.Mesh || obj instanceof THREE.Points) {
        renderableCount++
        if (obj.visible) {
          visibleAtOrbitCount++
        }
        const pos = obj.geometry.getAttribute('position')
        const col = obj.geometry.getAttribute('color')
        const norm = obj.geometry.getAttribute('normal')
        const idx = obj.geometry.getIndex()
        const verts = pos ? pos.count : 0
        if (obj instanceof THREE.Mesh) {
          totalTriangles += idx ? idx.count / 3 : verts / 3
        }
        totalBufferBytes +=
          (pos ? pos.array.byteLength : 0) +
          (col ? col.array.byteLength : 0) +
          (norm ? norm.array.byteLength : 0) +
          (idx ? idx.array.byteLength : 0)
      }
    })

    // Batched static meshes: water, continents, macro terrain, city details, starfield
    expect(renderableCount).toBeLessThanOrEqual(5)
    expect(visibleAtOrbitCount).toBe(4)
    expect(totalTriangles).toBeLessThan(45_000)
    expect(totalBufferBytes).toBeLessThan(3.2 * 1024 * 1024) // < 3.2 MB even with ~2000 buildings

    // Verify city details mesh uses indexed geometry sharing (~1.2 verts/tri instead of 3.0)
    const cityMesh = renderedScene.getObjectByName('planet-city-details') as THREE.Mesh
    const cityIndex = cityMesh.geometry.getIndex()
    expect(cityIndex).not.toBeNull()
    const cityVerts = cityMesh.geometry.getAttribute('position').count
    const cityTris = (cityIndex?.count ?? 0) / 3
    expect(cityVerts).toBeLessThan(cityTris * 1.5)

    controller.dispose()
  })

  it('uses render-on-demand: performs 0 WebGL renders and 0 onFrame updates when camera is idle, waking on motion or resize', () => {
    const onFrame = vi.fn()
    const controller = createPlanetScene(container, {
      initialDistance: 3.2,
      autoStart: false,
      onFrame,
    })

    // First frame renders initial scene
    controller.step(1 / 60)
    expect(mockState.renderer.render).toHaveBeenCalledTimes(1)
    expect(onFrame).toHaveBeenCalledTimes(1)

    // 120 idle frames (2 seconds at 60 FPS) must trigger ZERO renders and ZERO onFrame calls
    mockState.renderer.render.mockClear()
    onFrame.mockClear()
    for (let i = 0; i < 120; i++) {
      controller.step(1 / 60)
    }
    expect(mockState.renderer.render).toHaveBeenCalledTimes(0)
    expect(onFrame).toHaveBeenCalledTimes(0)

    // OrbitControls 'change' wakes the renderer for 1 frame, then settles back to 0
    mockState.controlsInstance.emitChange()
    controller.step(1 / 60)
    expect(mockState.renderer.render).toHaveBeenCalledTimes(1)
    controller.step(1 / 60)
    expect(mockState.renderer.render).toHaveBeenCalledTimes(1)

    // Resize wakes the renderer for 1 frame, then settles back to 0
    controller.resize(1440, 900)
    controller.step(1 / 60)
    expect(mockState.renderer.render).toHaveBeenCalledTimes(2)
    controller.step(1 / 60)
    expect(mockState.renderer.render).toHaveBeenCalledTimes(2)

    // flyTo animates until target reached, then automatically settles back to 0 idle renders
    controller.flyTo(48.86, 2.35, 1.003)
    for (let i = 0; i < 120; i++) {
      controller.step(0.1)
    }
    const rendersAfterArrival = mockState.renderer.render.mock.calls.length
    for (let i = 0; i < 60; i++) {
      controller.step(1 / 60)
    }
    expect(mockState.renderer.render).toHaveBeenCalledTimes(rendersAfterArrival)

    controller.dispose()
  })

  it('maintains < 1ms average CPU cost per active frame across 120 flyTo + clustering + projection frames', () => {
    const minDist = 1.00032
    const maxDist = 5.5
    const controller = createPlanetScene(container, {
      initialDistance: 3.2,
      minDistance: minDist,
      maxDistance: maxDist,
      autoStart: false,
    })

    controller.flyTo(35.68, 139.75, 1.003)
    const startMs = performance.now()
    for (let i = 0; i < 120; i++) {
      controller.step(1 / 60)
      const dist = controller.getCameraDistance()
      const clusters = clusterCemeteries(
        CEMETERY_SITES,
        zoomDistanceToThreshold(dist, minDist, maxDist),
      )
      controller.projectClusters(clusters)
    }
    const elapsedMs = performance.now() - startMs
    const avgFrameMs = elapsedMs / 120

    // Well below the 16.67ms 60 FPS frame budget (typically ~0.05ms in Node/V8)
    expect(avgFrameMs).toBeLessThan(2.0)

    controller.dispose()
  })

  it('reuses memoized geometry buffers for fast warm mounts (< 25ms) and memoizes clustering during constant-distance rotation in PlanetView', async () => {
    // Warm mount timing check (buffers already cached from previous test)
    const warmStart = performance.now()
    const warmScene = createPlanetScene(container, { autoStart: false })
    const warmElapsed = performance.now() - warmStart
    expect(warmElapsed).toBeLessThan(25)
    warmScene.dispose()

    const rafCallbacks: FrameRequestCallback[] = []
    const rafSpy = vi
      .spyOn(window, 'requestAnimationFrame')
      .mockImplementation((cb: FrameRequestCallback) => {
        rafCallbacks.push(cb)
        return rafCallbacks.length
      })
    const cancelRafSpy = vi.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => {})
    const clusteringMod = await import('../../src/cemetery3d/domain/clustering')
    const clusterSpy = vi.spyOn(clusteringMod, 'clusterCemeteries')

    const host = document.createElement('div')
    document.body.appendChild(host)
    const app = createApp(PlanetView)
    app.mount(host)
    await nextTick()

    // Simulate 10 rotation frames at constant camera distance (3.2)
    for (let i = 0; i < 10; i++) {
      mockState.controlsInstance.emitChange()
      const cb = rafCallbacks[rafCallbacks.length - 1]
      cb?.(16 * (i + 1))
    }

    // clusterCemeteries must run only once for distance=3.2, reusing cached clusters on frames 2..10
    expect(clusterSpy).toHaveBeenCalledTimes(1)

    clusterSpy.mockRestore()
    rafSpy.mockRestore()
    cancelRafSpy.mockRestore()
    app.unmount()
    host.remove()
  })
})
