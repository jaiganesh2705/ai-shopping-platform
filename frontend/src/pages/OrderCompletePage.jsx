import './OrderCompletePage.css'
import { useNavigate } from 'react-router-dom'

export default function OrderCompletePage() {
  const navigate = useNavigate()

  return (
    <main className="order-complete-page">
      <div className="order-complete-card">
        <div className="order-complete-icon" aria-hidden="true">
          <svg viewBox="0 0 52 52" width="72" height="72">
            <circle cx="26" cy="26" r="25" fill="none" stroke="#067d62" strokeWidth="2" />
            <path fill="none" stroke="#067d62" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" d="M14 27l8 8 16-18" />
          </svg>
        </div>

        <h1 className="order-complete-title">Thank you for your purchase!</h1>
        <p className="order-complete-message">
          Your order has been placed successfully. A confirmation email is on its way to you.
        </p>
        <p className="order-complete-submessage">
          We appreciate your business and hope to see you again soon.
        </p>

        <button
          type="button"
          className="order-complete-button"
          onClick={() => navigate('/')}
        >
          Continue shopping
        </button>
      </div>
    </main>
  )
}
