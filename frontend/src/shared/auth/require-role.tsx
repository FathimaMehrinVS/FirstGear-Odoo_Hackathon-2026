import type { ReactNode } from "react"
import { Navigate } from "react-router-dom"
import { home, useAuth, type Role } from "./auth-context"

export function RequireRole({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="loading-row">Restoring your session…</div>
  if (!user) return <Navigate to="/login" replace />
  return roles.includes(user.role) ? children : <Navigate to={home(user.role)} replace />
}
