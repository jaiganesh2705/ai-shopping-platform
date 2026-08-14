import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { resetPassword } from '../services/api'
import './PersonalInfoDetail.css'

const SECTIONS = {
  email: { title: 'Email Address', subtitle: 'Update the email address used to sign in and receive notifications.', icon: 'email' },
  password: { title: 'Password', subtitle: 'Change your password to keep your account secure.', icon: 'password' },
  customer: { title: 'Customer Information', subtitle: 'Edit your name, phone number, and profile details.', icon: 'customer' },
  delivery: { title: 'Delivery Address', subtitle: 'Add or update detailed shipping information.', icon: 'delivery' },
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
        <span className="pid-hint">Use 6-64 characters.</span>
      </div>
      <div className="pid-field">
        <label className="pid-label">Confirm new password</label>
        <input className="pid-input" type="password" required value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} />
      </div>
      <div className="pid-actions">
        <button type="submit" className="pid-btn pid-btn-primary" disabled={loading}>
          {loading ? 'Saving...' : 'Update password'}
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
  const [form, setForm] = useState({
    registrationName: '',
    lastName: '',
    firstName: '',
    lastNamePhonetic: '',
    firstNamePhonetic: '',
    phone1a: '',
    phone1b: '',
    phone1c: '',
    phone2a: '',
    phone2b: '',
    phone2c: '',
    postalCode: '',
    prefecture: 'Tokyo',
    cityWard: '',
    town: '',
    block1: '',
    block2: '',
    block3: '',
    block4: '',
    noBlockNumber: false,
    buildingName: '',
    roomNumber: '',
    buildingType: 'detached',
    elevator: 'none',
    setDefault: true,
  })
  const [status, setStatus] = useState({ type: '', msg: '' })
  const update = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))

  const handleSubmit = (e) => {
    e.preventDefault()
    setStatus({ type: 'ok', msg: 'Delivery information saved successfully.' })
  }

  return (
    <div className="pid-delivery-wireframe">
      <h1 className="pid-delivery-wireframe-title">Delivery Address Update</h1>
      <form onSubmit={handleSubmit}>
        <div className="pid-field">
          <label className="pid-label">Registration name <span className="pid-required">Required</span></label>
          <span className="pid-note">Name shown in address list (for example, Home).</span>
          <input className="pid-input" type="text" required value={form.registrationName} onChange={update('registrationName')} placeholder="Home" />
        </div>

        <div className="pid-field">
          <label className="pid-label">Name <span className="pid-required">Required</span></label>
          <span className="pid-note">Enter first and last name.</span>
          <div className="pid-row">
            <input className="pid-input" type="text" required value={form.lastName} onChange={update('lastName')} placeholder="Last name" />
            <input className="pid-input" type="text" required value={form.firstName} onChange={update('firstName')} placeholder="First name" />
          </div>
        </div>

        <div className="pid-field">
          <label className="pid-label">Name (Phonetic) <span className="pid-required">Required</span></label>
          <span className="pid-note">Use phonetic characters for shipping staff.</span>
          <div className="pid-row">
            <input className="pid-input" type="text" required value={form.lastNamePhonetic} onChange={update('lastNamePhonetic')} placeholder="SEI" />
            <input className="pid-input" type="text" required value={form.firstNamePhonetic} onChange={update('firstNamePhonetic')} placeholder="MEI" />
          </div>
        </div>

        <div className="pid-field">
          <label className="pid-label">Phone number 1 <span className="pid-required">Required</span></label>
          <span className="pid-note">Primary contact number.</span>
          <div className="pid-segmented">
            <input className="pid-input pid-seg-input" type="text" required value={form.phone1a} onChange={update('phone1a')} placeholder="090" />
            <span>-</span>
            <input className="pid-input pid-seg-input" type="text" required value={form.phone1b} onChange={update('phone1b')} placeholder="1234" />
            <span>-</span>
            <input className="pid-input pid-seg-input" type="text" required value={form.phone1c} onChange={update('phone1c')} placeholder="5678" />
          </div>
        </div>

        <div className="pid-field">
          <label className="pid-label">Phone number 2</label>
          <span className="pid-note">Optional secondary number.</span>
          <div className="pid-segmented">
            <input className="pid-input pid-seg-input" type="text" value={form.phone2a} onChange={update('phone2a')} placeholder="03" />
            <span>-</span>
            <input className="pid-input pid-seg-input" type="text" value={form.phone2b} onChange={update('phone2b')} placeholder="1234" />
            <span>-</span>
            <input className="pid-input pid-seg-input" type="text" value={form.phone2c} onChange={update('phone2c')} placeholder="5678" />
          </div>
        </div>

        <div className="pid-field">
          <label className="pid-label">Postal code <span className="pid-required">Required</span></label>
          <span className="pid-note">Enter 7 digits without spaces.</span>
          <input className="pid-input" type="text" required value={form.postalCode} onChange={update('postalCode')} placeholder="1234567" />
          <button type="button" className="pid-inline-link">Search address by postal code</button>
        </div>

        <div className="pid-row">
          <div className="pid-field">
            <label className="pid-label">Prefecture <span className="pid-required">Required</span></label>
            <input className="pid-input" type="text" required value={form.prefecture} onChange={update('prefecture')} />
          </div>
          <div className="pid-field">
            <label className="pid-label">City / Ward <span className="pid-required">Required</span></label>
            <select className="pid-select" required value={form.cityWard} onChange={update('cityWard')}>
              <option value="">Select city / ward</option>
              <option value="Shibuya-ku">Shibuya-ku</option>
              <option value="Shinjuku-ku">Shinjuku-ku</option>
              <option value="Chiyoda-ku">Chiyoda-ku</option>
              <option value="Setagaya-ku">Setagaya-ku</option>
              <option value="Minato-ku">Minato-ku</option>
            </select>
          </div>
        </div>

        <div className="pid-field">
          <label className="pid-label">Town <span className="pid-required">Required</span></label>
          <span className="pid-note">Enter town or district name.</span>
          <input className="pid-input" type="text" required value={form.town} onChange={update('town')} placeholder="Nitori" />
        </div>

        <div className="pid-field">
          <label className="pid-label">Block number <span className="pid-required">Required</span></label>
          <span className="pid-note">Use half-width numerals.</span>
          <div className="pid-segmented pid-segmented-4">
            <input className="pid-input pid-seg-input" type="text" value={form.block1} onChange={update('block1')} placeholder="1" disabled={form.noBlockNumber} required={!form.noBlockNumber} />
            <span>-</span>
            <input className="pid-input pid-seg-input" type="text" value={form.block2} onChange={update('block2')} placeholder="2" disabled={form.noBlockNumber} required={!form.noBlockNumber} />
            <span>-</span>
            <input className="pid-input pid-seg-input" type="text" value={form.block3} onChange={update('block3')} placeholder="3" disabled={form.noBlockNumber} required={!form.noBlockNumber} />
            <span>-</span>
            <input className="pid-input pid-seg-input" type="text" value={form.block4} onChange={update('block4')} placeholder="4" disabled={form.noBlockNumber} required={!form.noBlockNumber} />
          </div>
          <label className="pid-inline-check">
            <input type="checkbox" checked={form.noBlockNumber} onChange={(e) => setForm((f) => ({ ...f, noBlockNumber: e.target.checked }))} />
            <span>No block number available for this address.</span>
          </label>
        </div>

        <div className="pid-field">
          <label className="pid-label">Building name (Apartment / Condo)</label>
          <input className="pid-input" type="text" value={form.buildingName} onChange={update('buildingName')} />
        </div>

        <div className="pid-field">
          <label className="pid-label">Room number</label>
          <span className="pid-note">If available, include room number.</span>
          <input className="pid-input" type="text" value={form.roomNumber} onChange={update('roomNumber')} />
        </div>

        <div className="pid-field">
          <label className="pid-label">Building type <span className="pid-required">Required</span></label>
          <div className="pid-radio-row">
            <label><input type="radio" name="buildingType" value="detached" checked={form.buildingType === 'detached'} onChange={update('buildingType')} /> Detached house</label>
            <label><input type="radio" name="buildingType" value="apartment" checked={form.buildingType === 'apartment'} onChange={update('buildingType')} /> Apartment / Condo</label>
          </div>
        </div>

        <div className="pid-field">
          <label className="pid-label">Elevator <span className="pid-required">Required</span></label>
          <div className="pid-radio-row">
            <label><input type="radio" name="elevator" value="none" checked={form.elevator === 'none'} onChange={update('elevator')} /> None</label>
            <label><input type="radio" name="elevator" value="available" checked={form.elevator === 'available'} onChange={update('elevator')} /> Available</label>
          </div>
        </div>

        <label className="pid-inline-check">
          <input type="checkbox" checked={form.setDefault} onChange={(e) => setForm((f) => ({ ...f, setDefault: e.target.checked }))} />
          <span>Set as default delivery destination.</span>
        </label>

        <div className="pid-actions pid-actions-single">
          <button type="submit" className="pid-btn pid-btn-dark">Save</button>
        </div>
        <Alert status={status} />
      </form>
    </div>
  )
}

