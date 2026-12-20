import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useAuth } from "../../shared/auth/auth-context"

type Teacher = {
  id: number
  full_name: string
  shift: "morning" | "evening" | "both"
  can_teach_car: boolean
  can_teach_scooter: boolean
}
type Outcome = { reassigned: number[]; needs_attention: number[] }
const hours = { morning: "06:00–13:00", evening: "13:00–20:00", both: "06:00–20:00" }

export function InstructorPanel({ day }: {day: string}) {
  const { user, api } = useAuth()
  const cache = useQueryClient()
  const [active, setActive] = useState<number | null>(null)
  const roster = useQuery({queryKey:["instructors"], queryFn:()=>api<Teacher[]>("/instructors")})
  const accounts = useQuery({
    queryKey:["instructor-accounts"], enabled:user?.role === "owner",
    queryFn:()=>api<{id:number;full_name:string}[]>("/instructors/unassigned")
  })
  const save = useMutation({
    mutationFn:({path,body}:{path:string;body:object}) =>
      api<Outcome | {id:number}>(path, {method:"POST",body:JSON.stringify(body)}),
    onSuccess:async()=>{
      setActive(null)
      await Promise.all(["instructors","instructor-accounts","lessons","availability","my-day"]
        .map(key=>cache.invalidateQueries({queryKey:[key]})))
    }
  })
  const result = save.data
  return <details className="fg-roster">
    <summary>Instructors and absences {roster.data && "· "+roster.data.length}</summary>
    <p>All times are in India time. Recording leave moves affected lessons to available instructors.</p>
    {roster.isPending && <p>Loading instructors…</p>}
    {roster.data?.length===0 && <p>No active instructor profiles.</p>}
    {roster.data?.map(i=><div className="fg-teacher" key={i.id}>
      <div className="actions">
        <div><strong>{i.full_name} · #{i.id}</strong><br/>{hours[i.shift]} · {[i.can_teach_car && "Car",i.can_teach_scooter && "Scooter"].filter(Boolean).join(" / ")}</div>
        {user?.role === 'staff' && <button disabled={save.isPending} aria-expanded={active===i.id} onClick={()=>{
          save.reset(); setActive(active===i.id?null:i.id)
        }}>{active===i.id?"Close":"Record absence"}</button>}
      </div>
      {active===i.id && <form onSubmit={event=>{
        event.preventDefault()
        const data=new FormData(event.currentTarget)
        if (!confirm("Record leave for "+i.full_name+" and reassign overlapping lessons?")) return
        save.mutate({path:"/instructors/"+i.id+"/absences",body:{
          starts_at:data.get("start")+"+05:30",ends_at:data.get("end")+"+05:30",reason:data.get("reason")||null
        }})
      }}>
        <label>From<input required type="datetime-local" name="start" defaultValue={day+"T"+hours[i.shift].slice(0,5)}/></label>
        <label>Until<input required type="datetime-local" name="end" defaultValue={day+"T"+hours[i.shift].slice(-5)}/></label>
        <label>Reason (optional)<input name="reason" maxLength={200}/></label>
        <button disabled={save.isPending}>Save absence</button>
      </form>}
    </div>)}
    {user?.role==="owner" && <details><summary>Register instructor</summary>
      {accounts.data?.length===0 && <p>No unassigned instructor accounts. Create an instructor login first.</p>}
      {!!accounts.data?.length && <form onSubmit={event=>{
        event.preventDefault()
        const data=new FormData(event.currentTarget)
        save.mutate({path:"/instructors",body:{
          user_id:Number(data.get("account")),gender:data.get("gender"),shift:data.get("shift"),
          hourly_rate:data.get("rate"),can_teach_car:data.get("type")!=="scooter",
          can_teach_scooter:data.get("type")!=="car"
        }})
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
    {result && <p role="status">{"id" in result ? "Instructor #"+result.id+" registered." :
      "Absence saved. Reassigned "+result.reassigned.length+" lessons. "+(result.needs_attention.length?
        "Review lessons #"+result.needs_attention.join(", #"):"No lessons need review.")}</p>}
  </details>
}
