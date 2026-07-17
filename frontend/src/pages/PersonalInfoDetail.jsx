import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { resetPassword } from '../services/api'
import './PersonalInfoDetail.css'

const SECTIONS = {
  email: { title: 'Email Address', subtitle: 'Update the email address used to sign in and receive notifications.', icon: 'email' },
  password: { title: 'Password', subtitle: 'Change your password to keep your account secure.', icon: 'password' },
  customer: { title: 'Customer Information', subtitle: 'Edit your name, phone number, and profile details.', icon: 'customer' },
  delivery: { title: 'Delivery Address', subtitle: 'Manage the shipping addresses used at checkout.', icon: 'delivery' },
  'credit-card': { title: 'Credit Card Information', subtitle: 'Add, remove, or update your saved payment methods.', icon: 'card' },
  withdrawal: { title: 'Account Cancellation', subtitle: 'Close your account and delete your registered data.', icon: 'withdrawal', danger: true },
}

function SectionIcon({ type }) {
  const p = { width: '24', height: '24', viewBox: '0 0 24 24', fill: 'none', xmlns: 'http://www.w3.org/2000/svg', 'aria-hidden': 'true' }
  if (type === 'email') {
    return (<svg {...p}><rect x="3" y="5" width="18" height="14" rx="2.5" stroke="currentColor" strokeWidth="1.8" /><path d="M4 7l8 6 8-6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>)
  }
  if (type === 'password') {
    return (<svg {...p}><rect x="5" y="10" width="14" height="10" rx="2.5" stroke="currentColor" strokeWidth="1.8" /><path d="M8 10V7.5a4 4 0 0 1 8 0V10" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /><circle cx="12" cy="15" r="1.4" fill="currentColor" /></svg>)
  }
  if (type === 'customer') {
    return (<svg {...p}><circle cx="12" cy="8.5" r="3.5" stroke="currentColor" strokeWidth="1.8" /><path d="M5.5 19.5c0-3.3 2.9-5.5 6.5-5.5s6.5 2.2 6.5 5.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>)
  }
  if (type === 'delivery') {
    return (<svg {...p}><path d="M3 7h11v9H3zM14 10h4l3 3v3h-7z" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" /><circle cx="7" cy="18" r="1.8" stroke="currentColor" strokeWidth="1.8" /><circle cx="17.5" cy="18" r="1.8" stroke="currentColor" strokeWidth="1.8" /></svg>)
  }
  if (type === 'card') {
    return (<svg {...p}><rect x="3" y="6" width="18" height="12" rx="2.5" stroke="currentColor" strokeWidth="1.8" /><path d="M3 10h18" stroke="currentColor" strokeWidth="1.8" /><path d="M7 14.5h4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>)
  }
  return (<svg {...p}><path d="M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /><path d="M10 8l-4 4 4 4M6 12h9" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>)
}

function Alert({ status }) {
  if (!status?.msg) return null
  return (
    <div className={`pid-alert ${status.type === 'ok' ? 'pid-alert-ok' : 'pid-alert-err'}`}>
      {status.msg}
    </div>
  )
}

function EmailForm() {
  const currentEmail = localStorage.getItem('userEmail') || ''
  const [newEmail, setNewEmail] = useState('')
  const [confirmEmail, setConfirmEmail] = useState('')
  const [status, setStatus] = useState({ type: '', msg: '' })

  const handleSubmit = (e) => {
    e.preventDefault()
    if (newEmail !== confirmEmail) {
      setStatus({ type: 'err', msg: 'The email addresses do not match.' })
      return
    }
    localStorage.setItem('userEmail', newEmail)
    setStatus({ type: 'ok', msg: 'Your email address has been updated.' })
  }

  return (
    <form onSubmit={handleSubmit}>
      <div className="pid-field">
        <label className="pid-label">Current email</label>
        <input className="pid-input" type="email" value={currentEmail} disabled />
      </div>
      <div className="pid-field">
        <label className="pid-label">New email</label>
        <input className="pid-input" type="email" required value={newEmail} onChange={(e) => setNewEmail(e.target.value)} placeholder="you@example.com" />
      </div>
      <div className="pid-field">
        <label className="pid-label">Confirm new email</label>
        <input className="pid-input" type="email" required value={confirmEmail} onChange={(e) => setConfirmEmail(e.target.value)} placeholder="you@example.com" />
      </div>
      <div className="pid-actions">
        <button type="submit" className="pid-btn pid-btn-primary">Save changes</button>
      </div>
      <Alert status={status} />
    </form>
  )
}

function PasswordForm() {
  const identifier = localStorage.getItem('userEmail') || ''
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [status, setStatus] = useState({ type: '', msg: '' })

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (newPassword.length < 6) {
      setStatus({ type: 'err', msg: 'Password must be at least 6 characters.' })
      return
    }
    if (newPassword !== confirmPassword) {
      setStatus({ type: 'err', msg: 'The passwords do not match.' })
      return
    }
    if (!identifier) {
      setStatus({ type: 'err', msg: 'You need to be signed in to change your password.' })
      return
    }
    setLoading(true)
    setStatus({ type: '', msg: '' })
    try {
      await resetPassword({ identifier, new_password: newPassword })
      setStatus({ type: 'ok', msg: 'Your password has been updated.' })
      setNewPassword('')
      setConfirmPassword('')
    } catch {
      setStatus({ type: 'err', msg: 'Could not update your password. Please try again.' })
    } finally {
      setLoading(false)
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <div className="pid-field">
        <label className="pid-label">New password</label>
        <input className="pid-input" type="password" required value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="At least 6 characters" />
        <span className="pid-hint">Use 6–64 characters.</span>
      </div>
      <div className="pid-field">
        <label className="pid-label">Confirm new password</label>
        <input className="pid-input" type="password" required value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} />
      </div>
      <div className="pid-actions">
        <button type="submit" className="pid-btn pid-btn-primary" disabled={loading}>
          {loading ? 'Saving…' : 'Update password'}
        </button>
      </div>
      <Alert status={status} />
    </form>
  )
}

function CustomerForm() {
  const [form, setForm] = useState({ name: '', phone: '', birthday: '', gender: '' })
  const [status, setStatus] = useState({ type: '', msg: '' })
  const update = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))

  const handleSubmit = (e) => {
    e.preventDefault()
    setStatus({ type: 'ok', msg: 'Your customer information has been saved.' })
  }

  return (
    <form onSubmit={handleSubmit}>
      <div className="pid-field">
        <label className="pid-label">Full name</label>
        <input className="pid-input" type="text" required value={form.name} onChange={update('name')} placeholder="Taro Yamada" />
      </div>
      <div className="pid-field">
        <label className="pid-label">Phone number</label>
        <input className="pid-input" type="tel" value={form.phone} onChange={update('phone')} placeholder="+81 90 1234 5678" />
      </div>
      <div className="pid-row">
        <div className="pid-field">
          <label className="pid-label">Date of birth</label>
          <input className="pid-input" type="date" value={form.birthday} onChange={update('birthday')} />
        </div>
        <div className="pid-field">
          <label className="pid-label">Gender</label>
          <select className="pid-select" value={form.gender} onChange={update('gender')}>
            <option value="">Prefer not to say</option>
            <option value="female">Female</option>
            <option value="male">Male</option>
            <option value="other">Other</option>
          </select>
        </div>
      </div>
      <div className="pid-actions">
        <button type="submit" className="pid-btn pid-btn-primary">Save changes</button>
      </div>
      <Alert status={status} />
    </form>
  )
}

function DeliveryForm() {
  const [addresses, setAddresses] = useState([])
  const [form, setForm] = useState({ line1: '', line2: '', city: '', state: '', postal: '', country: 'Japan' })
  const [status, setStatus] = useState({ type: '', msg: '' })
  const update = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))

  const handleSubmit = (e) => {
    e.preventDefault()
    const summary = [form.line1, form.line2, form.city, form.state, form.postal, form.country].filter(Boolean).join(', ')
    setAddresses((list) => [...list, { id: Date.now(), summary }])
    setForm({ line1: '', line2: '', city: '', state: '', postal: '', country: 'Japan' })
    setStatus({ type: 'ok', msg: 'Delivery address added.' })
  }

  const removeAddress = (id) => setAddresses((list) => list.filter((a) => a.id !== id))

  return (
    <>
      {addresses.length > 0 && (
        <div className="pid-saved-list">
          {addresses.map((a) => (
            <div key={a.id} className="pid-saved-item">
              <span>{a.summary}</span>
              <button type="button" className="pid-saved-remove" onClick={() => removeAddress(a.id)}>Remove</button>
            </div>
          ))}
        </div>
      )}
      <form onSubmit={handleSubmit}>
        <div className="pid-field">
          <label className="pid-label">Address line 1</label>
          <input className="pid-input" type="text" required value={form.line1} onChange={update('line1')} placeholder="1-2-3 Shibuya" />
        </div>
        <div className="pid-field">
          <label className="pid-label">Address line 2 (optional)</label>
          <input className="pid-input" type="text" value={form.line2} onChange={update('line2')} placeholder="Apartment, suite, etc." />
        </div>
        <div className="pid-row">
          <div className="pid-field">
            <label className="pid-label">City</label>
            <input className="pid-input" type="text" required value={form.city} onChange={update('city')} placeholder="Shibuya-ku" />
          </div>
          <div className="pid-field">
            <label className="pid-label">State / Prefecture</label>
            <input className="pid-input" type="text" value={form.state} onChange={update('state')} placeholder="Tokyo" />
          </div>
        </div>
        <div className="pid-row">
          <div className="pid-field">
            <label className="pid-label">Postal code</label>
            <input className="pid-input" type="text" required value={form.postal} onChange={update('postal')} placeholder="150-0002" />
          </div>
          <div className="pid-field">
            <label className="pid-label">Country</label>
            <input className="pid-input" type="text" required value={form.country} onChange={update('country')} />
          </div>
        </div>
        <div className="pid-actions">
          <button type="submit" className="pid-btn pid-btn-primary">Add address</button>
        </div>
        <Alert status={status} />
      </form>
    </>
  )
}

