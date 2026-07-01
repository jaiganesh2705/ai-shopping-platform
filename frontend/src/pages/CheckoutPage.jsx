import './CheckoutPage.css'

const checkoutItems = [
  {
    id: 1,
    name: 'Comfort Design Chair',
    color: 'Red',
    quantity: 1,
    price: 7700,
    image: null,
  },
  {
    id: 2,
    name: 'Comfort Design Chair',
    color: 'Red',
    quantity: 1,
    price: 7700,
    image: null,
  },
]

const formatPrice = (price) => `¥${price.toLocaleString()}`

export default function CheckoutPage() {
  const productTotal = checkoutItems.reduce(
    (sum, item) => sum + item.price * item.quantity,
    0
  )
  const shippingFee = 550
  const pointDiscount = 0
  const orderTotal = productTotal + shippingFee - pointDiscount

  return (
    <main className="checkout-page">
      <div className="checkout-container">
        <h1 className="checkout-title">Order Review</h1>

        <div className="checkout-layout">
          <section className="checkout-main-panel" aria-label="Order details">
            <section className="checkout-section checkout-address">
              <h2>Deliver to selected address</h2>
              <dl>
                <div>
                  <dt>Delivery info</dt>
                  <dd />
                </div>
                <div>
                  <dt>Name</dt>
                  <dd>Taro Yamada</dd>
                </div>
                <div>
                  <dt>Address</dt>
                  <dd>108-40 Kawasaki-shi, Kanagawa 320-0001</dd>
                </div>
                <div>
                  <dt>Contact</dt>
                  <dd>080-8888-9999</dd>
                </div>
              </dl>
            </section>

            <section className="checkout-section checkout-delivery">
              <div>
                <label htmlFor="checkout-date">Delivery Date</label>
                <select id="checkout-date" defaultValue="8/20 (Thu)">
                  <option>8/20 (Thu)</option>
                  <option>8/21 (Fri)</option>
                  <option>8/22 (Sat)</option>
                </select>
              </div>

              <div>
                <label htmlFor="checkout-time">Delivery Time</label>
                <select id="checkout-time" defaultValue="No preference">
                  <option>No preference</option>
                  <option>Morning</option>
                  <option>14:00-16:00</option>
                  <option>18:00-20:00</option>
                </select>
              </div>
            </section>

            <section className="checkout-section checkout-items" aria-label="Order items">
              {checkoutItems.map((item) => (
                <article className="checkout-item" key={item.id}>
                  <div className="checkout-item-image">
                    {item.image ? <img src={item.image} alt={item.name} /> : null}
                  </div>

                  <div className="checkout-item-info">
                    <h2>{item.name}</h2>
                    <p>Color {item.color}</p>

                    <div className="checkout-item-meta">
                      <span>Quantity {item.quantity}</span>
                      <strong>Subtotal {formatPrice(item.price * item.quantity)}</strong>
                    </div>
                  </div>
                </article>
              ))}
            </section>

            <section className="checkout-section checkout-service-list" aria-label="Order options">
              <div className="checkout-service-block">
                <h2>Earned Points</h2>
                <div className="checkout-service-row checkout-points-row">
                  <span>Standard Points</span>
                  <strong>24 pt</strong>
                </div>
              </div>

              <div className="checkout-service-block">
                <h2>Coupon</h2>
                <button type="button" className="checkout-service-button">
                  <span>Not applied</span>
                  <span aria-hidden="true">&gt;</span>
                </button>
              </div>

              <div className="checkout-service-block">
                <h2>Payment Method</h2>
                <button type="button" className="checkout-service-button checkout-alert-row">
                  <span>Please select a payment method</span>
                  <span aria-hidden="true">&gt;</span>
                </button>
              </div>

              <div className="checkout-service-block">
                <h2>Options</h2>
                <button type="button" className="checkout-service-button">
                  <span>Web Receipt</span>
                  <span>Do not issue &gt;</span>
                </button>
                <button type="button" className="checkout-service-button">
                  <span>Delivery Box Request</span>
                  <span>No request &gt;</span>
                </button>
              </div>
            </section>
          </section>

          <aside className="checkout-summary" aria-label="Payment details">
            <h2>Payment Details</h2>

            <div className="checkout-summary-row">
              <span>Product Total</span>
              <strong>{formatPrice(productTotal)}</strong>
            </div>
            <div className="checkout-summary-row">
              <span>Shipping & Options</span>
              <strong>{formatPrice(shippingFee)}</strong>
            </div>
            <div className="checkout-summary-row">
              <span>Coupon</span>
              <strong>{formatPrice(0)}</strong>
            </div>
            <div className="checkout-summary-row checkout-points">
              <span>Points</span>
              <strong>0 pt</strong>
            </div>

            <div className="checkout-summary-total">
              <span>Total Payment</span>
              <strong>{formatPrice(orderTotal)}</strong>
            </div>

            <p className="checkout-summary-note">
              Review your order details, then place your order when everything looks correct.
            </p>

            <button type="button" className="checkout-confirm-button">
              Place Order
            </button>

            <p className="checkout-legal-note">
              Most items can be canceled within 14 days after delivery, excluding select products.
            </p>
          </aside>
        </div>
      </div>
    </main>
  )
}