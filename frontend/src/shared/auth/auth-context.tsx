import { createContext, useContext, useState, type ReactNode } from "react"
import { useQueryClient } from "@tanstack/react-query"

export type Role = "owner" | "staff" | "instructor" | "learner"
type Profile = { id: number; full_name: string; role: Role; learner_id: number | null; instructor_id: number | null }
type Session = { token: string; user: Profile }
type Auth = {
  user: Profile | null
  login: (email: string, password: string) => Promise<Profile>
  logout: () => void
  api: <T>(path: string, init?: RequestInit) => Promise<T>
}

const Context = createContext<Auth | null>(null)
const base = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/v1"

async function request<T>(path: string, init: RequestInit, token?: string): Promise<T> {
  const headers = new Headers(init.headers)
  if (token) headers.set("Authorization", "Bearer " + token)
  if (init.body) headers.set("Content-Type", "application/json")
  const response = await fetch(base + path, { ...init, headers })
  const data = await response.json()
  if (!response.ok) throw Object.assign(new Error(data.message || "Request failed"), { status: response.status })
  return data
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null)
  const cache = useQueryClient()
  function logout() {
    cache.clear()
    setSession(null)
  }
  async function login(email: string, password: string) {
    const result = await request<{ access_token: string }>("/auth/login", {
      method: "POST", body: JSON.stringify({ email, password }),
    })
    const user = await request<Profile>("/auth/me", {}, result.access_token)
    cache.clear()
    setSession({ user, token: result.access_token })
    return user
  }
  async function api<T>(path: string, init: RequestInit = {}) {
    try {
      return await request<T>(path, init, session?.token)
    } catch (error) {
      if ((error as { status?: number }).status === 401) logout()
      throw error
    }
  }
  return <Context.Provider value={{ user: session?.user ?? null, login, logout, api }}>{children}</Context.Provider>
}

export function useAuth() {
  const value = useContext(Context)
  if (!value) throw new Error("Mount AuthProvider inside QueryClientProvider")
  return value
}

export function home(role: Role) {
  return role === "learner" ? "/m/home" : role === "instructor" ? "/m/today" : "/schedule"
}
