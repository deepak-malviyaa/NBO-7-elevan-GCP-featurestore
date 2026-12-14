import { useId } from 'react';
import { ArrowRight, ScanBarcode, ShoppingBasket, Tag } from 'lucide-react';
import './shopper-experience.css';

export default function ShopperExperience({
  customers = [],
  customerId = '',
  onCustomerChange,
  products = [],
  selectedProductId = '',
  onProductChange,
  onScanProduct,
  basket = [],
  decisionStatus = 'idle',
  decisionMessage,
  offer,
  feedback,
  feedbackPending = false,
  onSaveOffer,
  onDismissOffer,
}) {
  const customerField = useId();
  const productField = useId();
  const customer = customers.find(({ id }) => String(id) === String(customerId));
  const selectedProduct = products.find(({ id }) => String(id) === String(selectedProductId));
  const optedOut = customer?.optedOut === true;
  const checking = decisionStatus === 'loading';
  const showOffer = customer && !optedOut && decisionStatus === 'offer' && offer;
  const itemCount = basket.reduce((count, item) => count + (item.quantity ?? 1), 0);

  let title = 'Choose a customer';
  let message = 'Select a customer to start a basket.';

  if (optedOut) {
    title = 'Personalized offers are off';
    message = 'This customer opted out. You can still scan items.';
  } else if (customer && checking) {
    title = 'Checking for an offer';
    message = 'We’re reviewing the customer and basket.';
  } else if (customer && decisionStatus === 'error') {
    title = 'We couldn’t check for an offer';
    message = decisionMessage || 'Try checking again.';
  } else if (customer && decisionStatus === 'empty') {
    title = 'No eligible offer right now';
    message = decisionMessage || 'You can continue scanning items.';
  } else if (customer) {
    title = 'Ready for the first scan';
    message = 'Scan an item to check for an eligible offer.';
  }

  return (
    <main className="nbo">
      <header className="nbo-header">
        <div className="nbo-brand">
          <span className="nbo-mark" aria-hidden="true">7</span>
          <div><strong>7-Eleven</strong><span>Shopper Offers</span></div>
        </div>
      </header>

      <div className="nbo-content">
        <h1>Offers for this basket</h1>

        <div className="nbo-grid">
          <section className="nbo-card" aria-labelledby={`${customerField}-basket`}>
            <h2 id={`${customerField}-basket`}>
              <ShoppingBasket size={20} aria-hidden="true" /> Current basket
            </h2>

            <label htmlFor={customerField}>Customer</label>
            <select
              id={customerField}
              value={customerId}
              onChange={(event) => onCustomerChange(event.target.value)}
              disabled={checking || feedbackPending}
            >
              <option value="">Choose a customer</option>
              {customers.map(({ id, name, tier, storeId, optedOut: isOptedOut }) => (
                <option key={id} value={id}>
                  {[name || id, tier, storeId, isOptedOut && 'Opted out'].filter(Boolean).join(' · ')}
                </option>
              ))}
            </select>

            <label htmlFor={productField}>Catalog item</label>
            <select
              id={productField}
              value={selectedProductId}
              onChange={(event) => onProductChange(event.target.value)}
              disabled={!customer || checking || feedbackPending}
            >
              {products.map(({ id, name, unitPrice }) => (
                <option key={id} value={id}>
                  {name} — ₹{Number(unitPrice).toFixed(0)}
                </option>
              ))}
            </select>

            <button
              type="button"
              className="nbo-button nbo-primary nbo-scan"
              onClick={() => selectedProduct && onScanProduct(selectedProduct)}
              disabled={!customer || !selectedProduct || checking || feedbackPending}
            >
              <ScanBarcode size={18} aria-hidden="true" /> Scan {selectedProduct?.name || 'item'}
              <ArrowRight size={17} className="nbo-arrow" aria-hidden="true" />
            </button>

            <div className="nbo-basket-total">
              <strong>Scanned items</strong><span>{itemCount}</span>
            </div>
            {basket.length ? (
              <ul className="nbo-items">
                {basket.map(({ id, name, quantity = 1 }) => (
                  <li key={id}><span>{name}</span><span>× {quantity}</span></li>
                ))}
              </ul>
            ) : (
              <p className="nbo-muted">Your basket is empty.</p>
            )}
            {feedback && <p className="nbo-feedback" role="status">{feedback}</p>}
          </section>

          <section className="nbo-card" aria-labelledby={`${customerField}-offer`}>
            <h2 id={`${customerField}-offer`}>
              <Tag size={20} aria-hidden="true" /> Recommended offer
            </h2>

            {showOffer ? (
              <div className="nbo-offer">
                <div aria-live="polite">
                  {offer.savings && <p className="nbo-savings">{offer.savings}</p>}
                  <h3>{offer.title}</h3>
                  {offer.description && <p>{offer.description}</p>}
                  {offer.terms && <p className="nbo-muted">{offer.terms}</p>}
                </div>
                <div className="nbo-actions">
                  {onSaveOffer && (
                    <button
                      type="button"
                      className="nbo-button nbo-primary"
                      disabled={feedbackPending || offer.saved}
                      onClick={() => onSaveOffer(offer.id)}
                    >
                      {offer.saved ? 'Offer saved' : 'Save offer'}
                    </button>
                  )}
                  {onDismissOffer && (
                    <button
                      type="button"
                      className="nbo-button nbo-secondary"
                      disabled={feedbackPending}
                      onClick={() => onDismissOffer(offer.id)}
                    >
                      Dismiss
                    </button>
                  )}
                </div>
              </div>
            ) : (
              <div className="nbo-empty" role="status">
                <h3>{title}</h3>
                <p>{message}</p>
              </div>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}
