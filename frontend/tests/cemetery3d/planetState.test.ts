import { describe, expect, it } from 'vitest'
import {
  AUTO_DIVE_DISTANCE,
  CLOUD_VEIL_START_DISTANCE,
  clearSelection,
  computeCloudVeilOpacity,
  createInitialPlanetState,
  findAutoDiveCemetery,
  focusLocation,
  resetPlanetView,
  selectCluster,
  selectSite,
  setHoveredCluster,
} from '../../src/cemetery3d/application/planetState'
import { clusterCemeteries, zoomDistanceToThreshold } from '../../src/cemetery3d/domain/clustering'
import type { CemeterySite, PlanetCluster } from '../../src/cemetery3d/domain/types'

const SITE_MOSCOW_A: CemeterySite = {
  id: 'moscow-novodevichy',
  name: 'Novodevichy Cemetery',
  city: 'Moscow',
  lat: 55.7244,
  lon: 37.5542,
}

const SITE_MOSCOW_B: CemeterySite = {
  id: 'moscow-vagankovo',
  name: 'Vagankovo Cemetery',
  city: 'Moscow',
  lat: 55.7689,
  lon: 37.5514,
}

const SITE_MINSK: CemeterySite = {
  id: 'minsk-vostochnoye',
  name: 'Eastern Cemetery',
  city: 'Minsk',
  lat: 53.9408,
  lon: 27.6611,
}

