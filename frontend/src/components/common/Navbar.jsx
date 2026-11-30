import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Sprout,
  User,
  LogOut,
  Menu,
  X,
  LayoutDashboard,
  Globe,
  Sun,
  Moon,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useLanguage } from '../../context/LanguageContext';
import { useTheme } from '../../context/ThemeContext';
import { useWebSocket } from '../../context/WebSocketContext';
import NotificationBell from '../notifications/NotificationBell';

export default function Navbar() {
  const { user, isAuthenticated, logout } = useAuth();
  const { language, changeLanguage, availableLanguages, t } = useLanguage();
  const { dark, toggleTheme } = useTheme();
  const { connected } = useWebSocket();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <header className="sticky top-0 z-40 bg-white/95 dark:bg-slate-900/95 backdrop-blur border-b border-agri-100 dark:border-slate-800 shadow-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
        <Link to="/" className="flex items-center gap-2.5 shrink-0">
          <div className="w-10 h-10 rounded-xl agri-gradient flex items-center justify-center text-white shadow-md">
            <Sprout className="w-6 h-6" />
          </div>
          <div>
            <span className="text-lg font-bold text-agri-900 dark:text-white tracking-tight">
              {t('app_name')}
            </span>
            <p className="text-[10px] uppercase tracking-wider text-slate-500 dark:text-slate-400 -mt-1">
              {t('tagline')}
            </p>
          </div>
        </Link>

        {/* Quick Center Links (Desktop) */}
        <nav className="hidden lg:flex items-center gap-1">
          <Link
            to="/marketplace"
            className="px-3 py-2 rounded-lg text-sm font-medium text-slate-700 dark:text-slate-200 hover:bg-agri-50 dark:hover:bg-slate-800"
          >
            {t('nav.marketplace')}
          </Link>
          <Link
            to="/equipment"
            className="px-3 py-2 rounded-lg text-sm font-medium text-slate-700 dark:text-slate-200 hover:bg-agri-50 dark:hover:bg-slate-800"
          >
            {t('nav.equipment')}
          </Link>
          <Link
            to="/market-intelligence"
            className="px-3 py-2 rounded-lg text-sm font-medium text-slate-700 dark:text-slate-200 hover:bg-agri-50 dark:hover:bg-slate-800"
          >
            {t('nav.market_intel')}
          </Link>
          {isAuthenticated && (
            <Link
              to="/ai-assistant"
              className="px-3 py-2 rounded-lg text-sm font-medium text-agri-700 dark:text-agri-400 hover:bg-agri-50 dark:hover:bg-slate-800"
            >
              {t('nav.ai_assistant')}
            </Link>
          )}
        </nav>

        {/* Right Controls */}
        <div className="hidden md:flex items-center gap-2">
          {/* Language Switcher */}
          <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800 rounded-lg px-2 py-1">
            <Globe className="w-4 h-4 text-agri-700 dark:text-agri-400" />
            <select
              value={language}
              onChange={(e) => changeLanguage(e.target.value)}
              aria-label="Language Selector"
              className="bg-transparent text-xs font-semibold text-slate-700 dark:text-slate-200 outline-none cursor-pointer"
            >
              {availableLanguages.map((l) => (
                <option key={l.code} value={l.code} className="text-slate-900">
                  {l.label}
                </option>
              ))}
            </select>
          </div>

          {/* Theme Toggle */}
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle theme"
            className="p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-agri-50 dark:hover:bg-slate-800"
          >
            {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>

          {isAuthenticated ? (
            <>
              <span
                title={connected ? 'Real-time WebSocket Connected' : 'Connecting WebSocket...'}
                className={`p-1.5 rounded-lg ${
                  connected ? 'text-agri-600' : 'text-amber-500'
                }`}
              >
                {connected ? <Wifi className="w-4 h-4" /> : <WifiOff className="w-4 h-4" />}
              </span>

              <NotificationBell />

              <Link
                to={`/dashboard/${user.role}`}
                className="flex items-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium text-slate-700 dark:text-slate-200 hover:bg-agri-50 dark:hover:bg-slate-800 transition"
              >
                <LayoutDashboard className="w-4 h-4" />
                {t('nav.dashboard')}
              </Link>
              <Link
                to="/profile"
                className="flex items-center gap-1.5 px-3 py-2 rounded-lg text-sm font-medium text-slate-700 dark:text-slate-200 hover:bg-agri-50 dark:hover:bg-slate-800 transition"
              >
                <User className="w-4 h-4" />
                <span className="max-w-[110px] truncate">{user.full_name}</span>
              </Link>
              <button
                onClick={handleLogout}
                className="flex items-center gap-1 px-3 py-2 rounded-lg text-sm font-medium text-red-600 hover:bg-red-50 dark:hover:bg-red-950/30 transition"
              >
                <LogOut className="w-4 h-4" />
                {t('nav.logout')}
              </button>
            </>
          ) : (
            <>
              <Link
                to="/login"
                className="px-4 py-2 rounded-lg text-sm font-semibold text-agri-700 dark:text-agri-400 hover:bg-agri-50 dark:hover:bg-slate-800 transition"
              >
                {t('nav.sign_in')}
              </Link>
              <Link
                to="/register"
                className="px-4 py-2 rounded-lg text-sm font-semibold text-white agri-gradient hover:opacity-95 shadow-sm transition"
              >
                {t('nav.register_free')}
              </Link>
            </>
          )}
        </div>

        {/* Mobile menu button */}
        <div className="md:hidden flex items-center gap-2">
          <NotificationBell />
          <button
            className="p-2 rounded-lg text-slate-700 dark:text-slate-200 hover:bg-agri-50 dark:hover:bg-slate-800"
            onClick={() => setMenuOpen(!menuOpen)}
            aria-label="Toggle Menu"
          >
            {menuOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
          </button>
        </div>
      </div>

      {/* Mobile Nav */}
      {menuOpen && (
        <div className="md:hidden border-t border-agri-100 dark:border-slate-800 bg-white dark:bg-slate-900 px-4 py-3 space-y-2">
          <div className="flex items-center justify-between pb-2 border-b border-slate-100 dark:border-slate-800">
            <select
              value={language}
              onChange={(e) => changeLanguage(e.target.value)}
              className="text-sm font-medium bg-slate-100 dark:bg-slate-800 rounded-lg px-2.5 py-1.5"
            >
              {availableLanguages.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.label}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={toggleTheme}
              className="px-3 py-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 text-xs font-semibold flex items-center gap-1"
            >
              {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
              {dark ? t('common.light_mode') : t('common.dark_mode')}
            </button>
          </div>

          <Link
            to="/marketplace"
            onClick={() => setMenuOpen(false)}
            className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-agri-50"
          >
            {t('nav.marketplace')}
          </Link>
          <Link
            to="/equipment"
            onClick={() => setMenuOpen(false)}
            className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-agri-50"
          >
            {t('nav.equipment')}
          </Link>
          <Link
            to="/market-intelligence"
            onClick={() => setMenuOpen(false)}
            className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-agri-50"
          >
            {t('nav.market_intel')}
          </Link>

          {isAuthenticated ? (
            <>
              <Link
                to={`/dashboard/${user.role}`}
                onClick={() => setMenuOpen(false)}
                className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-agri-50"
              >
                {t('nav.dashboard')} ({user.role})
              </Link>
              <Link
                to="/ai-assistant"
                onClick={() => setMenuOpen(false)}
                className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-agri-50"
              >
                {t('nav.ai_assistant')}
              </Link>
              <Link
                to="/chat"
                onClick={() => setMenuOpen(false)}
                className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-agri-50"
              >
                {t('nav.chat')}
              </Link>
              <Link
                to="/profile"
                onClick={() => setMenuOpen(false)}
                className="block px-3 py-2 rounded-lg text-sm font-medium hover:bg-agri-50"
              >
                {t('nav.profile')}
              </Link>
              <button
                onClick={() => {
                  setMenuOpen(false);
                  handleLogout();
                }}
                className="w-full text-left px-3 py-2 rounded-lg text-sm font-medium text-red-600 hover:bg-red-50"
              >
                {t('nav.logout')}
              </button>
            </>
          ) : (
            <>
              <Link
                to="/login"
                onClick={() => setMenuOpen(false)}
                className="block px-3 py-2 rounded-lg text-sm font-semibold text-agri-700"
              >
                {t('nav.sign_in')}
              </Link>
              <Link
                to="/register"
                onClick={() => setMenuOpen(false)}
                className="block px-3 py-2 rounded-lg text-sm font-semibold text-white agri-gradient text-center"
              >
                {t('nav.register_free')}
              </Link>
            </>
          )}
        </div>
      )}
    </header>
  );
}
