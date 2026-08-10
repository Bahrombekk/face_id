import { useState, useRef, useEffect, useCallback } from 'react'
import LivenessChallenge, { IdentifyResult } from './LivenessChallenge'
import {
  Upload, CheckCircle, XCircle, Loader2, Trash2,
  Camera, CameraOff, UserPlus, UserCheck, ScanFace,
  ChevronRight, AlertCircle, Users, RefreshCw,
} from 'lucide-react'

// Landing demo kaliti build-time env'dan olinadi — repoda hardcoded secret yo'q.
const API = (import.meta as any).env?.VITE_DEMO_API_KEY ?? ''
const post = (path: string, body: object) =>
  fetch(`/api/${path}`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', 'x-api-key': API },
    body: JSON.stringify(body),
  }).then(r => r.json())

// ── Tab 1: Enroll ─────────────────────────────────────────────
type EnrollState = 'idle' | 'checking' | 'confirm_name' | 'warn_face' | 'loading' | 'ok' | 'err'

function EnrollTab({ onEnrolled }: { onEnrolled?: () => void }) {
  const fileRef = useRef<HTMLInputElement>(null!)
  const [name, setName] = useState('')
  const [preview, setPreview] = useState<string | null>(null)
  const [state, setState] = useState<EnrollState>('idle')
  const [msg, setMsg] = useState('')
  const [warnName, setWarnName] = useState('')   // name of existing face match

  const pick = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]; if (!f) return
    const r = new FileReader()
    r.onload = ev => setPreview(ev.target?.result as string)
    r.readAsDataURL(f)
  }

  const doEnroll = async () => {
    if (!preview || !name.trim()) return
    setState('loading'); setMsg('')
    try {
      const d = await post('enroll', { person_id: name.trim(), image: preview })
      if (d.person_id) {
        setState('ok')
        setMsg(`"${d.person_id}" muvaffaqiyatli saqlandi! Sifat: ${(d.quality * 100).toFixed(0)}%`)
        onEnrolled?.()
      } else {
        setState('err')
        setMsg(d.detail || 'Xato yuz berdi')
      }
    } catch { setState('err'); setMsg('Server xatosi') }
  }

  const enroll = async () => {
    if (!preview || !name.trim()) return
    const trimmed = name.trim()
    setState('checking'); setMsg('')

    try {
      // Check 1: does name already exist?
      const persons: { external_id: string }[] = await fetch('/api/persons', {
        credentials: 'include',
        headers: { 'x-api-key': API },
      }).then(r => r.ok ? r.json() : [])

      const nameExists = persons.some(p => p.external_id.toLowerCase() === trimmed.toLowerCase())
      if (nameExists) {
        setState('confirm_name')
        return
      }

      // Check 2: is this face already registered under another name?
      const identified = await post('identify', { image: preview })
      if (identified.found && identified.matches?.length > 0) {
        const existingName: string = identified.matches[0].person_id
        if (existingName.toLowerCase() !== trimmed.toLowerCase()) {
          setWarnName(existingName)
          setState('warn_face')
          return
        }
      }
    } catch {
      // If checks fail, proceed anyway
    }

    await doEnroll()
  }

  const reset = () => {
    setState('idle'); setPreview(null); setName(''); setMsg(''); setWarnName('')
    if (fileRef.current) fileRef.current.value = ''
  }

  const busy = state === 'checking' || state === 'loading'

  return (
    <div className="space-y-4">
      <p className="text-muted text-sm text-center">Rasm va ism kiriting — yuzni demo bazasiga saqlang</p>

      {/* Name input */}
      <input
        className="input w-full"
        placeholder="Ism (masalan: Alisher, John)"
        value={name}
        onChange={e => setName(e.target.value)}
        disabled={busy}
      />

      {/* Image pick */}
      {!preview ? (
        <div
          className="border-2 border-dashed border-border rounded-xl p-8 text-center cursor-pointer hover:border-accent/50 hover:bg-surface-3/30 transition-colors"
          onClick={() => fileRef.current?.click()}
        >
          <Upload className="w-8 h-8 text-muted mx-auto mb-2" />
          <p className="text-sm text-white font-medium">Rasm tanlang</p>
          <p className="text-xs text-muted mt-1">JPG, PNG</p>
          <input ref={fileRef} type="file" accept="image/*" className="hidden" onChange={pick} />
        </div>
      ) : (
        <div className="relative">
          <img src={preview} className="w-full h-48 object-cover rounded-xl border border-border" />
          {state === 'idle' && (
            <button onClick={reset}
              className="absolute top-2 right-2 bg-surface/80 hover:bg-surface text-white rounded-lg p-1.5 transition-colors">
              <XCircle className="w-4 h-4" />
            </button>
          )}
        </div>
      )}

      {/* Confirm: name already exists */}
      {state === 'confirm_name' && (
        <div className="bg-warning/10 border border-warning/25 rounded-xl px-4 py-3 space-y-3">
          <div className="flex items-start gap-2 text-warning text-sm">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span><span className="font-semibold">"{name.trim()}"</span> bazada mavjud. Rasmini yangilamoqchimisiz?</span>
          </div>
          <div className="flex gap-2">
            <button onClick={doEnroll} className="btn-primary py-1.5 px-4 text-xs flex-1 justify-center">
              Ha, yangilash
            </button>
            <button onClick={() => setState('idle')} className="btn-secondary py-1.5 px-4 text-xs flex-1 justify-center">
              Bekor qilish
            </button>
          </div>
        </div>
      )}

      {/* Warn: face already registered under different name */}
      {state === 'warn_face' && (
        <div className="bg-danger/10 border border-danger/25 rounded-xl px-4 py-3 space-y-3">
          <div className="flex items-start gap-2 text-danger text-sm">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>Bu yuz allaqachon <span className="font-semibold">"{warnName}"</span> nomi bilan saqlangan.</span>
          </div>
          <button onClick={() => setState('idle')} className="btn-secondary py-1.5 px-4 text-xs w-full justify-center">
            Tushundim
          </button>
        </div>
      )}

      {/* Result */}
      {msg && (
        <div className={`flex items-start gap-2 px-4 py-3 rounded-xl text-sm ${
          state === 'ok'
            ? 'bg-success/10 border border-success/20 text-success'
            : 'bg-danger/10 border border-danger/20 text-danger'
        }`}>
          {state === 'ok' ? <CheckCircle className="w-4 h-4 shrink-0 mt-0.5" /> : <XCircle className="w-4 h-4 shrink-0 mt-0.5" />}
          {msg}
        </div>
      )}

      {/* Buttons */}
      {state === 'ok' ? (
        <button onClick={reset} className="btn-secondary w-full justify-center py-2.5 text-sm">
          Yana bitta saqlash
        </button>
      ) : !['confirm_name', 'warn_face'].includes(state) && (
        <button
          onClick={enroll}
          disabled={!preview || !name.trim() || busy}
          className="btn-primary w-full justify-center py-2.5 text-sm disabled:opacity-40"
        >
          {busy
            ? <><Loader2 className="w-4 h-4 animate-spin" /> {state === 'checking' ? 'Tekshirilmoqda...' : 'Saqlanmoqda...'}</>
            : <><UserPlus className="w-4 h-4" /> Yuzni saqlash</>
          }
        </button>
      )}
    </div>
  )
}