function CreditCardForm() {
  const [cards, setCards] = useState([])
  const [form, setForm] = useState({ number: '', name: '', expiry: '', cvc: '' })
  const [status, setStatus] = useState({ type: '', msg: '' })
  const update = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))

  const handleSubmit = (e) => {
    e.preventDefault()
    const digits = form.number.replace(/\D/g, '')
    if (digits.length < 13) {
      setStatus({ type: 'err', msg: 'Please enter a valid card number.' })
      return
    }
    setCards((list) => [...list, { id: Date.now(), last4: digits.slice(-4), name: form.name, expiry: form.expiry }])
    setForm({ number: '', name: '', expiry: '', cvc: '' })
    setStatus({ type: 'ok', msg: 'Payment method saved.' })
  }

  const removeCard = (id) => setCards((list) => list.filter((c) => c.id !== id))

  return (
    <>
      {cards.length > 0 && (
        <div className="pid-saved-list">
          {cards.map((c) => (
            <div key={c.id} className="pid-saved-item">
              <span>•••• •••• •••• {c.last4} &nbsp;·&nbsp; {c.name || 'Card'} &nbsp;·&nbsp; {c.expiry || '—'}</span>
              <button type="button" className="pid-saved-remove" onClick={() => removeCard(c.id)}>Remove</button>
            </div>
          ))}
        </div>
      )}
      <form onSubmit={handleSubmit}>
        <div className="pid-field">
          <label className="pid-label">Card number</label>
          <input className="pid-input" type="text" inputMode="numeric" required value={form.number} onChange={update('number')} placeholder="1234 5678 9012 3456" maxLength={19} />
        </div>
        <div className="pid-field">
          <label className="pid-label">Name on card</label>
          <input className="pid-input" type="text" required value={form.name} onChange={update('name')} placeholder="TARO YAMADA" />
        </div>
        <div className="pid-row">
          <div className="pid-field">
            <label className="pid-label">Expiry (MM/YY)</label>
            <input className="pid-input" type="text" required value={form.expiry} onChange={update('expiry')} placeholder="12/28" maxLength={5} />
          </div>
          <div className="pid-field">
            <label className="pid-label">CVC</label>
            <input className="pid-input" type="text" inputMode="numeric" required value={form.cvc} onChange={update('cvc')} placeholder="123" maxLength={4} />
          </div>
        </div>
        <div className="pid-actions">
          <button type="submit" className="pid-btn pid-btn-primary">Save card</button>
        </div>
        <Alert status={status} />
      </form>
    </>
  )
}

