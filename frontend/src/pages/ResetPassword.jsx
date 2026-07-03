import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { resetPassword, sendLoginOtp } from '../services/api'

export default function ResetPassword() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const [identifier, setIdentifier] = useState(searchParams.get('identifier') || '')
  const [verificationCode, setVerificationCode] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [isSendingCode, setIsSendingCode] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)

  const handleSendCode = async () => {
    const trimmedIdentifier = identifier.trim()
    setError('')
    setMessage('')

    if (!trimmedIdentifier) {
      setError('Please enter your email address or phone number')
      return
    }

    setIsSendingCode(true)
    try {
      await sendLoginOtp(trimmedIdentifier)
      setMessage('We sent a verification code. Enter it below to reset your password.')
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not send the verification code')
    } finally {
      setIsSendingCode(false)
    }
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setMessage('')

    if (!verificationCode.trim()) {
      setError('Please enter the verification code')
      return
    }

    if (newPassword.length < 6) {
      setError('Password must be at least 6 characters')
      return
    }

    if (newPassword !== confirmPassword) {
      setError('Passwords do not match')
      return
    }

    setIsSubmitting(true)
    try {
      await resetPassword({
        identifier: identifier.trim(),
        verification_code: verificationCode.trim(),
        new_password: newPassword,
      })
      setMessage('Password reset successfully. You can now sign in.')
      window.setTimeout(() => navigate('/login'), 1200)
    } catch (err) {
      setError(err.response?.data?.detail || 'Password reset failed')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div style={styles.page}>
      <div style={styles.leftSidebar}>
        <div style={styles.sidebarContent}>
          <div style={styles.logoText}>HD</div>
          <h2 style={styles.sidebarTitle}>Reset your HOME DECO password.</h2>
          <p style={styles.sidebarSubtitle}>Use a verification code to protect your account.</p>
        </div>
      </div>

      <div style={styles.rightPanel}>
        <button style={styles.backButtonHeader} type="button" onClick={() => navigate('/login')} title="Back to login">
          ←
        </button>

        <div style={styles.card}>
          <h1 style={styles.title}>Reset password</h1>

          <form onSubmit={handleSubmit} style={styles.form}>
            <label style={styles.label}>Email address or phone number</label>
            <div style={styles.codeRow}>
              <input
                style={styles.input}
                value={identifier}
                onChange={(event) => {
                  setIdentifier(event.target.value)
                  setError('')
                }}
                autoComplete="username"
                required
              />
              <button style={styles.secondaryButton} type="button" onClick={handleSendCode} disabled={isSendingCode}>
                {isSendingCode ? 'Sending...' : 'Send code'}
              </button>
            </div>

            <label style={styles.label}>Verification code</label>
            <input
              style={styles.input}
              value={verificationCode}
              onChange={(event) => {
                setVerificationCode(event.target.value)
                setError('')
              }}
              inputMode="numeric"
              autoComplete="one-time-code"
              required
            />

            <label style={styles.label}>New password</label>
            <input
              style={styles.input}
              type="password"
              value={newPassword}
              onChange={(event) => {
                setNewPassword(event.target.value)
                setError('')
              }}
              autoComplete="new-password"
              required
            />

            <label style={styles.label}>Confirm new password</label>
            <input
              style={styles.input}
              type="password"
              value={confirmPassword}
              onChange={(event) => {
                setConfirmPassword(event.target.value)
                setError('')
              }}
              autoComplete="new-password"
              required
            />

            {message && <p style={styles.message}>{message}</p>}
            {error && <p style={styles.error}>{error}</p>}

            <button style={styles.primaryButton} type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Updating...' : 'Update password'}
            </button>
          </form>

          <button style={styles.textButton} type="button" onClick={() => navigate('/login')}>
            Back to sign in
          </button>
        </div>
      </div>
    </div>
  )
}

const styles = {
  page: {
    minHeight: '100vh',
    background: '#fff',
    display: 'flex',
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
    color: '#111',
  },
  leftSidebar: {
    width: '40%',
    background: 'linear-gradient(135deg, #0058a3 0%, #004080 100%)',
    color: '#fff',
    padding: '60px 40px',
    display: 'flex',
    minHeight: '100vh',
  },
  sidebarContent: {
    display: 'flex',
    flexDirection: 'column',
    justifyContent: 'center',
    alignItems: 'flex-start',
  },
  logoText: {
    width: '70px',
    height: '70px',
    marginBottom: '40px',
    backgroundColor: '#fbd914',
    color: '#0058a3',
    fontSize: '28px',
    fontWeight: 'bold',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: '8px',
    border: '3px solid #fff',
  },
  sidebarTitle: {
    maxWidth: '420px',
    fontSize: '42px',
    fontWeight: '700',
    marginBottom: '20px',
    lineHeight: '1.2',
  },
  sidebarSubtitle: {
    fontSize: '16px',
    color: 'rgba(255,255,255,0.9)',
    lineHeight: '1.6',
  },
  rightPanel: {
    width: '60%',
    padding: '60px 80px',
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    position: 'relative',
  },
  backButtonHeader: {
    position: 'absolute',
    top: '30px',
    left: '60px',
    width: '44px',
    height: '44px',
    borderRadius: '50%',
    border: 'none',
    background: '#0058a3',
    color: '#fff',
    cursor: 'pointer',
    fontSize: '20px',
  },
  card: {
    width: '100%',
    maxWidth: '560px',
    textAlign: 'center',
  },
  title: {
    fontSize: '32px',
    margin: '0 0 28px',
  },
  form: {
    display: 'grid',
    gap: '12px',
    textAlign: 'left',
  },
  label: {
    color: '#555',
    fontSize: '14px',
    fontWeight: 600,
  },
  input: {
    width: '100%',
    height: '46px',
    border: '1px solid #ccc',
    borderRadius: '4px',
    padding: '0 12px',
    fontSize: '16px',
    boxSizing: 'border-box',
  },
  codeRow: {
    display: 'grid',
    gridTemplateColumns: '1fr 130px',
    gap: '10px',
  },
  primaryButton: {
    height: '48px',
    marginTop: '8px',
    border: 'none',
    borderRadius: '999px',
    backgroundColor: '#000',
    color: '#fff',
    cursor: 'pointer',
    fontSize: '16px',
    fontWeight: 700,
  },
  secondaryButton: {
    border: '1px solid #ccc',
    borderRadius: '999px',
    backgroundColor: '#fff',
    cursor: 'pointer',
    fontWeight: 700,
  },
  textButton: {
    marginTop: '18px',
    border: 'none',
    background: 'transparent',
    color: '#555',
    cursor: 'pointer',
    fontSize: '15px',
  },
  message: {
    margin: '4px 0 0',
    color: '#0f7b35',
    fontSize: '14px',
    textAlign: 'center',
  },
  error: {
    margin: '4px 0 0',
    color: '#d32f2f',
    fontSize: '14px',
    textAlign: 'center',
  },
}
