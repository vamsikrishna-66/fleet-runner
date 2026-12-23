import React, {useEffect, useState} from "react"
import {createRoot} from "react-dom/client"

type Job = {id:string, state:string, worker?:string, attempt:string, task:string, events:string[]}

function Dashboard() {
  const [jobs, setJobs] = useState<Job[]>([])
  const [offline, setOffline] = useState(false)
  const [pending, setPending] = useState<{task:string, key:string} | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  useEffect(() => {
    let stopped = false
    let timer: number
    async function poll() {
      try {
        const response = await fetch("/jobs")
        if (!response.ok) throw Error()
        setJobs(await response.json())
        setOffline(false)
      } catch {
        setOffline(true)
      }
      if (!stopped) timer = window.setTimeout(poll, 900)
    }
    poll()
    return () => {stopped = true; clearTimeout(timer)}
  }, [])
  async function submit(task: string, key = Array.from(
    crypto.getRandomValues(new Uint32Array(4)), n => n.toString(16).padStart(8, "0")
  ).join("")) {
    setBusy(true)
    setError("")
    const controller = new AbortController()
    const timer = window.setTimeout(() => controller.abort(), 8000)
    try {
      const response = await fetch("/jobs/"+task, {
        method:"POST", signal:controller.signal,
        headers:{"X-Fleet":"1", "Idempotency-Key":key}
      })
      if (response.status === 400 || response.status === 409) {
        setError("Request rejected. Check history before starting a new run.")
      } else if (!response.ok) throw Error()
      setPending(null)
    } catch {
      setPending({task,key})
      setError("No confirmation for "+task+". Retry to recover the same run.")
    } finally {
      clearTimeout(timer)
      setBusy(false)
    }
  }
  return <main>
    <h1>Fleet Runner</h1>
    <p>Start a test · Three attempts per run</p>
    {["smoke","slow","retry","failure"].map(t =>
      <button disabled={busy || !!pending} key={t} onClick={()=>submit(t)}>Run {t}</button>)}
    {offline && <p role="alert">Queue unavailable. Showing last known state.</p>}
    {error && <p role="alert">{error}</p>}
    {pending && <>
      <button disabled={busy} onClick={()=>submit(pending.task,pending.key)}>Retry dispatch</button>
      <button disabled={busy} onClick={()=>{setPending(null); setError("")}}>Dismiss</button>
    </>}
    <h2>Recent runs · {jobs.length}</h2>
    {!jobs.length && !offline && <p>Choose a test to see worker activity.</p>}
    {jobs.map(j => <article key={j.id}>
      <details><summary><strong className={j.state}>{j.state}</strong> · {j.task} · {j.attempt}/3 · {j.worker || "waiting"}</summary>
      <pre>{j.id}{"\n"}{j.events.join("\n")}</pre></details>
    </article>)}
  </main>
}
createRoot(document.getElementById("root")!).render(<Dashboard/>)
