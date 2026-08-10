import { useState, useRef, useEffect } from 'react'
import {
  Upload, CheckCircle, XCircle, Loader2,
  Camera, CameraOff, ScanFace,
  AlertCircle, ShieldCheck,
} from 'lucide-react'
import LivenessChallenge, { IdentifyResult } from '../LivenessChallenge'
import { makeApi } from './api'
import { Bracket } from './CameraTab'

// ── Tab 4: Live 1:1 Verify ────────────────────────────────────
export function LiveVerifyTab({ apiKey }: { apiKey: string }) {
  const { apiPost } = makeApi(apiKey)
  const videoRef  = useRef<HTMLVideoElement>(null!)
  const streamRef = useRef<MediaStream | null>(null)
  const fileRef   = useRef<HTMLInputElement>(null!)

  type Phase =
    | 'setup'          // ID + rasm kiriting
    | 'pre_checking'   // yuklangan rasm ↔ baza tekshirilmoqda
    | 'pre_ok'         // rasm baza bilan mos — kamera tayyor
    | 'pre_warn'       // rasm baza bilan mos emas — ogohlantirish
    | 'liveness'       // live kamera + WS anti-spoof
    | 'match'          // tasdiqlandi
    | 'no_match'       // mos kelmadi
    | 'not_enrolled'   // bazada yo'q
    | 'spoof'          // soxta yuz
    | 'compare_error'  // server xatosi — compare bajarilmadi

  const [phase,        setPhase]        = useState<Phase>('setup')
  const [personId,     setPersonId]     = useState('')
  const [refPhoto,     setRefPhoto]     = useState<string | null>(null)
  const [preResult,    setPreResult]    = useState<{ match: boolean; confidence: number } | null>(null)
  const [liveConf,     setLiveConf]     = useState<number | null>(null)
  const [camError,     setCamError]     = useState('')
  const [compareErr,   setCompareErr]   = useState('')
  const [photoSaved,   setPhotoSaved]   = useState<{ saved: boolean; db_conf: number; slot2?: boolean; slot3?: boolean } | null>(null)
  const [topCandidate, setTopCandidate] = useState<{ person_id: string; confidence: number } | null>(null)
  const capturedRef    = useRef<string | null>(null)

  const stopStream = () => {
    streamRef.current?.getTracks().forEach(t => t.stop())
    streamRef.current = null
    if (videoRef.current) videoRef.current.srcObject = null
  }

  // ── Rasm ↔ baza tekshirish + kamera ochish (fonda) ──────────
  const preCheck = async () => {
    if (!personId.trim() || !refPhoto) return
    setPhase('pre_checking')
    // DB tekshiruvi fonda — natija saqlanadi, asosiy oqimni bloklamas
    apiPost('verify', { person_id: personId.trim(), image: refPhoto })
      .then(d => setPreResult({ match: d.match === true, confidence: d.confidence ?? 0 }))
      .catch(() => setPreResult(null))  // DB bo'sh yoki ulanmasa ham davom etaveradi
    // Kamerani shu zahoti ochish
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 720 } }
      })
      streamRef.current = stream
      setPhase('liveness')
    } catch (e: any) {
      setCamError(e.name === 'NotAllowedError' ? 'Kamera ruxsati berilmadi.' : 'Kamera topilmadi.')
      setPhase('pre_warn')  // kamera ishlamasa pre_warn — foydalanuvchi qayta uruna oladi
    }
  }

  // ── Kamera ochish (to'g'ridan) ──────────────────────────────
  const openCamera = async () => {
    setCamError('')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 720 } }
      })
      streamRef.current = stream
      setPhase('liveness')
    } catch (e: any) {
      setCamError(e.name === 'NotAllowedError' ? 'Kamera ruxsati berilmadi.' : 'Kamera topilmadi.')
      setPhase(preResult?.match ? 'pre_ok' : 'pre_warn')
    }
  }

  // ── Liveness natijasi ───────────────────────────────────────
  // Asosiy logika: live yuz ↔ yuklangan rasm (DB shart emas)
  const onLivenessSuccess = async (result: IdentifyResult) => {
    stopStream()
    if (result.spoof) { setPhase('spoof'); return }

    // Kamera kadri bo'lmasa ham davom et — refPhoto bilan solishtirish baribir ishlaydi
    capturedRef.current = result.capturedImage ?? null
    if (!result.capturedImage || !refPhoto) {
      setPhase('no_match')
      return
    }

    setTopCandidate(result.top_candidate ?? null)

    try {
      // Asosiy 1:1 solishtirish: live yuz ↔ yuklangan rasm (DB kerak emas)
      const cmp = await apiPost('compare', { image1: refPhoto, image2: result.capturedImage, person_id: personId.trim() })
      const matched = cmp.same_person === true
      setLiveConf(cmp.similarity ?? 0)
      setPhase(matched ? 'match' : 'no_match')

      if (matched) {
        // Ixtiyoriy: DB da bor bo'lsa slot 2/3 ni yangilash — yo'q bo'lsa jim o'tadi
        apiPost(`persons/${encodeURIComponent(personId.trim())}/live-photo`, {
          ref_photo_b64:  refPhoto,
          live_photo_b64: result.capturedImage,
        }).then(saveRes => setPhotoSaved({
          saved:   saveRes.slot2_updated || saveRes.slot3_updated,
          db_conf: saveRes.db_conf ?? 0,
          slot2:   saveRes.slot2_updated,
          slot3:   saveRes.slot3_updated,
        })).catch(() => setPhotoSaved(null))
      }
    } catch (e: any) {
      // Server xatosi — compare bajarilmadi
      const detail = e?.detail || e?.message || 'Noma\'lum xato'
      const is403 = e?.status === 403
      setCompareErr(is403
        ? `Loyihada "compare" API yoqilmagan. Loyiha sozlamalaridan "compare" ni faollashtiring.\n(${detail})`
        : detail
      )
      setPhase('compare_error')
    }
  }

  const onSkip = () => {
    stopStream()
    // Liveness o'tkazib yuborildi — natija yo'q, lekin setup'ga qaytmaymiz
    setPhase('no_match')
  }

  const reset = () => {
    stopStream()
    setPhase('setup')
    setPersonId('')
    setRefPhoto(null)
    setPreResult(null)
    setLiveConf(null)
    setCamError('')
    setCompareErr('')
    setPhotoSaved(null)
    setTopCandidate(null)
    capturedRef.current = null
    if (fileRef.current) fileRef.current.value = ''
  }

  useEffect(() => {
    if (phase === 'liveness' && videoRef.current && streamRef.current) {
      videoRef.current.srcObject = streamRef.current
      videoRef.current.play().catch(() => {})
    }
  }, [phase])

  useEffect(() => () => stopStream(), [])

  // ── Person badge (qayta ishlatiladi) ────────────────────────
  const PersonBadge = ({ label = 'Tekshirilayotgan shaxs', extra }: { label?: string; extra?: React.ReactNode }) => (
    <div className="flex items-center gap-3 px-3 py-2 bg-surface-3 rounded-xl border border-border">
      {refPhoto ? (
        <img src={refPhoto} className="w-10 h-10 rounded-lg object-cover shrink-0 border border-border" />
      ) : (
        <div className="w-10 h-10 rounded-lg bg-accent/10 flex items-center justify-center shrink-0">
          <span className="text-accent text-sm font-bold">{personId[0]?.toUpperCase()}</span>
        </div>
      )}
      <div className="min-w-0 flex-1">
        <p className="text-xs text-muted">{label}</p>
        <p className="text-white text-sm font-semibold truncate">{personId}</p>
      </div>
      {extra}
    </div>
  )

  // ── Setup ───────────────────────────────────────────────────
  if (phase === 'setup') return (
    <div className="space-y-4">
      <p className="text-muted text-sm text-center">
        Hodim ID va <strong className="text-white">majburiy</strong> taqqoslash rasmini kiriting
      </p>
      <input
        className="input w-full"
        placeholder="Hodim ID (masalan: 30108873950068)"
        value={personId}
        onChange={e => setPersonId(e.target.value)}
      />
      {!refPhoto ? (
        <div
          className="border-2 border-dashed border-border rounded-xl p-6 text-center cursor-pointer hover:border-accent/50 hover:bg-surface-3/30 transition-colors"
          onClick={() => fileRef.current?.click()}
        >
          <Upload className="w-7 h-7 text-muted mx-auto mb-2" />
          <p className="text-sm text-white font-medium">Taqqoslash rasmi</p>
          <p className="text-xs text-muted mt-0.5">Hodimning haqiqiy rasmi — bazadagi bilan solishtirish uchun</p>
          <input ref={fileRef} type="file" accept="image/*" className="hidden"
            onChange={e => {
              const f = e.target.files?.[0]; if (!f) return
              const r = new FileReader()
              r.onload = ev => setRefPhoto(ev.target?.result as string)
              r.readAsDataURL(f)
            }}
          />
        </div>
      ) : (
        <div className="relative">
          <img src={refPhoto} className="w-full h-36 object-cover rounded-xl border border-border" />
          <button onClick={() => { setRefPhoto(null); if (fileRef.current) fileRef.current.value = '' }}
            className="absolute top-2 right-2 bg-surface/80 hover:bg-surface text-white rounded-lg p-1.5">
            <XCircle className="w-4 h-4" />
          </button>
        </div>
      )}
      <button
        onClick={preCheck}
        disabled={!personId.trim() || !refPhoto}
        className="btn-primary w-full justify-center py-3 text-sm disabled:opacity-40"
      >
        <ShieldCheck className="w-4 h-4" /> Rasm va bazani solishtirish
      </button>
    </div>
  )

  // ── Pre-checking ────────────────────────────────────────────
  if (phase === 'pre_checking') return (
    <div className="space-y-4">
      <PersonBadge label="Tekshirilmoqda..." />
      <div className="py-10 flex flex-col items-center gap-3 text-muted">
        <Loader2 className="w-8 h-8 animate-spin text-accent" />
        <p className="text-sm">Rasm ↔ baza taqqoslanmoqda...</p>
      </div>
    </div>
  )

  // ── Pre-check: OK ───────────────────────────────────────────
  if (phase === 'pre_ok') return (
    <div className="space-y-4">
      <PersonBadge label="Shaxs tasdiqlandi" />
      <div className="flex items-start gap-3 px-4 py-3 rounded-xl bg-success/10 border border-success/20">
        <CheckCircle className="w-5 h-5 text-success shrink-0 mt-0.5" />
        <div>
          <p className="text-success text-sm font-semibold">Rasm bazadagi yuz bilan mos!</p>
          <p className="text-success/70 text-xs mt-0.5 font-mono">
            O'xshashlik: {preResult ? (preResult.confidence * 100).toFixed(1) : '—'}%
          </p>
          <p className="text-muted text-xs mt-1">Endi kamerani ochib jonli tekshirish mumkin.</p>
        </div>
      </div>
      {camError && (
        <div className="flex items-start gap-2 px-4 py-3 rounded-xl text-sm bg-danger/10 border border-danger/20 text-danger">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" /> {camError}
        </div>
      )}
      <div className="flex gap-2">
        <button onClick={reset} className="btn-secondary flex-1 justify-center py-2.5 text-sm">Qayta boshlash</button>
        <button onClick={openCamera} className="btn-primary flex-1 justify-center py-2.5 text-sm">
          <Camera className="w-4 h-4" /> Kamera ochish
        </button>
      </div>
    </div>
  )

  // ── Pre-check: Warning (DB da yo'q yoki mos emas) ───────────
  if (phase === 'pre_warn') return (
    <div className="space-y-4">
      <PersonBadge label="Ma'lumot" />
      <div className="flex items-start gap-3 px-4 py-3 rounded-xl bg-surface-3 border border-border">
        <AlertCircle className="w-5 h-5 text-muted shrink-0 mt-0.5" />
        <div>
          <p className="text-white text-sm font-semibold">"{personId}" bazada topilmadi yoki mos emas</p>
          {preResult && preResult.confidence > 0 && (
            <p className="text-muted text-xs mt-0.5 font-mono">
              Bazada o'xshashlik: {(preResult.confidence * 100).toFixed(1)}%
            </p>
          )}
          <p className="text-muted text-xs mt-1">
            Jonli 1:1 solishtirish yuklangan rasm asosida ishlaydi — bazasiz ham ishlaydi.
          </p>
        </div>
      </div>
      {camError && (
        <div className="flex items-start gap-2 px-4 py-3 rounded-xl text-sm bg-danger/10 border border-danger/20 text-danger">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" /> {camError}
        </div>
      )}
      <div className="flex gap-2">
        <button onClick={reset} className="btn-secondary flex-1 justify-center py-2.5 text-sm">Qayta boshlash</button>
        <button onClick={openCamera} className="btn-primary flex-1 justify-center py-2.5 text-sm">
          <Camera className="w-4 h-4" /> Kamera ochish
        </button>
      </div>
    </div>
  )

  // ── Liveness phase ──────────────────────────────────────────
  if (phase === 'liveness') return (
    <div className="space-y-3">
      <PersonBadge
        label="Jonli tekshirish"
        extra={
          <span className="flex items-center gap-1 text-xs text-accent shrink-0 ml-auto">
            <ShieldCheck className="w-3.5 h-3.5" /> Anti-spoof
          </span>
        }
      />
      <p className="text-xs text-center text-muted">
        <span className="text-accent font-medium">Jonlilik + 1:1 Tekshirish</span> — kamerani qarating
      </p>
      <div className="relative bg-black rounded-2xl overflow-hidden aspect-video">
        <video ref={videoRef} autoPlay playsInline muted
          className="w-full h-full object-cover" style={{ transform: 'scaleX(-1)' }} />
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
            <LivenessChallenge videoRef={videoRef} apiKey={apiKey} personId={personId} onSuccess={onLivenessSuccess} onSkip={onSkip} />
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

  // ── Natija ekranlar ─────────────────────────────────────────
  type RProps = { color: string; icon: any; badge: string; title: string; sub: string; bg: string; border: string; allow: boolean }
  const ResultScreen = ({ color, icon: Icon, badge, title, sub, bg, border, allow }: RProps) => (
    <div className="space-y-4">
      <PersonBadge label="Tekshirilgan shaxs" />
      <div className="bg-black rounded-2xl overflow-hidden aspect-video flex flex-col items-center justify-center gap-5 relative">
        <div className={`absolute inset-0 ${bg} rounded-2xl`} />
        <div className={`absolute inset-0 rounded-2xl border-2 ${border}`} />
        <div className={`w-16 h-16 rounded-full ${bg} border-2 ${border} flex items-center justify-center z-10`}>
          <Icon className={`w-8 h-8 ${color}`} />
        </div>
        <div className="text-center z-10 px-4">
          <p className={`${color} text-xs font-medium tracking-widest uppercase mb-1`}>{badge}</p>
          <p className="text-white text-2xl font-bold tracking-wide">{title}</p>
          {sub && <p className={`text-sm mt-1 font-mono ${color}`} style={{ opacity: 0.7 }}>{sub}</p>}
        </div>
        <div className={`absolute bottom-0 left-0 right-0 ${bg} border-t ${border} px-4 py-2 flex items-center justify-center gap-2`}>
          <ScanFace className={`w-3.5 h-3.5 ${color}`} />
          <span className={`${color} text-xs font-medium tracking-wider`}>
            {allow ? 'KIRISH RUXSAT ETILDI' : 'KIRISH TAQIQLANDI'}
          </span>
        </div>
      </div>
      {/* Pre-check result summary */}
      {preResult && (
        <div className={`flex items-center gap-2 px-3 py-2 rounded-xl text-xs border ${
          preResult.match ? 'bg-success/5 border-success/20 text-success/80' : 'bg-warning/5 border-warning/20 text-warning/80'
        }`}>
          {preResult.match ? <CheckCircle className="w-3.5 h-3.5 shrink-0" /> : <AlertCircle className="w-3.5 h-3.5 shrink-0" />}
          Oldindan tekshiruv: rasm ↔ baza {preResult.match ? 'mos' : 'mos emas'} ({(preResult.confidence * 100).toFixed(1)}%)
        </div>
      )}
      <button onClick={reset} className="btn-secondary w-full justify-center py-2.5 text-sm">
        <Camera className="w-4 h-4" /> Qayta tekshirish
      </button>
    </div>
  )

  if (phase === 'match') return (
    <div className="space-y-3">
      <ResultScreen color="text-success" icon={CheckCircle} badge="Tasdiqlandi"
        title={personId} sub={liveConf != null ? `Rasm ↔ Live: ${(liveConf * 100).toFixed(1)}%` : ''}
        bg="bg-success/10" border="border-success/60" allow={true} />
      {photoSaved !== null && (
        <div className={`text-xs px-3 py-2 rounded-lg border space-y-0.5 ${photoSaved.saved ? 'bg-accent/10 border-accent/40 text-accent' : 'bg-surface-3 border-border text-muted'}`}>
          <div>DB mos: {(photoSaved.db_conf * 100).toFixed(1)}%</div>
          <div>Taqqoslash rasmi (slot 2): {photoSaved.slot2 ? '✓ yangilandi' : '— yangilanmadi'}</div>
          <div>Live rasm (slot 3): {photoSaved.slot3 ? '✓ yangilandi' : '— yangilanmadi'}</div>
        </div>
      )}
    </div>
  )
  if (phase === 'compare_error') return (
    <div className="space-y-4">
      <PersonBadge label="Xato yuz berdi" />
      <div className="flex items-start gap-3 px-4 py-3 rounded-xl bg-danger/10 border border-danger/20">
        <AlertCircle className="w-5 h-5 text-danger shrink-0 mt-0.5" />
        <div>
          <p className="text-danger text-sm font-semibold">Taqqoslash bajarilmadi</p>
          <p className="text-danger/70 text-xs mt-1 whitespace-pre-line">{compareErr || 'Server bilan ulanishda xato. Tarmoqni tekshirib qayta urining.'}</p>
        </div>
      </div>
      <div className="flex gap-2">
        <button onClick={reset} className="btn-secondary flex-1 justify-center py-2.5 text-sm">Qayta boshlash</button>
        <button onClick={openCamera} className="btn-primary flex-1 justify-center py-2.5 text-sm">
          <Camera className="w-4 h-4" /> Qayta urinish
        </button>
      </div>
    </div>
  )
  if (phase === 'spoof') return (
    <ResultScreen color="text-warning" icon={AlertCircle} badge="Soxta yuz"
      title="Rasm yoki ekran aniqlandi" sub=""
      bg="bg-warning/10" border="border-warning/60" allow={false} />
  )
  if (phase === 'no_match') return (
    <div className="space-y-3">
      <ResultScreen color="text-danger" icon={XCircle} badge="Mos emas"
        title={`"${personId}" emas`} sub="Boshqa shaxs yoki yuz saqlanmagan"
        bg="bg-danger/10" border="border-danger/60" allow={false} />
      {topCandidate && (
        <div className="text-xs px-3 py-2 rounded-lg border bg-surface-3 border-border text-muted">
          Eng yaqin: <span className="text-white font-medium">{topCandidate.person_id}</span>
          {' '}({(topCandidate.confidence * 100).toFixed(1)}%)
        </div>
      )}
    </div>
  )
  return (
    <div className="space-y-3">
      <ResultScreen color="text-danger" icon={XCircle} badge="Topilmadi"
        title="Bazada yo'q" sub={`"${personId}" ro'yxatdan o'tmagan`}
        bg="bg-danger/10" border="border-danger/60" allow={false} />
      {topCandidate && (
        <div className="text-xs px-3 py-2 rounded-lg border bg-surface-3 border-border text-muted">
          Eng yaqin topilgan: <span className="text-white font-medium">{topCandidate.person_id}</span>
          {' '}({(topCandidate.confidence * 100).toFixed(1)}%)
        </div>
      )}
    </div>
  )
}
