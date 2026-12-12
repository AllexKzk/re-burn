/** Geographic coordinates in decimal degrees. */
export interface GeoPoint {
  readonly lat: number
  readonly lon: number
}

/** 3D Cartesian coordinates. */
export interface Vec3 {
  readonly x: number
  readonly y: number
  readonly z: number
}

/** A cemetery site plotted on the 3D planet. */
export interface CemeterySite extends GeoPoint {
  readonly id: string
  readonly name: string
  readonly city: string
}

/** A zoom-dependent cluster of one or more cemetery sites. */
export interface PlanetCluster {
  readonly id: string
  readonly centroid: GeoPoint
  readonly count: number
  readonly sites: readonly CemeterySite[]
}
