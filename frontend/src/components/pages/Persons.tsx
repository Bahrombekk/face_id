import { useState } from 'react'
import { Search, Trash2, User } from 'lucide-react'
import api from '../../api/client'

export default function Persons() {
  const [apiKey, setApiKey] = useState('')
  const [persons, setPersons] = useState<any[]>([])
  const [loading, setLoading] = useState(false)
  const [search, setSearch] = useState('')

  const load = async () => {
    if (!apiKey) return
    setLoading(true)
    try {
      const r = await api.get('/persons', { headers: { 'x-api-key': apiKey } })
      setPersons(r.data)
    } catch {
      setPersons([])
    } finally {
      setLoading(false)
    }
  }

  const remove = async (id: string) => {
    if (!confirm("O'chirilsinmi?")) return
    await api.delete(`/persons/${id}`, { headers: { 'x-api-key': apiKey } })
    setPersons((p) => p.filter((x) => x.external_id !== id))
  }

  const filtered = persons.filter((p) =>
    p.external_id.toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-white">Shaxslar</h1>
        <p className="text-muted text-sm mt-1">Ro'yxatdan o'tgan yuzlarni boshqarish</p>
      </div>

      <div className="flex gap-3">
        <input className="input flex-1 font-mono text-xs" placeholder="API Key kiriting..." value={apiKey} onChange={(e) => setApiKey(e.target.value)} />
        <button onClick={load} className="btn-primary px-6">Yuklash</button>
      </div>

      {persons.length > 0 && (
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted" />
          <input className="input pl-9" placeholder="Qidirish..." value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
      )}

      <div className="card p-0 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="border-b border-border">
            <tr className="text-xs text-muted">
              <th className="text-left px-6 py-4 font-medium">Person ID</th>
              <th className="text-left px-6 py-4 font-medium">Metadata</th>
              <th className="text-left px-6 py-4 font-medium">Sana</th>
              <th className="text-right px-6 py-4 font-medium">Amal</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={4} className="text-center py-12 text-muted">Yuklanmoqda...</td></tr>
            ) : filtered.length === 0 ? (
              <tr><td colSpan={4} className="text-center py-12 text-muted">
                <User className="w-8 h-8 mx-auto mb-2 opacity-20" />
                {persons.length === 0 ? 'API key kiriting va yuklang' : 'Natija topilmadi'}
              </td></tr>
            ) : filtered.map((p) => (
              <tr key={p.id} className="border-b border-border last:border-0 hover:bg-surface-2 transition-colors">
                <td className="px-6 py-4">
                  <code className="text-xs font-mono text-accent bg-accent/10 px-2 py-1 rounded">{p.external_id}</code>
                </td>
                <td className="px-6 py-4 text-xs text-muted">{JSON.stringify(p.metadata) === '{}' ? '—' : JSON.stringify(p.metadata)}</td>
                <td className="px-6 py-4 text-xs text-muted">{new Date(p.created_at).toLocaleDateString('uz')}</td>
                <td className="px-6 py-4 text-right">
                  <button onClick={() => remove(p.external_id)} className="btn-danger text-xs">
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
