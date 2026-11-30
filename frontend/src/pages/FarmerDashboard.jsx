import React, { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import {
  Plus,
  Sprout,
  Gavel,
  Award,
  Check,
  X,
  Trash2,
  ExternalLink,
} from 'lucide-react';
import SidebarLayout from '../components/common/SidebarLayout';
import CreateListingModal from '../components/farmer/CreateListingModal';
import {
  productService,
  bidService,
  rewardService,
} from '../services/marketplaceService';
import { useWebSocket } from '../context/WebSocketContext';
import { useLanguage } from '../context/LanguageContext';
import { API_URL } from '../services/api';

export default function FarmerDashboard() {
  const { t } = useLanguage();
  const { subscribe } = useWebSocket();

  const [listings, setListings] = useState([]);
  const [bids, setBids] = useState([]);
  const [rewards, setRewards] = useState(null);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [myProds, incBids, myRew] = await Promise.all([
        productService.myListings(),
        bidService.farmerIncoming(),
        rewardService.myRewards(),
      ]);
      setListings(myProds);
      setBids(incBids);
      setRewards(myRew);
    } catch {
      toast.error('Failed to load farmer dashboard data.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Real-time refresh when a new bid or transaction arrives
  useEffect(() => {
    const unsubNotif = subscribe('notification', (payload) => {
      const nType = payload?.notification?.type;
      if (['bid_received', 'payment_received', 'reward_earned'].includes(nType)) {
        loadData();
      }
    });
    const unsubTx = subscribe('transaction_completed', () => loadData());
    return () => {
      unsubNotif();
      unsubTx();
    };
  }, [subscribe, loadData]);

  const handleAcceptBid = async (bidId) => {
    if (!window.confirm('Accept this bid? This will close bidding on the listing.')) return;
    try {
      await bidService.accept(bidId);
      toast.success('Bid accepted! Buyer has been notified to complete payment.');
      loadData();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to accept bid.');
    }
  };

  const handleRejectBid = async (bidId) => {
    try {
      await bidService.reject(bidId);
      toast.success('Bid rejected.');
      loadData();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to reject bid.');
    }
  };

  const handleDeleteListing = async (id) => {
    if (!window.confirm('Remove this crop listing?')) return;
    try {
      await productService.remove(id);
      toast.success('Listing removed.');
      setListings((prev) => prev.filter((p) => p.id !== id));
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Cannot remove listing.');
    }
  };

  const activeCount = listings.filter((l) =>
    ['active', 'bidding'].includes(l.status)
  ).length;
  const pendingBids = bids.filter((b) => b.status === 'pending');

  return (
    <SidebarLayout>
      <div className="space-y-6">
        {/* Top bar */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
              {t('farmer.title')}
            </h1>
            <p className="text-sm text-slate-500">
              Real-time crop listings, live buyer bids, and loyalty rewards
            </p>
          </div>
          <button
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-white font-semibold agri-gradient shadow hover:opacity-95 transition"
          >
            <Plus className="w-5 h-5" />
            {t('farmer.create_listing')}
          </button>
        </div>

        {/* Stat Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-agri-100 dark:border-slate-800 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-500">Active Crop Listings</span>
              <Sprout className="w-5 h-5 text-agri-600" />
            </div>
            <div className="text-3xl font-bold mt-2">{activeCount}</div>
          </div>
          <div className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-agri-100 dark:border-slate-800 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-500">Open Buyer Bids</span>
              <Gavel className="w-5 h-5 text-amber-600" />
            </div>
            <div className="text-3xl font-bold mt-2">{pendingBids.length}</div>
          </div>
          <Link
            to="/rewards"
            className="bg-white dark:bg-slate-900 rounded-2xl p-5 border border-agri-100 dark:border-slate-800 shadow-sm hover:border-agri-400 transition"
          >
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-500">Reward Points</span>
              <Award className="w-5 h-5 text-agri-600" />
            </div>
            <div className="text-3xl font-bold mt-2">
              {rewards?.total_points ?? 0}{' '}
              <span className="text-sm font-semibold text-agri-600">
                ({rewards?.current_level || 'Bronze'})
              </span>
            </div>
          </Link>
        </div>

        {/* Incoming Live Bids */}
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 p-6 shadow-sm">
          <h2 className="text-lg font-bold mb-4">{t('farmer.incoming_bids')}</h2>
          {loading ? (
            <p className="text-sm text-slate-500">{t('common.loading')}</p>
          ) : bids.length === 0 ? (
            <p className="text-sm text-slate-500">{t('farmer.no_bids')}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs uppercase text-slate-500 border-b border-slate-100 dark:border-slate-800">
                  <tr>
                    <th className="py-2.5 pr-4">Crop</th>
                    <th className="py-2.5 pr-4">Buyer</th>
                    <th className="py-2.5 pr-4">Bid Amount</th>
                    <th className="py-2.5 pr-4">Status</th>
                    <th className="py-2.5">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {bids.map((b) => (
                    <tr key={b.id}>
                      <td className="py-3 pr-4 font-semibold">
                        <Link
                          to={`/marketplace/${b.product_id}`}
                          className="text-agri-700 hover:underline"
                        >
                          {b.crop_name || 'Crop'}
                        </Link>
                      </td>
                      <td className="py-3 pr-4">{b.buyer_name}</td>
                      <td className="py-3 pr-4 font-bold text-agri-700">
                        ₹{b.amount.toLocaleString()}
                      </td>
                      <td className="py-3 pr-4">
                        <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize bg-slate-100 dark:bg-slate-800">
                          {b.status}
                        </span>
                      </td>
                      <td className="py-3 flex items-center gap-2">
                        {b.status === 'pending' && b.product_status !== 'sold' && (
                          <>
                            <button
                              onClick={() => handleAcceptBid(b.id)}
                              className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-agri-600 text-white text-xs font-semibold hover:bg-agri-700"
                            >
                              <Check className="w-3.5 h-3.5" />
                              {t('farmer.accept_bid')}
                            </button>
                            <button
                              onClick={() => handleRejectBid(b.id)}
                              className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-red-50 text-red-700 text-xs font-semibold hover:bg-red-100"
                            >
                              <X className="w-3.5 h-3.5" />
                              {t('farmer.reject_bid')}
                            </button>
                          </>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* My Listings */}
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 p-6 shadow-sm">
          <h2 className="text-lg font-bold mb-4">{t('farmer.my_listings')}</h2>
          {loading ? (
            <p className="text-sm text-slate-500">{t('common.loading')}</p>
          ) : listings.length === 0 ? (
            <p className="text-sm text-slate-500">{t('farmer.no_listings')}</p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {listings.map((p) => (
                <div
                  key={p.id}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 flex gap-4 items-start"
                >
                  <div className="w-20 h-20 rounded-xl bg-agri-100 overflow-hidden shrink-0 flex items-center justify-center">
                    {p.images?.[0] ? (
                      <img
                        src={`${API_URL}${p.images[0]}`}
                        alt={p.crop_name}
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <Sprout className="w-8 h-8 text-agri-600" />
                    )}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="font-bold text-slate-900 dark:text-white truncate">
                        {p.crop_name}
                      </h3>
                      <span className="text-xs px-2 py-0.5 rounded-full bg-agri-100 text-agri-800 capitalize font-semibold">
                        {p.status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 mt-1">
                      {p.quantity} {p.unit} • Min ₹{p.expected_price.toLocaleString()}
                    </p>
                    <p className="text-sm font-semibold text-agri-700 mt-1">
                      Highest Bid:{' '}
                      {p.highest_bid > 0
                        ? `₹${p.highest_bid.toLocaleString()} (${p.total_bids} bids)`
                        : 'No bids yet'}
                    </p>
                    <div className="mt-3 flex items-center gap-3">
                      <Link
                        to={`/marketplace/${p.id}`}
                        className="text-xs font-semibold text-agri-700 hover:underline inline-flex items-center gap-1"
                      >
                        Open Bidding Room
                        <ExternalLink className="w-3.5 h-3.5" />
                      </Link>
                      {p.status !== 'sold' && (
                        <button
                          onClick={() => handleDeleteListing(p.id)}
                          className="text-xs font-semibold text-red-600 hover:underline inline-flex items-center gap-1"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                          Delete
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <CreateListingModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onCreated={loadData}
      />
    </SidebarLayout>
  );
}
