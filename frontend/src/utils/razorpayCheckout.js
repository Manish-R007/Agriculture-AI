import { paymentService } from '../services/marketplaceService';

export function loadRazorpayScript() {
  return new Promise((resolve) => {
    if (window.Razorpay) {
      resolve(true);
      return;
    }
    const script = document.createElement('script');
    script.src = 'https://checkout.razorpay.com/v1/checkout.js';
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

export async function launchRazorpayCheckout({
  purpose,
  transactionId = null,
  amountInr = null,
  user,
  description,
  onSuccess,
  onError,
}) {
  const loaded = await loadRazorpayScript();
  if (!loaded) {
    onError?.('Unable to load Razorpay Checkout SDK. Check your internet connection.');
    return;
  }

  try {
    const order = await paymentService.createOrder({
      purpose,
      transaction_id: transactionId,
      amount_inr: amountInr,
    });

    const options = {
      key: order.key_id,
      amount: order.amount_paise,
      currency: order.currency,
      name: 'AgriConnect AI',
      description: description || 'AgriConnect Test Mode Payment',
      order_id: order.order_id,
      prefill: {
        name: user?.full_name || '',
        email: user?.email || '',
        contact: user?.phone || '',
      },
      theme: {
        color: '#16a34a',
      },
      handler: async (response) => {
        try {
          const verified = await paymentService.verify({
            razorpay_order_id: response.razorpay_order_id,
            razorpay_payment_id: response.razorpay_payment_id,
            razorpay_signature: response.razorpay_signature,
            purpose,
            transaction_id: transactionId,
          });
          onSuccess?.(verified);
        } catch (err) {
          onError?.(
            err.response?.data?.detail || 'Payment signature verification failed.'
          );
        }
      },
      modal: {
        ondismiss: () => {
          onError?.('Payment popup closed before completion.');
        },
      },
    };

    const rzp = new window.Razorpay(options);
    rzp.open();
  } catch (err) {
    onError?.(
      err.response?.data?.detail || 'Could not initialize Razorpay order.'
    );
  }
}
