import type { PlotCoord } from './types'

export type MonumentKind = 'arch' | 'obelisk' | 'monolith' | 'cross' | 'chapel'
export type StoneTone = 'granite' | 'marble' | 'slate' | 'travertine'
export type SanctuaryTreeKind = 'cypress' | 'pine' | 'willow'

export interface PlotPlacement3D extends PlotCoord {
  readonly worldX: number
  readonly worldZ: number
  readonly groundY: number
  readonly rotationY: number
  readonly monumentKind: MonumentKind
  readonly monumentScale: number
  readonly stoneTone: StoneTone
}

export interface SanctuaryTreePlacement {
  readonly worldX: number
  readonly worldZ: number
  readonly groundY: number
  readonly kind: SanctuaryTreeKind
  readonly height: number
  readonly radius: number
  readonly rotationY: number
}

export interface LanternPlacement {
  readonly worldX: number
  readonly worldZ: number
  readonly groundY: number
  readonly height: number
}

export interface PathStonePlacement {
  readonly worldX: number
  readonly worldZ: number
  readonly groundY: number
  readonly radiusX: number
  readonly radiusZ: number
  readonly rotationY: number
}

export interface FencePillarPlacement {
  readonly worldX: number
  readonly worldZ: number
  readonly groundY: number
  readonly rotationY: number
  readonly isGatePost: boolean
}

export interface CemeteryLayout3D {
  readonly seedId: string
  readonly islandRadius: number
  readonly plots: readonly PlotPlacement3D[]
  readonly trees: readonly SanctuaryTreePlacement[]
  readonly lanterns: readonly LanternPlacement[]
  readonly pathStones: readonly PathStonePlacement[]
  readonly fencePillars: readonly FencePillarPlacement[]
}

const GRID_SIZE = 5
const ISLAND_RADIUS = 23.5
const FENCE_RADIUS = 20.6
const PLOT_CLEARANCE_RADIUS = 2.15

const MONUMENT_KINDS: readonly MonumentKind[] = ['arch', 'obelisk', 'monolith', 'cross', 'chapel']
const STONE_TONES: readonly StoneTone[] = ['granite', 'marble', 'slate', 'travertine']
const TREE_KINDS: readonly SanctuaryTreeKind[] = ['cypress', 'pine', 'willow']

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

/**
 * Deterministic gentle hillock elevation across the memorial sanctuary island.
 */
export function sampleSanctuaryElevation(worldX: number, worldZ: number, seedPhase = 0): number {
  const r = Math.hypot(worldX, worldZ)
  const dome = Math.max(0, 1 - (r / ISLAND_RADIUS) ** 2) * 0.42
  const ripple =
    Math.sin(worldX * 0.16 + seedPhase) * 0.14 +
    Math.cos(worldZ * 0.15 - seedPhase * 0.7) * 0.14
  const edgeTaper = Math.max(0, Math.min(1, (ISLAND_RADIUS - r) / 4.5))
  return dome + ripple * edgeTaper
}

/**
 * Compute a smooth [0, 1] logarithmic valuation heat factor for a plot price
 * relative to all prices in the cemetery (handles arbitrary finite prices up to 1e21+).
 */
export function computePlotValuationHeat(price: number, allPrices: readonly number[]): number {
  if (!Number.isFinite(price) || price <= 0 || allPrices.length === 0) {
    return 0
  }
  let minLog = Infinity
  let maxLog = -Infinity
  for (const p of allPrices) {
    if (!Number.isFinite(p) || p <= 0) continue
    const lp = Math.log(Math.max(1, p))
    if (lp < minLog) minLog = lp
    if (lp > maxLog) maxLog = lp
  }
  if (!Number.isFinite(minLog) || maxLog - minLog < 1e-9) {
    return 0
  }
  const curLog = Math.log(Math.max(1, price))
  return Math.min(1, Math.max(0, (curLog - minLog) / (maxLog - minLog)))
}

/**
 * Human-readable monument label for UI details.
 */
export function formatMonumentKind(kind: MonumentKind): string {
  switch (kind) {
    case 'arch':
      return 'Memorial Arch'
    case 'obelisk':
      return 'Granite Obelisk'
    case 'monolith':
      return 'Obsidian Monolith'
    case 'cross':
      return 'Sanctuary Cross'
    case 'chapel':
      return 'Shrine Stele'
  }
}

