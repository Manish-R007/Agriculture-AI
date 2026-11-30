import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { Camera, Save, MapPin, KeyRound } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { authService } from '../services/authService';
import { API_URL } from '../services/api';

export default function ProfilePage() {
  const { user, setUser } = useAuth();

  const [form, setForm] = useState({
    full_name: user?.full_name || '',
    phone: user?.phone || '',
    preferred_language: user?.preferred_language || 'en',
    farm_address: user?.farm_address || '',
    farm_size: user?.farm_size || '',
    district: user?.district || '',
    state: user?.state || 'Karnataka',
    crops_grown: (user?.crops_grown || []).join(', '),
    farming_experience_years: user?.farming_experience_years ?? '',
    lat: user?.farm_location?.lat ?? '',
    lng: user?.farm_location?.lng ?? '',
    business_name: user?.business_name || '',
    business_type: user?.business_type || 'wholesaler',
    business_address: user?.business_address || '',
    gst_number: user?.gst_number || '',
  });

  const [passwords, setPasswords] = useState({ current: '', next: '' });
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);

  const handleDetectLocation = () => {
    if (!navigator.geolocation) {
      toast.error('Geolocation is not supported by your browser.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setForm((p) => ({
          ...p,
          lat: Number(pos.coords.latitude.toFixed(6)),
          lng: Number(pos.coords.longitude.toFixed(6)),
        }));
        toast.success('GPS coordinates captured!');
      },
      () => toast.error('Unable to fetch location. Please allow permission or enter manually.')
    );
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        full_name: form.full_name,
        phone: form.phone || null,
        preferred_language: form.preferred_language,
      };
      if (user.role === 'farmer') {
        payload.farm_address = form.farm_address || null;
        payload.farm_size = form.farm_size || null;
        payload.district = form.district || null;
        payload.state = form.state || null;
        payload.crops_grown = form.crops_grown
          .split(',')
          .map((c) => c.trim())
          .filter(Boolean);
        payload.farming_experience_years =
          form.farming_experience_years !== ''
            ? Number(form.farming_experience_years)
            : null;
        if (form.lat !== '' && form.lng !== '') {
          payload.farm_location = { lat: Number(form.lat), lng: Number(form.lng) };
        }
      } else if (user.role === 'buyer') {
        payload.business_name = form.business_name || null;
        payload.business_type = form.business_type || null;
        payload.business_address = form.business_address || null;
        payload.gst_number = form.gst_number || null;
      }

      const updated = await authService.updateProfile(payload);
      setUser(updated);
      toast.success('Profile saved to database!');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to update profile.');
    } finally {
      setSaving(false);
    }
  };

  const handleAvatarChange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const updated = await authService.uploadAvatar(file);
      setUser(updated);
      toast.success('Profile photo updated!');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Image upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    try {
      await authService.changePassword(passwords.current, passwords.next);
      setPasswords({ current: '', next: '' });
      toast.success('Password updated!');
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to change password.');
    }
  };

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      {/* Header Card */}
      <div className="bg-white rounded-2xl border border-agri-100 p-6 shadow-sm flex flex-col sm:flex-row items-center gap-6">
        <div className="relative">
          <div className="w-24 h-24 rounded-full bg-agri-100 overflow-hidden flex items-center justify-center text-agri-700 text-2xl font-bold border-2 border-agri-200">
            {user?.profile_image ? (
              <img
                src={`${API_URL}${user.profile_image}`}
                alt={user.full_name}
                className="w-full h-full object-cover"
              />
            ) : (
              user?.full_name?.[0]?.toUpperCase()
            )}
          </div>
          <label className="absolute bottom-0 right-0 w-8 h-8 rounded-full bg-agri-600 text-white flex items-center justify-center cursor-pointer shadow hover:bg-agri-700">
            <Camera className="w-4 h-4" />
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={handleAvatarChange}
              disabled={uploading}
              className="hidden"
            />
          </label>
        </div>
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{user?.full_name}</h1>
          <p className="text-sm text-slate-500">{user?.email}</p>
          <span className="inline-block mt-2 px-3 py-1 rounded-full text-xs font-semibold bg-agri-100 text-agri-800 capitalize">
            {user?.role} Account
          </span>
        </div>
      </div>

      {/* Profile Form */}
      <form
        onSubmit={handleSaveProfile}
        className="bg-white rounded-2xl border border-agri-100 p-6 shadow-sm space-y-5"
      >
        <h2 className="text-lg font-bold text-slate-900">Profile Details</h2>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Full Name</label>
            <input
              value={form.full_name}
              onChange={(e) => setForm((p) => ({ ...p, full_name: e.target.value }))}
              required
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">Phone</label>
            <input
              value={form.phone}
              onChange={(e) => setForm((p) => ({ ...p, phone: e.target.value }))}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1">
              Preferred Language
            </label>
            <select
              value={form.preferred_language}
              onChange={(e) =>
                setForm((p) => ({ ...p, preferred_language: e.target.value }))
              }
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 bg-white"
            >
              <option value="en">English</option>
              <option value="kn">ಕನ್ನಡ (Kannada)</option>
            </select>
          </div>
        </div>

        {user?.role === 'farmer' && (
          <div className="space-y-4 pt-4 border-t border-slate-100">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold text-slate-800">Farm Location & Details</h3>
              <button
                type="button"
                onClick={handleDetectLocation}
                className="inline-flex items-center gap-1.5 text-sm font-medium text-agri-700 hover:underline"
              >
                <MapPin className="w-4 h-4" />
                Capture GPS Coordinates
              </button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <input
                placeholder="District"
                value={form.district}
                onChange={(e) => setForm((p) => ({ ...p, district: e.target.value }))}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
              />
              <input
                placeholder="State"
                value={form.state}
                onChange={(e) => setForm((p) => ({ ...p, state: e.target.value }))}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
              />
              <input
                placeholder="Farm Size (e.g. 5 Acres)"
                value={form.farm_size}
                onChange={(e) => setForm((p) => ({ ...p, farm_size: e.target.value }))}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
              />
              <input
                type="number"
                placeholder="Experience (years)"
                value={form.farming_experience_years}
                onChange={(e) =>
                  setForm((p) => ({ ...p, farming_experience_years: e.target.value }))
                }
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
              />
              <input
                type="number"
                step="any"
                placeholder="Latitude"
                value={form.lat}
                onChange={(e) => setForm((p) => ({ ...p, lat: e.target.value }))}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
              />
              <input
                type="number"
                step="any"
                placeholder="Longitude"
                value={form.lng}
                onChange={(e) => setForm((p) => ({ ...p, lng: e.target.value }))}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
              />
            </div>
            <input
              placeholder="Farm Address"
              value={form.farm_address}
              onChange={(e) => setForm((p) => ({ ...p, farm_address: e.target.value }))}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
            />
            <input
              placeholder="Crops Grown (comma-separated)"
              value={form.crops_grown}
              onChange={(e) => setForm((p) => ({ ...p, crops_grown: e.target.value }))}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
            />
          </div>
        )}

        {user?.role === 'buyer' && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-4 border-t border-slate-100">
            <input
              placeholder="Business Name"
              value={form.business_name}
              onChange={(e) => setForm((p) => ({ ...p, business_name: e.target.value }))}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
            />
            <select
              value={form.business_type}
              onChange={(e) => setForm((p) => ({ ...p, business_type: e.target.value }))}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 bg-white"
            >
              <option value="wholesaler">Wholesaler</option>
              <option value="retailer">Retailer</option>
              <option value="company">Agri Company</option>
              <option value="consumer">Direct Consumer</option>
            </select>
            <input
              placeholder="Business Address"
              value={form.business_address}
              onChange={(e) =>
                setForm((p) => ({ ...p, business_address: e.target.value }))
              }
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
            />
            <input
              placeholder="GST Number (Optional)"
              value={form.gst_number}
              onChange={(e) => setForm((p) => ({ ...p, gst_number: e.target.value }))}
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
            />
          </div>
        )}

        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 px-6 py-2.5 rounded-xl text-white font-semibold agri-gradient hover:opacity-95"
        >
          <Save className="w-4 h-4" />
          {saving ? 'Saving...' : 'Save Profile'}
        </button>
      </form>

      {/* Change Password */}
      <form
        onSubmit={handlePasswordChange}
        className="bg-white rounded-2xl border border-agri-100 p-6 shadow-sm space-y-4"
      >
        <h2 className="text-lg font-bold text-slate-900 flex items-center gap-2">
          <KeyRound className="w-5 h-5 text-agri-600" />
          Change Password
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <input
            type="password"
            required
            placeholder="Current Password"
            value={passwords.current}
            onChange={(e) => setPasswords((p) => ({ ...p, current: e.target.value }))}
            className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
          />
          <input
            type="password"
            required
            minLength={8}
            placeholder="New Password (min 8 chars)"
            value={passwords.next}
            onChange={(e) => setPasswords((p) => ({ ...p, next: e.target.value }))}
            className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300"
          />
        </div>
        <button
          type="submit"
          className="px-5 py-2 rounded-xl border border-agri-600 text-agri-700 font-semibold hover:bg-agri-50"
        >
          Update Password
        </button>
      </form>
    </div>
  );
}
