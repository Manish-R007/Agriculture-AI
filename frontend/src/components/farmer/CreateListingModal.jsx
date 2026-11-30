import React, { useState } from 'react';
import toast from 'react-hot-toast';
import { X, Upload, MapPin } from 'lucide-react';
import { productService } from '../../services/marketplaceService';
import LocationPickerMap from '../maps/LocationPickerMap';
import { useAuth } from '../../context/AuthContext';

export default function CreateListingModal({ open, onClose, onCreated }) {
  const { user } = useAuth();
  const [form, setForm] = useState({
    crop_name: '',
    category: 'crops',
    quantity: '',
    unit: 'quintal',
    expected_price: '',
    quality: 'premium',
    harvest_date: '',
    location: user?.farm_address || '',
    district: user?.district || '',
    state: user?.state || 'Karnataka',
    description: '',
  });
  const [coords, setCoords] = useState(user?.farm_location || null);
  const [files, setFiles] = useState([]);
  const [submitting, setSubmitting] = useState(false);

  if (!open) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const payload = {
        crop_name: form.crop_name,
        category: form.category,
        quantity: Number(form.quantity),
        unit: form.unit,
        expected_price: Number(form.expected_price),
        quality: form.quality,
        harvest_date: form.harvest_date ? new Date(form.harvest_date).toISOString() : null,
        location: form.location || null,
        location_coords: coords,
        district: form.district || null,
        state: form.state || 'Karnataka',
        description: form.description || null,
      };
      let created = await productService.create(payload);
      if (files.length > 0) {
        created = await productService.uploadImages(created.id, files);
      }
      toast.success(`Listed ${created.crop_name} live on the marketplace!`);
      onCreated?.(created);
      onClose();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to create crop listing.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white dark:bg-slate-900 rounded-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto shadow-2xl border border-agri-100 dark:border-slate-800 p-6">
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
          <h2 className="text-xl font-bold text-slate-900 dark:text-white">
            Create New Crop Listing
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Crop Name *</label>
              <input
                required
                value={form.crop_name}
                onChange={(e) => setForm((p) => ({ ...p, crop_name: e.target.value }))}
                placeholder="e.g. Sona Masoori Rice, Tomato"
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Category</label>
              <select
                value={form.category}
                onChange={(e) => setForm((p) => ({ ...p, category: e.target.value }))}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="crops">Crops</option>
                <option value="grains">Grains & Pulses</option>
                <option value="vegetables">Vegetables</option>
                <option value="fruits">Fruits</option>
                <option value="spices">Spices</option>
                <option value="oilseeds">Oilseeds</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Quantity *</label>
              <input
                type="number"
                step="any"
                min="0.1"
                required
                value={form.quantity}
                onChange={(e) => setForm((p) => ({ ...p, quantity: e.target.value }))}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Unit</label>
              <select
                value={form.unit}
                onChange={(e) => setForm((p) => ({ ...p, unit: e.target.value }))}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="kg">Kilogram (kg)</option>
                <option value="quintal">Quintal</option>
                <option value="ton">Ton</option>
                <option value="pieces">Pieces</option>
                <option value="dozen">Dozen</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">
                Min Expected Total Price (₹) *
              </label>
              <input
                type="number"
                step="any"
                min="1"
                required
                value={form.expected_price}
                onChange={(e) =>
                  setForm((p) => ({ ...p, expected_price: e.target.value }))
                }
                placeholder="e.g. 25000"
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Quality Grade</label>
              <select
                value={form.quality}
                onChange={(e) => setForm((p) => ({ ...p, quality: e.target.value }))}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="premium">Premium (Grade A)</option>
                <option value="standard">Standard</option>
                <option value="economy">Economy</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Harvest Date</label>
              <input
                type="date"
                value={form.harvest_date}
                onChange={(e) => setForm((p) => ({ ...p, harvest_date: e.target.value }))}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">District</label>
              <input
                value={form.district}
                onChange={(e) => setForm((p) => ({ ...p, district: e.target.value }))}
                placeholder="Shivamogga"
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium mb-1">Description</label>
            <textarea
              rows={2}
              value={form.description}
              onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))}
              placeholder="Organic, moisture level, packaging or delivery notes..."
              className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
            />
          </div>

          <div>
            <label className="block text-sm font-medium mb-1 flex items-center gap-1.5">
              <MapPin className="w-4 h-4 text-agri-600" />
              Click Map to Pin Farm / Pickup Location
            </label>
            <LocationPickerMap
              coords={coords}
              onSelect={setCoords}
              interactive
              height="200px"
            />
          </div>

          <div>
            <label className="block text-sm font-medium mb-1 flex items-center gap-1.5">
              <Upload className="w-4 h-4 text-agri-600" />
              Crop Photographs (JPEG/PNG/WebP, up to 5)
            </label>
            <input
              type="file"
              multiple
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => setFiles(Array.from(e.target.files || []))}
              className="w-full text-sm file:mr-4 file:py-2 file:px-4 file:rounded-xl file:border-0 file:bg-agri-100 file:text-agri-800 file:font-semibold"
            />
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl border border-slate-300 dark:border-slate-700 font-medium"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-6 py-2 rounded-xl text-white font-semibold agri-gradient disabled:opacity-60"
            >
              {submitting ? 'Publishing...' : 'Publish Listing'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
