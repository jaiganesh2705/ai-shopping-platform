import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  checkUserExists,
  loginUser,
  sendLoginOtp,
  loginWithOtp,
} from '../services/api'
import CreateAccount from './CreateAccount'
import OtpCodeScreen from './OtpCodeScreen'

const countries = [
  { code: 'JP', name: 'Japan', dialCode: '+81' },
  { code: 'US', name: 'United States', dialCode: '+1' },
  { code: 'GB', name: 'United Kingdom', dialCode: '+44' },
  { code: 'KR', name: 'South Korea', dialCode: '+82' },
  { code: 'CN', name: 'China', dialCode: '+86' },
  { code: 'IN', name: 'India', dialCode: '+91' },
  { code: 'FR', name: 'France', dialCode: '+33' },
  { code: 'DE', name: 'Germany', dialCode: '+49' },
  { code: 'AU', name: 'Australia', dialCode: '+61' },
]

export default function Login({ onLogin }) {
  const navigate = useNavigate()
  const handleLoginSuccess = () => { if (onLogin) onLogin(); else navigate('/') }
  const [step, setStep] = useState('identifier')
  // 'identifier' | 'password' | 'register' | 'otp-login'

  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [verificationCode, setVerificationCode] = useState('')
  const [otpNotice, setOtpNotice] = useState('')
  const [selectedCountry, setSelectedCountry] = useState(countries[0])

  const [error, setError] = useState('')
  const [isCheckingIdentifier, setIsCheckingIdentifier] = useState(false)
  const [isPasswordLoginLoading, setIsPasswordLoginLoading] = useState(false)
  const [isSendingLoginOtp, setIsSendingLoginOtp] = useState(false)
  const [isOtpLoginLoading, setIsOtpLoginLoading] = useState(false)

  const getIdentifierType = (value) => {
    const trimmed = value.trim()

    if (!trimmed) return 'default'
    if (trimmed.includes('@')) return 'email'
    if (/^\d+$/.test(trimmed)) return 'phone'

    return 'default'
  }

  const isValidEmail = (value) => {
    return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim())
  }

  const isValidPhone = (value) => {
    return /^\d+$/.test(value.trim())
  }

  const identifierType = getIdentifierType(identifier)

  const getSubmitIdentifier = () => {
    const trimmed = identifier.trim()

    if (identifierType === 'phone') {
      const nationalNumber = trimmed.replace(/^0+/, '')
      return `${selectedCountry.dialCode}${nationalNumber}`
    }

    return trimmed
  }

  const getOtpNoticeMessage = (submitIdentifier) => {
    if (submitIdentifier.includes('@')) {
      return '上記のEメールアドレスに認証コードを送信しました。確認を完了するために入力してください。'
    }

    return '上記の電話番号に認証コードを送信しました。確認を完了するために入力してください。'
  }

  const handleIdentifierChange = (e) => {
    setIdentifier(e.target.value)
    setError('')
  }

  const handleCountryChange = (e) => {
    const country = countries.find((item) => item.code === e.target.value)

    if (country) {
      setSelectedCountry(country)
    }
  }

  const handleClearIdentifier = () => {
    setIdentifier('')
    setError('')
  }

  const handleIdentifierSubmit = async (e) => {
    e.preventDefault()
    setError('')

    const trimmedIdentifier = identifier.trim()

    if (!trimmedIdentifier) {
      setError('メールアドレスまたは電話番号を入力してください')
      return
    }

    if (!isValidEmail(trimmedIdentifier) && !isValidPhone(trimmedIdentifier)) {
      setError('有効なメールアドレスまたは電話番号を入力してください')
      return
    }

    const submitIdentifier = getSubmitIdentifier()

    setIsCheckingIdentifier(true)

    try {
      const res = await checkUserExists(submitIdentifier)

      if (res.data.exists) {
        setStep('password')
      } else {
        setStep('register')
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'ユーザー確認に失敗しました')
    } finally {
      setIsCheckingIdentifier(false)
    }
  }

  const handlePasswordLogin = async (e) => {
    e.preventDefault()
    setError('')

    if (!password) {
      setError('パスワードを入力してください')
      return
    }

    const submitIdentifier = getSubmitIdentifier()

    setIsPasswordLoginLoading(true)

    try {
      const res = await loginUser({
        identifier: submitIdentifier,
        password,
      })

      if (res.data?.access_token) {
        localStorage.setItem('access_token', res.data.access_token)
      }

      handleLoginSuccess()
    } catch (err) {
      setError(err.response?.data?.detail || 'ログインに失敗しました')
    } finally {
      setIsPasswordLoginLoading(false)
    }
  }

  const handleBackToIdentifier = () => {
    setError('')
    setPassword('')
    setVerificationCode('')
    setOtpNotice('')
    setStep('identifier')
  }

  const requestLoginOtp = async () => {
    const submitIdentifier = getSubmitIdentifier()

    setIsSendingLoginOtp(true)
    setError('')
    setOtpNotice('')

    try {
      await sendLoginOtp(submitIdentifier)

      setOtpNotice(getOtpNoticeMessage(submitIdentifier))
      setVerificationCode('')
      setStep('otp-login')
    } catch (err) {
      setError(err.response?.data?.detail || '認証コード送信に失敗しました')
    } finally {
      setIsSendingLoginOtp(false)
    }
  }

  const handleCodeLogin = async () => {
    await requestLoginOtp()
  }

  const handleOtpLogin = async (e) => {
    e.preventDefault()
    setError('')

    if (!verificationCode.trim()) {
      setError('認証コードを入力してください')
      return
    }

    setIsOtpLoginLoading(true)

    try {
      const submitIdentifier = getSubmitIdentifier()

      const res = await loginWithOtp({
        identifier: submitIdentifier,
        verification_code: verificationCode.trim(),
      })

      if (res.data?.access_token) {
        localStorage.setItem('access_token', res.data.access_token)
      }

      handleLoginSuccess()
    } catch (err) {
      setError(err.response?.data?.detail || '認証コードログインに失敗しました')
    } finally {
      setIsOtpLoginLoading(false)
    }
  }

  const handleBackToPassword = () => {
    setError('')
    setVerificationCode('')
    setStep('password')
  }

  const displayIdentifier =
    identifierType === 'phone' ? getSubmitIdentifier() : identifier.trim()

  return (
    <div style={styles.page}>
      {step === 'identifier' && (
        <div style={styles.identifierCard}>
          <h1 style={styles.title}>Sign In/Register</h1>

          <div style={styles.couponBox}>
            <div style={styles.couponItem}>
              <div style={styles.couponIcon}>%</div>
              <strong>New Users 30% OFF</strong>
              <span>Coupon Code: NEWP</span>
            </div>

            <div style={styles.couponItem}>
              <div style={styles.couponIcon}>🚚</div>
              <strong>First Order Free Shipping</strong>
              <span>Delivered in 6-8 days</span>
            </div>

            <div style={styles.couponItem}>
              <div style={styles.couponIcon}>↩</div>
              <strong>Free Return within 40 Days</strong>
              <span>Safe+Secure Convenient</span>
            </div>
          </div>

          <form onSubmit={handleIdentifierSubmit} style={styles.form}>
            <label style={styles.label}>
              メールアドレスまたは電話番号を入力してください
            </label>

            <div style={styles.identifierInputWrapper}>
              {identifierType === 'phone' && (
                <div style={styles.countryCodeBox}>
                  <select
                    style={styles.countrySelect}
                    value={selectedCountry.code}
                    onChange={handleCountryChange}
                  >
                    {countries.map((country) => (
                      <option key={country.code} value={country.code}>
                        {country.code} {country.dialCode}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <input
                style={{
                  ...styles.identifierInput,
                  borderLeft:
                    identifierType === 'phone' ? 'none' : '1px solid #bbb',
                  borderRadius:
                    identifierType === 'phone' ? '0 3px 3px 0' : 3,
                }}
                value={identifier}
                onChange={handleIdentifierChange}
                inputMode={identifierType === 'phone' ? 'tel' : 'text'}
                autoComplete="username"
                required
              />

              {identifier && (
                <button
                  type="button"
                  style={styles.clearButton}
                  onClick={handleClearIdentifier}
                >
                  ×
                </button>
              )}
            </div>

            {error && <p style={styles.error}>{error}</p>}

            <button
              style={styles.mainButton}
              type="submit"
              disabled={isCheckingIdentifier}
            >
              {isCheckingIdentifier ? '確認中...' : '次へ進む'}
            </button>
          </form>

          <div style={styles.orRow}>
            <span style={styles.line}></span>
            <span style={styles.orText}>Or</span>
            <span style={styles.line}></span>
          </div>

          <div style={styles.socialArea}>
            <button style={styles.socialButton} type="button">
              <span style={{ ...styles.socialIcon, background: '#06c755' }}>
                LINE
              </span>
              Continue with Line
            </button>

            <button style={styles.socialButton} type="button">
              <span
                style={{
                  ...styles.socialIcon,
                  background: '#fff',
                  color: '#4285f4',
                  border: '1px solid #ddd',
                }}
              >
                G
              </span>
              Continue with Google
            </button>

            <button style={styles.socialButton} type="button">
              <span style={{ ...styles.socialIcon, background: '#1877f2' }}>
                f
              </span>
              Continue with Facebook
            </button>
          </div>

          <p style={styles.terms}>
            続行することで、利用規約およびプライバシー通知に同意したものとみなされます。
          </p>
        </div>
      )}

      {step === 'password' && (
        <div style={styles.passwordCard}>
          <h1 style={styles.passwordTitle}>パスワードを入力</h1>

          <p style={styles.identifierText}>{displayIdentifier}</p>

          <form onSubmit={handlePasswordLogin}>
            <input
              style={styles.passwordInput}
              type="password"
              value={password}
              onChange={(e) => {
                setPassword(e.target.value)
                setError('')
              }}
              autoComplete="current-password"
              required
            />

            <div style={styles.forgotWrapper}>
              <button style={styles.textButton} type="button">
                パスワード再設定
              </button>
            </div>

            <button
              style={styles.signInButton}
              type="submit"
              disabled={isPasswordLoginLoading}
            >
              {isPasswordLoginLoading ? 'ログイン中...' : 'Sign In'}
            </button>

            <button
              style={styles.codeLoginButton}
              type="button"
              onClick={handleCodeLogin}
              disabled={isSendingLoginOtp}
            >
              {isSendingLoginOtp ? '送信中...' : '認証コードでログイン'}
            </button>
          </form>

          {error && <p style={styles.error}>{error}</p>}

          <button
            style={styles.backButton}
            type="button"
            onClick={handleBackToIdentifier}
          >
            入力内容を変更
          </button>
        </div>
      )}

      {step === 'register' && (
        <CreateAccount
          identifier={getSubmitIdentifier()}
          onBack={handleBackToIdentifier}
          onLogin={onLogin}
        />
      )}

      {step === 'otp-login' && (
        <OtpCodeScreen
          title="認証コードを入力"
          identifier={displayIdentifier}
          notice={otpNotice}
          verificationCode={verificationCode}
          onChangeCode={(value) => {
            setVerificationCode(value)
            setError('')
          }}
          onSubmit={handleOtpLogin}
          onResend={requestLoginOtp}
          onBack={handleBackToPassword}
          isSubmitting={isOtpLoginLoading}
          isResending={isSendingLoginOtp}
          error={error}
          submitText="Sign In"
          submittingText="確認中..."
          resendText="コードの再送信"
          resendingText="送信中..."
          backText="パスワード入力に戻る"
        />
      )}
    </div>
  )
}

const styles = {
  page: {
    minHeight: '100vh',
    background: '#fff',
    display: 'flex',
    justifyContent: 'center',
    alignItems: 'center',
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
    color: '#111',
  },

  identifierCard: {
    width: 430,
    textAlign: 'center',
  },

  title: {
    fontSize: 30,
    fontWeight: 700,
    marginBottom: 16,
  },

  couponBox: {
    display: 'grid',
    gridTemplateColumns: 'repeat(3, 1fr)',
    background: '#fff3ef',
    marginBottom: 22,
    padding: '10px 8px',
    gap: 8,
  },

  couponItem: {
    fontSize: 9,
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    gap: 3,
    lineHeight: 1.2,
  },

  couponIcon: {
    fontSize: 15,
    fontWeight: 700,
  },

  form: {
    textAlign: 'left',
  },

  label: {
    display: 'block',
    fontSize: 15,
    fontWeight: 700,
    marginBottom: 12,
  },

  identifierInputWrapper: {
    display: 'flex',
    alignItems: 'center',
    width: '100%',
    height: 46,
    position: 'relative',
  },

  countryCodeBox: {
    width: 118,
    height: 46,
    border: '1px solid #bbb',
    borderRight: 'none',
    borderRadius: '3px 0 0 3px',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    background: '#fff',
    boxSizing: 'border-box',
  },

  countrySelect: {
    width: '100%',
    height: '100%',
    border: 'none',
    outline: 'none',
    background: 'transparent',
    fontSize: 14,
    color: '#333',
    paddingLeft: 10,
    cursor: 'pointer',
  },

  identifierInput: {
    flex: 1,
    height: 46,
    border: '1px solid #bbb',
    fontSize: 16,
    padding: '0 42px 0 12px',
    boxSizing: 'border-box',
    outline: 'none',
  },

  clearButton: {
    position: 'absolute',
    right: 14,
    top: '50%',
    transform: 'translateY(-50%)',
    width: 18,
    height: 18,
    borderRadius: '50%',
    border: 'none',
    background: '#cfcfcf',
    color: '#fff',
    fontSize: 14,
    lineHeight: '18px',
    cursor: 'pointer',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    padding: 0,
  },

  mainButton: {
    width: '80%',
    height: 44,
    display: 'block',
    margin: '30px auto 0',
    border: 'none',
    borderRadius: 24,
    background: '#000',
    color: '#fff',
    fontSize: 16,
    fontWeight: 700,
    cursor: 'pointer',
  },

  orRow: {
    display: 'flex',
    alignItems: 'center',
    gap: 12,
    margin: '24px 40px 16px',
  },

  line: {
    flex: 1,
    height: 1,
    background: '#e5e5e5',
  },

  orText: {
    color: '#aaa',
    fontSize: 14,
  },

  socialArea: {
    display: 'flex',
    flexDirection: 'column',
    gap: 10,
    alignItems: 'center',
  },

  socialButton: {
    width: '78%',
    height: 38,
    background: '#fff',
    border: '1px solid #ddd',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 12,
    fontSize: 13,
    cursor: 'pointer',
  },

  socialIcon: {
    width: 24,
    height: 24,
    borderRadius: '50%',
    color: '#fff',
    fontSize: 10,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    fontWeight: 700,
  },

  terms: {
    textAlign: 'left',
    fontSize: 13,
    fontWeight: 700,
    lineHeight: 1.5,
    marginTop: 24,
  },

  passwordCard: {
    width: 560,
  },

  passwordTitle: {
    fontSize: 28,
    fontWeight: 700,
    marginBottom: 8,
  },

  identifierText: {
    fontSize: 16,
    marginBottom: 22,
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

  forgotWrapper: {
    textAlign: 'right',
    marginTop: 8,
    marginBottom: 22,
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

  signInButton: {
    width: '80%',
    height: 44,
    display: 'block',
    margin: '0 auto 20px',
    border: 'none',
    borderRadius: 24,
    background: '#000',
    color: '#fff',
    fontSize: 17,
    fontWeight: 700,
    cursor: 'pointer',
  },

  codeLoginButton: {
    width: '80%',
    height: 44,
    display: 'block',
    margin: '0 auto',
    border: '1px solid #111',
    borderRadius: 24,
    background: '#fff',
    color: '#111',
    fontSize: 17,
    fontWeight: 700,
    cursor: 'pointer',
  },

  backButton: {
    display: 'block',
    margin: '18px auto 0',
    border: 'none',
    background: 'transparent',
    color: '#555',
    cursor: 'pointer',
    fontSize: 14,
  },

  error: {
    color: 'red',
    textAlign: 'center',
    fontSize: 14,
    marginTop: 14,
  },
}