import { useState } from 'react'
import { loginUser } from '../services/api'

export default function Login({ onSwitch, onLogin }) {
  const [form, setForm] = useState({ email: '', password: '' })
  const [error, setError] = useState('')

  const handleChange = (e) => setForm({ ...form, [e.target.name]: e.target.value })

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const res = await loginUser(form)
      localStorage.setItem('access_token', res.data.access_token)
      onLogin()
    } catch (err) {
      setError(err.response?.data?.detail || 'Login failed')
    }
  }

  return (
    <div style={styles.card}>
      <h2>Login</h2>
      <form onSubmit={handleSubmit}>
        <input style={styles.input} name="email" type="email" placeholder="Email" value={form.email} onChange={handleChange} required />
        <input style={styles.input} name="password" type="password" placeholder="Password" value={form.password} onChange={handleChange} required />
        <button style={styles.btn} type="submit">Login</button>
      </form>
      {error && <p style={{ color: 'red' }}>{error}</p>}
      <p>Don't have an account? <span style={styles.link} onClick={onSwitch}>Register</span></p>
    </div>
  )
}

const styles = {
  card: { maxWidth: 400, margin: '60px auto', padding: 32, border: '1px solid #ddd', borderRadius: 8 },
  input: { display: 'block', width: '100%', padding: 10, margin: '10px 0', borderRadius: 4, border: '1px solid #ccc', boxSizing: 'border-box' },
  btn: { width: '100%', padding: 10, background: '#1a73e8', color: '#fff', border: 'none', borderRadius: 4, cursor: 'pointer' },
  link: { color: '#1a73e8', cursor: 'pointer' },
}
