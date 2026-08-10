import { useState } from 'react'
import {
  ScanFace, CheckCircle2, XCircle, Loader2, Upload, Camera,
  Info, ChevronRight,
} from 'lucide-react'
import api from '../../api/client'

type Mode = 'identify' | 'verify' | 'enroll'

const MODE_INFO: Record<Mode, { title: string; desc: string; color: string }> = {
  identify: {
    title: '1:N Aniqlash',
    desc: 'Rasmni bazadagi barcha hodimlar bilan solishtiradi va eng yaqin mosliklarni qaytaradi.',
    color: 'text-accent',
  },
  verify: {
    title: '1:1 Tasdiqlash',
    desc: 'Berilgan rasim va Person ID juftligini tekshiradi — bir xil odammi?',
    color: 'text-warning',
  },
  enroll: {
    title: "Ro'yxatdan o'tkazish",
    desc: "Yangi yuz vektorini bazaga saqlaydi. Person ID — hodimning unikal identifikatori.",
    color: 'text-success',
  },
}

export default function Verify() {
  const [mode, setMode] = useState<Mode>('identify')
  const [image, setImage] = useState('')
  const [imagePreview, setImagePreview] = useState('')
  const [urlInput, setUrlInput] = useState('')
  const [personId, setPersonId] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<any>(null)

  const handleFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = (ev) => {
      const b64 = ev.target?.result as string
      setImage(b64)
      setImagePreview(b64)
      setUrlInput('')
    }
    reader.readAsDataURL(file)
  }

  const setUrl = (url: string) => {
    setUrlInput(url)
    setImage(url)
    setImagePreview(url)
  }

  const run = async () => {
    if (!image) return
    setLoading(true)
    setResult(null)
    try {
      let r
      if (mode === 'identify') {
        r = await api.post('/identify', { image, top_k: 3 })
      } else if (mode === 'verify') {
        r = await api.post('/verify', { image, person_id: personId })
      } else {
        r = await api.post('/enroll', { image, person_id: personId })
      }
      setResult(r.data)
    } catch (e: any) {
      setResult({ error: e.response?.data?.detail ?? 'Xatolik yuz berdi' })
    } finally {
      setLoading(false)
    }
  }

  const modeInfo = MODE_INFO[mode]

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-white">Yuz Tekshirish</h1>
        <p className="text-muted text-sm mt-1">Enroll, Verify, Identify operatsiyalarini sinab ko'ring</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">

        {/* ── Left panel ── */}
        <div className="space-y-4">

          {/* Mode selector */}
          <div className="card-sm">
            <p className="section-title mb-3">Operatsiya turi</p>
            <div className="grid grid-cols-3 gap-2">
              {(['identify', 'verify', 'enroll'] as Mode[]).map(m => (
                <button
                  key={m}
                  onClick={() => { setMode(m); setResult(null) }}
                  className={`py-2.5 rounded-xl text-sm font-medium transition-all border ${
                    mode === m
                      ? 'bg-accent/10 text-accent border-accent/30'
                      : 'border-border text-zinc-400 hover:text-white hover:border-zinc-600'
                  }`}
                >
                  {m === 'identify' ? 'Identify' : m === 'verify' ? 'Verify' : 'Enroll'}
                </button>
              ))}
            </div>
            {/* Mode description */}
            <div className="mt-3 flex items-start gap-2 p-3 bg-surface-2 rounded-xl">
              <Info className={`w-4 h-4 shrink-0 mt-0.5 ${modeInfo.color}`} />
              <div>
                <p className={`text-xs font-semibold ${modeInfo.color}`}>{modeInfo.title}</p>
                <p className="text-xs text-muted mt-0.5">{modeInfo.desc}</p>
              </div>
            </div>
          </div>

          {/* Person ID */}
          {mode !== 'identify' && (
            <div className="card-sm">
              <label className="section-title block mb-2">
                Person ID {mode === 'enroll' ? '(yangi hodim ID si)' : '(tekshiriladigan shaxs)'}
              </label>
              <input
                className="input"
                placeholder={mode === 'enroll' ? '30016660640012 yoki EMP001' : 'Bazadagi person ID'}
                value={personId}
                onChange={e => setPersonId(e.target.value)}
              />
            </div>
          )}

          {/* Image input */}
          <div className="card-sm">
            <p className="section-title mb-3">Rasm</p>

            {/* URL input */}
            <input
              className="input mb-3"
              placeholder="https://example.com/photo.jpg (URL kiritish)"
              value={urlInput}
              onChange={e => setUrl(e.target.value)}
            />

            {/* File upload */}
            <label className="flex items-center justify-center gap-2 w-full border-2 border-dashed border-border hover:border-accent/50 hover:bg-accent/5 rounded-xl py-4 cursor-pointer transition-all text-muted hover:text-accent">
              <Upload className="w-4 h-4" />
              <span className="text-sm">Fayl yuklash (JPG, PNG)</span>
              <input type="file" accept="image/*" className="hidden" onChange={handleFile} />
            </label>

            {/* Preview */}
            {imagePreview && (
              <div className="mt-3 rounded-xl overflow-hidden border border-border bg-surface-3 aspect-video flex items-center justify-center relative">
                <img
                  src={imagePreview}
                  alt="preview"
                  className="max-h-48 object-contain"
                  onError={() => { setImagePreview(''); setImage('') }}
                />
                <button
                  onClick={() => { setImage(''); setImagePreview('') }}
                  className="absolute top-2 right-2 w-6 h-6 bg-black/60 rounded-full flex items-center justify-center text-white hover:bg-black/80 text-xs"
                >
                  ×
                </button>
              </div>
            )}
          </div>

          {/* Run button */}
          <button
            onClick={run}
            disabled={loading || !image || (mode !== 'identify' && !personId)}
            className="btn-primary w-full justify-center py-3 text-base"
          >
            {loading
              ? <><Loader2 className="w-4 h-4 animate-spin" />Tahlil qilinmoqda...</>
              : <><ScanFace className="w-4 h-4" />Ishga tushirish</>}
          </button>
        </div>

        {/* ── Right panel — Result ── */}
        <div className="card">
          <h2 className="font-semibold text-white mb-4 flex items-center gap-2">
            <Camera className="w-4 h-4 text-muted" />
            Natija
          </h2>

          {!result && !loading && (
            <div className="flex flex-col items-center justify-center h-64 text-muted gap-3">
              <ScanFace className="w-14 h-14 opacity-10" />
              <div className="text-center">
                <p className="text-sm font-medium text-zinc-500">Natija bu yerda ko'rinadi</p>
                <p className="text-xs text-muted/60 mt-1">Rasm yuklang va ishga tushiring</p>
              </div>
            </div>
          )}

          {loading && (
            <div className="flex flex-col items-center justify-center h-64 gap-3">
              <div className="relative">
                <div className="w-14 h-14 rounded-full bg-accent/10 flex items-center justify-center">
                  <Loader2 className="w-7 h-7 text-accent animate-spin" />
                </div>
              </div>
              <div className="text-center">
                <p className="text-sm text-white font-medium">Yuz tahlil qilinmoqda</p>
                <p className="text-xs text-muted mt-1">InsightFace modeli ishlamoqda...</p>
              </div>
            </div>
          )}

          {result && !loading && (
            <div className="space-y-4 animate-slide-up">

              {/* Error */}
              {result.error ? (
                <div className="flex items-start gap-3 bg-danger/10 border border-danger/20 rounded-xl p-4">
                  <XCircle className="w-5 h-5 text-danger shrink-0 mt-0.5" />
                  <div>
                    <p className="text-sm font-medium text-danger">Xato</p>
                    <p className="text-xs text-danger/80 mt-0.5">{result.error}</p>
                  </div>
                </div>
              ) : (
                <>
                  {/* Status banner */}
                  <div className={`flex items-center gap-3 rounded-xl p-4 ${
                    (result.found || result.match || result.success)
                      ? 'bg-success/10 border border-success/20'
                      : 'bg-danger/10 border border-danger/20'
                  }`}>
                    {(result.found || result.match || result.success)
                      ? <CheckCircle2 className="w-5 h-5 text-success shrink-0" />
                      : <XCircle className="w-5 h-5 text-danger shrink-0" />}
                    <div>
                      <p className="text-sm font-semibold text-white">
                        {result.success ? 'Muvaffaqiyatli saqlandi'
                          : result.found ? 'Shaxs topildi'
                          : result.match ? 'Mos keldi'
                          : 'Topilmadi / Mos kelmadi'}
                      </p>
                      {result.latency_ms && (
                        <p className="text-xs text-muted mt-0.5">{result.latency_ms}ms</p>
                      )}
                    </div>
                  </div>

                  {/* Matches */}
                  {result.matches?.length > 0 && (
                    <div className="space-y-2">
                      <p className="section-title">Topilgan mosliklar</p>
                      {result.matches.map((m: any, i: number) => (
                        <div key={i} className="bg-surface-2 rounded-xl p-3 flex items-center gap-3">
                          <div className="w-8 h-8 rounded-lg bg-accent/10 flex items-center justify-center text-accent font-bold text-sm shrink-0">
                            {i + 1}
                          </div>
                          <div className="flex-1 min-w-0">
                            <p className="text-sm font-medium text-white truncate font-mono">{m.person_id}</p>
                            <div className="flex items-center gap-2 mt-1">
                              <div className="flex-1 bg-surface-3 rounded-full h-1.5">
                                <div
                                  className="h-1.5 rounded-full transition-all"
                                  style={{
                                    width: `${m.confidence * 100}%`,
                                    background: m.confidence >= 0.7 ? '#22c55e' : '#f59e0b',
                                  }}
                                />
                              </div>
                              <span className={`text-xs font-mono font-semibold shrink-0 ${m.confidence >= 0.7 ? 'text-success' : 'text-warning'}`}>
                                {(m.confidence * 100).toFixed(1)}%
                              </span>
                            </div>
                          </div>
                          <ChevronRight className="w-4 h-4 text-muted shrink-0" />
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Single confidence (verify) */}
                  {result.confidence !== undefined && !result.matches && (
                    <div className="bg-surface-2 rounded-xl p-4 space-y-2">
                      <div className="flex justify-between text-sm mb-1">
                        <span className="text-muted">Ishonch darajasi</span>
                        <span className={`font-bold font-mono ${result.confidence >= 0.7 ? 'text-success' : 'text-warning'}`}>
                          {(result.confidence * 100).toFixed(1)}%
                        </span>
                      </div>
                      <div className="w-full bg-surface-3 rounded-full h-2">
                        <div
                          className="h-2 rounded-full"
                          style={{
                            width: `${result.confidence * 100}%`,
                            background: result.confidence >= 0.7 ? '#22c55e' : '#f59e0b',
                          }}
                        />
                      </div>
                    </div>
                  )}

                  {/* Raw JSON */}
                  <details className="group">
                    <summary className="text-xs text-muted cursor-pointer hover:text-white transition-colors flex items-center gap-1">
                      <ChevronRight className="w-3 h-3 group-open:rotate-90 transition-transform" />
                      Raw JSON
                    </summary>
                    <pre className="mt-2 bg-surface-3 rounded-xl p-3 text-xs text-zinc-400 overflow-auto font-mono max-h-48">
                      {JSON.stringify(result, null, 2)}
                    </pre>
                  </details>
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
