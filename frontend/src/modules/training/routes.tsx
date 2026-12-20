import type { RouteObject } from "react-router-dom"
import { LoginPage } from "../../shared/auth/login-page"
import { RequireRole } from "../../shared/auth/require-role"
import { Training } from "./Training"
import { InstructorAttendance } from "./InstructorAttendance"
import "./training.css"

export const routes: RouteObject[] = [
  { path: "/login", element: <LoginPage /> },
  { path: "/schedule", element: <RequireRole roles={["staff","owner"]}><Training /></RequireRole> },
  { path: "/m/today", element: <RequireRole roles={["instructor"]}><Training /></RequireRole> },
  { path: "/m/attendance", element: <RequireRole roles={["instructor"]}><InstructorAttendance /></RequireRole> },
  { path: "/m/home", element: <RequireRole roles={["learner"]}><Training /></RequireRole> },
]