// ── Tab 2: 1:1 Verify ─────────────────────────────────────────
function VerifyTab() {
  const fileRef = useRef<HTMLInputElement>(null!)
  const [name, setName] = useState('')
  const [preview, setPreview] = useState<string | null>(null)
  const [state, setState] = useState<'idle' | 'loading' | 'done'>('idle')
  const [result, setResult] = useState<any>(null)

  const pick = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]; if (!f) return
    const r = new FileReader()
    r.onload = ev => setPreview(ev.target?.result as string)
    r.readAsDataURL(f)
  }

  const verify = async () => {
    if (!preview || !name.trim()) return
    setState('loading')
    try {
      const d = await post('verify', { person_id: name.trim(), image: preview })
      setResult(d)
    } catch { setResult({ detail: 'Server xatosi' }) }
    setState('done')
  }

  const reset = () => { setState('idle'); setPreview(null); setName(''); setResult(null); if (fileRef.current) fileRef.current.value = '' }

  const matched = result && result.match === true
  const noFace = result && result.detail?.includes('yuz')

  return (
    <div className="space-y-4">
      <p className="text-muted text-sm text-center">Avval "Saqlash" tabida yuz saqlang, keyin shu yerda tekshiring</p>

      <input
        className="input w-full"
        placeholder="Tekshiriladigan ism (avval saqlangan)"
        value={name}
        onChange={e => setName(e.target.value)}
        disabled={state === 'loading'}
      />

      {!preview ? (
        <div
          className="border-2 border-dashed border-border rounded-xl p-8 text-center cursor-pointer hover:border-accent/50 hover:bg-surface-3/30 transition-colors"
          onClick={() => fileRef.current?.click()}
        >
          <Upload className="w-8 h-8 text-muted mx-auto mb-2" />
          <p className="text-sm text-white font-medium">Taqqoslanadigan rasm</p>
          <p className="text-xs text-muted mt-1">JPG, PNG</p>
          <input ref={fileRef} type="file" accept="image/*" className="hidden" onChange={pick} />
        </div>
      ) : (
        <div className="relative">
          <img src={preview} className="w-full h-48 object-cover rounded-xl border border-border" />
          {state === 'idle' && (
            <button onClick={() => { setPreview(null); if (fileRef.current) fileRef.current.value = '' }}
              className="absolute top-2 right-2 bg-surface/80 hover:bg-surface text-white rounded-lg p-1.5 transition-colors">
              <XCircle className="w-4 h-4" />
            </button>
          )}
        </div>
      )}

      {state === 'done' && result && (
        <div>
          {noFace ? (
            <div className="flex items-center gap-2 px-4 py-3 rounded-xl text-sm bg-warning/10 border border-warning/20 text-warning">
              <AlertCircle className="w-4 h-4 shrink-0" /> Rasmda yuz topilmadi
            </div>
          ) : (
            <div className={`px-4 py-3 rounded-xl border text-sm space-y-2 ${matched ? 'bg-success/10 border-success/20' : 'bg-danger/10 border-danger/20'}`}>
              <div className={`flex items-center gap-2 font-semibold ${matched ? 'text-success' : 'text-danger'}`}>
                {matched ? <CheckCircle className="w-5 h-5" /> : <XCircle className="w-5 h-5" />}
                {matched ? `"${name}" ekanligini tasdiqladik!` : `"${name}" emas yoki bazada yo'q`}
              </div>
              {result.confidence != null && (
                <div className="text-muted text-xs">
                  O'xshashlik: <span className="text-white font-mono">{(result.confidence * 100).toFixed(1)}%</span>
                  {result.threshold != null && ` · Minimal: ${(result.threshold * 100).toFixed(0)}%`}
                </div>
              )}
              {result.liveness_score != null && (
                <div className="text-muted text-xs">
                  Jonlilik: <span className="text-white font-mono">{(result.liveness_score * 100).toFixed(1)}%</span>
                </div>
              )}
            </div>
          )}

          <details className="group mt-3">
            <summary className="cursor-pointer text-muted text-xs hover:text-white flex items-center gap-1 select-none">
              <ChevronRight className="w-3 h-3 group-open:rotate-90 transition-transform" /> JSON javob
            </summary>
            <pre className="mt-2 bg-surface-3 rounded-xl p-3 text-xs text-green-400 overflow-auto max-h-32 font-mono">
              {JSON.stringify(result, null, 2)}
            </pre>
          </details>
        </div>
      )}

      {state === 'done' ? (
        <button onClick={reset} className="btn-secondary w-full justify-center py-2.5 text-sm">
          Qayta tekshirish
        </button>
      ) : (
        <button
          onClick={verify}
          disabled={!preview || !name.trim() || state === 'loading'}
          className="btn-primary w-full justify-center py-2.5 text-sm disabled:opacity-40"
        >
          {state === 'loading' ? <><Loader2 className="w-4 h-4 animate-spin" /> Tekshirilmoqda...</> : <><UserCheck className="w-4 h-4" /> 1:1 Tekshirish</>}
        </button>
      )}
    </div>
  )
}

