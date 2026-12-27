import type { CemeterySite } from './types'

/**
 * Focused cemetery sites across Moscow, Minsk, and Rome (3 sites per city).
 */
export const CEMETERY_SITES: readonly CemeterySite[] = [
  // Moscow
  { id: 'moscow-novodevichy', name: 'Novodevichy Cemetery', city: 'Moscow', lat: 55.7244, lon: 37.5542 },
  { id: 'moscow-vagankovo', name: 'Vagankovo Cemetery', city: 'Moscow', lat: 55.7689, lon: 37.5514 },
  { id: 'moscow-troyekurovskoye', name: 'Troyekurovskoye Cemetery', city: 'Moscow', lat: 55.6967, lon: 37.4139 },

  // Minsk
  { id: 'minsk-vostochnoye', name: 'Eastern Cemetery', city: 'Minsk', lat: 53.9408, lon: 27.6611 },
  { id: 'minsk-kalvariyskoye', name: 'Calvary Cemetery', city: 'Minsk', lat: 53.9086, lon: 27.5044 },
  { id: 'minsk-voyennoye', name: 'Military Cemetery', city: 'Minsk', lat: 53.9094, lon: 27.5886 },

  // Rome
  { id: 'rome-verano', name: 'Campo Verano', city: 'Rome', lat: 41.9014, lon: 12.5233 },
  { id: 'rome-acattolico', name: 'Non-Catholic Cemetery', city: 'Rome', lat: 41.8765, lon: 12.4795 },
  { id: 'rome-flaminio', name: 'Flaminio Cemetery', city: 'Rome', lat: 41.9861, lon: 12.4956 },
]
