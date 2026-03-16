import { useMutation } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { useAuthStore } from '@/stores/auth-store'
import type { LoginResponse } from '@/types'

export function useLogin() {
  const { setAccessToken, setUser } = useAuthStore((s) => s.auth)

  return useMutation({
    mutationFn: (credentials: { username: string; password: string }) =>
      api.post<LoginResponse>('/auth/login', credentials),
    onSuccess: (data) => {
      setAccessToken(data.access_token)
      setUser({
        accountNo: String(data.user.id),
        email: data.user.username,
        role: [data.user.role],
        exp: Date.now() + 86400000,
      })
    },
  })
}
