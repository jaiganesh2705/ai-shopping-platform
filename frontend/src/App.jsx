import { useState } from 'react'
import Login from './components/Login'
import Register from './components/Register'
import Home from './pages/Home'

export default function App() {
  const [view, setView] = useState('home')   // 'login' | 'register' | 'home'

  const handleLogin = () => setView('home')
  const handleLogout = () => {
    localStorage.removeItem('access_token')
    setView('login')
  }

  if (view === 'home') return <Home onLogout={handleLogout} onOpenAuth={() => setView('login')} />
  if (view === 'register') return <Register onSwitch={() => setView('login')} />
  return <Login onSwitch={() => setView('register')} onLogin={handleLogin} />
}
