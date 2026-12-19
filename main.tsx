import React, {useEffect, useState} from "react"
import {createRoot} from "react-dom/client"

type Job = {id:string, state:string, worker?:string, attempt:string, task:string, events:string[]}

function Dashboard() {
  const [jobs, setJobs] = useState<Job[]>([])
  const [offline, setOffline] = useState(false)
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
  async function submit(task: string) {
    try {
      const response = await fetch("/jobs/"+task, {method:"POST", headers:{"X-Fleet":"1"}})
      if (!response.ok) throw Error()
      setError("")
    } catch {
      setError("Dispatch failed. Check history before resubmitting.")
    }
  }
  return <main>
    <h1>Fleet Runner</h1>
    <p>Start a test · Three attempts per run</p>
    {["smoke","slow","retry","failure"].map(t =>
      <button key={t} onClick={()=>submit(t)}>Run {t}</button>)}
    {offline && <p role="alert">Queue unavailable. Showing last known state.</p>}
    {error && <p role="alert">{error}</p>}
    <h2>Recent runs · {jobs.length}</h2>
    {!jobs.length && !offline && <p>Choose a test to see worker activity.</p>}
    {jobs.map(j => <article key={j.id}>
      <details><summary><strong className={j.state}>{j.state}</strong> · {j.task} · {j.attempt}/3 · {j.worker || "waiting"}</summary>
      <pre>{j.id}{"\n"}{j.events.join("\n")}</pre></details>
    </article>)}
  </main>
}
createRoot(document.getElementById("root")!).render(<Dashboard/>)
