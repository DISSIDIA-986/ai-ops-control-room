import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import type { Incident, IncidentCreate } from '@/types'

export function useIncidents() {
  return useQuery({
    queryKey: ['incidents'],
    queryFn: () => api.get<Incident[]>('/incidents/'),
  })
}

export function useIncident(id: number) {
  return useQuery({
    queryKey: ['incidents', id],
    queryFn: () => api.get<Incident>(`/incidents/${id}`),
    enabled: !!id,
  })
}

export function useCreateIncident() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (data: IncidentCreate) => api.post<Incident>('/incidents/', data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['incidents'] }),
  })
}

export function useUpdateIncident() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: Record<string, unknown> }) =>
      api.put<Incident>(`/incidents/${id}`, data),
    onSuccess: (updatedIncident, { id }) => {
      qc.invalidateQueries({ queryKey: ['incidents'] })
      qc.invalidateQueries({ queryKey: ['incidents', id] })
      qc.setQueryData(['incidents', id], updatedIncident)
    },
  })
}

export function useGenerateSummary() {
  return useMutation({
    mutationFn: (id: number) =>
      api.post<{ draft_summary: { stakeholder_summary: string; root_causes: string[] }; incident_id: number }>(
        `/incidents/${id}/generate-summary`
      ),
  })
}

export function useApproveSummary() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: ({ id, summary, root_causes }: { id: number; summary: string; root_causes: string }) =>
      api.post(`/incidents/${id}/approve-summary`, { summary, root_causes }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['incidents'] }),
  })
}
