import { describe, expect, it } from 'vitest'
import { CEMETERY_SITES } from '../../src/cemetery3d/domain/cities'
import {
  clusterCemeteries,
  computeFramingDistance,
  computeNextDetailDistance,
  zoomDistanceToThreshold,
} from '../../src/cemetery3d/domain/clustering'

describe('CEMETERY_SITES', () => {
  const expectedCities = [
    'New York',
    'Miami',
    'Moscow',
    'Berlin',
    'Paris (France)',
    'Tokyo',
    'Beijing (Pekin)',
  ]

  it('includes all 7 required cities with 2 to 3 cemetery sites each', () => {
    const countsByCity = new Map<string, number>()
    for (const site of CEMETERY_SITES) {
      countsByCity.set(site.city, (countsByCity.get(site.city) ?? 0) + 1)
    }

    expect([...countsByCity.keys()].sort()).toEqual([...expectedCities].sort())
    for (const city of expectedCities) {
      const count = countsByCity.get(city) ?? 0
      expect(count).toBeGreaterThanOrEqual(2)
      expect(count).toBeLessThanOrEqual(3)
    }
  })

  it('has unique ids and valid geographic coordinates for every site', () => {
    const ids = new Set(CEMETERY_SITES.map((s) => s.id))
    expect(ids.size).toBe(CEMETERY_SITES.length)

    for (const site of CEMETERY_SITES) {
      expect(site.name.trim().length).toBeGreaterThan(0)
      expect(site.lat).toBeGreaterThanOrEqual(-90)
      expect(site.lat).toBeLessThanOrEqual(90)
      expect(site.lon).toBeGreaterThanOrEqual(-180)
      expect(site.lon).toBeLessThanOrEqual(180)
    }
  })
})

describe('zoomDistanceToThreshold', () => {
  it('returns 0 at or below minDist and increases monotonically up to maxDist', () => {
    const minDist = 1.5
    const maxDist = 5.0

    expect(zoomDistanceToThreshold(1.0, minDist, maxDist)).toBe(0)
    expect(zoomDistanceToThreshold(minDist, minDist, maxDist)).toBe(0)

    const mid = zoomDistanceToThreshold(3.25, minDist, maxDist)
    const far = zoomDistanceToThreshold(maxDist, minDist, maxDist)
    const beyond = zoomDistanceToThreshold(10.0, minDist, maxDist)

    expect(mid).toBeGreaterThan(0)
    expect(far).toBeGreaterThan(mid)
    expect(beyond).toBe(far)
  })

  it('returns 0 when minDist >= maxDist', () => {
    expect(zoomDistanceToThreshold(3, 5, 5)).toBe(0)
    expect(zoomDistanceToThreshold(3, 6, 4)).toBe(0)
  })
})

describe('clusterCemeteries', () => {
  it('returns an empty array for empty input', () => {
    expect(clusterCemeteries([], 0.1)).toEqual([])
  })

  it('keeps every cemetery separate when threshold is 0 (close zoom)', () => {
    const clusters = clusterCemeteries(CEMETERY_SITES, 0)
    expect(clusters).toHaveLength(CEMETERY_SITES.length)

    for (const cluster of clusters) {
      expect(cluster.count).toBe(1)
      expect(cluster.sites).toHaveLength(1)
      expect(cluster.id).toBe(cluster.sites[0].id)
      expect(cluster.centroid.lat).toBeCloseTo(cluster.sites[0].lat, 10)
      expect(cluster.centroid.lon).toBeCloseTo(cluster.sites[0].lon, 10)
    }
  })

  it('groups cemeteries into 7 city clusters at medium zoom threshold (0.05 rad)', () => {
    const clusters = clusterCemeteries(CEMETERY_SITES, 0.05)
    expect(clusters).toHaveLength(7)

    const totalSites = clusters.reduce((sum, c) => sum + c.count, 0)
    expect(totalSites).toBe(CEMETERY_SITES.length)

    for (const cluster of clusters) {
      expect(cluster.count).toBeGreaterThanOrEqual(2)
      expect(cluster.sites).toHaveLength(cluster.count)
      const citiesInCluster = new Set(cluster.sites.map((s) => s.city))
      expect(citiesInCluster.size).toBe(1)
    }
  })

  it('merges nearby cities into regional clusters at far zoom threshold (0.4 rad)', () => {
    const clusters = clusterCemeteries(CEMETERY_SITES, 0.4)
    expect(clusters.length).toBeLessThan(7)

    const totalSites = clusters.reduce((sum, c) => sum + c.count, 0)
    expect(totalSites).toBe(CEMETERY_SITES.length)
  })

  it('is deterministic regardless of input site ordering', () => {
    const forward = clusterCemeteries(CEMETERY_SITES, 0.05)
    const reversed = clusterCemeteries([...CEMETERY_SITES].reverse(), 0.05)

    expect(reversed.map((c) => c.id)).toEqual(forward.map((c) => c.id))
    expect(reversed.map((c) => c.count)).toEqual(forward.map((c) => c.count))
  })
})

describe('computeNextDetailDistance & computeFramingDistance', () => {
  const minDist = 1.00032
  const maxDist = 5.5

  it('transitions every regional and city cluster to the next level of detail in a single step', () => {
    // Test from far regional zoom (where cities merge) all the way down to individual spots
    const farThreshold = zoomDistanceToThreshold(5.0, minDist, maxDist)
    const regionalClusters = clusterCemeteries(CEMETERY_SITES, farThreshold)
    expect(regionalClusters.some((c) => c.count > 3)).toBe(true)

    for (const regional of regionalClusters) {
      if (regional.count <= 1) continue
      const nextDist = computeNextDetailDistance(regional.sites, 5.0, minDist, maxDist)
      expect(nextDist).toBeLessThan(5.0)
      expect(nextDist).toBeGreaterThanOrEqual(minDist)

      const nextThreshold = zoomDistanceToThreshold(nextDist, minDist, maxDist)
      const subClusters = clusterCemeteries(regional.sites, nextThreshold)
      expect(subClusters.length).toBeGreaterThanOrEqual(2)

      // Clicking any remaining multi-site sub-cluster (city or neighborhood) must also split it
      for (const sub of subClusters) {
        if (sub.count <= 1) continue
        const cityDist = computeNextDetailDistance(sub.sites, nextDist, minDist, maxDist)
        const cityThreshold = zoomDistanceToThreshold(cityDist, minDist, maxDist)
        const citySplit = clusterCemeteries(sub.sites, cityThreshold)
        expect(citySplit.length).toBeGreaterThanOrEqual(2)
      }
    }
  })

  it('returns minDist for single-site or zero-span inputs', () => {
    expect(computeFramingDistance([CEMETERY_SITES[0]], minDist, maxDist)).toBe(minDist)
    expect(computeNextDetailDistance([CEMETERY_SITES[0]], 3.2, minDist, maxDist)).toBe(minDist)
  })
})
