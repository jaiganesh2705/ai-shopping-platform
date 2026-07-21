import './HelpPage.css'
import { useNavigate } from 'react-router-dom'

export default function HelpPage() {
  const navigate = useNavigate()

  return (
    <main className="help-page">
      <div className="help-container">
        <button
          type="button"
          className="help-back-button"
          onClick={() => navigate(-1)}
        >
          <span aria-hidden="true">&larr;</span> Back
        </button>

        <header className="help-header">
          <h1>Help &amp; Support</h1>
          <p>
            We&apos;re here to help. If you have any questions about your orders,
            products, or account, please reach out to us using the contact details
            below.
          </p>
        </header>

        <section className="help-contact-grid" aria-label="Contact methods">
          <article className="help-contact-card">
            <div className="help-contact-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.9.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z" />
              </svg>
            </div>
            <h2>Call Us</h2>
            <p className="help-contact-value">+1 (800) 555-0199</p>
            <p className="help-contact-note">
              Available Monday to Friday, 9:00 AM &ndash; 6:00 PM (JST)
            </p>
          </article>

          <article className="help-contact-card">
            <div className="help-contact-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24" width="28" height="28" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <rect x="2" y="4" width="20" height="16" rx="2" />
                <path d="m22 6-10 7L2 6" />
              </svg>
            </div>
            <h2>Email Us</h2>
            <p className="help-contact-value">
              <a href="mailto:support@homedeco.example.com">support@homedeco.example.com</a>
            </p>
            <p className="help-contact-note">
              We usually respond within 24 hours.
            </p>
          </article>
        </section>

        <p className="help-footer-note">
          Please contact us at the phone number or email address above, and our
          customer support team will be happy to assist you.
        </p>
      </div>
    </main>
  )
}
