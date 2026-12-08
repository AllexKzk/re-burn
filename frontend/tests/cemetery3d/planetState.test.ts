import { describe, expect, it } from 'vitest'
import {
  clearSelection,
  createInitialPlanetState,
  focusLocation,
  resetPlanetView,
  selectCluster,
  selectSite,
  setHoveredCluster,
} from '../../src/cemetery3d/application/planetState'
import type { CemeterySite, PlanetCluster } from '../../src/cemetery3d/domain/types'

const SITE_A: CemeterySite = {
  id: 'ny-greenwood',
  name: 'Green-Wood Cemetery',
  city: 'New York',
  lat: 40.6581,
  lon: -73.9946,
}

const SITE_B: CemeterySite = {
  id: 'ny-woodlawn',
  name: 'Woodlawn Cemetery',
  city: 'New York',
  lat: 40.8892,
  lon: -73.8734,
}

describe('planetState', () => {
  it('creates an empty initial view state with no selection, hover, or fly-to target', () => {
    expect(createInitialPlanetState()).toEqual({
      selectedSite: null,
      hoveredClusterId: null,
      flyToTarget: null,
    })
  })

  it('zooms toward cluster centroid and clears selectedSite when selecting a multi-site cluster', () => {
    const initial = {
      ...createInitialPlanetState(),
      selectedSite: SITE_A,
    }
    const multiCluster: PlanetCluster = {
      id: 'cluster-ny',
      centroid: { lat: 40.77, lon: -73.93 },
      count: 2,
      sites: [SITE_A, SITE_B],
    }

    const next = selectCluster(initial, multiCluster, 4.0, 1.5)

    expect(next.selectedSite).toBeNull()
    expect(next.flyToTarget).not.toBeNull()
    expect(next.flyToTarget?.lat).toBe(40.77)
    expect(next.flyToTarget?.lon).toBe(-73.93)
    expect(next.flyToTarget?.distance).toBe(2.75)
  })

  it('selects the cemetery and flies to minDistance when selecting a single-site cluster', () => {
    const initial = createInitialPlanetState()
    const singleCluster: PlanetCluster = {
      id: SITE_A.id,
      centroid: { lat: SITE_A.lat, lon: SITE_A.lon },
      count: 1,
      sites: [SITE_A],
    }

    const next = selectCluster(initial, singleCluster, 3.0, 1.5)

    expect(next.selectedSite).toEqual(SITE_A)
    expect(next.flyToTarget).toEqual({
      lat: SITE_A.lat,
      lon: SITE_A.lon,
      distance: 1.5,
    })
  })

  it('selects a cemetery directly via selectSite with the given focus distance', () => {
    const initial = createInitialPlanetState()
    const next = selectSite(initial, SITE_B, 1.8)

    expect(next.selectedSite).toEqual(SITE_B)
    expect(next.flyToTarget).toEqual({
      lat: SITE_B.lat,
      lon: SITE_B.lon,
      distance: 1.8,
    })
  })

  it('clamps multi-site cluster zoom distance to minDistance when already at or below minDistance', () => {
    const multiCluster: PlanetCluster = {
      id: 'cluster-ny',
      centroid: { lat: 40.77, lon: -73.93 },
      count: 2,
      sites: [SITE_A, SITE_B],
    }

    const next = selectCluster(createInitialPlanetState(), multiCluster, 1.2, 1.5)
    expect(next.flyToTarget?.distance).toBe(1.5)
  })

  it('updates hoveredClusterId without altering selection or flyToTarget', () => {
    const state = selectSite(createInitialPlanetState(), SITE_A, 1.8)
    const hovered = setHoveredCluster(state, 'cluster-ny')

    expect(hovered.hoveredClusterId).toBe('cluster-ny')
    expect(hovered.selectedSite).toEqual(SITE_A)
    expect(hovered.flyToTarget).toEqual(state.flyToTarget)

    const unhovered = setHoveredCluster(hovered, null)
    expect(unhovered.hoveredClusterId).toBeNull()
  })

  it('clears selectedSite via clearSelection while preserving flyToTarget', () => {
    const state = selectSite(createInitialPlanetState(), SITE_A, 1.8)
    const cleared = clearSelection(state)

    expect(cleared.selectedSite).toBeNull()
    expect(cleared.flyToTarget).toEqual(state.flyToTarget)
  })

  it('focuses an arbitrary location (e.g. quick-jump city pill) and clears selectedSite', () => {
    const state = selectSite(createInitialPlanetState(), SITE_A, 1.8)
    const focused = focusLocation(state, { lat: 35.6762, lon: 139.6503 }, 2.2)

    expect(focused.selectedSite).toBeNull()
    expect(focused.flyToTarget).toEqual({
      lat: 35.6762,
      lon: 139.6503,
      distance: 2.2,
    })
  })

  it('resets selection, hover, and flies back to the default view target', () => {
    const reset = resetPlanetView(3.6, { lat: 20, lon: 10 })

    expect(reset).toEqual({
      selectedSite: null,
      hoveredClusterId: null,
      flyToTarget: { lat: 20, lon: 10, distance: 3.6 },
    })

    const resetDefaultCenter = resetPlanetView(3.6)
    expect(resetDefaultCenter.flyToTarget).toEqual({ lat: 0, lon: 0, distance: 3.6 })
  })
})
