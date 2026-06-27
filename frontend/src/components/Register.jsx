import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { registerUser } from '../services/api'

export default function Register({ onSwitch }) {
  const navigate = useNavigate()
  const goToLogin = () => { if (onSwitch) onSwitch(); else navigate('/login') }
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const handleChange = (e) => setForm({ ...form, [e.target.name]: e.target.value })

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setMessage('')
    try {
      await registerUser(form)
      setMessage('Registration successful! Please login.')
    } catch (err) {
      setError(err.response?.data?.detail || 'Registration failed')
    }
  }

  return (
    <div style={styles.card}>
      <h2>Register</h2>
      <form onSubmit={handleSubmit}>
        <input style={styles.input} name="name" placeholder="Full Name" value={form.name} onChange={handleChange} required />
        <input style={styles.input} name="email" type="email" placeholder="Email" value={form.email} onChange={handleChange} required />
        <input style={styles.input} name="password" type="password" placeholder="Password" value={form.password} onChange={handleChange} required />
        <button style={styles.btn} type="submit">Register</button>
      </form>
      {message && <p style={{ color: 'green' }}>{message}</p>}
      {error && <p style={{ color: 'red' }}>{error}</p>}
      <p>Already have an account? <span style={styles.link} onClick={goToLogin}>Login</span></p>
    </div>
  )
}

const styles = {
  card: { maxWidth: 400, margin: '60px auto', padding: 32, border: '1px solid #ddd', borderRadius: 8 },
  input: { display: 'block', width: '100%', padding: 10, margin: '10px 0', borderRadius: 4, border: '1px solid #ccc', boxSizing: 'border-box' },
  btn: { width: '100%', padding: 10, background: '#1a73e8', color: '#fff', border: 'none', borderRadius: 4, cursor: 'pointer' },
  link: { color: '#1a73e8', cursor: 'pointer' },
}
