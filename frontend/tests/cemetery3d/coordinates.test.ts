import { describe, expect, it } from 'vitest'
import { angularDistance, latLonToCartesian } from '../../src/cemetery3d/domain/coordinates'

describe('latLonToCartesian', () => {
  it('maps equator prime meridian (0, 0) to +Z at given radius', () => {
    const point = latLonToCartesian(0, 0, 10)
    expect(point.x).toBeCloseTo(0, 10)
    expect(point.y).toBeCloseTo(0, 10)
    expect(point.z).toBeCloseTo(10, 10)
  })

  it('maps North Pole (90, 0) to +Y and South Pole (-90, 0) to -Y regardless of longitude', () => {
    const north = latLonToCartesian(90, 45, 5)
    expect(north.x).toBeCloseTo(0, 10)
    expect(north.y).toBeCloseTo(5, 10)
    expect(north.z).toBeCloseTo(0, 10)

    const south = latLonToCartesian(-90, -120, 5)
    expect(south.x).toBeCloseTo(0, 10)
    expect(south.y).toBeCloseTo(-5, 10)
    expect(south.z).toBeCloseTo(0, 10)
  })

  it('maps 90E to +X, 90W to -X, and 180 to -Z on the equator', () => {
    const east = latLonToCartesian(0, 90, 2)
    expect(east.x).toBeCloseTo(2, 10)
    expect(east.y).toBeCloseTo(0, 10)
    expect(east.z).toBeCloseTo(0, 10)

    const west = latLonToCartesian(0, -90, 2)
    expect(west.x).toBeCloseTo(-2, 10)
    expect(west.y).toBeCloseTo(0, 10)
    expect(west.z).toBeCloseTo(0, 10)

    const back = latLonToCartesian(0, 180, 2)
    expect(back.x).toBeCloseTo(0, 10)
    expect(back.y).toBeCloseTo(0, 10)
    expect(back.z).toBeCloseTo(-2, 10)
  })

  it('preserves sphere radius for arbitrary coordinates', () => {
    const radius = 3.5
    const point = latLonToCartesian(55.7558, 37.6173, radius)
    const magnitude = Math.hypot(point.x, point.y, point.z)
    expect(magnitude).toBeCloseTo(radius, 10)
  })
})

describe('angularDistance', () => {
  it('returns 0 for identical points', () => {
    expect(angularDistance({ lat: 40.7128, lon: -74.006 }, { lat: 40.7128, lon: -74.006 })).toBeCloseTo(0, 10)
  })

  it('returns pi/2 for orthogonal points (equator to pole, or 90 deg along equator)', () => {
    expect(angularDistance({ lat: 0, lon: 0 }, { lat: 90, lon: 0 })).toBeCloseTo(Math.PI / 2, 10)
    expect(angularDistance({ lat: 0, lon: 0 }, { lat: 0, lon: 90 })).toBeCloseTo(Math.PI / 2, 10)
  })

  it('returns pi for antipodal points', () => {
    expect(angularDistance({ lat: 0, lon: 0 }, { lat: 0, lon: 180 })).toBeCloseTo(Math.PI, 10)
    expect(angularDistance({ lat: 90, lon: 0 }, { lat: -90, lon: 0 })).toBeCloseTo(Math.PI, 10)
    expect(angularDistance({ lat: 35.6762, lon: 139.6503 }, { lat: -35.6762, lon: -40.3497 })).toBeCloseTo(
      Math.PI,
      10,
    )
  })

  it('is symmetric and matches known great-circle angle', () => {
    const ny = { lat: 40.7128, lon: -74.006 }
    const miami = { lat: 25.7617, lon: -80.1918 }
    const d1 = angularDistance(ny, miami)
    const d2 = angularDistance(miami, ny)
    expect(d1).toBeCloseTo(d2, 12)
    // NY to Miami is ~1757 km / 6371 km ≈ 0.2758 rad
    expect(d1).toBeGreaterThan(0.27)
    expect(d1).toBeLessThan(0.28)
  })
})
