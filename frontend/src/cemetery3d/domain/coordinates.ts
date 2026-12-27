import type { GeoPoint, Vec3 } from './types'

const DEG_TO_RAD = Math.PI / 180

/**
 * Convert geographic coordinates (degrees) on a sphere of given radius
 * into right-handed Y-up 3D Cartesian coordinates (prime meridian at +Z, 90°E at +X).
 */
export function latLonToCartesian(lat: number, lon: number, radius: number): Vec3 {
  const latRad = lat * DEG_TO_RAD
  const lonRad = lon * DEG_TO_RAD
  const cosLat = Math.cos(latRad)

  return {
    x: radius * cosLat * Math.sin(lonRad),
    y: radius * Math.sin(latRad),
    z: radius * cosLat * Math.cos(lonRad),
  }
}

/**
 * Compute the central angular distance in radians between two geographic points
 * using unit-vector cross and dot products (accurate at 0, pi/2, and antipodal pi).
 */
export function angularDistance(a: GeoPoint, b: GeoPoint): number {
  const u = latLonToCartesian(a.lat, a.lon, 1)
  const v = latLonToCartesian(b.lat, b.lon, 1)

  const crossX = u.y * v.z - u.z * v.y
  const crossY = u.z * v.x - u.x * v.z
  const crossZ = u.x * v.y - u.y * v.x
  const crossNorm = Math.hypot(crossX, crossY, crossZ)
  const dot = u.x * v.x + u.y * v.y + u.z * v.z

  return Math.atan2(crossNorm, dot)
}