function CreditCardForm() {
  const [form, setForm] = useState({
    cardNumber: '',
    cardholderName: '',
    expiryMonth: '',
    expiryYear: '',
    securityCode: '',
    setDefaultPayment: true,
  })
  const [status, setStatus] = useState({ type: '', msg: '' })
  const update = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))

  const handleSubmit = (e) => {
    e.preventDefault()
    const digits = form.cardNumber.replace(/\D/g, '')
    if (digits.length < 13) {
      setStatus({ type: 'err', msg: 'Please enter a valid card number.' })
      return
    }
    if (!form.expiryMonth || !form.expiryYear) {
      setStatus({ type: 'err', msg: 'Please select expiry month and year.' })
      return
    }
    if (form.securityCode.trim().length < 3) {
      setStatus({ type: 'err', msg: 'Security code must be at least 3 digits.' })
      return
    }
    setStatus({ type: 'ok', msg: 'Credit card information saved.' })
  }

  return (
    <div className="pid-credit-update-shell">
      <h1 className="pid-credit-update-title">Credit Card Information Update</h1>
      <p className="pid-credit-update-subtitle">You can register a new credit card from this screen.</p>

      <form className="pid-credit-update-form" onSubmit={handleSubmit}>
        <div className="pid-field">
          <label className="pid-label">Card number <span className="pid-required">Required</span></label>
          <input
            className="pid-input"
            type="text"
            inputMode="numeric"
            required
            value={form.cardNumber}
            onChange={update('cardNumber')}
            placeholder="1234 5678 9012 3456"
            maxLength={19}
          />
        </div>

        <div className="pid-field">
          <label className="pid-label">Cardholder name <span className="pid-required">Required</span></label>
          <input
            className="pid-input"
            type="text"
            required
            value={form.cardholderName}
            onChange={update('cardholderName')}
            placeholder="TARO YAMADA"
          />
        </div>

        <div className="pid-field">
          <label className="pid-label">Expiry date <span className="pid-required">Required</span></label>
          <div className="pid-expiry-row">
            <select className="pid-select" required value={form.expiryMonth} onChange={update('expiryMonth')}>
              <option value="">Month</option>
              {Array.from({ length: 12 }, (_, i) => {
                const m = String(i + 1).padStart(2, '0')
                return <option key={m} value={m}>{m}</option>
              })}
            </select>
            <span>Month</span>
            <select className="pid-select" required value={form.expiryYear} onChange={update('expiryYear')}>
              <option value="">Year</option>
              {Array.from({ length: 12 }, (_, i) => {
                const y = String(new Date().getFullYear() + i)
                return <option key={y} value={y}>{y}</option>
              })}
            </select>
            <span>Year</span>
          </div>
        </div>

        <div className="pid-field">
          <label className="pid-label">Security code <span className="pid-required">Required</span> <span className="pid-help-dot" aria-hidden="true">i</span></label>
          <input
            className="pid-input pid-cvc-input"
            type="text"
            inputMode="numeric"
            required
            value={form.securityCode}
            onChange={update('securityCode')}
            maxLength={4}
          />
        </div>

        <label className="pid-inline-check pid-credit-default-check">
          <input
            type="checkbox"
            checked={form.setDefaultPayment}
            onChange={(e) => setForm((f) => ({ ...f, setDefaultPayment: e.target.checked }))}
          />
          <span>Set as the default payment method.</span>
        </label>

        <div className="pid-actions pid-actions-single">
          <button type="submit" className="pid-btn pid-btn-dark">Save</button>
        </div>
      </form>

      <Alert status={status} />
    </div>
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
        {section === 'delivery' || section === 'credit-card' ? (
          <FormComponent />
        ) : (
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
        )}
      </section>
    </main>
  )
}