function WithdrawalForm() {
  const navigate = useNavigate()
  const [reason, setReason] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [status, setStatus] = useState({ type: '', msg: '' })

  const handleSubmit = (e) => {
    e.preventDefault()
    if (!confirmed) {
      setStatus({ type: 'err', msg: 'Please confirm that you understand this action is permanent.' })
      return
    }
    setStatus({ type: 'ok', msg: 'Your cancellation request has been received.' })
  }

  return (
    <form onSubmit={handleSubmit}>
      <div className="pid-warning">
        Cancelling your account permanently deletes your profile, order history, points, and saved items. This cannot be undone.
      </div>
      <div className="pid-field">
        <label className="pid-label">Reason for leaving (optional)</label>
        <select className="pid-select" value={reason} onChange={(e) => setReason(e.target.value)}>
          <option value="">Select a reason</option>
          <option value="not-using">I no longer use the service</option>
          <option value="privacy">Privacy concerns</option>
          <option value="another-account">I have another account</option>
          <option value="other">Other</option>
        </select>
      </div>
      <label className="pid-checkbox">
        <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
        <span>I understand that this action is permanent and my data will be deleted.</span>
      </label>
      <div className="pid-actions">
        <button type="button" className="pid-btn pid-btn-ghost" onClick={() => navigate('/mypage/personal-information')}>Cancel</button>
        <button type="submit" className="pid-btn pid-btn-danger" disabled={!confirmed}>Close my account</button>
      </div>
      <Alert status={status} />
    </form>
  )
}

