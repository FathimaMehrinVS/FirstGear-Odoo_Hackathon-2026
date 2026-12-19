import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { home, useAuth } from "./auth-context"

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState("")
  const [busy, setBusy] = useState(false)
  return <main className="fg-training"><h1>FirstGear</h1>
    <form onSubmit={async event => {
      event.preventDefault()
      const data = new FormData(event.currentTarget)
      setBusy(true)
      setError("")
      try {
        const user = await login(String(data.get("email")), String(data.get("password")))
        navigate(home(user.role), { replace: true })
      } catch (e) {
        setError((e as Error).message)
      } finally {
        setBusy(false)
      }
    }}>
      <label>Email<input name="email" type="email" autoComplete="username" required /></label>
      <label>Password<input name="password" type="password" autoComplete="current-password" required /></label>
      {error && <p role="alert">{error}</p>}
      <button disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
    </form>
  </main>
}
