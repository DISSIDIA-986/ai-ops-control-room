import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { EvalRunStatus } from '@/types'

export function useActiveEvalRun(serviceId: number) {
  return useQuery({
    queryKey: ['eval-run-active', serviceId],
    queryFn: () => api.get<EvalRunStatus | null>(`/services/${serviceId}/evaluations/runs/active`),
    refetchInterval: 3_000,
    enabled: !!serviceId,
    retry: false,
  })
}

export function useEvalRunStatus(serviceId: number, runId: number | null) {
  return useQuery({
    queryKey: ['eval-run-status', serviceId, runId],
    queryFn: () => api.get<EvalRunStatus>(`/services/${serviceId}/evaluations/runs/${runId}/status`),
    refetchInterval: 3_000,
    enabled: !!serviceId && !!runId,
  })
}

export function useRecentEvalRuns(serviceId: number) {
  return useQuery({
    queryKey: ['eval-runs', serviceId],
    queryFn: () => api.get<EvalRunStatus[]>(`/services/${serviceId}/evaluations/runs`),
    enabled: !!serviceId,
  })
}

export function useStartEval(serviceId: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api.post<{ run_id: number; status: string }>(`/services/${serviceId}/evaluations/run`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['eval-run-active', serviceId] })
    },
  })
}

export function useCancelEval(serviceId: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (runId: number) => api.post(`/services/${serviceId}/evaluations/runs/${runId}/cancel`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['eval-run-active', serviceId] })
      qc.invalidateQueries({ queryKey: ['eval-runs', serviceId] })
      qc.invalidateQueries({ queryKey: ['evaluations', serviceId] })
    },
  })
}

export function useResumeEval(serviceId: number) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (runId: number) => api.post(`/services/${serviceId}/evaluations/runs/${runId}/resume`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['eval-run-active', serviceId] })
    },
  })
}
