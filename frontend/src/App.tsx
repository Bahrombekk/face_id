import React, { Suspense } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuthStore } from './store/auth'
import Layout from './components/layout/Layout'
import ErrorBoundary from './components/ErrorBoundary'

// Lazy-loaded page components
const Login = React.lazy(() => import('./components/pages/Login'))
const Dashboard = React.lazy(() => import('./components/pages/Dashboard'))
const Employees = React.lazy(() => import('./components/pages/Employees'))
const Verify = React.lazy(() => import('./components/pages/Verify'))
const Logs = React.lazy(() => import('./components/pages/Logs'))
const Analytics = React.lazy(() => import('./components/pages/Analytics'))
const Settings = React.lazy(() => import('./components/pages/Settings'))
const Divisions = React.lazy(() => import('./components/pages/Divisions'))
const Projects = React.lazy(() => import('./components/pages/Projects'))
const Demo = React.lazy(() => import('./components/pages/Demo'))

function LoadingFallback() {
  return (
    <div className="min-h-screen bg-[#09090b] flex items-center justify-center">
      <div className="flex flex-col items-center gap-3">
        <div className="w-8 h-8 border-2 border-zinc-700 border-t-zinc-100 rounded-full animate-spin" />
        <p className="text-zinc-500 text-sm">Yuklanmoqda...</p>
      </div>
    </div>
  )
}

function PrivateRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useAuthStore()
  return isAuthenticated ? <>{children}</> : <Navigate to="/login" replace />
}

export default function App() {
  return (
    <ErrorBoundary>
      <Suspense fallback={<LoadingFallback />}>
        <Routes>
          <Route path="/" element={<Navigate to="/login" replace />} />
          <Route path="/login" element={<Login />} />
          <Route path="/" element={<PrivateRoute><Layout /></PrivateRoute>}>
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="employees" element={<Employees />} />
            <Route path="divisions" element={<Divisions />} />
            <Route path="projects" element={<Projects />} />
            <Route path="logs" element={<Logs />} />
            <Route path="analytics" element={<Analytics />} />
            <Route path="verify" element={<Verify />} />
            <Route path="settings" element={<Settings />} />
            <Route path="demo" element={<Demo />} />
          </Route>
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </Suspense>
    </ErrorBoundary>
  )
}
