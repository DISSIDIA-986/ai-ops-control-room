import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { Metric, EvalResult, DriftStatus } from '@/types'

export function useMetrics(serviceId: number, hours = 24) {
  return useQuery({
    queryKey: ['metrics', serviceId, hours],
    queryFn: () => api.get<Metric[]>(`/services/${serviceId}/metrics/?hours=${hours}`),
    refetchInterval: 30_000,
    enabled: !!serviceId,
  })
}

export function useEvaluations(serviceId: number) {
  return useQuery({
    queryKey: ['evaluations', serviceId],
    queryFn: () => api.get<EvalResult[]>(`/services/${serviceId}/evaluations/`),
    enabled: !!serviceId,
  })
}

export function useDriftStatus(serviceId: number) {
  return useQuery({
    queryKey: ['drift', serviceId],
    queryFn: () => api.get<DriftStatus>(`/services/${serviceId}/evaluations/drift`),
    refetchInterval: 60_000,
    enabled: !!serviceId,
  })
}
