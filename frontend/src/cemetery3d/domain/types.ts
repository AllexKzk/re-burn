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

/** Grid coordinates of a cemetery plot (0..4, 0..4). */
export interface PlotCoord {
  readonly x: number
  readonly y: number
}

/** A valued cemetery plot returned by the backend valuation engine. */
export interface CemeteryPlot extends PlotCoord {
  readonly price: number
  readonly owner_user_id?: number | null
  readonly owner_full_name?: string | null
}
