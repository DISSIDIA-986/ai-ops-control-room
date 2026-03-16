import { createFileRoute } from '@tanstack/react-router'
import { Dashboard } from '@/features/monitoring'

export const Route = createFileRoute('/_authenticated/')({
  component: Dashboard,
})
