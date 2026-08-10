/**
 * LivenessChallenge — liveness + identify in one WebSocket.
 * Server runs MiniFASNetV2SE per frame (anti-spoof) and on confirmation
 * immediately queries the face DB and returns identify result.
 *
 * Response on live: { status: "live", found: bool, matches: [...],
 *                     snapshot_id: string, live_photo: "/snapshots/..." }
 */
import { useEffect, useRef, useState } from 'react'
import { CheckCircle, SkipForward } from 'lucide-react'

export interface IdentifyResult {
  found:           boolean
  matches:         Array<{ person_id: string; confidence: number; metadata: Record<string, any> }>
  spoof?:          boolean
  capturedImage?:  string | null
  top_candidate?:  { person_id: string; confidence: number } | null
}

interface Props {
  videoRef:  React.RefObject<HTMLVideoElement>
  apiKey:    string
  personId?: string
  onSuccess: (result: IdentifyResult) => void
  onSkip:    () => void
}

type Status = 'connecting' | 'no_face' | 'too_far' | 'too_close' | 'in_range' | 'look_left' | 'look_right' | 'live' | 'spoof' | 'error'

export default function LivenessChallenge({ videoRef, apiKey, personId, onSuccess, onSkip }: Props) {
  const wsRef         = useRef<WebSocket | null>(null)
  const canvRef       = useRef<HTMLCanvasElement>(null!)
  const timerRef      = useRef<ReturnType<typeof setInterval> | null>(null)
  const busyRef       = useRef(false)
  const doneRef       = useRef(false)
  const lastFrameRef  = useRef<string | null>(null)

  const [status,   setStatus]   = useState<Status>('connecting')
  const [progress, setProgress] = useState(0)
  const [attempt,  setAttempt]  = useState(0)  // retry → effect qayta ishga tushadi

  // Capture a frame from video → base64 jpeg
  const capture = (): string | null => {
    const v = videoRef.current
    const c = canvRef.current
    if (!v || !c || v.readyState < 2 || !v.videoWidth) return null
    c.width  = v.videoWidth
    c.height = v.videoHeight
    c.getContext('2d')?.drawImage(v, 0, 0)
    return c.toDataURL('image/jpeg', 0.82)
  }

  useEffect(() => {
    if (doneRef.current) return

    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const pidParam = personId ? `&person_id=${encodeURIComponent(personId)}` : ''
    const ws = new WebSocket(`${proto}://${location.host}/api/liveness/ws?api_key=${apiKey}${pidParam}`)
    wsRef.current = ws

    ws.onopen = () => {
      setStatus('no_face')
      timerRef.current = setInterval(() => {
        if (busyRef.current || !ws || ws.readyState !== WebSocket.OPEN) return
        const img = capture()
        if (!img) return
        busyRef.current = true
        lastFrameRef.current = img
        ws.send(img)
      }, 250)
    }

    ws.onmessage = (e) => {
      busyRef.current = false
      if (doneRef.current) return
      try {
        const d = JSON.parse(e.data)
        if (d.type === 'ping') return

        if (d.score !== undefined) console.log('[liveness] score:', d.score, 'progress:', d.progress)
        setStatus(d.status)
        if (d.status === 'in_range') {
          setProgress(Math.round((d.progress ?? 0) * 100))
        } else {
          setProgress(0)
        }

        if (d.status === 'live') {
          doneRef.current = true
          const captured = lastFrameRef.current
          cleanup()
          setTimeout(() => onSuccess({
            found:         d.found ?? false,
            matches:       d.matches ?? [],
            capturedImage: captured,
            top_candidate: d.top_candidate ?? null,
          }), 400)
        }

        if (d.status === 'spoof') {
          doneRef.current = true
          cleanup()
          setTimeout(() => onSuccess({ found: false, matches: [], spoof: true } as any), 400)
        }
      } catch {}
    }

    ws.onerror = () => { setStatus('error') }
    ws.onclose = () => { if (!doneRef.current) setStatus('error') }

    return cleanup
  }, [attempt])

  const cleanup = () => {
    if (timerRef.current) clearInterval(timerRef.current)
    wsRef.current?.close()
    wsRef.current = null
    busyRef.current = false
  }

  // ─── UI ──────────────────────────────────────────────────────
  if (status === 'live') return (
    <div className="flex items-center justify-center gap-2 py-2">
      <CheckCircle className="w-5 h-5 text-success" />
      <span className="text-success text-sm font-semibold">Tasdiqlandi</span>
    </div>
  )

  const MSG: Record<Status, string> = {
    connecting: 'Ulanmoqda...',
    no_face:    'Yuzingizni kameraga qarating',
    too_far:    'Yaqinroq keling',
    too_close:  'Uzoqroq turing',
    look_left:  "Ozroq chapga qarang",
    look_right: "Ozroq o'ngga qarang",
    in_range:   progress > 60 ? 'Davom eting...' : 'Tekshirilmoqda...',
    live:       'Tasdiqlandi',
    spoof:      'Soxta yuz aniqlandi',
    error:      'Xato yuz berdi',
  }

  const COLOR: Record<Status, string> = {
    connecting: 'text-white/50',
    no_face:    'text-white/70',
    too_far:    'text-yellow-400',
    too_close:  'text-yellow-400',
    look_left:  'text-yellow-400',
    look_right: 'text-yellow-400',
    in_range:   'text-accent',
    live:       'text-success',
    spoof:      'text-danger',
    error:      'text-danger',
  }

  return (
    <div className="space-y-2">
      <canvas ref={canvRef} className="hidden" />

      <div className="flex items-center gap-2">
        {/* Status dot */}
        <div className={`w-2 h-2 rounded-full shrink-0 ${
          status === 'too_far' || status === 'too_close' || status === 'look_left' || status === 'look_right' ? 'bg-yellow-400 animate-pulse' :
          status === 'in_range' ? 'bg-accent animate-pulse' :
          status === 'error'    ? 'bg-danger' : 'bg-white/30 animate-pulse'
        }`} />

        <span className={`text-sm font-medium flex-1 ${COLOR[status]}`}>{MSG[status]}</span>

        {status === 'in_range' && (
          <div className="w-20 bg-white/10 rounded-full h-1.5 overflow-hidden shrink-0">
            <div className="h-1.5 bg-accent rounded-full transition-all duration-200"
              style={{ width: `${progress}%` }} />
          </div>
        )}

        <button onClick={onSkip}
          className="text-white/25 hover:text-white/60 shrink-0"
          title="O'tkazib yuborish">
          <SkipForward className="w-3.5 h-3.5" />
        </button>
      </div>

      {status === 'error' && (
        <div className="flex gap-2">
          <button onClick={() => { doneRef.current=false; busyRef.current=false; setStatus('connecting'); setProgress(0); setAttempt(a => a + 1) }}
            className="btn-primary py-1 px-3 text-xs">Qayta ulanish</button>
          <button onClick={onSkip} className="btn-secondary py-1 px-3 text-xs">O'tkazib yuborish</button>
        </div>
      )}
    </div>
  )
}
