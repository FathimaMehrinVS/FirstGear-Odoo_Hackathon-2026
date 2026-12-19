import { InstructorPanel } from './InstructorPanel'
import { AssistantWidget } from './AssistantWidget'
import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useAuth } from "../../shared/auth/auth-context"

type Lesson = { id:number; enrollment_id:number | null; starts_at:string; version:number; learner_id:number; instructor_id:number; vehicle_id:number; status:string; needs_attention:boolean }
type Slot = { starts_at:string; instructor_ids:number[]; vehicle_ids:number[] }
type Progress = { skill_id:number; name:string; rating:number; trend:number|null; remarks:string|null }
type Balance = { remaining:number; booked:number; consumed:number }
type EnrollmentOption = { id:number; learner:string; course:string }
const zone = "Asia/Kolkata"
const today = () => new Date().toLocaleDateString("sv-SE", { timeZone: zone })
const time = (iso:string) => new Date(iso).toLocaleString("en-IN", { timeZone:zone, dateStyle:"medium",timeStyle:"short" })

export function ProgressTab({learnerId}:{learnerId:number}) {
  const {api} = useAuth()
  const q = useQuery({ queryKey:["progress",learnerId], queryFn:()=>api<Progress[]>("/learners/"+learnerId+"/progress") })
  return <section><h2>Skill progress</h2>
    {q.error?.message || (q.isPending ? "Loading…" : !q.data?.length && "No ratings yet")}
    {q.data?.map(p=><p key={p.skill_id}><strong>{p.name} · {p.rating}/5</strong> {p.trend !== null && ("Change "+p.trend)}<br/>{p.remarks}</p>)}
  </section>
}

export function LessonsTab({learnerId}:{learnerId:number}) {
  const {api} = useAuth()
  const q = useQuery({queryKey:["lessons",learnerId],queryFn:()=>api<Lesson[]>("/lessons?learner_id="+learnerId)})
  return <section><h2>Lesson history</h2>{q.error?.message || (q.isPending ? "Loading…" : !q.data?.length && "No lessons")}
    {q.data?.map(l=><p key={l.id}>{time(l.starts_at)} · {l.status}</p>)}</section>
}
// Phone browsers on a local network may not expose randomUUID.
function bookingKey() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), byte =>
    byte.toString(16).padStart(2, "0")
  ).join("")
}

