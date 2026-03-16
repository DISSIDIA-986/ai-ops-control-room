import { createFileRoute, redirect } from '@tanstack/react-router'
import { AuthenticatedLayout } from '@/components/layout/authenticated-layout'
import { useAuthStore } from '@/stores/auth-store'

export const Route = createFileRoute('/_authenticated')({
  beforeLoad: async () => {
    await useAuthStore.getState().auth.restoreUser()
    const { user, accessToken } = useAuthStore.getState().auth
    if (!accessToken || !user || user.exp < Date.now()) {
      useAuthStore.getState().auth.reset()
      throw redirect({ to: '/sign-in', search: { redirect: location.pathname } })
    }
  },
  component: AuthenticatedLayout,
})