const FORMS = {
  email: EmailForm,
  password: PasswordForm,
  customer: CustomerForm,
  delivery: DeliveryForm,
  'credit-card': CreditCardForm,
  withdrawal: WithdrawalForm,
}

export default function PersonalInfoDetail() {
  const { section } = useParams()
  const navigate = useNavigate()
  const meta = SECTIONS[section]
  const FormComponent = FORMS[section]

  if (!meta || !FormComponent) {
    return (
      <main className="pid-page">
        <section className="pid-shell">
          <button type="button" className="pid-back" onClick={() => navigate('/mypage/personal-information')}>
            <span aria-hidden="true">&larr;</span> Back to Personal Information
          </button>
          <div className="pid-card">
            <h1 className="pid-title">Section not found</h1>
            <p className="pid-subtitle">The page you are looking for does not exist.</p>
          </div>
        </section>
      </main>
    )
  }

  return (
    <main className="pid-page">
      <section className="pid-shell">
        <button type="button" className="pid-back" onClick={() => navigate('/mypage/personal-information')}>
          <span aria-hidden="true">&larr;</span> Back to Personal Information
        </button>
        <div className="pid-card">
          <div className="pid-header">
            <span className={`pid-icon${meta.danger ? ' pid-danger' : ''}`}>
              <SectionIcon type={meta.icon} />
            </span>
            <h1 className="pid-title">{meta.title}</h1>
          </div>
          <p className="pid-subtitle">{meta.subtitle}</p>
          <FormComponent />
        </div>
      </section>
    </main>
  )
}
