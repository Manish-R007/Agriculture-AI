import React, { createContext, useContext, useState, useEffect } from 'react';
import en from '../i18n/locales/en.json';
import kn from '../i18n/locales/kn.json';
import { useAuth } from './AuthContext';

// Extensible translation registry for future Indian scheduled languages
const LOCALES = {
  en: { label: 'English', dict: en },
  kn: { label: 'ಕನ್ನಡ (Kannada)', dict: kn },
};

const LanguageContext = createContext(null);

export function LanguageProvider({ children }) {
  const { user } = useAuth();
  const [language, setLanguage] = useState(
    () => localStorage.getItem('agriconnect_lang') || 'en'
  );

  useEffect(() => {
    if (user?.preferred_language && LOCALES[user.preferred_language]) {
      setLanguage(user.preferred_language);
    }
  }, [user?.preferred_language]);

  const changeLanguage = (lang) => {
    if (LOCALES[lang]) {
      setLanguage(lang);
      localStorage.setItem('agriconnect_lang', lang);
    }
  };

  const t = (path) => {
    const parts = path.split('.');
    let node = LOCALES[language]?.dict || en;
    for (const part of parts) {
      node = node?.[part];
      if (node === undefined) break;
    }
    if (node !== undefined) return node;
    // Fallback to English
    let fallback = en;
    for (const part of parts) {
      fallback = fallback?.[part];
      if (fallback === undefined) return path;
    }
    return fallback;
  };

  return (
    <LanguageContext.Provider
      value={{
        language,
        changeLanguage,
        t,
        availableLanguages: Object.entries(LOCALES).map(([code, meta]) => ({
          code,
          label: meta.label,
        })),
      }}
    >
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error('useLanguage must be used inside LanguageProvider');
  return ctx;
}
