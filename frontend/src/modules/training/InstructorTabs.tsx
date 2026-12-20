import { NavLink } from "react-router-dom"
import "./instructor-tabs.css"

export function InstructorTabs({ active }: { active: "day" | "attendance" }) {
  return <nav className="instructor-tabs" aria-label="Instructor pages">
    <NavLink to="/m/today" aria-current={active === "day" ? "page" : undefined} className={active === "day" ? "active" : ""}>My Day</NavLink>
    <NavLink to="/m/attendance" aria-current={active === "attendance" ? "page" : undefined} className={active === "attendance" ? "active" : ""}>Attendance</NavLink>
  </nav>
}
