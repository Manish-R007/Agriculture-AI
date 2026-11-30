import React, { useState, useEffect, useCallback } from 'react';
import toast from 'react-hot-toast';
import { Award, Gift, Sparkles } from 'lucide-react';
import SidebarLayout from '../components/common/SidebarLayout';
import { rewardService } from '../services/marketplaceService';
import { useWebSocket } from '../context/WebSocketContext';

export default function RewardsPage() {
  const { subscribe } = useWebSocket();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [redeemPoints, setRedeemPoints] = useState('100');
  const [redeemItem, setRedeemItem] = useState('Agricultural Equipment Discount');
  const [voucher, setVoucher] = useState(null);

  const loadRewards = useCallback(async () => {
    try {
      const res = await rewardService.myRewards();
      setData(res);
    } catch {
      toast.error('Failed to load reward points.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadRewards();
  }, [loadRewards]);

  useEffect(() => {
    return subscribe('notification', (p) => {
      if (p?.notification?.type === 'reward_earned') loadRewards();
    });
  }, [subscribe, loadRewards]);

  const handleRedeem = async (e) => {
    e.preventDefault();
    try {
      const res = await rewardService.redeem(Number(redeemPoints), redeemItem);
      setVoucher(res);
      toast.success(`Voucher ${res.voucher_code} generated!`);
      loadRewards();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Redemption failed.');
    }
  };

  return (
    <SidebarLayout>
      <div className="space-y-6">
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          Farmer Loyalty Rewards
        </h1>

        {loading ? (
          <div className="p-8 bg-white dark:bg-slate-900 rounded-2xl">Loading...</div>
        ) : (
          <>
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Points & Tier Progress */}
              <div className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 p-6 shadow-sm space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <span className="text-xs uppercase font-semibold text-slate-500">
                      Current Loyalty Level
                    </span>
                    <div className="text-2xl font-extrabold text-agri-700 dark:text-agri-400 flex items-center gap-2 mt-1">
                      <Award className="w-7 h-7" />
                      {data?.current_level}
                    </div>
                  </div>
                  <div className="text-right">
                    <span className="text-xs text-slate-500 block">Available Points</span>
                    <span className="text-3xl font-extrabold">
                      {data?.total_points ?? 0}
                    </span>
                  </div>
                </div>

                <div>
                  <div className="flex justify-between text-xs font-semibold mb-1.5">
                    <span>Progress to {data?.next_level}</span>
                    <span>
                      {data?.points_to_next_level > 0
                        ? `${data.points_to_next_level} pts needed`
                        : 'Max Tier Reached!'}
                    </span>
                  </div>
                  <div className="w-full h-3 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
                    <div
                      className="h-full agri-gradient transition-all duration-500"
                      style={{ width: `${data?.progress_percent ?? 0}%` }}
                    />
                  </div>
                </div>

                {data?.rules && (
                  <p className="text-xs text-slate-500 pt-2 border-t border-slate-100 dark:border-slate-800">
                    Earn <strong>{data.rules.points_per_100_inr} pts</strong> per ₹100
                    completed crop sale • 100 pts = ₹
                    {data.rules.discount_per_100_points_inr} equipment discount.
                  </p>
                )}
              </div>

              {/* Redeem Points */}
              <form
                onSubmit={handleRedeem}
                className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 p-6 shadow-sm space-y-4"
              >
                <h2 className="text-lg font-bold flex items-center gap-2">
                  <Gift className="w-5 h-5 text-agri-600" />
                  Redeem Points for Equipment Discount
                </h2>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium mb-1">Points</label>
                    <input
                      type="number"
                      min="1"
                      value={redeemPoints}
                      onChange={(e) => setRedeemPoints(e.target.value)}
                      className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium mb-1">Category</label>
                    <select
                      value={redeemItem}
                      onChange={(e) => setRedeemItem(e.target.value)}
                      className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
                    >
                      <option>Agricultural Equipment Discount</option>
                      <option>Seeds & Fertilizers Offer</option>
                      <option>Irrigation Tools Discount</option>
                    </select>
                  </div>
                </div>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl text-white font-semibold agri-gradient text-sm"
                >
                  Redeem Voucher
                </button>
                {voucher && (
                  <div className="p-3 rounded-xl bg-agri-50 border border-agri-300 text-xs text-agri-900 flex items-center gap-2">
                    <Sparkles className="w-4 h-4 text-agri-700 shrink-0" />
                    <span>
                      Voucher Code: <strong>{voucher.voucher_code}</strong> (₹
                      {voucher.discount_inr} off)
                    </span>
                  </div>
                )}
              </form>
            </div>

            {/* History */}
            <div className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 p-6 shadow-sm">
              <h2 className="text-lg font-bold mb-4">Reward History</h2>
              {!data?.history?.length ? (
                <p className="text-sm text-slate-500">
                  No reward points earned yet. Complete a crop sale to start earning!
                </p>
              ) : (
                <div className="divide-y divide-slate-100 dark:divide-slate-800">
                  {data.history.map((h) => (
                    <div
                      key={h.id}
                      className="py-3 flex items-center justify-between gap-4 text-sm"
                    >
                      <div>
                        <div className="font-medium">{h.description}</div>
                        <div className="text-xs text-slate-400">
                          {new Date(h.created_at).toLocaleString()}
                        </div>
                      </div>
                      <span
                        className={`font-bold ${
                          h.points >= 0 ? 'text-green-700' : 'text-amber-600'
                        }`}
                      >
                        {h.points >= 0 ? `+${h.points}` : h.points} pts
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </SidebarLayout>
  );
}