describe('planetState', () => {
  it('creates an empty initial view state with no selection, hover, or fly-to target', () => {
    expect(createInitialPlanetState()).toEqual({
      selectedSite: null,
      hoveredClusterId: null,
      flyToTarget: null,
    })
  })

  it('zooms toward cluster centroid enough to split the cluster into the next level of detail and clears selectedSite', () => {
    const minDist = 1.00045
    const maxDist = 5.5
    const initial = {
      ...createInitialPlanetState(),
      selectedSite: SITE_MOSCOW_A,
    }
    const regionalCluster: PlanetCluster = {
      id: 'cluster-east-europe',
      centroid: { lat: 55.1, lon: 34.2 },
      count: 3,
      sites: [SITE_MOSCOW_A, SITE_MOSCOW_B, SITE_MINSK],
    }

    const regionalNext = selectCluster(initial, regionalCluster, 4.5, minDist, maxDist)
    expect(regionalNext.selectedSite).toBeNull()
    expect(regionalNext.flyToTarget).not.toBeNull()
    const regionalDist = regionalNext.flyToTarget?.distance ?? 4.5
    expect(regionalDist).toBeGreaterThan(minDist)
    expect(regionalDist).toBeLessThan(4.5)
    expect(
      clusterCemeteries(regionalCluster.sites, zoomDistanceToThreshold(regionalDist, minDist, maxDist))
        .length,
    ).toBeGreaterThanOrEqual(2)

    const cityCluster: PlanetCluster = {
      id: 'cluster-moscow',
      centroid: { lat: 55.74, lon: 37.55 },
      count: 2,
      sites: [SITE_MOSCOW_A, SITE_MOSCOW_B],
    }
    const cityNext = selectCluster(regionalNext, cityCluster, regionalDist, minDist, maxDist)
    const cityDist = cityNext.flyToTarget?.distance ?? regionalDist
    expect(
      clusterCemeteries(cityCluster.sites, zoomDistanceToThreshold(cityDist, minDist, maxDist)),
    ).toHaveLength(2)
  })

  it('selects the cemetery and flies to minDistance when selecting a single-site cluster', () => {
    const initial = createInitialPlanetState()
    const singleCluster: PlanetCluster = {
      id: SITE_MOSCOW_A.id,
      centroid: { lat: SITE_MOSCOW_A.lat, lon: SITE_MOSCOW_A.lon },
      count: 1,
      sites: [SITE_MOSCOW_A],
    }

    const next = selectCluster(initial, singleCluster, 3.0, 1.5)

    expect(next.selectedSite).toEqual(SITE_MOSCOW_A)
    expect(next.flyToTarget).toEqual({
      lat: SITE_MOSCOW_A.lat,
      lon: SITE_MOSCOW_A.lon,
      distance: 1.5,
    })
  })

  it('selects a cemetery directly via selectSite with the given focus distance', () => {
    const initial = createInitialPlanetState()
    const next = selectSite(initial, SITE_MOSCOW_B, 1.8)

    expect(next.selectedSite).toEqual(SITE_MOSCOW_B)
    expect(next.flyToTarget).toEqual({
      lat: SITE_MOSCOW_B.lat,
      lon: SITE_MOSCOW_B.lon,
      distance: 1.8,
    })
  })

  it('clamps multi-site cluster zoom distance to minDistance when already at or below minDistance', () => {
    const multiCluster: PlanetCluster = {
      id: 'cluster-moscow',
      centroid: { lat: 55.74, lon: 37.55 },
      count: 2,
      sites: [SITE_MOSCOW_A, SITE_MOSCOW_B],
    }

    const next = selectCluster(createInitialPlanetState(), multiCluster, 1.2, 1.5)
    expect(next.flyToTarget?.distance).toBe(1.5)
  })

  it('updates hoveredClusterId without altering selection or flyToTarget', () => {
    const state = selectSite(createInitialPlanetState(), SITE_MOSCOW_A, 1.8)
    const hovered = setHoveredCluster(state, 'cluster-moscow')

    expect(hovered.hoveredClusterId).toBe('cluster-moscow')
    expect(hovered.selectedSite).toEqual(SITE_MOSCOW_A)
    expect(hovered.flyToTarget).toEqual(state.flyToTarget)

    const unhovered = setHoveredCluster(hovered, null)
    expect(unhovered.hoveredClusterId).toBeNull()
  })

  it('clears selectedSite via clearSelection while preserving flyToTarget', () => {
    const state = selectSite(createInitialPlanetState(), SITE_MOSCOW_A, 1.8)
    const cleared = clearSelection(state)

    expect(cleared.selectedSite).toBeNull()
    expect(cleared.flyToTarget).toEqual(state.flyToTarget)
  })

  it('focuses an arbitrary location and clears selectedSite', () => {
    const state = selectSite(createInitialPlanetState(), SITE_MOSCOW_A, 1.8)
    const focused = focusLocation(state, { lat: 41.9, lon: 12.5 }, 2.2)

    expect(focused.selectedSite).toBeNull()
    expect(focused.flyToTarget).toEqual({
      lat: 41.9,
      lon: 12.5,
      distance: 2.2,
    })
  })

  it('resets selection, hover, and flies back to the default view target', () => {
    const reset = resetPlanetView(3.6, { lat: 48.5, lon: 25 })

    expect(reset).toEqual({
      selectedSite: null,
      hoveredClusterId: null,
      flyToTarget: { lat: 48.5, lon: 25, distance: 3.6 },
    })

    const resetDefaultCenter = resetPlanetView(3.6)
    expect(resetDefaultCenter.flyToTarget).toEqual({ lat: 0, lon: 0, distance: 3.6 })
  })

  it('computes smooth cloud-wisp opacity and finds nearby cemetery on auto-dive', () => {
    expect(computeCloudVeilOpacity(2.5)).toBe(0)
    expect(computeCloudVeilOpacity(CLOUD_VEIL_START_DISTANCE)).toBe(0)
    const mid = computeCloudVeilOpacity((CLOUD_VEIL_START_DISTANCE + AUTO_DIVE_DISTANCE) * 0.5)
    expect(mid).toBeGreaterThan(0.1)
    expect(mid).toBeLessThan(0.9)
    expect(computeCloudVeilOpacity(AUTO_DIVE_DISTANCE)).toBe(1)

    const sites = [SITE_MOSCOW_A, SITE_MOSCOW_B, SITE_MINSK]
    expect(findAutoDiveCemetery(sites, { lat: 55.725, lon: 37.554 }, 1.01)).toBeNull()
    expect(
      findAutoDiveCemetery(sites, { lat: 55.725, lon: 37.554 }, AUTO_DIVE_DISTANCE),
    ).toEqual(SITE_MOSCOW_A)
    // Zooming over open ocean far from any focus city returns null
    expect(findAutoDiveCemetery(sites, { lat: 0, lon: -140 }, AUTO_DIVE_DISTANCE)).toBeNull()
  })
})