// Corner bracket SVG for face frame
function Bracket({ pos }: { pos: 'tl' | 'tr' | 'bl' | 'br' }) {
  const size = 20, thick = 3
  const isTop = pos === 'tl' || pos === 'tr'
  const isLeft = pos === 'tl' || pos === 'bl'
  return (
    <svg width={size} height={size} className="absolute"
      style={{
        top: isTop ? 0 : 'auto', bottom: isTop ? 'auto' : 0,
        left: isLeft ? 0 : 'auto', right: isLeft ? 'auto' : 0,
      }}>
      {isLeft
        ? <path d={`M${thick/2},${size} L${thick/2},${thick/2} L${size},${thick/2}`} fill="none" stroke="currentColor" strokeWidth={thick} strokeLinecap="round"/>
        : <path d={`M${thick/2},${thick/2} L${size-thick/2},${thick/2} L${size-thick/2},${size}`} fill="none" stroke="currentColor" strokeWidth={thick} strokeLinecap="round"/>
      }
    </svg>
  )
}

// ── Tab 3: Real-time Camera via WebSocket ─────────────────────
function CameraTab() {
  const videoRef  = useRef<HTMLVideoElement>(null!)
  const streamRef = useRef<MediaStream | null>(null)
  const [phase, setPhase] = useState<'idle' | 'liveness' | 'found' | 'not_found' | 'spoof'>('idle')
  const [identified, setIdentified] = useState<{ name: string; confidence: number } | null>(null)
  const [error, setError] = useState('')

  const stopStream = () => {
    streamRef.current?.getTracks().forEach(t => t.stop())
    streamRef.current = null
  }

  const startCamera = async () => {
    setError(''); setIdentified(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 720 } }
      })
      streamRef.current = stream
      setPhase('liveness')
    } catch (e: any) {
      setError(e.name === 'NotAllowedError' ? 'Kamera ruxsati berilmadi.' : 'Kamera topilmadi yoki ishlamayapti.')
    }
  }

  const onLivenessSuccess = (result: IdentifyResult) => {
    stopStream()
    if (result.spoof) {
      setPhase('spoof')
    } else if (result.found && result.matches.length > 0) {
      setIdentified({ name: result.matches[0].person_id, confidence: result.matches[0].confidence })
      setPhase('found')
    } else {
      setPhase('not_found')
    }
  }

  const onSkip = () => {
    stopStream()
    setPhase('not_found')
  }

  const reset = () => {
    stopStream(); setPhase('idle'); setIdentified(null); setError('')
  }

  // Attach stream to video when liveness starts
  useEffect(() => {
    if (phase === 'liveness' && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current
      videoRef.current.play().catch(() => {})
    }
  }, [phase])

  useEffect(() => () => stopStream(), [])

  // ── Idle ─────────────────────────────────────────────────────
  if (phase === 'idle') return (
    <div className="space-y-4">
      <p className="text-muted text-sm text-center">Avval "Yuz saqlash" tabida ro'yxatdan o'ting</p>
      <div className="bg-black rounded-2xl overflow-hidden aspect-video flex flex-col items-center justify-center gap-4">
        <div className="w-20 h-20 rounded-full border-2 border-dashed border-gray-600 flex items-center justify-center">
          <Camera className="w-8 h-8 text-gray-500" />
        </div>
        <p className="text-gray-500 text-sm">Kamera o'chiq</p>
      </div>
      {error && (
        <div className="flex items-start gap-2 px-4 py-3 rounded-xl text-sm bg-danger/10 border border-danger/20 text-danger">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" /> {error}
        </div>
      )}
      <button onClick={startCamera} className="btn-primary w-full justify-center py-3 text-sm">
        <Camera className="w-4 h-4" /> Skanerlashni boshlash
      </button>
    </div>
  )

  // ── Liveness phase — camera + liveness + identify simultaneously ──
  if (phase === 'liveness') return (
    <div className="space-y-3">
      <p className="text-xs text-center text-muted">
        <span className="text-accent font-medium">Jonlilik + Identifikatsiya</span> — kamerani qarating
      </p>
      <div className="relative bg-black rounded-2xl overflow-hidden aspect-video">
        <video ref={videoRef} autoPlay playsInline muted
          className="w-full h-full object-cover"
          style={{ transform: 'scaleX(-1)' }}
        />

        {/* Corner brackets */}
        <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
          <div className="relative w-40 h-48 sm:w-52 sm:h-64 text-accent"
            style={{ filter: 'drop-shadow(0 0 6px rgba(99,102,241,0.7))' }}>
            <Bracket pos="tl" /><Bracket pos="tr" /><Bracket pos="bl" /><Bracket pos="br" />
            {/* Scan line */}
            <div className="absolute left-2 right-2 h-px bg-accent/60"
              style={{ animation: 'scanLine 2s linear infinite', top: 0 }} />
          </div>
        </div>

        {/* Bottom overlay */}
        <div className="absolute inset-0 flex flex-col justify-end pointer-events-none"
          style={{ background: 'linear-gradient(to top, rgba(0,0,0,0.8) 0%, transparent 55%)' }}>
          <div className="p-3 pointer-events-auto">
            <LivenessChallenge
              videoRef={videoRef}
              apiKey={API}
              onSuccess={onLivenessSuccess}
              onSkip={onSkip}
            />
          </div>
        </div>
      </div>
      <button onClick={reset} className="btn-secondary w-full justify-center py-2 text-xs">
        <CameraOff className="w-3.5 h-3.5" /> Bekor qilish
      </button>
      <style>{`
        @keyframes scanLine {
          0%   { top: 4px; opacity: 1; }
          90%  { top: calc(100% - 4px); opacity: 1; }
          100% { top: calc(100% - 4px); opacity: 0; }
        }
      `}</style>
    </div>
  )

  // ── Found ─────────────────────────────────────────────────────
  if (phase === 'found' && identified) return (
    <div className="space-y-4">
      <div className="bg-black rounded-2xl overflow-hidden aspect-video flex flex-col items-center justify-center gap-5 relative">
        <div className="absolute inset-0 bg-success/5 rounded-2xl" />
        <div className="absolute inset-0 rounded-2xl border-2 border-success/60"
          style={{ boxShadow: '0 0 40px rgba(34,197,94,0.25) inset' }} />
        <div className="w-16 h-16 rounded-full bg-success/20 border-2 border-success flex items-center justify-center z-10"
          style={{ boxShadow: '0 0 30px rgba(34,197,94,0.4)' }}>
          <CheckCircle className="w-8 h-8 text-success" />
        </div>
        <div className="text-center z-10 px-4">
          <p className="text-success text-xs font-medium tracking-widest uppercase mb-1">Tasdiqlandi</p>
          <p className="text-white text-2xl font-bold tracking-wide">{identified.name}</p>
          <p className="text-success/70 text-sm mt-1 font-mono">{(identified.confidence * 100).toFixed(1)}% mos</p>
        </div>
        <div className="absolute bottom-0 left-0 right-0 bg-success/10 border-t border-success/20 px-4 py-2 flex items-center justify-center gap-2">
          <ScanFace className="w-3.5 h-3.5 text-success" />
          <span className="text-success text-xs font-medium tracking-wider">KIRISH RUXSAT ETILDI</span>
        </div>
      </div>
      <button onClick={reset} className="btn-secondary w-full justify-center py-2.5 text-sm">
        <Camera className="w-4 h-4" /> Qayta skanerlash
      </button>
    </div>
  )

  // ── Spoof ─────────────────────────────────────────────────────
  if (phase === 'spoof') return (
    <div className="space-y-4">
      <div className="bg-black rounded-2xl overflow-hidden aspect-video flex flex-col items-center justify-center gap-5 relative">
        <div className="absolute inset-0 bg-warning/5 rounded-2xl" />
        <div className="absolute inset-0 rounded-2xl border-2 border-warning/60"
          style={{ boxShadow: '0 0 40px rgba(234,179,8,0.2) inset' }} />
        <div className="w-16 h-16 rounded-full bg-warning/20 border-2 border-warning flex items-center justify-center z-10">
          <AlertCircle className="w-8 h-8 text-warning" />
        </div>
        <div className="text-center z-10 px-4">
          <p className="text-warning text-xs font-medium tracking-widest uppercase mb-1">Soxta yuz</p>
          <p className="text-white text-xl font-bold">Rasm yoki ekran aniqlandi</p>
        </div>
        <div className="absolute bottom-0 left-0 right-0 bg-warning/10 border-t border-warning/20 px-4 py-2 flex items-center justify-center gap-2">
          <ScanFace className="w-3.5 h-3.5 text-warning" />
          <span className="text-warning text-xs font-medium tracking-wider">KIRISH TAQIQLANDI</span>
        </div>
      </div>
      <button onClick={reset} className="btn-secondary w-full justify-center py-2.5 text-sm">
        <Camera className="w-4 h-4" /> Qayta skanerlash
      </button>
    </div>
  )

  // ── Not found ─────────────────────────────────────────────────
  return (
    <div className="space-y-4">
      <div className="bg-black rounded-2xl overflow-hidden aspect-video flex flex-col items-center justify-center gap-5 relative">
        <div className="absolute inset-0 bg-danger/5 rounded-2xl" />
        <div className="absolute inset-0 rounded-2xl border-2 border-danger/60"
          style={{ boxShadow: '0 0 40px rgba(239,68,68,0.2) inset' }} />
        <div className="w-16 h-16 rounded-full bg-danger/20 border-2 border-danger flex items-center justify-center z-10">
          <XCircle className="w-8 h-8 text-danger" />
        </div>
        <div className="text-center z-10 px-4">
          <p className="text-danger text-xs font-medium tracking-widest uppercase mb-1">Topilmadi</p>
          <p className="text-white text-xl font-bold">Yuz bazada yo'q</p>
        </div>
        <div className="absolute bottom-0 left-0 right-0 bg-danger/10 border-t border-danger/20 px-4 py-2 flex items-center justify-center gap-2">
          <ScanFace className="w-3.5 h-3.5 text-danger" />
          <span className="text-danger text-xs font-medium tracking-wider">KIRISH TAQIQLANDI</span>
        </div>
      </div>
      <button onClick={reset} className="btn-secondary w-full justify-center py-2.5 text-sm">
        <Camera className="w-4 h-4" /> Qayta skanerlash
      </button>
    </div>
  )
}

