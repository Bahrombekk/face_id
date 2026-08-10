import { useState, useRef, useEffect } from 'react'
import {
  CheckCircle, XCircle,
  Camera, CameraOff, ScanFace, AlertCircle,
} from 'lucide-react'
import LivenessChallenge, { IdentifyResult } from '../LivenessChallenge'

// Corner bracket SVG
function Bracket({ pos }: { pos: 'tl' | 'tr' | 'bl' | 'br' }) {
  const size = 20, thick = 3
  const isTop = pos === 'tl' || pos === 'tr'
  const isLeft = pos === 'tl' || pos === 'bl'
  return (
    <svg width={size} height={size} className="absolute"
      style={{ top: isTop ? 0 : 'auto', bottom: isTop ? 'auto' : 0, left: isLeft ? 0 : 'auto', right: isLeft ? 'auto' : 0 }}>
      {isLeft
        ? <path d={`M${thick/2},${size} L${thick/2},${thick/2} L${size},${thick/2}`} fill="none" stroke="currentColor" strokeWidth={thick} strokeLinecap="round"/>
        : <path d={`M${thick/2},${thick/2} L${size-thick/2},${thick/2} L${size-thick/2},${size}`} fill="none" stroke="currentColor" strokeWidth={thick} strokeLinecap="round"/>
      }
    </svg>
  )
}

// ── Tab 3: Camera (WebSocket liveness + identify) ─────────────
export { Bracket }

export function CameraTab({ apiKey }: { apiKey: string }) {
  const videoRef  = useRef<HTMLVideoElement>(null!)
  const streamRef = useRef<MediaStream | null>(null)
  const [phase, setPhase] = useState<'idle' | 'liveness' | 'found' | 'not_found' | 'spoof'>('idle')
  const [identified, setIdentified] = useState<{ name: string; confidence: number } | null>(null)
  const [error, setError] = useState('')

  const stopStream = () => {
    streamRef.current?.getTracks().forEach(t => t.stop())
    streamRef.current = null
    if (videoRef.current) videoRef.current.srcObject = null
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

  const onSkip = () => { stopStream(); setPhase('not_found') }
  const reset  = () => { stopStream(); setPhase('idle'); setIdentified(null); setError('') }

  useEffect(() => {
    if (phase === 'liveness' && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current
      videoRef.current.play().catch(() => {})
    }
  }, [phase])

  useEffect(() => () => stopStream(), [])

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
        <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
          <div className="relative w-40 h-48 sm:w-52 sm:h-64 text-accent"
            style={{ filter: 'drop-shadow(0 0 6px rgba(99,102,241,0.7))' }}>
            <Bracket pos="tl" /><Bracket pos="tr" /><Bracket pos="bl" /><Bracket pos="br" />
            <div className="absolute left-2 right-2 h-px bg-accent/60"
              style={{ animation: 'scanLine 2s linear infinite', top: 0 }} />
          </div>
        </div>
        <div className="absolute inset-0 flex flex-col justify-end pointer-events-none"
          style={{ background: 'linear-gradient(to top, rgba(0,0,0,0.8) 0%, transparent 55%)' }}>
          <div className="p-3 pointer-events-auto">
            <LivenessChallenge
              videoRef={videoRef}
              apiKey={apiKey}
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
