import { createFileRoute } from '@tanstack/react-router'
import { z } from 'zod'
import { Dashboard } from '@/features/monitoring'

const monitoringSearchSchema = z.object({
  quick: z.coerce.string().optional(),
})

export const Route = createFileRoute('/_authenticated/monitoring/')({
  component: Dashboard,
  validateSearch: monitoringSearchSchema,
})
