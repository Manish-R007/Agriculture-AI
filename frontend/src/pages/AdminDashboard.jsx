import React, { useState, useEffect, useCallback } from 'react';
import toast from 'react-hot-toast';
import { Shield, Users, Sprout, Gavel, Receipt, Award, Flag } from 'lucide-react';
import SidebarLayout from '../components/common/SidebarLayout';
import { adminService, rewardService } from '../services/marketplaceService';

export default function AdminDashboard() {
  const [tab, setTab] = useState('overview');
  const [stats, setStats] = useState(null);
  const [users, setUsers] = useState([]);
  const [listings, setListings] = useState([]);
  const [bids, setBids] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [reports, setReports] = useState([]);
  const [rules, setRules] = useState(null);

  const loadAll = useCallback(async () => {
    try {
      const [s, u, l, b, tx, rep, r] = await Promise.all([
        adminService.stats(),
        adminService.users(),
        adminService.listings(),
        adminService.bids(),
        adminService.transactions(),
        adminService.reports(),
        rewardService.rules(),
      ]);
      setStats(s);
      setUsers(u);
      setListings(l);
      setBids(b);
      setTransactions(tx);
      setReports(rep);
      setRules(r);
    } catch {
      toast.error('Failed to load admin data.');
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleToggleUser = async (id) => {
    try {
      await adminService.toggleUser(id);
      toast.success('User status updated.');
      loadAll();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Action failed.');
    }
  };

  const handleResolveReport = async (id, status) => {
    try {
      await adminService.resolveReport(id, { status });
      toast.success(`Report marked ${status}.`);
      loadAll();
    } catch {
      toast.error('Failed to update report.');
    }
  };

  const handleSaveRules = async (e) => {
    e.preventDefault();
    try {
      await adminService.updateRewardRules({
        points_per_100_inr: Number(rules.points_per_100_inr),
        first_listing_bonus: Number(rules.first_listing_bonus),
        profile_completion_bonus: Number(rules.profile_completion_bonus),
        silver_threshold: Number(rules.silver_threshold),
        gold_threshold: Number(rules.gold_threshold),
        platinum_threshold: Number(rules.platinum_threshold),
        discount_per_100_points_inr: Number(rules.discount_per_100_points_inr),
      });
      toast.success('Reward rules updated in MongoDB!');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to save rules.');
    }
  };

  const tabs = [
    { id: 'overview', label: 'Overview', icon: Shield },
    { id: 'users', label: `Users (${users.length})`, icon: Users },
    { id: 'listings', label: `Listings (${listings.length})`, icon: Sprout },
    { id: 'bids', label: `Bids (${bids.length})`, icon: Gavel },
    { id: 'transactions', label: `Transactions (${transactions.length})`, icon: Receipt },
    { id: 'reports', label: `Reports (${reports.length})`, icon: Flag },
    { id: 'rules', label: 'Reward Rules', icon: Award },
  ];

  return (
    <SidebarLayout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Administrator Control Center
          </h1>
          <p className="text-sm text-slate-500">
            Real-time platform monitoring, moderation, and reward configuration
          </p>
        </div>

        {/* Tabs */}
        <div className="flex flex-wrap gap-2">
          {tabs.map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={`px-3.5 py-2 rounded-xl text-xs font-semibold inline-flex items-center gap-1.5 ${
                  tab === t.id
                    ? 'agri-gradient text-white'
                    : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800'
                }`}
              >
                <Icon className="w-4 h-4" />
                {t.label}
              </button>
            );
          })}
        </div>

        {tab === 'overview' && stats && (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-agri-100 dark:border-slate-800">
              <span className="text-xs text-slate-500">Farmers</span>
              <div className="text-2xl font-bold mt-1">{stats.total_farmers}</div>
            </div>
            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-agri-100 dark:border-slate-800">
              <span className="text-xs text-slate-500">Buyers</span>
              <div className="text-2xl font-bold mt-1">{stats.total_buyers}</div>
            </div>
            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-agri-100 dark:border-slate-800">
              <span className="text-xs text-slate-500">Active Listings</span>
              <div className="text-2xl font-bold mt-1">{stats.active_listings}</div>
            </div>
            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-agri-100 dark:border-slate-800">
              <span className="text-xs text-slate-500">Total Bids</span>
              <div className="text-2xl font-bold mt-1">{stats.total_bids}</div>
            </div>
            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-agri-100 dark:border-slate-800">
              <span className="text-xs text-slate-500">Trade Volume</span>
              <div className="text-2xl font-bold mt-1 text-agri-700">
                ₹{stats.total_trade_volume_inr.toLocaleString()}
              </div>
            </div>
            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-agri-100 dark:border-slate-800">
              <span className="text-xs text-slate-500">Rewards Issued</span>
              <div className="text-2xl font-bold mt-1">
                {stats.total_reward_points_issued} pts
              </div>
            </div>
            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-agri-100 dark:border-slate-800">
              <span className="text-xs text-slate-500">Open Reports</span>
              <div className="text-2xl font-bold mt-1 text-red-600">
                {stats.open_reports}
              </div>
            </div>
            <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-agri-100 dark:border-slate-800">
              <span className="text-xs text-slate-500">Online Users (WS)</span>
              <div className="text-2xl font-bold mt-1">{stats.online_users_count}</div>
            </div>
          </div>
        )}

        {tab === 'users' && (
          <div className="bg-white dark:bg-slate-900 rounded-2xl border p-5 overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="uppercase text-slate-500 border-b">
                <tr>
                  <th className="py-2 pr-4">Name</th>
                  <th className="py-2 pr-4">Email</th>
                  <th className="py-2 pr-4">Role</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="py-2.5 pr-4 font-semibold">{u.full_name}</td>
                    <td className="py-2.5 pr-4">{u.email}</td>
                    <td className="py-2.5 pr-4 capitalize">{u.role}</td>
                    <td className="py-2.5 pr-4">
                      {u.is_active ? 'Active' : 'Suspended'}
                    </td>
                    <td className="py-2.5">
                      {u.role !== 'admin' && (
                        <button
                          onClick={() => handleToggleUser(u.id)}
                          className="px-2.5 py-1 rounded bg-slate-100 dark:bg-slate-800 font-semibold hover:bg-slate-200"
                        >
                          {u.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === 'listings' && (
          <div className="bg-white dark:bg-slate-900 rounded-2xl border p-5 overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="uppercase text-slate-500 border-b">
                <tr>
                  <th className="py-2 pr-4">Crop</th>
                  <th className="py-2 pr-4">Farmer</th>
                  <th className="py-2 pr-4">Qty</th>
                  <th className="py-2 pr-4">Highest Bid</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {listings.map((l) => (
                  <tr key={l.id}>
                    <td className="py-2.5 pr-4 font-semibold">{l.crop_name}</td>
                    <td className="py-2.5 pr-4">{l.farmer_name}</td>
                    <td className="py-2.5 pr-4">
                      {l.quantity} {l.unit}
                    </td>
                    <td className="py-2.5 pr-4">₹{l.highest_bid.toLocaleString()}</td>
                    <td className="py-2.5 capitalize">{l.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === 'bids' && (
          <div className="bg-white dark:bg-slate-900 rounded-2xl border p-5 overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="uppercase text-slate-500 border-b">
                <tr>
                  <th className="py-2 pr-4">Buyer</th>
                  <th className="py-2 pr-4">Amount</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2">Time</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {bids.map((b) => (
                  <tr key={b.id}>
                    <td className="py-2.5 pr-4 font-semibold">{b.buyer_name}</td>
                    <td className="py-2.5 pr-4">₹{b.amount.toLocaleString()}</td>
                    <td className="py-2.5 pr-4 capitalize">{b.status}</td>
                    <td className="py-2.5">{new Date(b.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === 'transactions' && (
          <div className="bg-white dark:bg-slate-900 rounded-2xl border p-5 overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="uppercase text-slate-500 border-b">
                <tr>
                  <th className="py-2 pr-4">Crop</th>
                  <th className="py-2 pr-4">Amount</th>
                  <th className="py-2 pr-4">Method</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {transactions.map((t) => (
                  <tr key={t.id}>
                    <td className="py-2.5 pr-4 font-semibold">{t.crop_name}</td>
                    <td className="py-2.5 pr-4">₹{t.amount.toLocaleString()}</td>
                    <td className="py-2.5 pr-4">{t.payment_method || '-'}</td>
                    <td className="py-2.5 capitalize">{t.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {tab === 'reports' && (
          <div className="bg-white dark:bg-slate-900 rounded-2xl border p-5 space-y-3">
            {reports.length === 0 ? (
              <p className="text-sm text-slate-500">No moderation reports filed.</p>
            ) : (
              reports.map((r) => (
                <div
                  key={r.id}
                  className="p-3 rounded-xl border flex items-center justify-between gap-4 text-xs"
                >
                  <div>
                    <div className="font-bold">
                      [{r.target_type}] by {r.reporter_name} — Status: {r.status}
                    </div>
                    <p className="text-slate-600 mt-1">{r.reason}</p>
                  </div>
                  {r.status === 'open' && (
                    <div className="flex gap-2">
                      <button
                        onClick={() => handleResolveReport(r.id, 'resolved')}
                        className="px-3 py-1 rounded bg-agri-600 text-white font-semibold"
                      >
                        Resolve
                      </button>
                      <button
                        onClick={() => handleResolveReport(r.id, 'dismissed')}
                        className="px-3 py-1 rounded bg-slate-200 text-slate-800 font-semibold"
                      >
                        Dismiss
                      </button>
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {tab === 'rules' && rules && (
          <form
            onSubmit={handleSaveRules}
            className="bg-white dark:bg-slate-900 rounded-2xl border p-6 space-y-4 max-w-xl"
          >
            <h2 className="font-bold text-lg">Configurable Farmer Reward Rules</h2>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <label className="block text-xs mb-1">Points per ₹100 Sale</label>
                <input
                  type="number"
                  value={rules.points_per_100_inr}
                  onChange={(e) =>
                    setRules((r) => ({ ...r, points_per_100_inr: e.target.value }))
                  }
                  className="w-full px-3 py-2 rounded-xl border dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="block text-xs mb-1">₹ Discount per 100 pts</label>
                <input
                  type="number"
                  value={rules.discount_per_100_points_inr}
                  onChange={(e) =>
                    setRules((r) => ({
                      ...r,
                      discount_per_100_points_inr: e.target.value,
                    }))
                  }
                  className="w-full px-3 py-2 rounded-xl border dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="block text-xs mb-1">Silver Threshold</label>
                <input
                  type="number"
                  value={rules.silver_threshold}
                  onChange={(e) =>
                    setRules((r) => ({ ...r, silver_threshold: e.target.value }))
                  }
                  className="w-full px-3 py-2 rounded-xl border dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="block text-xs mb-1">Gold Threshold</label>
                <input
                  type="number"
                  value={rules.gold_threshold}
                  onChange={(e) =>
                    setRules((r) => ({ ...r, gold_threshold: e.target.value }))
                  }
                  className="w-full px-3 py-2 rounded-xl border dark:bg-slate-800"
                />
              </div>
              <div>
                <label className="block text-xs mb-1">Platinum Threshold</label>
                <input
                  type="number"
                  value={rules.platinum_threshold}
                  onChange={(e) =>
                    setRules((r) => ({ ...r, platinum_threshold: e.target.value }))
                  }
                  className="w-full px-3 py-2 rounded-xl border dark:bg-slate-800"
                />
              </div>
            </div>
            <button
              type="submit"
              className="px-5 py-2 rounded-xl text-white font-semibold agri-gradient text-sm"
            >
              Save Rules
            </button>
          </form>
        )}
      </div>
    </SidebarLayout>
  );
}
