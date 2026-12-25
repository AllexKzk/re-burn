import { describe, expect, it } from 'vitest'
import { CEMETERY_SITES } from '../../src/cemetery3d/domain/cities'
import { isPointOnLand } from '../../src/cemetery3d/domain/continents'
import { angularDistance } from '../../src/cemetery3d/domain/coordinates'
import {
  BUILDING_SANCTUARY_RAD,
  CITY_DETAIL_FULL_DISTANCE,
  CITY_DETAIL_MAX_DISTANCE,
  LAKE_SANCTUARY_RAD,
  TREE_SANCTUARY_RAD,
  buildCityMicroEnvironment,
  buildPlanetMacroRelief,
  computeCityDetailReveal,
} from '../../src/cemetery3d/domain/environment'

describe('buildPlanetMacroRelief', () => {
  it('generates mountains, lakes, forests, winding rivers, and sanctuary halos strictly on land', () => {
    const relief = buildPlanetMacroRelief()

    expect(relief.mountains.length).toBeGreaterThan(20)
    expect(relief.mountains.some((m) => m.snowCap)).toBe(true)
    expect(relief.mountains.some((m) => !m.snowCap)).toBe(true)
    expect(relief.lakes.length).toBeGreaterThanOrEqual(8)
    expect(relief.forests.length).toBeGreaterThan(50)
    expect(relief.rivers.length).toBeGreaterThanOrEqual(10)
    expect(relief.halos).toHaveLength(CEMETERY_SITES.length)

    const riverNames = new Set(relief.rivers.map((r) => r.name))
    expect(riverNames.has('Moskva & Volga')).toBe(true)
    expect(riverNames.has('Svislach & Dnieper')).toBe(true)
    expect(riverNames.has('Tiber')).toBe(true)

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

    for (const river of relief.rivers) {
      expect(river.points.length).toBeGreaterThanOrEqual(2)
      for (const pt of river.points) {
        expect(isPointOnLand(pt)).toBe(true)
        expect(pt.widthRad).toBeGreaterThan(0)
        for (const site of CEMETERY_SITES) {
          expect(angularDistance(pt, site)).toBeGreaterThanOrEqual(0.00013)
        }
      }
    }
  })
})

describe('buildCityMicroEnvironment', () => {
  it('builds dense recognizable urban fabric and landmarks for Moscow, Minsk, and Rome clear of cemetery sanctuaries', () => {
    const first = buildCityMicroEnvironment()
    const second = buildCityMicroEnvironment()

    expect(second.buildings.length).toBe(first.buildings.length)
    expect(first.buildings.length).toBeGreaterThan(800)
    expect(first.trees.length).toBeGreaterThan(80)
    expect(first.lakes.length).toBeGreaterThanOrEqual(3)

    const countsByCity = new Map<string, number>()
    for (const b of first.buildings) {
      countsByCity.set(b.city, (countsByCity.get(b.city) ?? 0) + 1)
    }
    expect([...countsByCity.keys()].sort()).toEqual(['Minsk', 'Moscow', 'Rome'])
    for (const city of ['Moscow', 'Minsk', 'Rome']) {
      expect(countsByCity.get(city) ?? 0, `${city} should have dense urban fabric`).toBeGreaterThan(200)
    }

    // Verify iconic city-specific landmarks exist
    const kinds = new Set(first.buildings.map((b) => b.kind))
    expect(kinds.has('stalinist-spire')).toBe(true)
    expect(kinds.has('dome')).toBe(true)
    expect(kinds.has('amphitheater')).toBe(true)
    expect(kinds.has('diamond')).toBe(true)
    expect(kinds.has('pyramid')).toBe(true)

    // Historic Rome stays free of modern glass skyscrapers
    expect(first.buildings.some((b) => b.city === 'Rome' && b.palette === 'glass')).toBe(false)

    for (const b of first.buildings) {
      expect(isPointOnLand(b)).toBe(true)
      expect(b.heightRatio * 1.25).toBeLessThan(0.00045)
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
  })
})

describe('computeCityDetailReveal', () => {
  it('stays 0 at orbit, interpolates smoothly, and reaches 1 at city zoom', () => {
    expect(computeCityDetailReveal(2.85)).toBe(0)
    expect(computeCityDetailReveal(CITY_DETAIL_MAX_DISTANCE)).toBe(0)
    const mid = computeCityDetailReveal((CITY_DETAIL_MAX_DISTANCE + CITY_DETAIL_FULL_DISTANCE) * 0.5)
    expect(mid).toBeGreaterThan(0.1)
    expect(mid).toBeLessThan(0.9)
    expect(computeCityDetailReveal(CITY_DETAIL_FULL_DISTANCE)).toBe(1)
    expect(computeCityDetailReveal(1.002)).toBe(1)
  })
})
