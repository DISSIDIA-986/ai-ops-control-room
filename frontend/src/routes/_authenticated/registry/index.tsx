import { createFileRoute } from '@tanstack/react-router'
import { Registry } from '@/features/registry'

export const Route = createFileRoute('/_authenticated/registry/')({
  component: Registry,
})
