import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  checkUserExists,
  loginUser,
  sendLoginOtp,
  loginWithOtp,
  getCart,
  linkLoyaltySession,
  mergeSessionWishlist,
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
  const [searchParams] = useSearchParams()
  // Return URL after successful login/register (Option A: checkout deep-link)
  const returnTo = searchParams.get('returnTo') || '/'

  const handleLoginSuccess = async (userIdentifier) => {
    // Store email/phone for cart requests
    localStorage.setItem('userEmail', userIdentifier)

    // Fix #2: Migrate guest loyalty (coupons/points/spin history) to user account
    try {
      await linkLoyaltySession()
    } catch {
      // Silent fail - user still logged in, but guest rewards may not transfer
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
    window.dispatchEvent(new CustomEvent('loyalty:reward-earned', { detail: { type: 'LOGIN' } }))
    // Notify header to refresh wishlist badge
    window.dispatchEvent(new CustomEvent('wishlist:changed'))

    if (onLogin) {
      onLogin(userIdentifier)
    }
    // Navigate to return URL (e.g. /checkout) or home
    navigate(returnTo)
  }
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
      return 'We sent a verification code to the email address above. Enter it to complete verification.'
    }

    return 'We sent a verification code to the phone number above. Enter it to complete verification.'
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
      setError('Please enter your email address or phone number')
      return
    }

    if (!isValidEmail(trimmedIdentifier) && !isValidPhone(trimmedIdentifier)) {
      setError('Please enter a valid email address or phone number')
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
      setError(err.response?.data?.detail || 'Could not verify the user')
    } finally {
      setIsCheckingIdentifier(false)
    }
  }

  const handlePasswordLogin = async (e) => {
    e.preventDefault()
    setError('')

    if (!password) {
      setError('Please enter your password')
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

      handleLoginSuccess(submitIdentifier)
    } catch (err) {
      setError(err.response?.data?.detail || 'Sign in failed')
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
      setError(err.response?.data?.detail || 'Could not send the verification code')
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
      setError('Please enter the verification code')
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

      handleLoginSuccess(submitIdentifier)
    } catch (err) {
      setError(err.response?.data?.detail || 'Verification code sign in failed')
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
      {/* BLUE LEFT SIDEBAR */}
      <div style={styles.leftSidebar}>
        <div style={styles.sidebarContent}>
          <div style={styles.logo}>
            <div style={styles.logoText}>HD</div>
          </div>
          <h2 style={styles.sidebarTitle}>Login to your HOME DECO account.</h2>
          <p style={styles.sidebarSubtitle}>Discover quality furniture and home decor at great prices</p>
        </div>
        <div style={styles.sidebarFooter}>
          <p style={styles.footerText}>HOME DECO - Your Home, Your Style</p>
          <p style={styles.footerText}>© HOME DECO 2024</p>
        </div>
      </div>

      {/* RIGHT CONTENT AREA */}
      <div style={styles.rightPanel}>
        <button 
          style={styles.backButtonHeader}
          onClick={() => navigate('/')}
          title="Back to Home"
        >
          ←
        </button>

        {step === 'identifier' && (
          <div style={styles.identifierCard}>
            <h1 style={styles.title}>Sign In/Register</h1>

            {returnTo === '/checkout' && (
              <div style={styles.checkoutHint}>
                🛒 <strong>Your cart is waiting!</strong> Sign in to complete your order and unlock member rewards.
              </div>
            )}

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
                Enter your email address or phone number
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
                {isCheckingIdentifier ? 'Checking...' : 'Continue'}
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
            By continuing, you agree to the Terms of Use and Privacy Notice.
          </p>
        </div>
      )}

      {step === 'password' && (
        <div style={styles.passwordCard}>
          <h1 style={styles.passwordTitle}>Enter your password</h1>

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
              <button
                style={styles.textButton}
                type="button"
                onClick={() => navigate(`/reset-password?identifier=${encodeURIComponent(displayIdentifier)}`)}
              >
                Reset password
              </button>
            </div>

            <button
              style={styles.signInButton}
              type="submit"
              disabled={isPasswordLoginLoading}
            >
              {isPasswordLoginLoading ? 'Signing in...' : 'Sign In'}
            </button>

            <button
              style={styles.codeLoginButton}
              type="button"
              onClick={handleCodeLogin}
              disabled={isSendingLoginOtp}
            >
              {isSendingLoginOtp ? 'Sending...' : 'Sign in with verification code'}
            </button>
          </form>

          {error && <p style={styles.error}>{error}</p>}

          <button
            style={styles.backButton}
            type="button"
            onClick={handleBackToIdentifier}
          >
            Change entered information
          </button>
        </div>
      )}

      {step === 'register' && (
        <CreateAccount
          identifier={getSubmitIdentifier()}
          onBack={handleBackToIdentifier}
          onLogin={handleLoginSuccess}
        />
      )}

      {step === 'otp-login' && (
        <OtpCodeScreen
          title="Enter verification code"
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
          submittingText="Checking..."
          resendText="Resend code"
          resendingText="Sending..."
          backText="Back to password entry"
        />
      )}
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

  // LEFT SIDEBAR (BLUE)
  leftSidebar: {
    width: '40%',
    background: 'linear-gradient(135deg, #0058a3 0%, #004080 100%)',
    color: '#fff',
    padding: '60px 40px',
    display: 'flex',
    flexDirection: 'column',
    justifyContent: 'space-between',
    minHeight: '100vh',
  },

  sidebarContent: {
    flex: 1,
    display: 'flex',
    flexDirection: 'column',
    justifyContent: 'center',
    alignItems: 'flex-start',
  },

  logo: {
    marginBottom: '40px',
  },

  logoText: {
    width: '70px',
    height: '70px',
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
    fontSize: '42px',
    fontWeight: '700',
    marginBottom: '20px',
    lineHeight: '1.2',
  },

  sidebarSubtitle: {
    fontSize: '16px',
    fontWeight: '400',
    color: 'rgba(255,255,255,0.9)',
    lineHeight: '1.6',
  },

  sidebarFooter: {
    fontSize: '12px',
    color: 'rgba(255,255,255,0.8)',
    borderTop: '1px solid rgba(255,255,255,0.2)',
    paddingTop: '20px',
  },

  footerText: {
    margin: '5px 0',
  },

  // RIGHT PANEL
  rightPanel: {
    width: '60%',
    padding: '60px 80px',
    display: 'flex',
    flexDirection: 'column',
    justifyContent: 'center',
    alignItems: 'center',
    overflowY: 'auto',
    maxHeight: '100vh',
    position: 'relative',
  },

  identifierCard: {
    width: '100%',
    textAlign: 'center',
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
  },

  title: {
    fontSize: '32px',
    fontWeight: '700',
    marginBottom: '30px',
    textAlign: 'center',
  },

  subtitle: {
    fontSize: '14px',
    color: '#666',
    marginBottom: '20px',
    textAlign: 'left',
  },

  couponBox: {
    display: 'grid',
    gridTemplateColumns: 'repeat(3, 1fr)',
    background: '#fff3ef',
    marginBottom: '30px',
    padding: '15px 12px',
    gap: '12px',
    borderRadius: '6px',
    maxWidth: '500px',
  },

  checkoutHint: {
    background: 'linear-gradient(135deg, #0d4d3f 0%, #175c4a 100%)',
    color: '#fff',
    padding: '14px 20px',
    borderRadius: '10px',
    marginBottom: '24px',
    fontSize: '14px',
    lineHeight: '1.5',
    maxWidth: '500px',
    border: '1px solid rgba(244, 208, 143, 0.4)',
    boxShadow: '0 4px 12px rgba(13, 77, 63, 0.2)',
  },

  couponItem: {
    fontSize: '11px',
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    gap: '4px',
    lineHeight: '1.2',
  },

  couponIcon: {
    fontSize: '18px',
    fontWeight: '700',
  },

  form: {
    textAlign: 'center',
    width: '100%',
    maxWidth: '500px',
  },

  label: {
    display: 'block',
    fontSize: '15px',
    fontWeight: '600',
    marginBottom: '12px',
    color: '#111',
  },

  identifierInputWrapper: {
    display: 'flex',
    alignItems: 'center',
    width: '100%',
    height: '48px',
    position: 'relative',
    marginBottom: '20px',
    maxWidth: '500px',
  },

  countryCodeBox: {
    width: '140px',
    height: '48px',
    border: '1px solid #ccc',
    borderRight: 'none',
    borderRadius: '4px 0 0 4px',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    background: '#f9f9f9',
    boxSizing: 'border-box',
  },

  countrySelect: {
    width: '100%',
    height: '100%',
    border: 'none',
    outline: 'none',
    background: 'transparent',
    fontSize: '14px',
    color: '#333',
    paddingLeft: '12px',
    cursor: 'pointer',
  },

  identifierInput: {
    flex: 1,
    height: '48px',
    border: '1px solid #ccc',
    borderRadius: '4px',
    fontSize: '16px',
    padding: '0 42px 0 16px',
    boxSizing: 'border-box',
    outline: 'none',
    transition: 'border-color 0.2s',
  },

  clearButton: {
    position: 'absolute',
    right: '12px',
    top: '50%',
    transform: 'translateY(-50%)',
    background: 'none',
    border: 'none',
    fontSize: '24px',
    color: '#999',
    cursor: 'pointer',
    width: '30px',
    height: '30px',
    padding: 0,
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
  },

  passwordInput: {
    width: '100%',
    height: '48px',
    border: '1px solid #ccc',
    borderRadius: '4px',
    fontSize: '16px',
    padding: '12px 16px',
    boxSizing: 'border-box',
    outline: 'none',
    marginBottom: '20px',
  },

  error: {
    color: '#d32f2f',
    fontSize: '13px',
    marginBottom: '16px',
    textAlign: 'left',
  },

  mainButton: {
    width: '100%',
    height: '48px',
    backgroundColor: '#0058a3',
    color: '#fff',
    border: 'none',
    borderRadius: '4px',
    fontSize: '16px',
    fontWeight: '600',
    cursor: 'pointer',
    transition: 'background-color 0.2s',
    marginBottom: '20px',
  },

  submitButton: {
    width: '100%',
    height: '48px',
    backgroundColor: '#0058a3',
    color: '#fff',
    border: 'none',
    borderRadius: '4px',
    fontSize: '16px',
    fontWeight: '600',
    cursor: 'pointer',
    transition: 'background-color 0.2s',
  },

  submitButtonDisabled: {
    backgroundColor: '#ccc',
    cursor: 'not-allowed',
  },

  submitButtonRow: {
    marginBottom: '20px',
  },

  orRow: {
    display: 'flex',
    alignItems: 'center',
    gap: '12px',
    margin: '20px 0',
  },

  line: {
    flex: 1,
    height: '1px',
    background: '#ddd',
  },

  orText: {
    color: '#999',
    fontSize: '13px',
  },

  socialArea: {
    display: 'flex',
    flexDirection: 'column',
    gap: '10px',
    marginBottom: '20px',
    width: '100%',
    maxWidth: '500px',
  },

  socialButton: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: '10px',
    height: '44px',
    border: '1px solid #ddd',
    borderRadius: '4px',
    background: '#fff',
    fontSize: '14px',
    cursor: 'pointer',
    transition: 'background-color 0.2s',
    width: '100%',
  },

  socialIcon: {
    width: '32px',
    height: '32px',
    borderRadius: '4px',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    color: '#fff',
    fontWeight: 'bold',
    fontSize: '14px',
  },

  terms: {
    fontSize: '11px',
    color: '#999',
    lineHeight: '1.5',
    textAlign: 'center',
    maxWidth: '500px',
  },

  backButtonHeader: {
    position: 'absolute',
    top: '20px',
    left: '80px',
    background: 'linear-gradient(135deg, #0058a3 0%, #004080 100%)',
    border: '2px solid #0058a3',
    fontSize: '20px',
    cursor: 'pointer',
    color: '#fff',
    padding: '10px',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: '50%',
    width: '44px',
    height: '44px',
    transition: 'all 0.3s ease',
    fontWeight: 'bold',
    boxShadow: '0 4px 12px rgba(0, 88, 163, 0.3)',
  },

  altLoginRow: {
    textAlign: 'center',
    marginTop: '20px',
  },

  altLink: {
    background: 'none',
    border: 'none',
    color: '#0058a3',
    cursor: 'pointer',
    fontSize: '13px',
    textDecoration: 'underline',
    padding: '5px 0',
  },

  forgotWrapper: {
    marginBottom: '20px',
  },

  passwordCard: {
    width: '100%',
    textAlign: 'center',
  },

  passwordTitle: {
    fontSize: '32px',
    fontWeight: '700',
    marginBottom: '16px',
  },

  identifierText: {
    fontSize: '14px',
    color: '#666',
    marginBottom: '20px',
  },

  textButton: {
    border: 'none',
    background: 'transparent',
    color: '#555',
    fontSize: '14px',
    cursor: 'pointer',
    padding: 0,
  },

  signInButton: {
    width: '80%',
    height: '40px',
    display: 'block',
    margin: '0 auto 10px',
    border: 'none',
    borderRadius: '24px',
    background: '#000',
    color: '#fff',
    fontSize: '15px',
    fontWeight: '700',
    cursor: 'pointer',
  },

  codeLoginButton: {
    width: '80%',
    height: '40px',
    display: 'block',
    margin: '0 auto',
    border: '1px solid #bdbdbd',
    borderRadius: '24px',
    background: '#fff',
    color: '#111',
    fontSize: '14px',
    fontWeight: '600',
    cursor: 'pointer',
  },

  backButton: {
    display: 'block',
    margin: '18px auto 0',
    border: 'none',
    background: 'transparent',
    color: '#555',
    cursor: 'pointer',
    fontSize: '14px',
  },
}