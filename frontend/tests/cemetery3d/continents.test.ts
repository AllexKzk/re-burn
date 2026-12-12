import { describe, expect, it } from 'vitest'
import { CEMETERY_SITES } from '../../src/cemetery3d/domain/cities'
import { CONTINENT_POLYGONS, isPointOnLand } from '../../src/cemetery3d/domain/continents'

describe('CONTINENT_POLYGONS', () => {
  it('defines valid, non-degenerate polygons covering all major Earth continents', () => {
    const ids = new Set(CONTINENT_POLYGONS.map((p) => p.id))
    expect(ids.has('north-america')).toBe(true)
    expect(ids.has('south-america')).toBe(true)
    expect(ids.has('eurasia')).toBe(true)
    expect(ids.has('africa')).toBe(true)
    expect(ids.has('australia')).toBe(true)
    expect(ids.has('antarctica')).toBe(true)
    expect(ids.has('japan-honshu')).toBe(true)

    for (const poly of CONTINENT_POLYGONS) {
      expect(poly.ring.length).toBeGreaterThanOrEqual(3)
      for (const pt of poly.ring) {
        expect(pt.lat).toBeGreaterThanOrEqual(-90)
        expect(pt.lat).toBeLessThanOrEqual(90)
        expect(pt.lon).toBeGreaterThanOrEqual(-180)
        expect(pt.lon).toBeLessThanOrEqual(180)
      }
    }
  })

  it('places every cemetery site across all 7 cities on land rather than ocean', () => {
    for (const site of CEMETERY_SITES) {
      expect(isPointOnLand(site), `${site.id} (${site.city}) should be on land`).toBe(true)
    }
  })

  it('classifies major ocean basins as water', () => {
    const oceanPoints = [
      { name: 'Mid-North Atlantic', lat: 30, lon: -45 },
      { name: 'South Atlantic', lat: -20, lon: -15 },
      { name: 'Central Pacific', lat: 0, lon: -150 },
      { name: 'Indian Ocean', lat: -20, lon: 80 },
      { name: 'Gulf of Guinea (0, 0)', lat: 0, lon: 0 },
    ]

    for (const pt of oceanPoints) {
      expect(isPointOnLand(pt), `${pt.name} should be water`).toBe(false)
    }
  })
})
