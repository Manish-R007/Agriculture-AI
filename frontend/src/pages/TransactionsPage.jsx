import React, { useState, useEffect, useCallback } from 'react';
import toast from 'react-hot-toast';
import { Receipt, CreditCard, Wallet, CheckCircle2 } from 'lucide-react';
import SidebarLayout from '../components/common/SidebarLayout';
import { paymentService } from '../services/marketplaceService';
import { launchRazorpayCheckout } from '../utils/razorpayCheckout';
import { useAuth } from '../context/AuthContext';
import { useWebSocket } from '../context/WebSocketContext';

export default function TransactionsPage() {
  const { user } = useAuth();
  const { subscribe } = useWebSocket();
  const [transactions, setTransactions] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadTransactions = useCallback(async () => {
    try {
      const data = await paymentService.listTransactions();
      setTransactions(data);
    } catch {
      toast.error('Failed to load transactions.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadTransactions();
  }, [loadTransactions]);

  useEffect(() => {
    return subscribe('transaction_completed', () => loadTransactions());
  }, [subscribe, loadTransactions]);

  const handleRazorpay = (tx) => {
    launchRazorpayCheckout({
      purpose: 'transaction',
      transactionId: tx.id,
      user,
      description: `${tx.crop_name} (${tx.quantity} ${tx.unit})`,
      onSuccess: () => {
        toast.success('Payment verified and transaction completed!');
        loadTransactions();
      },
      onError: (m) => toast.error(m),
    });
  };

  const handleWallet = async (tx) => {
    try {
      await paymentService.payWithWallet(tx.id);
      toast.success('Paid via Prepaid Wallet!');
      loadTransactions();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Wallet payment failed.');
    }
  };

  return (
    <SidebarLayout>
      <div className="space-y-6">
        <div className="flex items-center gap-2">
          <Receipt className="w-6 h-6 text-agri-600" />
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Transactions & Digital Receipts
          </h1>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 p-6 shadow-sm">
          {loading ? (
            <p className="text-sm text-slate-500">Loading transactions...</p>
          ) : transactions.length === 0 ? (
            <p className="text-sm text-slate-500">
              No transactions yet. Transactions are created when a farmer accepts a buyer's bid.
            </p>
          ) : (
            <div className="space-y-4">
              {transactions.map((tx) => (
                <div
                  key={tx.id}
                  className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-base">{tx.crop_name}</span>
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize ${
                          tx.status === 'completed'
                            ? 'bg-green-100 text-green-800'
                            : 'bg-amber-100 text-amber-800'
                        }`}
                      >
                        {tx.status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 mt-1">
                      Qty: {tx.quantity} {tx.unit} • Created:{' '}
                      {new Date(tx.created_at).toLocaleString()}
                    </p>
                    {tx.razorpay_payment_id && (
                      <p className="text-xs text-slate-400 mt-0.5">
                        Razorpay Ref: {tx.razorpay_payment_id}
                      </p>
                    )}
                    {tx.reward_points_earned > 0 && (
                      <p className="text-xs text-agri-700 font-semibold mt-0.5">
                        Farmer Reward Points Earned: +{tx.reward_points_earned} pts
                      </p>
                    )}
                  </div>

                  <div className="flex flex-col sm:items-end gap-2">
                    <div className="text-xl font-extrabold text-agri-700 dark:text-agri-400">
                      ₹{tx.amount.toLocaleString()}
                    </div>
                    {tx.status !== 'completed' && user?.role === 'buyer' ? (
                      <div className="flex gap-2">
                        <button
                          onClick={() => handleRazorpay(tx)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-semibold"
                        >
                          <CreditCard className="w-3.5 h-3.5" /> Razorpay
                        </button>
                        <button
                          onClick={() => handleWallet(tx)}
                          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-agri-600 text-white text-xs font-semibold"
                        >
                          <Wallet className="w-3.5 h-3.5" /> Wallet
                        </button>
                      </div>
                    ) : tx.status === 'completed' ? (
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-green-700">
                        <CheckCircle2 className="w-4 h-4" /> Settled ({tx.payment_method})
                      </span>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </SidebarLayout>
  );
}
