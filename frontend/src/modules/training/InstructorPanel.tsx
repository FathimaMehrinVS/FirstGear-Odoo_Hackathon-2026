import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useAuth } from "../../shared/auth/auth-context"

type Teacher = {
  id: number
  full_name: string
  shift: "morning" | "evening" | "both"
  can_teach_car: boolean
  can_teach_scooter: boolean
}
const hours = { morning: "06:00–13:00", evening: "13:00–20:00", both: "06:00–20:00" }
type Attendance = { instructor_id: number; full_name: string; status: "present" | "absent" | null; recorded_at: string | null }

export function InstructorPanel({ day }: {day: string}) {
  const { user, api } = useAuth()
  const cache = useQueryClient()
  const roster = useQuery({queryKey:["instructors"], queryFn:()=>api<Teacher[]>("/instructors")})
  const attendance = useQuery({
    queryKey:["instructor-attendance", day],
    queryFn:()=>api<Attendance[]>("/instructors/attendance?date="+day),
  })
  const accounts = useQuery({
    queryKey:["instructor-accounts"], enabled:user?.role === "owner",
    queryFn:()=>api<{id:number;full_name:string}[]>("/instructors/unassigned")
  })
  const save = useMutation({
    mutationFn:(body:object) => api<{id:number}>("/instructors", {method:"POST",body:JSON.stringify(body)}),
    onSuccess:async()=>{
      await Promise.all(["instructors","instructor-accounts"]
        .map(key=>cache.invalidateQueries({queryKey:[key]})))
    }
  })
  const result = save.data
  return <details className="fg-roster">
    <summary>Instructors and attendance {roster.data && "· "+roster.data.length}</summary>
    <p>Attendance is read-only here. Instructors record their own status from My attendance.</p>
    {roster.isPending && <p>Loading instructors…</p>}
    {roster.data?.length===0 && <p>No active instructor profiles.</p>}
    {attendance.isError && <p role="alert">Attendance status could not be loaded.</p>}
    {roster.data?.map(i=>{
      const row=attendance.data?.find(item=>item.instructor_id===i.id)
      const status=row?.status ?? null
      return <div className="fg-teacher" key={i.id}>
        <div><strong>{i.full_name} · #{i.id}</strong><br/>{hours[i.shift]} · {[i.can_teach_car && "Car",i.can_teach_scooter && "Scooter"].filter(Boolean).join(" / ")}</div>
        <span className={`attendance-status ${attendance.isPending ? "loading" : attendance.isError ? "unavailable" : status ?? "unrecorded"}`}>
          {attendance.isPending ? "Loading" : attendance.isError ? "Unavailable" : status ? status[0].toUpperCase()+status.slice(1) : "Not recorded"}
        </span>
      </div>
    })}
    {user?.role==="owner" && <details><summary>Register instructor</summary>
      {accounts.data?.length===0 && <p>No unassigned instructor accounts. Create an instructor login first.</p>}
      {!!accounts.data?.length && <form onSubmit={event=>{
        event.preventDefault()
        const data=new FormData(event.currentTarget)
        save.mutate({
          user_id:Number(data.get("account")),gender:data.get("gender"),shift:data.get("shift"),
          hourly_rate:data.get("rate"),can_teach_car:data.get("type")!=="scooter",
          can_teach_scooter:data.get("type")!=="car"
        })
      }}>
        <label>Account<select name="account" required>{accounts.data.map(a=><option key={a.id} value={a.id}>{a.full_name} · #{a.id}</option>)}</select></label>
        <label>Shift<select name="shift"><option value="morning">Morning</option><option value="evening">Evening</option><option value="both">Both</option></select></label>
        <label>Qualification<select name="type"><option value="car">Car</option><option value="scooter">Scooter</option><option value="both">Both</option></select></label>
        <label>Gender<select name="gender" required defaultValue=""><option value="">Choose</option><option value="female">Female</option><option value="male">Male</option><option value="other">Other</option></select></label>
        <label>Hourly rate (₹)<input required type="number" min="0" step=".01" max="999999.99" name="rate"/></label>
        <button disabled={save.isPending}>Register</button>
      </form>}
    </details>}
    {(roster.error||accounts.error||save.error) && <p role="alert">{(roster.error||accounts.error||save.error)?.message}</p>}
    {result && <p role="status">Instructor #{result.id} registered.</p>}
  </details>
}
