import { create } from 'zustand'
import { getCookie, setCookie, removeCookie } from '@/lib/cookies'

const ACCESS_TOKEN = 'thisisjustarandomstring'

interface AuthUser {
  accountNo: string
  email: string
  role: string[]
  exp: number
}

interface AuthState {
  auth: {
    user: AuthUser | null
    setUser: (user: AuthUser | null) => void
    accessToken: string
    setAccessToken: (accessToken: string) => void
    resetAccessToken: () => void
    reset: () => void
    restoreUser: () => Promise<void>
  }
}

export const useAuthStore = create<AuthState>()((set) => {
  const cookieState = getCookie(ACCESS_TOKEN)
  const initToken = cookieState ? JSON.parse(cookieState) : ''
  return {
    auth: {
      user: null,
      setUser: (user) =>
        set((state) => ({ ...state, auth: { ...state.auth, user } })),
      accessToken: initToken,
      setAccessToken: (accessToken) =>
        set((state) => {
          setCookie(ACCESS_TOKEN, JSON.stringify(accessToken))
          return { ...state, auth: { ...state.auth, accessToken } }
        }),
      resetAccessToken: () =>
        set((state) => {
          removeCookie(ACCESS_TOKEN)
          return { ...state, auth: { ...state.auth, accessToken: '' } }
        }),
      reset: () =>
        set((state) => {
          removeCookie(ACCESS_TOKEN)
          return {
            ...state,
            auth: { ...state.auth, user: null, accessToken: '' },
          }
        }),
      restoreUser: async () => {
        const { accessToken, user } = useAuthStore.getState().auth
        if (accessToken && !user) {
          try {
            // Use fetch directly to avoid circular dependency with lib/api.ts
            const res = await fetch('/api/auth/me', {
              headers: { Authorization: `Bearer ${accessToken}` },
            })
            if (!res.ok) throw new Error('auth failed')
            const me: { id: number; username: string; role: string } = await res.json()
            useAuthStore.getState().auth.setUser({
              accountNo: String(me.id),
              email: me.username,
              role: [me.role],
              exp: Date.now() + 24 * 60 * 60 * 1000,
            })
          } catch {
            useAuthStore.getState().auth.reset()
          }
        }
      },
    },
  }
})
