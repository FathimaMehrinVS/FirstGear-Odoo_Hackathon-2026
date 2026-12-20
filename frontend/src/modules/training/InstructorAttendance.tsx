import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Check, ChevronLeft, ChevronRight, CircleAlert, ClipboardCheck } from "lucide-react"
import { Link } from "react-router-dom"
import { AccountMenu } from "../../shared/auth/account-menu"
import { FirstGearBrand } from "../../shared/components/firstgear-brand"
import { useAuth } from "../../shared/auth/auth-context"
import { InstructorTabs } from "./InstructorTabs"
import "./instructor-attendance.css"

type Attendance = { date: string; status: "present" | "absent"; recorded_at: string | null }
const today = () => new Date().toLocaleDateString("sv-SE", { timeZone: "Asia/Kolkata" })
const firstOfMonth = (value: string) => value.slice(0, 7) + "-01"
const shiftMonth = (value: string, amount: number) => {
  const month = new Date(value + "T00:00:00Z")
  month.setUTCMonth(month.getUTCMonth() + amount)
  return month.toISOString().slice(0, 10)
}
const daysInMonth = (value: string) => {
  const [year, month] = value.slice(0, 7).split("-").map(Number)
  return new Date(Date.UTC(year, month, 0)).getUTCDate()
}
const weekdayOfFirst = (value: string) => new Date(value + "T00:00:00Z").getUTCDay()
const prettyDay = (value: string, options: Intl.DateTimeFormatOptions = { dateStyle: "long" }) =>
  new Intl.DateTimeFormat("en-IN", { ...options, timeZone: "UTC" }).format(new Date(value + "T00:00:00Z"))

export function InstructorAttendance() {
  const { user, api } = useAuth()
  const cache = useQueryClient()
  const currentDate = today()
  const [month, setMonth] = useState(() => firstOfMonth(currentDate))
  const [selectedDate, setSelectedDate] = useState(currentDate)
  const endOfMonth = month.slice(0, 7) + "-" + String(daysInMonth(month)).padStart(2, "0")
  const attendance = useQuery({
    queryKey: ["my-instructor-attendance-history", month],
    queryFn: () => api<Attendance[]>(`/instructors/me/attendance/history?from=${month}&to=${endOfMonth}`),
  })
  const record = useMutation({
    mutationFn: (status: "present" | "absent") => api<Attendance>("/instructors/me/attendance", {
      method: "PUT", body: JSON.stringify({ date: currentDate, status }),
    }),
    onSuccess: async () => { await cache.invalidateQueries({ queryKey: ["my-instructor-attendance-history"] }) },
  })
  const statuses = new Map((attendance.data ?? []).map(row => [row.date, row.status]))
  const selectedStatus = statuses.get(selectedDate)
  const canGoForward = month < firstOfMonth(currentDate)
  const calendarCells = Array.from({ length: weekdayOfFirst(month) + daysInMonth(month) }, (_, index) => {
    const day = index - weekdayOfFirst(month) + 1
    if (day < 1) return null
    return month.slice(0, 8) + String(day).padStart(2, "0")
  })

  return <main className="instructor-attendance-page">
    <header className="instructor-attendance-topbar">
      <Link to="/m/today" aria-label="My Day"><FirstGearBrand /></Link>
      <AccountMenu />
    </header>
    <InstructorTabs active="attendance" />
    <section className="instructor-attendance-card">
      <span className="instructor-attendance-kicker"><ClipboardCheck size={16} /> INSTRUCTOR ATTENDANCE</span>
      <h1>Attendance</h1>
      <section className="attendance-mark-section" aria-labelledby="mark-attendance-heading">
        <h2 id="mark-attendance-heading">Mark Attendance</h2>
        <p>{prettyDay(currentDate, { weekday: "long", day: "numeric", month: "long", year: "numeric" })} · {user?.full_name}</p>
        {attendance.isPending && <p className="instructor-attendance-message">Loading attendance…</p>}
        {attendance.isError && <p className="instructor-attendance-message error" role="alert"><CircleAlert size={17} /> Attendance could not be loaded. Please retry.</p>}
        {selectedDate === currentDate && selectedStatus && <p className="instructor-attendance-current" role="status"><Check size={17} /> You are marked {selectedStatus} today.</p>}
        {selectedDate !== currentDate && <p className="instructor-attendance-message">Past attendance is view-only.</p>}
        {record.isError && <p className="instructor-attendance-message error" role="alert">Your attendance could not be saved. Please try again.</p>}
        {selectedDate === currentDate && <div className="instructor-attendance-actions" aria-label="Record today's attendance">
          <button type="button" className="present" disabled={record.isPending || attendance.isPending} aria-pressed={selectedStatus === "present"} onClick={() => record.mutate("present")}>
            <Check size={19} /> Mark present
          </button>
          <button type="button" className="absent" disabled={record.isPending || attendance.isPending} aria-pressed={selectedStatus === "absent"} onClick={() => record.mutate("absent")}>
            <CircleAlert size={19} /> Mark absent
          </button>
        </div>}
      </section>
      <section className="attendance-history-section" aria-labelledby="attendance-history-heading">
        <div className="attendance-history-heading">
          <div><h2 id="attendance-history-heading">My Attendance History</h2><p>Green means present. Red means absent.</p></div>
          <div className="attendance-month-controls">
            <button type="button" aria-label="Previous month" onClick={() => { const next = shiftMonth(month, -1); setMonth(next); setSelectedDate(next) }}><ChevronLeft /></button>
            <strong>{prettyDay(month, { month: "long", year: "numeric" })}</strong>
            <button type="button" aria-label="Next month" disabled={!canGoForward} onClick={() => { const next = shiftMonth(month, 1); setMonth(next); setSelectedDate(next) }}><ChevronRight /></button>
          </div>
        </div>
        {attendance.isError && <p className="instructor-attendance-message error" role="alert">History could not be loaded for this month.</p>}
        <div className="attendance-calendar" role="grid" aria-label={prettyDay(month, { month: "long", year: "numeric" })}>
          {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map(day => <span className="attendance-weekday" role="columnheader" key={day}>{day}</span>)}
          {calendarCells.map((day, index) => {
            if (!day) return <span className="attendance-calendar-empty" key={`empty-${index}`} aria-hidden="true" />
            const status = statuses.get(day)
            return <button key={day} type="button" role="gridcell" className={`attendance-calendar-day ${status ?? ""}${day === selectedDate ? " selected" : ""}${day === currentDate ? " today" : ""}`} aria-label={`${prettyDay(day)}${status ? `, ${status}` : ", not recorded"}`} aria-pressed={day === selectedDate} disabled={day > currentDate} onClick={() => setSelectedDate(day)}>
              <span>{Number(day.slice(-2))}</span>{status && <small>{status === "present" ? "Present" : "Absent"}</small>}
            </button>
          })}
        </div>
        {attendance.isPending && <p className="instructor-attendance-message">Loading monthly history…</p>}
        {!attendance.isPending && !attendance.isError && attendance.data?.length === 0 && <p className="attendance-no-history">No attendance is recorded for this month yet.</p>}
      </section>
    </section>
  </main>
}
