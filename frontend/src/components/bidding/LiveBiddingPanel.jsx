import React, { useState, useEffect, useCallback } from 'react';
import toast from 'react-hot-toast';
import { Gavel, Users, TrendingUp, Check, X } from 'lucide-react';
import { bidService, marketService } from '../../services/marketplaceService';
import { useWebSocket } from '../../context/WebSocketContext';
import { useAuth } from '../../context/AuthContext';
import { useLanguage } from '../../context/LanguageContext';

export default function LiveBiddingPanel({ product, onProductStatusChange }) {
  const { user, isAuthenticated } = useAuth();
  const { joinBiddingRoom, leaveBiddingRoom, subscribe } = useWebSocket();
  const { t } = useLanguage();

  const [summary, setSummary] = useState(null);
  const [bidAmount, setBidAmount] = useState('');
  const [bidMessage, setBidMessage] = useState('');
  const [placing, setPlacing] = useState(false);
  const [marketBenchmark, setMarketBenchmark] = useState(null);
  const [benchmarkLoading, setBenchmarkLoading] = useState(false);

  useEffect(() => {
    const pricePerQuintalFactor = {
      kg: 100,
      quintal: 1,
      ton: 0.1,
    }[String(product.unit || '').toLowerCase()];

    if (!pricePerQuintalFactor || !product.crop_name || !product.expected_price) {
      setBenchmarkLoading(false);
      setMarketBenchmark({
        available: false,
        reason: `A market reference cannot be compared with listing prices measured in ${product.unit || 'an unknown unit'}.`,
      });
      return undefined;
    }

    let cancelled = false;
    setBenchmarkLoading(true);
    setMarketBenchmark(null);
    marketService
      .benchmark(
        product.crop_name,
        Number(product.expected_price) * pricePerQuintalFactor,
        product.state,
        product.district
      )
      .then((data) => {
        if (!cancelled) setMarketBenchmark(data);
      })
      .catch(() => {
        if (!cancelled) {
          setMarketBenchmark({
            available: false,
            reason: 'Could not load the market reference right now.',
          });
        }
      })
      .finally(() => {
        if (!cancelled) setBenchmarkLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [product.crop_name, product.district, product.expected_price, product.state, product.unit]);

  const loadBids = useCallback(async () => {
    try {
      const data = await bidService.getByProduct(product.id);
      setSummary(data);
      const minNext =
        data.highest_bid > 0 ? data.highest_bid + 100 : data.expected_price;
      setBidAmount((prev) => (prev === '' ? String(minNext) : prev));
    } catch {
      // ignore
    }
  }, [product.id]);

  useEffect(() => {
    loadBids();
    joinBiddingRoom(product.id);
    return () => {
      leaveBiddingRoom(product.id);
    };
  }, [product.id, loadBids, joinBiddingRoom, leaveBiddingRoom]);

  useEffect(() => {
    const u1 = subscribe('new_bid', (payload) => {
      if (payload.product_id === product.id) {
        loadBids();
      }
    });
    const u2 = subscribe('bid_accepted', (payload) => {
      if (payload.product_id === product.id) {
        loadBids();
        onProductStatusChange?.();
      }
    });
    const u3 = subscribe('bid_rejected', (payload) => {
      if (payload.product_id === product.id) {
        loadBids();
      }
    });
    return () => {
      u1();
      u2();
      u3();
    };
  }, [product.id, subscribe, loadBids, onProductStatusChange]);

  const handlePlaceBid = async (e) => {
    e.preventDefault();
    setPlacing(true);
    try {
      await bidService.place({
        product_id: product.id,
        amount: Number(bidAmount),
        message: bidMessage || undefined,
      });
      toast.success(`Live bid of ₹${Number(bidAmount).toLocaleString()} placed!`);
      setBidMessage('');
      setBidAmount(String(Number(bidAmount) + 100));
      loadBids();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Could not place bid.');
    } finally {
      setPlacing(false);
    }
  };

  const handleAccept = async (bidId) => {
    if (!window.confirm('Accept this bid and close bidding?')) return;
    try {
      await bidService.accept(bidId);
      toast.success('Bid accepted! Transaction created for buyer.');
      loadBids();
      onProductStatusChange?.();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to accept bid.');
    }
  };

  const handleReject = async (bidId) => {
    try {
      await bidService.reject(bidId);
      toast.success('Bid rejected.');
      loadBids();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to reject bid.');
    }
  };

  const isClosed =
    summary?.product_status === 'sold' ||
    summary?.product_status === 'cancelled' ||
    product.status === 'sold';
  const isOwnerFarmer = user?.id === product.farmer_id;

  return (
    <div className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-200 dark:border-slate-800 p-6 shadow-sm space-y-5">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-bold flex items-center gap-2">
          <Gavel className="w-5 h-5 text-agri-600" />
          {t('bidding.live_room')}
        </h2>
        <span
          className={`px-3 py-1 rounded-full text-xs font-bold ${
            isClosed
              ? 'bg-slate-200 text-slate-700'
              : 'bg-green-100 text-green-800 animate-pulse'
          }`}
        >
          {isClosed ? t('bidding.bidding_closed') : 'LIVE'}
        </span>
      </div>

      {/* Ticker Metrics */}
      <div className="grid grid-cols-3 gap-3">
        <div className="p-3.5 rounded-xl bg-agri-50 dark:bg-slate-800">
          <span className="text-xs text-slate-500 block">
            {t('bidding.highest_bid')}
          </span>
          <span className="text-xl font-extrabold text-agri-700 dark:text-agri-400">
            ₹{(summary?.highest_bid ?? product.highest_bid ?? 0).toLocaleString()}
          </span>
        </div>
        <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800">
          <span className="text-xs text-slate-500 block">
            {t('bidding.expected_price')}
          </span>
          <span className="text-xl font-bold">
            ₹{product.expected_price.toLocaleString()}
          </span>
        </div>
        <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800">
          <span className="text-xs text-slate-500 flex items-center gap-1">
            <Users className="w-3.5 h-3.5" /> Buyers
          </span>
          <span className="text-xl font-bold">
            {summary?.unique_buyers_count ?? 0}
          </span>
        </div>
      </div>

      <div className="rounded-xl border border-blue-100 dark:border-slate-700 bg-blue-50/70 dark:bg-slate-800/60 px-4 py-3 text-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-semibold text-slate-800 dark:text-slate-100">
            Market price reference
            {product.district || product.state
              ? ` · ${[product.district, product.state].filter(Boolean).join(', ')}`
              : ''}
          </span>
          {marketBenchmark?.expected_price_analysis?.available && (
            <span
              className={`rounded-full px-2.5 py-1 text-xs font-bold capitalize ${
                marketBenchmark.expected_price_analysis.status === 'low'
                  ? 'bg-amber-100 text-amber-800'
                  : marketBenchmark.expected_price_analysis.status === 'high'
                    ? 'bg-blue-100 text-blue-800'
                    : 'bg-green-100 text-green-800'
              }`}
            >
              Asking price: {marketBenchmark.expected_price_analysis.status}
            </span>
          )}
        </div>
        {benchmarkLoading ? (
          <p className="mt-1 text-slate-600 dark:text-slate-300">Checking recent market prices…</p>
        ) : marketBenchmark?.expected_price_analysis?.available ? (
          <>
            {(() => {
              const factor = { kg: 100, quintal: 1, ton: 0.1 }[String(product.unit || '').toLowerCase()];
              const band = marketBenchmark.expected_price_analysis.recent_reference_band;
              return (
                <p className="mt-1 text-slate-700 dark:text-slate-300">
                  Recent reference band: ₹{(band.lower_25th_percentile / factor).toLocaleString(undefined, { maximumFractionDigits: 2 })}–₹{(band.upper_75th_percentile / factor).toLocaleString(undefined, { maximumFractionDigits: 2 })} per {product.unit}.
                  {' '}Based on {marketBenchmark.expected_price_analysis.recent_observations} observations through {marketBenchmark.latest_record_date || 'the latest stored date'}.
                </p>
              );
            })()}
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Source: {marketBenchmark.forecast_source || 'stored market records'} ({marketBenchmark.forecast_scope || marketBenchmark.location}). {marketBenchmark.expected_price_analysis.advice} Reference only; actual bids depend on quality, supply, and buyer demand.
            </p>
          </>
        ) : (
          <p className="mt-1 text-slate-600 dark:text-slate-300">
            {marketBenchmark?.reason || 'No matching location-specific market history is available yet. Import or sync real market records to show a price reference.'}
          </p>
        )}
      </div>

      {/* Buyer Bid Form */}
      {!isClosed && isAuthenticated && user?.role === 'buyer' && (
        <form
          onSubmit={handlePlaceBid}
          className="p-4 rounded-xl border border-agri-200 dark:border-slate-700 bg-agri-50/50 dark:bg-slate-800/40 space-y-3"
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">
                Bid Amount (₹)
              </label>
              <input
                type="number"
                step="any"
                required
                value={bidAmount}
                onChange={(e) => setBidAmount(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-900 font-bold"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1">
                Delivery / Note (Optional)
              </label>
              <input
                value={bidMessage}
                onChange={(e) => setBidMessage(e.target.value)}
                placeholder="e.g. Pickup within 48 hours"
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-900 text-sm"
              />
            </div>
          </div>
          <button
            type="submit"
            disabled={placing}
            className="w-full py-2.5 rounded-xl text-white font-semibold agri-gradient hover:opacity-95 flex items-center justify-center gap-2 disabled:opacity-60"
          >
            <TrendingUp className="w-4 h-4" />
            {placing ? 'Placing Bid...' : t('bidding.place_bid')}
          </button>
        </form>
      )}

      {!isAuthenticated && (
        <div className="p-3 rounded-xl bg-amber-50 text-amber-800 text-sm">
          Sign in as a Buyer to participate in live bidding.
        </div>
      )}

      {/* Bid History */}
      <div>
        <h3 className="text-sm font-bold text-slate-700 dark:text-slate-200 mb-2">
          {t('bidding.bid_history')} ({summary?.bids?.length || 0})
        </h3>
        {!summary?.bids?.length ? (
          <p className="text-sm text-slate-500">
            No bids placed yet. Be the first buyer to bid!
          </p>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800 max-h-72 overflow-y-auto">
            {summary.bids.map((b) => (
              <div
                key={b.id}
                className="py-2.5 flex items-center justify-between gap-3 text-sm"
              >
                <div>
                  <div className="font-semibold flex items-center gap-2">
                    <span>{b.buyer_name}</span>
                    {b.is_highest && (
                      <span className="text-[10px] px-2 py-0.5 rounded-full bg-agri-100 text-agri-800 font-bold">
                        HIGHEST
                      </span>
                    )}
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 capitalize">
                      {b.status}
                    </span>
                  </div>
                  {b.message && (
                    <p className="text-xs text-slate-500 mt-0.5">{b.message}</p>
                  )}
                  <span className="text-[11px] text-slate-400">
                    {new Date(b.created_at).toLocaleString()}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-bold text-agri-700 dark:text-agri-400">
                    ₹{b.amount.toLocaleString()}
                  </span>
                  {isOwnerFarmer && !isClosed && b.status === 'pending' && (
                    <>
                      <button
                        onClick={() => handleAccept(b.id)}
                        title="Accept Bid"
                        className="p-1.5 rounded-lg bg-agri-600 text-white hover:bg-agri-700"
                      >
                        <Check className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => handleReject(b.id)}
                        title="Reject Bid"
                        className="p-1.5 rounded-lg bg-red-100 text-red-700 hover:bg-red-200"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
