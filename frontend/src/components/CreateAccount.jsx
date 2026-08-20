import { useEffect, useState } from 'react'
import { registerUser, sendOtp, getCart, linkLoyaltySession, mergeSessionWishlist } from '../services/api'

const AUTO_SEND_DEDUPE_MS = 4000

export default function CreateAccount({ identifier, onBack, onLogin }) {
  const [form, setForm] = useState({
    verificationCode: '',
    lastName: '',
    firstName: '',
    password: '',
    confirmPassword: '',
  })

  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [otpMessage, setOtpMessage] = useState('')
  const [otpLoading, setOtpLoading] = useState(false)

  const isEmail = (value) => value.includes('@')

  const handleChange = (e) => {
    setForm({
      ...form,
      [e.target.name]: e.target.value,
    })
  }

  const requestOtp = async () => {
    setOtpLoading(true)
    setOtpMessage('')

    try {
      await sendOtp(identifier)
      if (isEmail(identifier)) {
        setOtpMessage('We sent a verification code. Please check your email.')
      } else {
        setOtpMessage('We sent a verification code. Please check your SMS messages.')
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not send the verification code')
    } finally {
      setOtpLoading(false)
    }
  }

  useEffect(() => {
    if (!identifier) return

    const dedupeKey = `register-otp-auto-send:${identifier}`
    const lastSentAt = Number(sessionStorage.getItem(dedupeKey) || '0')
    const now = Date.now()

    if (now - lastSentAt < AUTO_SEND_DEDUPE_MS) {
      return
    }

    sessionStorage.setItem(dedupeKey, String(now))
    requestOtp()
  }, [identifier])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    if (form.password !== form.confirmPassword) {
      setError('Passwords do not match')
      return
    }

    if (form.password.length < 6) {
      setError('Password must be at least 6 characters')
      return
    }

    setLoading(true)

    try {
      const payload = {
        verification_code: form.verificationCode,
        last_name: form.lastName,
        first_name: form.firstName,
        name: `${form.lastName} ${form.firstName}`,
        password: form.password,
      }

      if (isEmail(identifier)) {
        payload.email = identifier
      } else {
        payload.phone = identifier
      }

      const res = await registerUser(payload)

      if (res.data?.access_token) {
        localStorage.setItem('access_token', res.data.access_token)
      }

      // Store email/phone for cart requests
      localStorage.setItem('userEmail', identifier)

      // Fix #2: Migrate guest loyalty (coupons/points/spin history) to user account
      try {
        await linkLoyaltySession()
      } catch {
        // Silent fail - user still registered, but guest rewards may not transfer
      }

      // Migrate guest wishlist to user account
      try {
        await mergeSessionWishlist()
      } catch {
        // Silent fail
      }

      // Refresh cart to trigger guest→user merge in backend
      try {
        await getCart()
      } catch {
        // Silent fail - cart will be loaded normally
      }

      // Notify checkout page to refresh its coupon wallet
      window.dispatchEvent(new CustomEvent('loyalty:reward-earned', { detail: { type: 'REGISTER' } }))
      // Notify header to refresh wishlist badge
      window.dispatchEvent(new CustomEvent('wishlist:changed'))

      onLogin?.(identifier)
    } catch (err) {
      setError(err.response?.data?.detail || 'Account creation failed')
    } finally {
      setLoading(false)
    }
  }

  const handleResendCode = () => {
    requestOtp()
  }

  return (
    <div style={styles.card}>
      <h1 style={styles.title}>Create Account</h1>

      <p style={styles.sendToText}>
        Verification code sent to: {identifier}{' '}
        <button style={styles.editButton} type="button" onClick={onBack}>
          Edit
        </button>
      </p>

      {otpMessage && <p style={styles.success}>{otpMessage}</p>}

      <form onSubmit={handleSubmit}>
        <label style={styles.label}>Verification Code</label>
        <input
          style={styles.input}
          name="verificationCode"
          value={form.verificationCode}
          onChange={handleChange}
          required
        />

        <div style={styles.resendWrapper}>
          <button
            style={styles.textButton}
            type="button"
            onClick={handleResendCode}
            disabled={otpLoading}
          >
            {otpLoading ? 'Sending...' : 'Resend code'}
          </button>
        </div>

        <div style={styles.nameRow}>
          <div style={styles.nameField}>
            <label style={styles.label}>Last Name</label>
            <input
              style={styles.input}
              name="lastName"
              value={form.lastName}
              onChange={handleChange}
              required
            />
          </div>

          <div style={styles.nameField}>
            <label style={styles.label}>First Name</label>
            <input
              style={styles.input}
              name="firstName"
              value={form.firstName}
              onChange={handleChange}
              required
            />
          </div>
        </div>

  <label style={styles.label}>Password</label>
        <input
          style={styles.passwordInput}
          name="password"
          type="password"
          value={form.password}
          onChange={handleChange}
          required
        />

  <label style={styles.label}>Confirm Password</label>
        <input
          style={styles.passwordInput}
          name="confirmPassword"
          type="password"
          value={form.confirmPassword}
          onChange={handleChange}
          required
        />

        {error && <p style={styles.error}>{error}</p>}

        <button style={styles.createButton} type="submit" disabled={loading}>
          {loading ? 'Creating...' : 'Create Account'}
        </button>
      </form>
    </div>
  )
}

const styles = {
  card: {
    width: 460,
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
    color: '#111',
  },

  title: {
    textAlign: 'center',
    fontSize: 28,
    fontWeight: 700,
    marginBottom: 18,
  },

  sendToText: {
    fontSize: 16,
    marginBottom: 18,
    textAlign: 'center',
  },

  editButton: {
    border: 'none',
    background: 'transparent',
    textDecoration: 'underline',
    color: '#555',
    cursor: 'pointer',
    fontSize: 16,
    padding: 0,
  },

  label: {
    display: 'block',
    fontSize: 14,
    fontWeight: 700,
    marginBottom: 6,
    marginTop: 10,
  },

  input: {
    width: '100%',
    height: 42,
    border: '1px solid #bbb',
    borderRadius: 3,
    fontSize: 15,
    padding: '0 10px',
    boxSizing: 'border-box',
  },

  passwordInput: {
    width: '100%',
    height: 48,
    border: '1px solid #bbb',
    borderRadius: 4,
    fontSize: 16,
    padding: '0 12px',
    boxSizing: 'border-box',
    outline: 'none',
  },

  resendWrapper: {
    textAlign: 'right',
    marginTop: 6,
  },

  textButton: {
    border: 'none',
    background: 'transparent',
    color: '#555',
    fontSize: 14,
    cursor: 'pointer',
    fontWeight: 600,
    padding: 0,
  },

  nameRow: {
    display: 'flex',
    gap: 8,
  },

  nameField: {
    flex: 1,
  },

  createButton: {
    width: '80%',
    height: 44,
    display: 'block',
    margin: '32px auto 0',
    border: 'none',
    borderRadius: 24,
    background: '#000',
    color: '#fff',
    fontSize: 16,
    fontWeight: 700,
    cursor: 'pointer',
  },

  error: {
    color: 'red',
    textAlign: 'center',
    fontSize: 14,
    marginTop: 14,
  },

  success: {
    color: '#0f7a2f',
    textAlign: 'center',
    fontSize: 14,
    marginTop: 8,
    marginBottom: 8,
  },
}
