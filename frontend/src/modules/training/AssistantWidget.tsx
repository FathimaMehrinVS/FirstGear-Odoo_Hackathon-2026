import { useState } from "react"
import { useMutation } from "@tanstack/react-query"
import { useAuth } from "../../shared/auth/auth-context"

type Reply = {answer:string; source:string; suggestions:string[]}

export function AssistantWidget() {
  const {api} = useAuth()
  const [message,setMessage] = useState("")
  const ask = useMutation({
    mutationFn:(message:string)=>api<Reply>("/assistant/chat",{method:"POST",body:JSON.stringify({message})})
  })
  return <details><summary>Training help · Rule-based</summary>
    <form onSubmit={e=>{e.preventDefault();ask.mutate(message)}}>
      <label>Question<input maxLength={500} required value={message} onChange={e=>setMessage(e.target.value)}/></label>
      <button disabled={ask.isPending}>Ask</button>
    </form>
    {ask.error && <p role="alert">{ask.error.message}</p>}
    {ask.data && <p role="status">{ask.data.answer} <small>({ask.data.source})</small></p>}
    <div className="actions">{(ask.data?.suggestions ?? ["Cancellation rules"]).map(q=>
      <button disabled={ask.isPending} key={q} onClick={()=>{setMessage(q);ask.mutate(q)}}>{q}</button>)}</div>
  </details>
}
