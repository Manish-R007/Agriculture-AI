import React, { useState, useEffect, useCallback } from 'react';
import toast from 'react-hot-toast';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
} from 'chart.js';
import { Line } from 'react-chartjs-2';
import {
  TrendingUp,
  RefreshCw,
  Upload,
  AlertTriangle,
  Clock,
} from 'lucide-react';
import SidebarLayout from '../components/common/SidebarLayout';
import { marketService } from '../services/marketplaceService';
import { useAuth } from '../context/AuthContext';

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend
);

export default function MarketIntelligencePage() {
  const { isAuthenticated } = useAuth();
  const [pricesData, setPricesData] = useState(null);
  const [selectedCrop, setSelectedCrop] = useState('');
  const [analysis, setAnalysis] = useState(null);
  const [syncing, setSyncing] = useState(false);

  const loadPrices = useCallback(async () => {
    try {
      const data = await marketService.prices();
      setPricesData(data);
      if (!selectedCrop && data.available_crops?.length > 0) {
        setSelectedCrop(data.available_crops[0]);
      }
    } catch {
      toast.error('Failed to load stored market prices.');
    }
  }, [selectedCrop]);

  useEffect(() => {
    loadPrices();
  }, [loadPrices]);

  useEffect(() => {
    if (!selectedCrop) return;
    marketService
      .predict(selectedCrop, 7)
      .then(setAnalysis)
      .catch(() => setAnalysis(null));
  }, [selectedCrop]);

  const handleSyncAgmarknet = async () => {
    setSyncing(true);
    try {
      const res = await marketService.sync({ state: 'Karnataka', limit: 50 });
      toast.success(`Synced ${res.records_saved} records from ${res.source}!`);
      await loadPrices();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'External API sync failed.');
    } finally {
      setSyncing(false);
    }
  };

  const handleCsvUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await marketService.importCsv(file);
      toast.success(`Imported ${res.records_saved} real market records!`);
      await loadPrices();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'CSV import failed.');
    }
  };

  const chartData = analysis
    ? {
        labels: [
          ...analysis.historical_prices.map((h) => h.date),
          ...analysis.predictions.map((p) => `${p.date} (ML)`),
        ],
        datasets: [
          {
            label: 'Actual Historical Market Price (₹/quintal)',
            data: [
              ...analysis.historical_prices.map((h) => h.modal_price),
              ...analysis.predictions.map(() => null),
            ],
            borderColor: '#16a34a',
            backgroundColor: '#22c55e',
            tension: 0.25,
          },
          {
            label: 'Scikit-learn ML Forecast (₹/quintal)',
            data: [
              ...analysis.historical_prices.map((_, idx) =>
                idx === analysis.historical_prices.length - 1
                  ? analysis.historical_prices[idx].modal_price
                  : null
              ),
              ...analysis.predictions.map((p) => p.predicted_modal_price),
            ],
            borderColor: '#2563eb',
            backgroundColor: '#3b82f6',
            borderDash: [6, 4],
            tension: 0.25,
          },
        ],
      }
    : null;

  const inner = (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <TrendingUp className="w-6 h-6 text-agri-600" />
            Market Intelligence & ML Forecasting
          </h1>
          <p className="text-xs text-slate-500 mt-1 flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5" />
            Latest Data Update:{' '}
            {pricesData?.latest_updated_at
              ? new Date(pricesData.latest_updated_at).toLocaleString()
              : 'No external market data synced yet'}
          </p>
        </div>

        {isAuthenticated && (
          <div className="flex flex-wrap gap-2">
            <button
              onClick={handleSyncAgmarknet}
              disabled={syncing}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-white text-xs font-semibold agri-gradient"
            >
              <RefreshCw className={`w-4 h-4 ${syncing ? 'animate-spin' : ''}`} />
              Sync data.gov.in (Agmarknet)
            </button>
            <label className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-agri-600 text-agri-700 text-xs font-semibold cursor-pointer hover:bg-agri-50">
              <Upload className="w-4 h-4" />
              Import Agmarknet CSV
              <input
                type="file"
                accept=".csv"
                onChange={handleCsvUpload}
                className="hidden"
              />
            </label>
          </div>
        )}
      </div>

      {/* Crop Selector */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center gap-3">
          <label className="text-sm font-semibold">Analyze Crop:</label>
          {pricesData?.available_crops?.length > 0 ? (
            <select
              value={selectedCrop}
              onChange={(e) => setSelectedCrop(e.target.value)}
              className="px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800 text-sm"
            >
              {pricesData.available_crops.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          ) : (
            <input
              placeholder="Enter crop name (e.g. Rice, Tomato)"
              value={selectedCrop}
              onChange={(e) => setSelectedCrop(e.target.value)}
              className="px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800 text-sm"
            />
          )}
        </div>

        {!analysis ? (
          <div className="p-6 rounded-xl bg-slate-50 dark:bg-slate-800 text-sm text-slate-500">
            Sync Agmarknet data or import an official Agmarknet CSV dataset to analyze prices and generate Scikit-learn forecasts.
          </div>
        ) : (
          <div className="space-y-5">
            {!analysis.prediction_available && (
              <div className="p-4 rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 text-amber-800 dark:text-amber-200 text-xs flex items-start gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                <div>
                  <strong>ML Prediction Unavailable:</strong> {analysis.reason}
                </div>
              </div>
            )}

            {analysis.recommendation && (
              <div className="p-4 rounded-xl bg-agri-50 dark:bg-agri-950/30 border border-agri-200 text-sm text-agri-900 dark:text-agri-200">
                <strong>ML Market Recommendation:</strong> {analysis.recommendation}
                <div className="text-[11px] text-slate-500 mt-1">
                  {analysis.model_info}
                </div>
              </div>
            )}

            {/* Demand Summary */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800">
                <span className="text-xs text-slate-500 block">Demand Signal</span>
                <span className="font-bold">{analysis.demand_analysis.signal}</span>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800">
                <span className="text-xs text-slate-500 block">Active Listings</span>
                <span className="font-bold">
                  {analysis.demand_analysis.active_listings}
                </span>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800">
                <span className="text-xs text-slate-500 block">Platform Bids</span>
                <span className="font-bold">
                  {analysis.demand_analysis.active_bids}
                </span>
              </div>
              <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800">
                <span className="text-xs text-slate-500 block">Stored Price Points</span>
                <span className="font-bold">{analysis.records_count}</span>
              </div>
            </div>

            {chartData && analysis.historical_prices.length > 0 && (
              <div className="h-72">
                <Line
                  data={chartData}
                  options={{ responsive: true, maintainAspectRatio: false }}
                />
              </div>
            )}
          </div>
        )}
      </div>

      {/* Real Mandi Records Table */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 p-5">
        <h2 className="text-lg font-bold mb-3">
          Verified Stored Market Records ({pricesData?.count || 0})
        </h2>
        {!pricesData?.records?.length ? (
          <p className="text-sm text-slate-500">
            No market price records stored yet. Use &ldquo;Sync data.gov.in&rdquo; (with{' '}
            <code>DATA_GOV_API_KEY</code>) or &ldquo;Import Agmarknet CSV&rdquo;.
          </p>
        ) : (
          <div className="overflow-x-auto max-h-80">
            <table className="w-full text-xs text-left">
              <thead className="uppercase text-slate-500 border-b border-slate-100 dark:border-slate-800">
                <tr>
                  <th className="py-2 pr-4">Crop</th>
                  <th className="py-2 pr-4">Market / District</th>
                  <th className="py-2 pr-4">Min / Max (₹)</th>
                  <th className="py-2 pr-4">Modal Price (₹)</th>
                  <th className="py-2">Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {pricesData.records.slice(0, 40).map((r) => (
                  <tr key={r.id}>
                    <td className="py-2 pr-4 font-semibold">{r.crop_name}</td>
                    <td className="py-2 pr-4">
                      {r.market_name || '-'} ({r.district || r.state})
                    </td>
                    <td className="py-2 pr-4">
                      ₹{r.min_price ?? '-'} / ₹{r.max_price ?? '-'}
                    </td>
                    <td className="py-2 pr-4 font-bold text-agri-700">
                      ₹{r.modal_price ?? '-'} / {r.unit}
                    </td>
                    <td className="py-2 text-slate-500">{r.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );

  return isAuthenticated ? (
    <SidebarLayout>{inner}</SidebarLayout>
  ) : (
    <div className="max-w-7xl mx-auto px-4 py-8">{inner}</div>
  );
}
