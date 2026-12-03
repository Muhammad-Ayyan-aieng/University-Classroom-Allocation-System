import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, tokenStore, UNAUTHORIZED_EVENT } from './api/client'

interface AuthState {
  username: string | null
  ready: boolean
  login: (username: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [username, setUsername] = useState<string | null>(null)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    if (!tokenStore.get()) {
      setReady(true)
      return
    }
    api
      .get<{ username: string }>('/api/auth/me')
      .then((me) => setUsername(me.username))
      .catch(() => tokenStore.clear())
      .finally(() => setReady(true))
  }, [])

  useEffect(() => {
    const onUnauthorized = () => setUsername(null)
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized)
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized)
  }, [])

  const login = useCallback(async (user: string, password: string) => {
    const { access_token } = await api.login(user, password)
    tokenStore.set(access_token)
    const me = await api.get<{ username: string }>('/api/auth/me')
    setUsername(me.username)
  }, [])

  const logout = useCallback(() => {
    tokenStore.clear()
    setUsername(null)
  }, [])

  return <AuthContext.Provider value={{ username, ready, login, logout }}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