// ── Demo Persons Panel ────────────────────────────────────────
interface Person { id: string; external_id: string; created_at: string }
interface DupPair { names: [string, string]; similarity: number }

function timeAgo(iso: string): string {
  const diff = Math.floor((Date.now() - new Date(iso).getTime()) / 1000)
  if (diff < 60)   return `${diff}s oldin`
  if (diff < 3600) return `${Math.floor(diff / 60)}m oldin`
  if (diff < 86400) return `${Math.floor(diff / 3600)}s oldin`
  return `${Math.floor(diff / 86400)}k oldin`
}

function avatarColor(name: string): string {
  const colors = [
    'bg-violet-500', 'bg-blue-500', 'bg-emerald-500',
    'bg-rose-500', 'bg-amber-500', 'bg-cyan-500', 'bg-pink-500',
  ]
  let h = 0
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) % colors.length
  return colors[h]
}

function Avatar({ name, size = 'sm' }: { name: string; size?: 'sm' | 'xs' }) {
  const dim = size === 'xs' ? 'w-6 h-6' : 'w-8 h-8'
  const txt = size === 'xs' ? 'text-[10px]' : 'text-xs'
  return (
    <div className={`${dim} rounded-full ${avatarColor(name)} flex items-center justify-center shrink-0`}>
      <span className={`text-white ${txt} font-bold`}>{name.slice(0, 2).toUpperCase()}</span>
    </div>
  )
}

