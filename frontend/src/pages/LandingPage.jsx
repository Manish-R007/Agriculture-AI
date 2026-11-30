import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Sprout,
  Gavel,
  Mic,
  TrendingUp,
  ShieldCheck,
  Award,
  ArrowRight,
  Tractor,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useLanguage } from '../context/LanguageContext';

const FEATURES = [
  {
    icon: Gavel,
    title: 'Real-Time Stock-Style Bidding',
    desc: 'Multiple verified buyers compete live on your harvest, driving fair and transparent price discovery.',
  },
  {
    icon: Mic,
    title: 'Browser Voice Assistant',
    desc: 'Speak naturally in Kannada or English; your browser transcribes your speech and reads the assistant reply aloud.',
  },
  {
    icon: TrendingUp,
    title: 'AI Market Intelligence',
    desc: 'Live agricultural mandi data paired with Scikit-learn price and demand forecasting.',
  },
  {
    icon: ShieldCheck,
    title: 'Zero Middlemen & Razorpay Checkout',
    desc: 'Direct farmer-to-buyer trading with secure Razorpay test-mode payment verification.',
  },
  {
    icon: Award,
    title: 'Farmer Loyalty Rewards',
    desc: 'Earn reward points on completed transactions and progress through Bronze, Silver, Gold, and Platinum tiers.',
  },
  {
    icon: Tractor,
    title: 'Agricultural Equipment Marketplace',
    desc: 'Browse and list tractors, harvesters, sprayers, and irrigation tools directly.',
  },
];

export default function LandingPage() {
  const { isAuthenticated, user } = useAuth();
  const { t } = useLanguage();

  return (
    <div className="min-h-screen bg-gradient-to-b from-agri-50 via-white to-agri-50 dark:from-slate-950 dark:via-slate-900 dark:to-slate-950">
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-16 pb-20">
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45 }}
          className="text-center max-w-4xl mx-auto"
        >
          <span className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-agri-100 text-agri-800 text-sm font-semibold mb-6">
            <Sprout className="w-4 h-4" />
            {t('hero.badge')}
          </span>

          <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold text-slate-900 dark:text-white tracking-tight leading-tight">
            {t('hero.title')}
          </h1>

          <p className="mt-6 text-lg text-slate-600 dark:text-slate-300 max-w-2xl mx-auto">
            {t('hero.subtitle')}
          </p>

          <div className="mt-10 flex flex-col sm:flex-row items-center justify-center gap-4">
            {isAuthenticated ? (
              <Link
                to={`/dashboard/${user.role}`}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-7 py-3.5 rounded-xl text-white font-semibold agri-gradient shadow-lg hover:opacity-95 transition"
              >
                {t('hero.cta_dashboard')}
                <ArrowRight className="w-5 h-5" />
              </Link>
            ) : (
              <>
                <Link
                  to="/register?role=farmer"
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-7 py-3.5 rounded-xl text-white font-semibold agri-gradient shadow-lg hover:opacity-95 transition"
                >
                  {t('hero.cta_farmer')}
                  <ArrowRight className="w-5 h-5" />
                </Link>
                <Link
                  to="/register?role=buyer"
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-7 py-3.5 rounded-xl text-agri-800 bg-white border-2 border-agri-200 font-semibold hover:bg-agri-50 transition"
                >
                  {t('hero.cta_buyer')}
                </Link>
              </>
            )}
          </div>
        </motion.div>

        <div className="mt-20 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {FEATURES.map((f, idx) => {
            const Icon = f.icon;
            return (
              <motion.div
                key={f.title}
                initial={{ opacity: 0, y: 16 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.06 }}
                className="bg-white dark:bg-slate-900 rounded-2xl p-6 border border-agri-100 dark:border-slate-800 shadow-sm hover:shadow-md transition"
              >
                <div className="w-12 h-12 rounded-xl bg-agri-100 text-agri-700 flex items-center justify-center mb-4">
                  <Icon className="w-6 h-6" />
                </div>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                  {f.title}
                </h3>
                <p className="mt-2 text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
                  {f.desc}
                </p>
              </motion.div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