/**
 * Build a deterministic, free-style 3D memorial sanctuary layout for a cemetery site.
 * Preserves topological (x, y) neighborhood adjacency for the 5x5 dynamic valuation plots
 * while arranging monuments organically along winding stone walkways among trees and lanterns.
 */
export function buildCemeteryLayout(seedId = 'default-sanctuary'): CemeteryLayout3D {
  const rand = createPrng(`cemetery-layout-${seedId}`)
  const seedPhase = (hashSeed(seedId) % 628) / 100

  // 1. Place the 25 plots (5x5) with organic free-style garden offsets & varied monuments
  const plots: PlotPlacement3D[] = []
  const SPACING_X = 5.15
  const SPACING_Z = 4.95

  for (let y = 0; y < GRID_SIZE; y++) {
    for (let x = 0; x < GRID_SIZE; x++) {
      const gx = x - 2
      const gz = y - 2
      // Widen central cross-avenue slightly and curve outer rows gently like a romantic park cemetery
      const avenuePushX = gx === 0 ? 0 : Math.sign(gx) * 0.55
      const avenuePushZ = gz === 0 ? 0 : Math.sign(gz) * 0.5
      const arcCurveZ = (gx * gx - 2) * 0.16 * (gz >= 0 ? 1 : -0.7)
      const jitterX = (rand() - 0.5) * 0.85
      const jitterZ = (rand() - 0.5) * 0.85

      const worldX = gx * SPACING_X + avenuePushX + jitterX
      const worldZ = gz * SPACING_Z + avenuePushZ + arcCurveZ + jitterZ
      const groundY = sampleSanctuaryElevation(worldX, worldZ, seedPhase)

      // Subtle free-style yaw facing roughly forward/center promenade with natural variation
      const towardPromenade = Math.atan2(-worldX * 0.18, 1) * 0.35
      const rotationY = towardPromenade + (rand() - 0.5) * 0.42

      const monumentKind = MONUMENT_KINDS[Math.floor(rand() * MONUMENT_KINDS.length)]
      const stoneTone = STONE_TONES[Math.floor(rand() * STONE_TONES.length)]
      const monumentScale = 0.9 + rand() * 0.32

      plots.push({
        x,
        y,
        worldX,
        worldZ,
        groundY,
        rotationY,
        monumentKind,
        monumentScale,
        stoneTone,
      })
    }
  }

  const isClearOfPlots = (wx: number, wz: number, minDist: number): boolean =>
    plots.every((p) => Math.hypot(wx - p.worldX, wz - p.worldZ) >= minDist)

  // 2. Winding stone walkways weaving between the memorial rows toward the south gate
  const pathStones: PathStonePlacement[] = []
  // North-South main cypress avenue (z from -16 to +20.5)
  for (let step = -15; step <= 20; step += 1.45) {
    const meanderX = Math.sin(step * 0.28 + seedPhase) * 0.65 + 2.55
    const wz = step
    if (!isClearOfPlots(meanderX, wz, 1.55)) continue
    pathStones.push({
      worldX: meanderX,
      worldZ: wz,
      groundY: sampleSanctuaryElevation(meanderX, wz, seedPhase),
      radiusX: 0.72 + (rand() - 0.5) * 0.16,
      radiusZ: 0.56 + (rand() - 0.5) * 0.14,
      rotationY: rand() * Math.PI,
    })
  }
  // East-West cross garden path
  for (let step = -16; step <= 16; step += 1.5) {
    const wx = step
    const meanderZ = Math.cos(step * 0.24 - seedPhase) * 0.55 - 2.45
    if (!isClearOfPlots(wx, meanderZ, 1.55)) continue
    pathStones.push({
      worldX: wx,
      worldZ: meanderZ,
      groundY: sampleSanctuaryElevation(wx, meanderZ, seedPhase),
      radiusX: 0.58 + (rand() - 0.5) * 0.14,
      radiusZ: 0.7 + (rand() - 0.5) * 0.16,
      rotationY: rand() * Math.PI,
    })
  }

  // 3. Warm memorial lanterns along avenues and entrance gate
  const lanternCandidates: ReadonlyArray<readonly [number, number]> = [
    [-2.6, -2.5],
    [2.6, -2.5],
    [2.6, 2.6],
    [-2.6, 2.6],
    [2.5, 8.2],
    [2.5, -8.2],
    [-8.2, -2.5],
    [8.2, -2.5],
    [-2.1, 19.8],
    [2.1, 19.8],
  ]
  const lanterns: LanternPlacement[] = []
  for (const [lx, lz] of lanternCandidates) {
    if (!isClearOfPlots(lx, lz, 1.65)) continue
    lanterns.push({
      worldX: lx,
      worldZ: lz,
      groundY: sampleSanctuaryElevation(lx, lz, seedPhase),
      height: 2.35 + (rand() - 0.5) * 0.2,
    })
  }

  // 4. Perimeter tree groves (cypresses, pines, weeping willows) & interior garden accents
  const trees: SanctuaryTreePlacement[] = []
  const preferredTreeIdx =
    seedId.startsWith('rome') ? 0 : seedId.startsWith('moscow') ? 1 : 2

  for (let attempt = 0; attempt < 90 && trees.length < 30; attempt++) {
    const isOuterRing = attempt < 64
    const angle = isOuterRing
      ? (attempt / 32) * Math.PI * 2 + (rand() - 0.5) * 0.18
      : rand() * Math.PI * 2
    // Keep south entrance gate corridor open (angle near pi/2 in (x, z) => x ~ 0, z > 15)
    const dist = isOuterRing ? 15.8 + rand() * 3.8 : 3.5 + rand() * 12.5
    const wx = Math.cos(angle) * dist
    const wz = Math.sin(angle) * dist

    if (wz > 14.5 && Math.abs(wx) < 3.6) {
      continue
    }
    if (
      !isClearOfPlots(wx, wz, PLOT_CLEARANCE_RADIUS + 0.55) ||
      lanterns.some((l) => Math.hypot(wx - l.worldX, wz - l.worldZ) < 1.4) ||
      trees.some((t) => Math.hypot(wx - t.worldX, wz - t.worldZ) < 2.2)
    ) {
      continue
    }

    const kindRoll = rand()
    const kind =
      kindRoll < 0.52
        ? TREE_KINDS[preferredTreeIdx]
        : TREE_KINDS[Math.floor(rand() * TREE_KINDS.length)]
    const height =
      kind === 'cypress'
        ? 4.2 + rand() * 1.6
        : kind === 'pine'
          ? 3.6 + rand() * 1.4
          : 3.1 + rand() * 1.1
    const radius =
      kind === 'cypress'
        ? 0.72 + rand() * 0.22
        : kind === 'pine'
          ? 1.15 + rand() * 0.35
          : 1.45 + rand() * 0.38

    trees.push({
      worldX: wx,
      worldZ: wz,
      groundY: sampleSanctuaryElevation(wx, wz, seedPhase),
      kind,
      height,
      radius,
      rotationY: rand() * Math.PI * 2,
    })
  }

  // 5. Wrought-iron & stone perimeter fence pillars with open south entrance gateway
  const fencePillars: FencePillarPlacement[] = []
  const pillarCount = 28
  for (let i = 0; i < pillarCount; i++) {
    const theta = (i / pillarCount) * Math.PI * 2
    const wx = Math.cos(theta) * FENCE_RADIUS
    const wz = Math.sin(theta) * FENCE_RADIUS
    // South gate opening around (wx ~ 0, wz ~ +FENCE_RADIUS)
    if (wz > FENCE_RADIUS * 0.94 && Math.abs(wx) < 2.4) {
      continue
    }
    const isGatePost = wz > FENCE_RADIUS * 0.88 && Math.abs(wx) < 4.8
    fencePillars.push({
      worldX: wx,
      worldZ: wz,
      groundY: sampleSanctuaryElevation(wx, wz, seedPhase),
      rotationY: Math.atan2(wx, wz),
      isGatePost,
    })
  }

  return {
    seedId,
    islandRadius: ISLAND_RADIUS,
    plots,
    trees,
    lanterns,
    pathStones,
    fencePillars,
  }
}
