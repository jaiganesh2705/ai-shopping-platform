export default function OtpCodeScreen({
  title = 'Enter verification code',
  identifier,
  notice,
  verificationCode,
  onChangeCode,
  onSubmit,
  onResend,
  onBack,
  isSubmitting,
  isResending,
  error,
  submitText = 'Sign In',
  submittingText = 'Checking...',
  resendText = 'Resend code',
  resendingText = 'Sending...',
  backText = 'Back',
}) {
  return (
    <div style={styles.otpCard}>
      <h1 style={styles.otpTitle}>{title}</h1>

      <p style={styles.otpIdentifier}>{identifier}</p>

      <p style={styles.otpHelpText}>{notice}</p>

      <form onSubmit={onSubmit} style={styles.otpForm}>
        <input
          style={styles.otpInput}
          value={verificationCode}
          onChange={(e) => onChangeCode(e.target.value)}
          autoComplete="one-time-code"
          inputMode="numeric"
          required
        />

        <div style={styles.otpActionRow}>
          <button
            style={styles.otpResendButton}
            type="button"
            onClick={onResend}
            disabled={isResending}
          >
            {isResending ? resendingText : resendText}
          </button>
        </div>

        <button
          style={styles.otpSignInButton}
          type="submit"
          disabled={isSubmitting}
        >
          {isSubmitting ? submittingText : submitText}
        </button>
      </form>

      {error && <p style={styles.error}>{error}</p>}

      {onBack && (
        <button style={styles.backButton} type="button" onClick={onBack}>
          {backText}
        </button>
      )}
    </div>
  )
}

const styles = {
  otpCard: {
    width: 480,
    marginTop: -90,
  },

  otpTitle: {
    fontSize: 24,
    fontWeight: 700,
    marginBottom: 8,
    lineHeight: 1.3,
  },

  otpIdentifier: {
    fontSize: 14,
    fontWeight: 600,
    marginTop: 0,
    marginBottom: 18,
    color: '#111',
  },

  otpHelpText: {
    fontSize: 13,
    fontWeight: 600,
    lineHeight: 1.6,
    marginTop: 0,
    marginBottom: 24,
    color: '#111',
  },

  otpForm: {
    width: '100%',
  },

  otpInput: {
    width: '100%',
    height: 44,
    border: '1px solid #cfcfcf',
    borderRadius: 4,
    fontSize: 16,
    padding: '0 12px',
    boxSizing: 'border-box',
    marginBottom: 8,
    outline: 'none',
  },

  otpActionRow: {
    marginBottom: 20,
  },

  otpResendButton: {
    border: 'none',
    background: 'transparent',
    color: '#555',
    fontSize: 14,
    cursor: 'pointer',
    padding: 0,
  },

  otpSignInButton: {
    width: '80%',
    height: 40,
    display: 'block',
    margin: '0 auto',
    border: 'none',
    borderRadius: 24,
    background: '#000',
    color: '#fff',
    fontSize: 15,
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