import { useNavigate } from 'react-router-dom'
import './PersonalInformation.css'

const infoItems = [
  {
    key: 'email',
    label: 'Email Address',
    description: 'Update the email address used to sign in and receive notifications.',
    icon: 'email',
  },
  {
    key: 'password',
    label: 'Password',
    description: 'Change your password to keep your account secure.',
    icon: 'password',
  },
  {
    key: 'customer',
    label: 'Customer Information',
    description: 'Edit your name, phone number, and profile details.',
    icon: 'customer',
  },
  {
    key: 'delivery',
    label: 'Delivery Address',
    description: 'Manage the shipping addresses used at checkout.',
    icon: 'delivery',
  },
  {
    key: 'credit-card',
    label: 'Credit Card Information',
    description: 'Add, remove, or update your saved payment methods.',
    icon: 'card',
  },
  {
    key: 'withdrawal',
    label: 'Account Cancellation',
    description: 'Close your account and delete your registered data.',
    icon: 'withdrawal',
    danger: true,
  },
]

function ItemIcon({ type }) {
  const p = {
    width: '24',
    height: '24',
    viewBox: '0 0 24 24',
    fill: 'none',
    xmlns: 'http://www.w3.org/2000/svg',
    'aria-hidden': 'true',
  }

  if (type === 'email') {
    return (
      <svg {...p}>
        <rect x="3" y="5" width="18" height="14" rx="2.5" stroke="currentColor" strokeWidth="1.8" />
        <path d="M4 7l8 6 8-6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    )
  }

  if (type === 'password') {
    return (
      <svg {...p}>
        <rect x="5" y="10" width="14" height="10" rx="2.5" stroke="currentColor" strokeWidth="1.8" />
        <path d="M8 10V7.5a4 4 0 0 1 8 0V10" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        <circle cx="12" cy="15" r="1.4" fill="currentColor" />
      </svg>
    )
  }

  if (type === 'customer') {
    return (
      <svg {...p}>
        <circle cx="12" cy="8.5" r="3.5" stroke="currentColor" strokeWidth="1.8" />
        <path d="M5.5 19.5c0-3.3 2.9-5.5 6.5-5.5s6.5 2.2 6.5 5.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      </svg>
    )
  }

  if (type === 'delivery') {
    return (
      <svg {...p}>
        <path d="M3 7h11v9H3zM14 10h4l3 3v3h-7z" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
        <circle cx="7" cy="18" r="1.8" stroke="currentColor" strokeWidth="1.8" />
        <circle cx="17.5" cy="18" r="1.8" stroke="currentColor" strokeWidth="1.8" />
      </svg>
    )
  }

  if (type === 'card') {
    return (
      <svg {...p}>
        <rect x="3" y="6" width="18" height="12" rx="2.5" stroke="currentColor" strokeWidth="1.8" />
        <path d="M3 10h18" stroke="currentColor" strokeWidth="1.8" />
        <path d="M7 14.5h4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      </svg>
    )
  }

  return (
    <svg {...p}>
      <path d="M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M10 8l-4 4 4 4M6 12h9" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export default function PersonalInformation() {
  const navigate = useNavigate()

  return (
    <main className="pi-page">
      <section className="pi-shell">
        <button type="button" className="pi-back" onClick={() => navigate('/mypage')}>
          <span aria-hidden="true">&larr;</span> Back to Your Account
        </button>

        <header className="pi-header">
          <h1 className="pi-title">Personal Information</h1>
          <p className="pi-subtitle">
            Manage your registered information, order history, points, and favorite items all in one place.
          </p>
        </header>

        <div className="pi-list">
          {infoItems.map((item) => (
            <button
              key={item.key}
              type="button"
              className={`pi-item${item.danger ? ' pi-danger' : ''}`}
              onClick={() => navigate(`/mypage/personal-information/${item.key}`)}
            >
              <span className="pi-icon">
                <ItemIcon type={item.icon} />
              </span>
              <span className="pi-texts">
                <span className="pi-label">{item.label}</span>
                <span className="pi-desc">{item.description}</span>
              </span>
              <span className="pi-arrow" aria-hidden="true">&rsaquo;</span>
            </button>
          ))}
        </div>
      </section>
    </main>
  )
}
