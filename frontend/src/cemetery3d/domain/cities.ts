import type { CemeterySite } from './types'

/**
 * Curated global cemetery sites across 7 major cities (2-3 sites per city).
 */
export const CEMETERY_SITES: readonly CemeterySite[] = [
  // New York
  { id: 'ny-greenwood', name: 'Green-Wood Cemetery', city: 'New York', lat: 40.6581, lon: -73.9946 },
  { id: 'ny-woodlawn', name: 'Woodlawn Cemetery', city: 'New York', lat: 40.8892, lon: -73.8734 },
  { id: 'ny-trinity', name: 'Trinity Churchyard', city: 'New York', lat: 40.7081, lon: -74.0122 },

  // Miami
  { id: 'miami-woodlawn', name: 'Woodlawn Park North', city: 'Miami', lat: 25.7717, lon: -80.2494 },
  { id: 'miami-city', name: 'Miami City Cemetery', city: 'Miami', lat: 25.7924, lon: -80.1972 },
  { id: 'miami-southern', name: 'Southern Memorial Park', city: 'Miami', lat: 25.9125, lon: -80.1636 },

  // Moscow
  { id: 'moscow-novodevichy', name: 'Novodevichy Cemetery', city: 'Moscow', lat: 55.7244, lon: 37.5542 },
  { id: 'moscow-vagankovo', name: 'Vagankovo Cemetery', city: 'Moscow', lat: 55.7689, lon: 37.5514 },
  { id: 'moscow-troyekurovskoye', name: 'Troyekurovskoye Cemetery', city: 'Moscow', lat: 55.6967, lon: 37.4139 },

  // Berlin
  { id: 'berlin-dorotheenstadt', name: 'Dorotheenstadt Cemetery', city: 'Berlin', lat: 52.5283, lon: 13.3831 },
  { id: 'berlin-weissensee', name: 'Weissensee Cemetery', city: 'Berlin', lat: 52.5439, lon: 13.4578 },
  { id: 'berlin-invaliden', name: 'Invalidenfriedhof', city: 'Berlin', lat: 52.5317, lon: 13.3714 },

  // Paris (France)
  { id: 'paris-pere-lachaise', name: 'Pere Lachaise Cemetery', city: 'Paris (France)', lat: 48.8614, lon: 2.3933 },
  { id: 'paris-montparnasse', name: 'Montparnasse Cemetery', city: 'Paris (France)', lat: 48.8378, lon: 2.3272 },
  { id: 'paris-montmartre', name: 'Montmartre Cemetery', city: 'Paris (France)', lat: 48.8878, lon: 2.3303 },

  // Tokyo
  { id: 'tokyo-aoyama', name: 'Aoyama Cemetery', city: 'Tokyo', lat: 35.6675, lon: 139.7208 },
  { id: 'tokyo-yanaka', name: 'Yanaka Cemetery', city: 'Tokyo', lat: 35.7244, lon: 139.7697 },
  { id: 'tokyo-zoshigaya', name: 'Zoshigaya Cemetery', city: 'Tokyo', lat: 35.7222, lon: 139.7186 },

  // Beijing (Pekin)
  { id: 'beijing-babaoshan', name: 'Babaoshan Cemetery', city: 'Beijing (Pekin)', lat: 39.9086, lon: 116.2367 },
  { id: 'beijing-wanan', name: "Wan'an Cemetery", city: 'Beijing (Pekin)', lat: 39.9853, lon: 116.2125 },
  { id: 'beijing-futian', name: 'Futian Cemetery', city: 'Beijing (Pekin)', lat: 39.9469, lon: 116.2006 },
]
