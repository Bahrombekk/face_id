import { Plus, Trash2, FolderOpen, Users, Building2 } from 'lucide-react'
import type { Project } from './types'

interface Props {
  projects: Project[]
  loadingList: boolean
  showCreate: boolean
  setShowCreate: (v: boolean) => void
  newName: string
  setNewName: (v: string) => void
  creating: boolean
  createProject: () => void
  deleteProject: (key: string) => void
  openDetail: (proj: Project) => void
}

export default function ProjectList({
  projects, loadingList, showCreate, setShowCreate,
  newName, setNewName, creating, createProject, deleteProject, openDetail,
}: Props) {
  return (
    <div className="space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Loyihalar</h1>
          <p className="text-muted text-sm mt-1">{projects.length} ta loyiha</p>
        </div>
        <button onClick={() => setShowCreate(true)} className="btn-primary gap-2">
          <Plus className="w-4 h-4" /> Yangi Loyiha
        </button>
      </div>

      {showCreate && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4">
          <div className="card w-full max-w-sm">
            <h2 className="font-semibold text-white mb-4">Yangi Loyiha</h2>
            <input className="input" placeholder="Loyiha nomi" autoFocus
              value={newName} onChange={e => setNewName(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && createProject()} />
            <p className="text-xs text-muted mt-1.5">Key avtomatik yaratiladi</p>
            <div className="flex gap-3 mt-4">
              <button onClick={createProject} disabled={creating || !newName.trim()} className="btn-primary flex-1 justify-center">
                {creating ? 'Yaratilmoqda...' : 'Yaratish'}
              </button>
              <button onClick={() => { setShowCreate(false); setNewName('') }} className="btn-ghost flex-1 justify-center">Bekor</button>
            </div>
          </div>
        </div>
      )}

      {loadingList ? (
        <div className="py-12 text-center text-muted">Yuklanmoqda...</div>
      ) : projects.length === 0 ? (
        <div className="card py-12 text-center">
          <FolderOpen className="w-10 h-10 text-muted mx-auto mb-3" />
          <p className="text-white font-medium">Loyihalar yo'q</p>
          <p className="text-muted text-sm mt-1">Birinchi loyihani yarating</p>
        </div>
      ) : (
        <div className="grid gap-3">
          {projects.map(proj => (
            <div key={proj.key} className="card flex items-center gap-4 cursor-pointer hover:border-accent/50 transition-colors"
              onClick={() => openDetail(proj)}>
              <div className="w-10 h-10 rounded-xl bg-accent/10 flex items-center justify-center shrink-0">
                <FolderOpen className="w-5 h-5 text-accent" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-white font-medium">{proj.name}</p>
                <p className="text-xs text-muted font-mono">{proj.key}</p>
              </div>
              <div className="flex items-center gap-3 shrink-0">
                <span className="text-xs text-muted flex items-center gap-1">
                  <Building2 className="w-3 h-3" /> {proj.division_count}
                </span>
                <span className="badge-indigo gap-1">
                  <Users className="w-3 h-3" /> {proj.member_count}
                </span>
              </div>
              <button onClick={e => { e.stopPropagation(); deleteProject(proj.key) }}
                className="text-muted hover:text-danger transition-colors p-1 shrink-0">
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
