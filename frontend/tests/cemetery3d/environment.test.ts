import { describe, expect, it } from 'vitest'
import { CEMETERY_SITES } from '../../src/cemetery3d/domain/cities'
import { isPointOnLand } from '../../src/cemetery3d/domain/continents'
import { angularDistance } from '../../src/cemetery3d/domain/coordinates'
import {
  BUILDING_SANCTUARY_RAD,
  CITY_DETAIL_FULL_DISTANCE,
  CITY_DETAIL_MAX_DISTANCE,
  HILL_SANCTUARY_RAD,
  LAKE_SANCTUARY_RAD,
  TREE_SANCTUARY_RAD,
  buildCityMicroEnvironment,
  buildPlanetMacroRelief,
  computeCityDetailReveal,
} from '../../src/cemetery3d/domain/environment'

describe('buildPlanetMacroRelief', () => {
  it('generates minimalist mountains, lakes, and forests strictly on land and away from cities', () => {
    const relief = buildPlanetMacroRelief()

    expect(relief.mountains.length).toBeGreaterThan(20)
    expect(relief.mountains.some((m) => m.snowCap)).toBe(true)
    expect(relief.mountains.some((m) => !m.snowCap)).toBe(true)
    expect(relief.lakes.length).toBeGreaterThanOrEqual(8)
    expect(relief.forests.length).toBeGreaterThan(50)

    for (const mtn of relief.mountains) {
      expect(isPointOnLand(mtn)).toBe(true)
      for (const site of CEMETERY_SITES) {
        expect(angularDistance(mtn, site)).toBeGreaterThanOrEqual(0.045)
      }
    }

    for (const lake of relief.lakes) {
      expect(isPointOnLand(lake)).toBe(true)
    }

    for (const tree of relief.forests) {
      expect(isPointOnLand(tree)).toBe(true)
      for (const site of CEMETERY_SITES) {
        expect(angularDistance(tree, site)).toBeGreaterThanOrEqual(0.045)
      }
    }
  })
})

describe('buildCityMicroEnvironment', () => {
  it('places deterministic buildings, park trees, local lakes, and hills on land across all 7 cities while keeping cemetery sanctuaries clear', () => {
    const first = buildCityMicroEnvironment()
    const second = buildCityMicroEnvironment()

    expect(second.buildings.length).toBe(first.buildings.length)
    expect(first.buildings.length).toBeGreaterThan(1500)
    expect(first.trees.length).toBeGreaterThan(150)
    expect(first.lakes.length).toBeGreaterThanOrEqual(7)
    expect(first.hills.length).toBeGreaterThanOrEqual(7)

    const countsByCity = new Map<string, number>()
    for (const b of first.buildings) {
      countsByCity.set(b.city, (countsByCity.get(b.city) ?? 0) + 1)
    }
    const expectedCities = new Set(CEMETERY_SITES.map((s) => s.city))
    expect(new Set(countsByCity.keys())).toEqual(expectedCities)
    for (const city of expectedCities) {
      expect(countsByCity.get(city) ?? 0, `${city} should have dense urban blocks`).toBeGreaterThan(100)
    }
    expect(first.buildings.some((b) => b.kind === 'tower')).toBe(true)

    for (const b of first.buildings) {
      expect(isPointOnLand(b)).toBe(true)
      // Keep building heights safely below minimum camera altitude (0.00032)
      expect(b.heightRatio * 1.25).toBeLessThan(0.00032)
      for (const site of CEMETERY_SITES) {
        expect(angularDistance(b, site)).toBeGreaterThanOrEqual(BUILDING_SANCTUARY_RAD)
      }
    }

    for (const t of first.trees) {
      expect(isPointOnLand(t)).toBe(true)
      for (const site of CEMETERY_SITES) {
        expect(angularDistance(t, site)).toBeGreaterThanOrEqual(TREE_SANCTUARY_RAD)
      }
    }

    for (const lk of first.lakes) {
      expect(isPointOnLand(lk)).toBe(true)
      for (const site of CEMETERY_SITES) {
        expect(angularDistance(lk, site)).toBeGreaterThanOrEqual(LAKE_SANCTUARY_RAD)
      }
    }

    for (const hill of first.hills) {
      expect(isPointOnLand(hill)).toBe(true)
      for (const site of CEMETERY_SITES) {
        expect(angularDistance(hill, site)).toBeGreaterThanOrEqual(HILL_SANCTUARY_RAD)
      }
    }
  })
})

describe('computeCityDetailReveal', () => {
  it('stays 0 at far distances, interpolates smoothly, and reaches 1 at close city/spot zoom', () => {
    expect(computeCityDetailReveal(3.2)).toBe(0)
    expect(computeCityDetailReveal(CITY_DETAIL_MAX_DISTANCE)).toBe(0)

    const mid = computeCityDetailReveal((CITY_DETAIL_MAX_DISTANCE + CITY_DETAIL_FULL_DISTANCE) * 0.5)
    expect(mid).toBeGreaterThan(0.1)
    expect(mid).toBeLessThan(0.9)

    expect(computeCityDetailReveal(CITY_DETAIL_FULL_DISTANCE)).toBe(1)
    expect(computeCityDetailReveal(1.00032)).toBe(1)
  })
})