function DemoPersonsPanel({ refreshKey }: { refreshKey: number }) {
  const [persons, setPersons]   = useState<Person[]>([])
  const [dups, setDups]         = useState<DupPair[]>([])
  const [loading, setLoading]   = useState(true)
  const [spinning, setSpinning] = useState(false)
  const [deleting, setDeleting] = useState<string | null>(null)

  const remove = async (externalId: string) => {
    setDeleting(externalId)
    try {
      await fetch(`/api/persons/${encodeURIComponent(externalId)}`, {
        method: 'DELETE',
        credentials: 'include',
        headers: { 'x-api-key': API },
      })
      setPersons(prev => prev.filter(p => p.external_id !== externalId))
      setDups(prev => prev.filter(d => !d.names.includes(externalId)))
    } finally {
      setDeleting(null)
    }
  }

  const load = useCallback(async (showSpin = false) => {
    if (showSpin) setSpinning(true)
    try {
      const [pRes, dRes] = await Promise.all([
        fetch('/api/persons',            { credentials: 'include', headers: { 'x-api-key': API } }),
        fetch('/api/persons/duplicates', { credentials: 'include', headers: { 'x-api-key': API } }),
      ])
      if (pRes.ok) setPersons(await pRes.json())
      if (dRes.ok) setDups(await dRes.json())
    } finally {
      setLoading(false)
      setSpinning(false)
    }
  }, [])

  useEffect(() => { load() }, [refreshKey])

  // Build set of names that appear in duplicate pairs
  const dupNames = new Set(dups.flatMap(d => d.names))

  return (
    <div className="mt-4 card !p-0 overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-border">
        <div className="flex items-center gap-2">
          <Users className="w-4 h-4 text-accent" />
          <span className="text-sm font-semibold text-white">Demo bazasi</span>
          {!loading && (
            <span className="text-xs font-bold bg-accent/15 text-accent px-2 py-0.5 rounded-full">
              {persons.length} ta yuz
            </span>
          )}
          {!loading && dups.length > 0 && (
            <span className="text-xs font-bold bg-warning/15 text-warning px-2 py-0.5 rounded-full flex items-center gap-1">
              <AlertCircle className="w-3 h-3" /> {dups.length} dublikat
            </span>
          )}
        </div>
        <button
          onClick={() => load(true)}
          className="text-muted hover:text-white transition-colors"
          title="Yangilash"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${spinning ? 'animate-spin' : ''}`} />
        </button>
      </div>

      {/* Duplicates section */}
      {!loading && dups.length > 0 && (
        <div className="border-b border-border bg-warning/5 px-3 py-2.5 space-y-2">
          <p className="text-xs font-semibold text-warning flex items-center gap-1.5">
            <AlertCircle className="w-3.5 h-3.5" /> Bir xil yuz, turli nomlar
          </p>
          <div className="space-y-1.5">
            {dups.map((d, i) => (
              <div key={i} className="flex items-center gap-2 bg-warning/8 rounded-xl px-3 py-2">
                <Avatar name={d.names[0]} size="xs" />
                <span className="text-sm font-medium text-white">{d.names[0]}</span>
                <span className="text-warning/60 text-xs mx-0.5">↔</span>
                <Avatar name={d.names[1]} size="xs" />
                <span className="text-sm font-medium text-white">{d.names[1]}</span>
                <span className="ml-auto text-xs font-mono text-warning/80 shrink-0">
                  {(d.similarity * 100).toFixed(1)}%
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Body — persons list */}
      <div className="p-3">
        {loading ? (
          <div className="flex items-center justify-center py-6 gap-2 text-muted text-sm">
            <Loader2 className="w-4 h-4 animate-spin" /> Yuklanmoqda...
          </div>
        ) : persons.length === 0 ? (
          <div className="text-center py-6 text-muted text-sm">
            <Users className="w-8 h-8 mx-auto mb-2 opacity-30" />
            Hali hech kim saqlanmagan
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-1.5 max-h-52 overflow-y-auto pr-0.5">
            {persons.map((p, i) => {
              const isDup = dupNames.has(p.external_id)
              return (
                <div key={p.id}
                  className={`flex items-center gap-3 px-3 py-2 rounded-xl transition-colors group ${
                    isDup ? 'bg-warning/8 hover:bg-warning/12' : 'bg-surface-3/50 hover:bg-surface-3'
                  }`}
                >
                  <Avatar name={p.external_id} />

                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-1.5">
                      <p className="text-sm font-medium text-white truncate">{p.external_id}</p>
                      {isDup && <AlertCircle className="w-3 h-3 text-warning shrink-0" />}
                    </div>
                    <p className="text-xs text-muted">{timeAgo(p.created_at)}</p>
                  </div>

                  <button
                    onClick={() => remove(p.external_id)}
                    disabled={deleting === p.external_id}
                    className="opacity-0 group-hover:opacity-100 transition-opacity text-muted hover:text-danger disabled:opacity-40 shrink-0"
                    title="O'chirish"
                  >
                    {deleting === p.external_id
                      ? <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      : <Trash2 className="w-3.5 h-3.5" />}
                  </button>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}

// ── Main Demo Section ─────────────────────────────────────────
const TABS = [
  { id: 'enroll', label: "Yuz saqlash", icon: UserPlus },
  { id: 'verify', label: '1:1 Tekshirish', icon: UserCheck },
  { id: 'camera', label: 'Jonli kamera', icon: Camera },
]

export default function DemoSection() {
  const [tab, setTab]           = useState('enroll')
  const [refreshKey, setRefreshKey] = useState(0)

  const onEnrolled = () => setRefreshKey(k => k + 1)

  return (
    <section id="demo" className="py-14 sm:py-20 px-4 sm:px-6 bg-surface-2">
      <div className="max-w-xl mx-auto">
        <div className="text-center mb-8 sm:mb-10">
          <h2 className="text-2xl sm:text-3xl font-bold mb-3 sm:mb-4">Real-time demo</h2>
          <p className="text-muted text-sm sm:text-base">
            Yuzingizni saqlang, keyin tekshiring — haqiqiy API ishlatilmoqda
          </p>
        </div>

        {/* How-to hint */}
        <div className="flex flex-col sm:flex-row gap-2 mb-6 text-xs text-muted">
          {['1. "Yuz saqlash" da rasm va ism kiriting', '2. Saqlang', '3. Kamera yoki rasm bilan tekshiring'].map((s, i) => (
            <div key={i} className="flex-1 flex items-center gap-2 bg-surface-3 rounded-xl px-3 py-2">
              <span className="w-5 h-5 rounded-full bg-accent text-white text-xs flex items-center justify-center shrink-0 font-bold">
                {i + 1}
              </span>
              <span>{s.replace(/^\d+\. /, '')}</span>
            </div>
          ))}
        </div>

        <div className="card !p-0 overflow-hidden">
          {/* Tabs */}
          <div className="flex border-b border-border">
            {TABS.map(t => (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={`flex-1 flex items-center justify-center gap-1.5 py-3 sm:py-3.5 text-xs sm:text-sm font-medium transition-colors ${
                  tab === t.id
                    ? 'bg-accent/10 text-accent border-b-2 border-accent'
                    : 'text-muted hover:text-white hover:bg-surface-3'
                }`}
              >
                <t.icon className="w-3.5 h-3.5 sm:w-4 sm:h-4 shrink-0" />
                <span className="hidden xs:inline sm:inline">{t.label}</span>
              </button>
            ))}
          </div>

          {/* Tab content */}
          <div className="p-4 sm:p-6">
            {tab === 'enroll' && <EnrollTab onEnrolled={onEnrolled} />}
            {tab === 'verify' && <VerifyTab />}
            {tab === 'camera' && <CameraTab />}
          </div>
        </div>

        {/* Demo persons panel */}
        <DemoPersonsPanel refreshKey={refreshKey} />

        <p className="mt-3 sm:mt-4 text-center text-xs text-muted">
          Demo org API key ishlatilmoqda · Ma'lumotlar vaqtincha saqlanadi
        </p>
      </div>
    </section>
  )
}
