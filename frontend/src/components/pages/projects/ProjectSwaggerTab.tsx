import { BookOpen, Copy, Check } from 'lucide-react'
import { useState } from 'react'

interface Props {
  projectKey: string
}

export default function ProjectSwaggerTab({ projectKey }: Props) {
  const [copied, setCopied] = useState(false)

  const swaggerUrl = `${window.location.origin}/api/project-docs/${projectKey}`
  const specUrl = `${window.location.origin}/api/face-spec/${projectKey}`
  const wsBase = `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}/api`

  const copyText = (text: string) => {
    navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="space-y-4">
      {/* Swagger link */}
      <div className="card-sm space-y-3">
        <p className="section-title">Swagger UI havolasi</p>
        <p className="text-xs text-muted">Bu loyiha uchun Swagger havolasini dasturchilaringizga yuboring. API key avtomatik kiritilgan.</p>
        <div className="flex items-center gap-2 bg-surface-2 rounded-xl px-3 py-2.5 border border-border">
          <code className="text-xs text-accent font-mono flex-1 truncate">{swaggerUrl}</code>
          <button
            onClick={() => copyText(swaggerUrl)}
            className="text-muted hover:text-white transition-colors shrink-0 p-1"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-success" /> : <Copy className="w-3.5 h-3.5" />}
          </button>
          <a href={swaggerUrl} target="_blank" rel="noopener noreferrer"
            className="btn-primary text-xs gap-1.5 py-1.5 px-3 shrink-0">
            <BookOpen className="w-3.5 h-3.5" />
            Ochish
          </a>
        </div>
      </div>

      {/* OpenAPI spec */}
      <div className="card-sm space-y-2">
        <p className="section-title">OpenAPI Spec (JSON)</p>
        <div className="flex items-center gap-2 bg-surface-2 rounded-xl px-3 py-2.5 border border-border">
          <code className="text-xs text-zinc-400 font-mono flex-1 truncate">{specUrl}</code>
          <a href={specUrl} target="_blank" rel="noopener noreferrer"
            className="text-muted hover:text-white transition-colors p-1">
            <BookOpen className="w-3.5 h-3.5" />
          </a>
        </div>
      </div>

      {/* WebSocket endpoints */}
      <div className="card-sm space-y-3">
        <p className="section-title">WebSocket endpointlar</p>
        <p className="text-xs text-muted">Swagger UIda ko'rsatilmaydi — quyida keltirilgan:</p>
        {[
          {
            path: '/identify/ws',
            label: 'Real-vaqt yuz aniqlash',
            desc: 'Base64 rasm yuboring — JSON natija qaytadi. Kamera oqimi uchun.',
            color: 'text-accent',
            bg: 'bg-accent/5 border-accent/20',
          },
          {
            path: '/liveness/ws',
            label: 'Liveness detection',
            desc: 'MiniFASNetV2SE ONNX modeli. Soxta yuz (foto/ekran) ni aniqlaydi.',
            color: 'text-warning',
            bg: 'bg-warning/5 border-warning/20',
          },
          {
            path: '/logs/stream',
            label: 'Real-vaqt log oqimi',
            desc: 'Redis pub/sub orqali yangi loglar real-vaqtda keladi.',
            color: 'text-success',
            bg: 'bg-success/5 border-success/20',
          },
        ].map(ws => (
          <div key={ws.path} className={`p-3 rounded-xl border ${ws.bg}`}>
            <div className="flex items-start gap-2 mb-2">
              <span className={`text-xs font-bold ${ws.color} font-mono`}>WS</span>
              <div>
                <p className="text-xs font-semibold text-white">{ws.label}</p>
                <p className="text-xs text-muted mt-0.5">{ws.desc}</p>
              </div>
            </div>
            <div className="flex items-center gap-2 bg-surface-3 rounded-lg px-2.5 py-1.5">
              <code className={`text-xs font-mono flex-1 truncate ${ws.color}`}>
                {wsBase}{ws.path}?api_key={projectKey}
              </code>
              <button
                onClick={() => navigator.clipboard.writeText(`${wsBase}${ws.path}?api_key=${projectKey}`)}
                className="text-muted hover:text-white shrink-0"
              >
                <Copy className="w-3 h-3" />
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
