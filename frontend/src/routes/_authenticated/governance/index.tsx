import { createFileRoute } from '@tanstack/react-router'
import { Governance } from '@/features/governance'

export const Route = createFileRoute('/_authenticated/governance/')({
  component: Governance,
})