export function Training() {
  const { user, logout, api } = useAuth()
  const cache = useQueryClient()
  const instructor = user?.role === "instructor"
  const learner = user?.role === "learner"
  const [day,setDay] = useState(today)
  const [picked,setEid] = useState("")
  const options = useQuery({
    queryKey:["booking-options",user?.id],
    enabled:!!user && !instructor,
    staleTime:0,
    queryFn:()=>api<EnrollmentOption[]>("/scheduling/enrollments"),
  })
  const eid = picked || (learner && options.data?.length === 1 ? String(options.data[0].id) : "")
  const [moving,setMoving] = useState<Lesson|null>(null)
  const [selected,setSelected] = useState("")
  const [key,setKey] = useState(bookingKey)
  const lessons = useQuery({queryKey:[instructor?"my-day":"lessons",learner?"mine":day],
    queryFn:()=>api<Lesson[]>(instructor?"/instructors/me/today":learner?"/lessons":"/lessons?date="+day)})
  const slots = useQuery({queryKey:["availability",eid,day],enabled:!!eid,
    queryFn:()=>api<Slot[]>("/availability?enrollment_id="+eid+"&date="+day)})
  const balance = useQuery({queryKey:["balance",Number(eid)],enabled:!!eid,
    queryFn:()=>api<Balance>("/enrollments/"+eid+"/lesson-balance")})
  const chosen = slots.data?.find(s=>s.starts_at===selected)
  const skills = useQuery({queryKey:["skills"],enabled:instructor,queryFn:()=>api<{id:number;name:string;vehicle_type:string}[]>("/skills")})
  const action = useMutation({
    mutationFn:({path,body,method="POST"}:{path:string;body?:unknown;method?:string})=>
      api(path,{method,body:JSON.stringify(body),headers:path==="/lessons"?{"Idempotency-Key":key}:{}}),
    onSuccess:async()=>{
      setMoving(null);setSelected("");setKey(bookingKey())
      await Promise.all(["lessons","availability","balance","learner","my-day","progress"].map(k=>cache.invalidateQueries({queryKey:[k]})))
    }
  })
  const next = lessons.data?.find(l=>l.status==="scheduled" && Date.parse(l.starts_at)>Date.now())
  return <main className="fg-training">
    <header><h1>{instructor?"My day":learner?"My training":"Lesson schedule"}</h1><button onClick={logout}>Sign out</button></header>
    <p>{user?.full_name} · India time</p>
    {!learner && !instructor && <InstructorPanel day={day}/>}
    {learner && <p>Next lesson · {next?time(next.starts_at):"None scheduled"}</p>}
    {!instructor && <section>
      <h2>{moving?"Move lesson #"+moving.id:"Book a lesson"}</h2>
      <div className="actions">
      <label>Date<input type="date" required value={day} onChange={e=>{setDay(e.target.value);setSelected("")}}/></label>
      <label>{learner?"Course":"Learner and course"}
        <select disabled={!!moving || !options.data?.length} value={eid} onChange={e=>{
          setEid(e.target.value); setSelected(""); setKey(bookingKey())
        }}>
          <option value="">{options.isPending?"Loading courses…":options.data?.length?"Select enrollment":"No active enrollments"}</option>
          {options.data?.map(o=><option key={o.id} value={o.id}>
            {learner?"":o.learner+" · "}{o.course} #{o.id}
          </option>)}
        </select>
      </label>
      {moving && <button onClick={()=>setMoving(null)}>Stop moving</button>}</div>
      {balance.data && <p>{balance.data.remaining} left · {balance.data.booked} booked · {balance.data.consumed} used</p>}
      {eid && <form onChange={()=>setKey(bookingKey())} onSubmit={e=>{
        e.preventDefault()
        if (!chosen) return
        const data = new FormData(e.currentTarget)
        const body = {starts_at:selected,instructor_id:Number(data.get("teacher")),vehicle_id:Number(data.get("car"))}
        if (moving) action.mutate({path:"/lessons/"+moving.id+"/reschedule",body:{...body,version:moving.version},method:"PATCH"})
        else if (balance.data && (balance.data.remaining || confirm("This lesson may incur an extra charge. Continue?")))
          action.mutate({path:"/lessons",body:{...body,enrollment_id:Number(eid)}})
      }}>
        <label>Available time<select required value={selected} onChange={e=>setSelected(e.target.value)}>
          <option value="">{slots.isFetching?"Checking…":slots.data?.length?"Pick a time":"No slots"}</option>
          {slots.data?.map(s=><option key={s.starts_at} value={s.starts_at}>{time(s.starts_at)}</option>)}
        </select></label>
        {chosen && <>
          <label>Instructor<select name="teacher">{chosen.instructor_ids.map(i=><option key={i} value={i}>Instructor {i}</option>)}</select></label>
          <label>Vehicle<select name="car">{chosen.vehicle_ids.map(i=><option key={i} value={i}>Vehicle {i}</option>)}</select></label>
          <button disabled={action.isPending||!balance.data}>{moving?"Confirm move":"Book lesson"}</button></>}
      </form>}
    </section>}
    {[options.error,lessons.error,slots.error,balance.error,skills.error,action.error].filter(Boolean).map((e,i)=><p key={i} role="alert">{e?.message}</p>)}
    {action.isSuccess && <p role="status">Changes saved</p>}
    {lessons.isPending?"Loading…":lessons.data?.length===0?"No lessons scheduled":null}
    {lessons.data?.map(l=>{
      const path="/lessons/"+l.id
      const left=Date.parse(l.starts_at)-Date.now()
      return <article key={l.id}><time>{time(l.starts_at)}</time> · {l.status}
        <p>Learner {l.learner_id} · Instructor {l.instructor_id} · Vehicle {l.vehicle_id} · {l.enrollment_id ? `Enrollment ${l.enrollment_id}` : "Trial"}</p>
        {l.needs_attention && <strong role="alert">Lesson #{l.id} needs a substitute</strong>}
        {l.status==="scheduled" && (instructor || l.enrollment_id != null) && (instructor?
          <form onSubmit={e=>{
            e.preventDefault()
            const data=new FormData(e.currentTarget)
            action.mutate({path:path+"/complete",body:{ratings:{[String(data.get("skill"))]:Number(data.get("score"))},remarks:data.get("notes")}})
          }}>
            <label>Skill<select name="skill" required><option value="">Choose</option>{skills.data?.map(s=><option key={s.id} value={s.id}>{s.vehicle_type} · {s.name}</option>)}</select></label>
            <label>Rating<select name="score">{[1,2,3,4,5].map(i=><option key={i}>{i}</option>)}</select></label>
            <label>Feedback<input name="notes" maxLength={1000}/></label>
            <button disabled={action.isPending}>Complete</button>
            <button type="button" disabled={action.isPending} onClick={()=>{if(confirm("Mark learner absent?"))action.mutate({path:path+"/no-show"})}}>No-show</button>
          </form>:left>0 && <div className="actions">
            <button disabled={action.isPending||left<10800000} onClick={()=>{setMoving(l);setEid(String(l.enrollment_id));setSelected("");window.scrollTo(0,0)}}>Move</button>
            <button disabled={action.isPending} onClick={()=>{if(confirm(Date.parse(l.starts_at)-Date.now()<10800000?"This cancellation counts as a used lesson. Continue?":"Cancel this lesson?"))action.mutate({path:path+"/cancel",body:{}})}}>Cancel</button>
          </div>)}
      </article>
    })}
    {learner && user?.learner_id && <ProgressTab learnerId={user.learner_id}/>}
  <AssistantWidget /></main>
}
