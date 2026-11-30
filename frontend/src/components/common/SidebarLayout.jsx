import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  LayoutDashboard,
  Store,
  Tractor,
  TrendingUp,
  Bot,
  Wallet,
  Receipt,
  Award,
  MessageSquare,
  User,
  Shield,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useLanguage } from '../../context/LanguageContext';

export default function SidebarLayout({ children }) {
  const { user } = useAuth();
  const { t } = useLanguage();
  const location = useLocation();

  if (!user) return <>{children}</>;

  const navItems = [
    {
      to: `/dashboard/${user.role}`,
      label: t('nav.dashboard'),
      icon: user.role === 'admin' ? Shield : LayoutDashboard,
    },
    { to: '/marketplace', label: t('nav.marketplace'), icon: Store },
    { to: '/equipment', label: t('nav.equipment'), icon: Tractor },
    { to: '/market-intelligence', label: t('nav.market_intel'), icon: TrendingUp },
    ...(user.role !== 'admin'
      ? [{ to: '/ai-assistant', label: t('nav.ai_assistant'), icon: Bot }]
      : []),
    ...(user.role === 'buyer'
      ? [{ to: '/wallet', label: t('nav.wallet'), icon: Wallet }]
      : []),
    ...(user.role === 'farmer'
      ? [{ to: '/rewards', label: t('nav.rewards'), icon: Award }]
      : []),
    { to: '/transactions', label: t('nav.transactions'), icon: Receipt },
    ...(user.role !== 'admin'
      ? [{ to: '/chat', label: t('nav.chat'), icon: MessageSquare }]
      : []),
    { to: '/profile', label: t('nav.profile'), icon: User },
  ];

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col lg:flex-row gap-6">
      <aside className="lg:w-64 shrink-0">
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 p-3 shadow-sm sticky top-20">
          <div className="px-3 py-2 mb-2 border-b border-slate-100 dark:border-slate-800">
            <div className="text-xs font-semibold uppercase tracking-wider text-agri-700 dark:text-agri-400">
              {user.role} Workspace
            </div>
            <div className="text-sm font-bold text-slate-900 dark:text-white truncate">
              {user.full_name}
            </div>
          </div>
          <nav className="flex lg:flex-col gap-1 overflow-x-auto pb-1 lg:pb-0">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = location.pathname === item.to;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium whitespace-nowrap transition ${
                    active
                      ? 'agri-gradient text-white shadow-sm'
                      : 'text-slate-700 dark:text-slate-300 hover:bg-agri-50 dark:hover:bg-slate-800'
                  }`}
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>
      </aside>
      <div className="flex-1 min-w-0">{children}</div>
    </div>
  );
}
