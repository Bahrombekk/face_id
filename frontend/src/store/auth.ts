import { create } from 'zustand'
import api from '../api/client'

interface AuthState {
  isAuthenticated: boolean
  role: string | null
  username: string | null
  login: (username: string, password: string) => Promise<void>
  logout: () => Promise<void>
}

export const useAuthStore = create<AuthState>((set) => ({
  isAuthenticated: !!localStorage.getItem('role'),
  role: localStorage.getItem('role'),
  username: localStorage.getItem('username'),

  login: async (username, password) => {
    const { data } = await api.post('/auth/login', { username, password })
    // Tokens are set as httpOnly cookies by the server — not accessible from JS
    // Only store non-sensitive user info in localStorage for UI state
    localStorage.setItem('role', data.role)
    localStorage.setItem('username', data.username)
    set({
      isAuthenticated: true,
      role: data.role,
      username: data.username,
    })
  },

  logout: async () => {
    // Serverga httpOnly cookie'larni tozalashni kutamiz — aks holda UI
    // "chiqdim" deb ko'rsatsa ham cookie tirik qolishi mumkin edi
    try {
      await api.post('/auth/logout')
    } catch { /* tarmoq xatosi bo'lsa ham lokal holatni tozalaymiz */ }
    localStorage.removeItem('role')
    localStorage.removeItem('username')
    set({ isAuthenticated: false, role: null, username: null })
  },
}))
