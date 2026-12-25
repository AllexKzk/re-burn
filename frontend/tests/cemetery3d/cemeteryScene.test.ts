// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  buildCemeteryLayout,
  computePlotValuationHeat,
  formatMonumentKind,
} from '../../src/cemetery3d/domain/cemeteryLayout'

const mockState = vi.hoisted(() => {
  const renderer = {
    setSize: vi.fn(),
    setPixelRatio: vi.fn(),
    setClearColor: vi.fn(),
    render: vi.fn(),
    dispose: vi.fn(),
    domElement: document.createElement('canvas'),
  }
  const targetVec = {
    x: 0,
    y: 0,
    z: 0,
    set(x: number, y: number, z: number) {
      this.x = x
      this.y = y
      this.z = z
      return this
    },
    copy(other: { x: number; y: number; z: number }) {
      this.x = other.x
      this.y = other.y
      this.z = other.z
      return this
    },
    lerp(other: { x: number; y: number; z: number }, alpha: number) {
      this.x += (other.x - this.x) * alpha
      this.y += (other.y - this.y) * alpha
      this.z += (other.z - this.z) * alpha
      return this
    },
    distanceTo(other: { x: number; y: number; z: number }) {
      return Math.hypot(this.x - other.x, this.y - other.y, this.z - other.z)
    },
    distanceToSquared(other: { x: number; y: number; z: number }) {
      const dx = this.x - other.x
      const dy = this.y - other.y
      const dz = this.z - other.z
      return dx * dx + dy * dy + dz * dz
    },
  }
  const controlsInstance = {
    enableDamping: false,
    dampingFactor: 0,
    enablePan: false,
    screenSpacePanning: true,
    minDistance: 0,
    maxDistance: Infinity,
    maxPolarAngle: Math.PI,
    target: targetVec,
    update: vi.fn(() => false),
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

import { createCemeteryScene } from '../../src/cemetery3d/infrastructure/cemeteryScene'

describe('cemeteryLayout & computePlotValuationHeat', () => {
  it('generates a deterministic free-style 25-plot layout with varied monuments, trees, lanterns, and fence', () => {
    const layoutA = buildCemeteryLayout('rome-verano')
    const layoutB = buildCemeteryLayout('rome-verano')
    const layoutMoscow = buildCemeteryLayout('moscow-novodevichy')

    expect(layoutA.plots).toHaveLength(25)
    expect(layoutB.plots).toEqual(layoutA.plots)
    expect(layoutMoscow.plots[0].worldX).not.toBe(layoutA.plots[0].worldX)

    const kinds = new Set(layoutA.plots.map((p) => p.monumentKind))
    expect(kinds.size).toBeGreaterThanOrEqual(3)
    expect(layoutA.trees.length).toBeGreaterThan(10)
    expect(layoutA.lanterns.length).toBeGreaterThan(4)
    expect(layoutA.fencePillars.length).toBeGreaterThan(15)

    for (const kind of kinds) {
      expect(formatMonumentKind(kind).length).toBeGreaterThan(3)
    }
  })

  it('computes bounded [0, 1] valuation heat across uniform, medium, and 1e21 prices', () => {
    expect(computePlotValuationHeat(1, [1, 1, 1])).toBe(0)
    expect(computePlotValuationHeat(1, [1, 10, 100])).toBeCloseTo(0, 5)
    expect(computePlotValuationHeat(10, [1, 10, 100])).toBeCloseTo(0.5, 5)
    expect(computePlotValuationHeat(100, [1, 10, 100])).toBeCloseTo(1, 5)
    expect(computePlotValuationHeat(1e21, [1, 1e21])).toBeCloseTo(1, 5)
  })
})

describe('cemeteryScene', () => {
  let container: HTMLDivElement

  beforeEach(() => {
    vi.clearAllMocks()
    mockState.renderer.domElement = document.createElement('canvas')
    mockState.controlsInstance.target.set(0, 0, 0)

    container = document.createElement('div')
    Object.defineProperty(container, 'clientWidth', { value: 960, configurable: true })
    Object.defineProperty(container, 'clientHeight', { value: 640, configurable: true })
    document.body.appendChild(container)
  })

  afterEach(() => {
    container.remove()
  })

  it('mounts 3D sanctuary scene, projects 25 plot anchors, updates valuation auras, glides camera, and disposes cleanly', () => {
    const controller = createCemeteryScene(container, {
      siteId: 'minsk-kalvariyskoye',
      descendFromClouds: true,
      autoStart: false,
    })

    controller.step(1 / 60)
    expect(mockState.renderer.render).toHaveBeenCalledTimes(1)

    const anchors = controller.projectPlots()
    expect(anchors).toHaveLength(25)
    expect(anchors.every((a) => a.visible && Number.isFinite(a.px) && Number.isFinite(a.py))).toBe(true)

    const plots = Array.from({ length: 25 }, (_, i) => ({
      x: i % 5,
      y: Math.floor(i / 5),
      price: i === 0 ? 50 : 1,
    }))
    controller.setValuationState(plots, { x: 0, y: 0 }, { x: 1, y: 0 })
    controller.focusPlot({ x: 0, y: 0 })
    for (let i = 0; i < 30; i++) {
      controller.step(0.05)
    }

    controller.resetCamera()
    controller.resize(1280, 720)
    controller.step(0.05)
    expect(mockState.renderer.setSize).toHaveBeenLastCalledWith(1280, 720)

    controller.dispose()
    controller.dispose()
    expect(mockState.renderer.dispose).toHaveBeenCalledTimes(1)
    expect(mockState.controlsInstance.dispose).toHaveBeenCalledTimes(1)
    expect(container.contains(mockState.renderer.domElement)).toBe(false)
  })
})
