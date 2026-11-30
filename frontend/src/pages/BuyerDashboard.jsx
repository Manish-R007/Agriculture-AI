import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import {
  ShoppingBag,
  Wallet,
  Gavel,
  CreditCard,
  ArrowRight,
  CheckCircle2,
} from 'lucide-react';
import SidebarLayout from '../components/common/SidebarLayout';
import { bidService, paymentService } from '../services/marketplaceService';
import { launchRazorpayCheckout } from '../utils/razorpayCheckout';
import { useAuth } from '../context/AuthContext';
import { useWebSocket } from '../context/WebSocketContext';
import { useLanguage } from '../context/LanguageContext';

export default function BuyerDashboard() {
  const { user } = useAuth();
  const { subscribe } = useWebSocket();
  const { t } = useLanguage();

  const [myBids, setMyBids] = useState([]);
  const [wallet, setWallet] = useState(null);
  const [loading, setLoading] = useState(true);
  const [payingId, setPayingId] = useState(null);

  const loadData = useCallback(async () => {
    try {
      const [bidsData, walletData] = await Promise.all([
        bidService.myBids(),
        paymentService.walletBalance(),
      ]);
      setMyBids(bidsData);
      setWallet(walletData);
    } catch {
      toast.error('Failed to load buyer dashboard.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  useEffect(() => {
    const u1 = subscribe('notification', () => loadData());
    const u2 = subscribe('wallet_updated', (d) => {
      setWallet((w) => (w ? { ...w, balance: d.balance } : w));
    });
    const u3 = subscribe('transaction_completed', () => loadData());
    return () => {
      u1();
      u2();
      u3();
    };
  }, [subscribe, loadData]);

  const handlePayRazorpay = (bid) => {
    setPayingId(bid.transaction_id);
    launchRazorpayCheckout({
      purpose: 'transaction',
      transactionId: bid.transaction_id,
      user,
      description: `Purchase of ${bid.crop_name}`,
      onSuccess: () => {
        toast.success('Payment verified via Razorpay Test Mode!');
        setPayingId(null);
        loadData();
      },
      onError: (msg) => {
        toast.error(msg);
        setPayingId(null);
      },
    });
  };

  const handlePayWallet = async (bid) => {
    setPayingId(bid.transaction_id);
    try {
      await paymentService.payWithWallet(bid.transaction_id);
      toast.success('Paid successfully from Prepaid Wallet!');
      loadData();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Wallet payment failed.');
    } finally {
      setPayingId(null);
    }
  };

  const acceptedPending = myBids.filter(
    (b) => b.status === 'accepted' && b.transaction_status !== 'completed'
  );

  return (
    <SidebarLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
              {t('buyer.title')}
            </h1>
            <p className="text-sm text-slate-500">
              Track live bids, settle accepted offers via Razorpay Test Mode or Prepaid Wallet
            </p>
          </div>
          <Link
            to="/marketplace"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-white font-semibold agri-gradient shadow hover:opacity-95"
          >
            {t('buyer.browse_crops')}
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-agri-100 dark:border-slate-800 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-500">Total Bids Placed</span>
              <Gavel className="w-5 h-5 text-agri-600" />
            </div>
            <div className="text-3xl font-bold mt-2">{myBids.length}</div>
          </div>

          <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-agri-100 dark:border-slate-800 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-500">Accepted (Action Required)</span>
              <ShoppingBag className="w-5 h-5 text-amber-600" />
            </div>
            <div className="text-3xl font-bold mt-2">{acceptedPending.length}</div>
          </div>

          <Link
            to="/wallet"
            className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-agri-100 dark:border-slate-800 shadow-sm hover:border-agri-400 transition"
          >
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-500">Prepaid Wallet</span>
              <Wallet className="w-5 h-5 text-agri-600" />
            </div>
            <div className="text-3xl font-bold mt-2 text-agri-700 dark:text-agri-400">
              ₹{(wallet?.balance ?? 0).toLocaleString()}
            </div>
          </Link>
        </div>

        {/* Buyer Bids Table */}
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 p-6 shadow-sm">
          <h2 className="text-lg font-bold mb-4">{t('buyer.my_bids')}</h2>
          {loading ? (
            <p className="text-sm text-slate-500">{t('common.loading')}</p>
          ) : myBids.length === 0 ? (
            <p className="text-sm text-slate-500">{t('buyer.no_bids')}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs uppercase text-slate-500 border-b border-slate-100 dark:border-slate-800">
                  <tr>
                    <th className="py-2.5 pr-4">Crop</th>
                    <th className="py-2.5 pr-4">Your Bid</th>
                    <th className="py-2.5 pr-4">Bid Status</th>
                    <th className="py-2.5">Payment / Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {myBids.map((b) => (
                    <tr key={b.id}>
                      <td className="py-3 pr-4 font-semibold">
                        <Link
                          to={`/marketplace/${b.product_id}`}
                          className="text-agri-700 hover:underline"
                        >
                          {b.crop_name || 'Crop Listing'}
                        </Link>
                      </td>
                      <td className="py-3 pr-4 font-bold">
                        ₹{b.amount.toLocaleString()}
                      </td>
                      <td className="py-3 pr-4">
                        <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize bg-slate-100 dark:bg-slate-800">
                          {b.status}
                        </span>
                      </td>
                      <td className="py-3">
                        {b.status === 'accepted' && b.transaction_id ? (
                          b.transaction_status === 'completed' ? (
                            <span className="inline-flex items-center gap-1 text-green-700 font-semibold text-xs">
                              <CheckCircle2 className="w-4 h-4" /> Paid
                            </span>
                          ) : (
                            <div className="flex flex-wrap gap-2">
                              <button
                                disabled={payingId === b.transaction_id}
                                onClick={() => handlePayRazorpay(b)}
                                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-semibold hover:bg-blue-700 disabled:opacity-50"
                              >
                                <CreditCard className="w-3.5 h-3.5" />
                                {t('buyer.pay_razorpay')}
                              </button>
                              <button
                                disabled={payingId === b.transaction_id}
                                onClick={() => handlePayWallet(b)}
                                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-agri-600 text-white text-xs font-semibold hover:bg-agri-700 disabled:opacity-50"
                              >
                                <Wallet className="w-3.5 h-3.5" />
                                {t('buyer.pay_wallet')}
                              </button>
                            </div>
                          )
                        ) : (
                          <Link
                            to={`/marketplace/${b.product_id}`}
                            className="text-xs font-semibold text-agri-700 hover:underline"
                          >
                            View Room
                          </Link>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </SidebarLayout>
  );
}
