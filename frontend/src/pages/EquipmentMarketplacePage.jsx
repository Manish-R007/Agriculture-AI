import React, { useState, useEffect, useCallback } from 'react';
import toast from 'react-hot-toast';
import { Tractor, Plus, Search, MapPin, Phone, X } from 'lucide-react';
import SidebarLayout from '../components/common/SidebarLayout';
import { equipmentService } from '../services/marketplaceService';
import { useAuth } from '../context/AuthContext';
import { API_URL } from '../services/api';

export default function EquipmentMarketplacePage() {
  const { isAuthenticated } = useAuth();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('all');
  const [showAdd, setShowAdd] = useState(false);

  const [form, setForm] = useState({
    name: '',
    category: 'tractor',
    brand: '',
    condition: 'used',
    price: '',
    location: '',
    contact_phone: '',
    description: '',
  });
  const [files, setFiles] = useState([]);

  const loadItems = useCallback(async () => {
    setLoading(true);
    try {
      const data = await equipmentService.list({
        search: search || undefined,
        category: category !== 'all' ? category : undefined,
      });
      setItems(data);
    } finally {
      setLoading(false);
    }
  }, [search, category]);

  useEffect(() => {
    loadItems();
  }, [loadItems]);

  const handleCreate = async (e) => {
    e.preventDefault();
    try {
      const created = await equipmentService.create({
        ...form,
        price: Number(form.price),
      });
      if (files.length > 0) {
        await equipmentService.uploadImages(created.id, files);
      }
      toast.success('Equipment listed!');
      setShowAdd(false);
      setForm({
        name: '',
        category: 'tractor',
        brand: '',
        condition: 'used',
        price: '',
        location: '',
        contact_phone: '',
        description: '',
      });
      setFiles([]);
      loadItems();
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to list equipment.');
    }
  };

  const inner = (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Agricultural Equipment Marketplace
          </h1>
          <p className="text-sm text-slate-500">
            Tractors, harvesters, irrigation kits, sprayers & farming tools
          </p>
        </div>
        {isAuthenticated && (
          <button
            onClick={() => setShowAdd(true)}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-white font-semibold agri-gradient shadow"
          >
            <Plus className="w-4 h-4" /> List Equipment
          </button>
        )}
      </div>

      {/* Filters */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 p-4 grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
          <input
            placeholder="Search equipment, brand, location..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800 text-sm"
          />
        </div>
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800 text-sm"
        >
          <option value="all">All Categories</option>
          <option value="tractor">Tractors</option>
          <option value="harvester">Harvesting Machines</option>
          <option value="irrigation">Irrigation Equipment</option>
          <option value="sprayer">Sprayers</option>
          <option value="tools">Agricultural Tools</option>
          <option value="other">Other Equipment</option>
        </select>
      </div>

      {loading ? (
        <div className="p-12 text-center text-slate-500">Loading equipment...</div>
      ) : items.length === 0 ? (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-dashed border-agri-300 p-12 text-center">
          <Tractor className="w-12 h-12 text-agri-500 mx-auto mb-3" />
          <h3 className="text-lg font-bold">No Equipment Listings Yet</h3>
          <p className="text-sm text-slate-500 mt-1">
            Only real user-submitted equipment listings appear here. Add your equipment to list it for farmers!
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {items.map((item) => (
            <div
              key={item.id}
              className="bg-white dark:bg-slate-900 rounded-2xl border border-agri-100 dark:border-slate-800 overflow-hidden shadow-sm"
            >
              <div className="h-44 bg-agri-100 flex items-center justify-center">
                {item.images?.[0] ? (
                  <img
                    src={`${API_URL}${item.images[0]}`}
                    alt={item.name}
                    className="w-full h-full object-cover"
                  />
                ) : (
                  <Tractor className="w-12 h-12 text-agri-500" />
                )}
              </div>
              <div className="p-5 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-bold text-lg truncate">{item.name}</h3>
                  <span className="text-xs px-2 py-0.5 rounded-full bg-agri-100 text-agri-800 capitalize font-semibold">
                    {item.condition}
                  </span>
                </div>
                <p className="text-xs text-slate-500 capitalize">
                  {item.category} {item.brand ? `• ${item.brand}` : ''} • Seller: {item.seller_name}
                </p>
                {item.description && (
                  <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-2">
                    {item.description}
                  </p>
                )}
                <div className="pt-2 flex items-center justify-between border-t border-slate-100 dark:border-slate-800">
                  <span className="text-xl font-extrabold text-agri-700 dark:text-agri-400">
                    ₹{item.price.toLocaleString()}
                  </span>
                  <div className="text-xs text-slate-500 flex items-center gap-2">
                    {item.location && (
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="w-3.5 h-3.5" /> {item.location}
                      </span>
                    )}
                    {item.contact_phone && (
                      <span className="inline-flex items-center gap-1">
                        <Phone className="w-3.5 h-3.5" /> {item.contact_phone}
                      </span>
                    )}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Add Modal */}
      {showAdd && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form
            onSubmit={handleCreate}
            className="bg-white dark:bg-slate-900 rounded-2xl max-w-lg w-full p-6 space-y-4 shadow-2xl"
          >
            <div className="flex justify-between items-center">
              <h2 className="text-lg font-bold">List Agricultural Equipment</h2>
              <button type="button" onClick={() => setShowAdd(false)}>
                <X className="w-5 h-5" />
              </button>
            </div>
            <input
              required
              placeholder="Equipment Name *"
              value={form.name}
              onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
            />
            <div className="grid grid-cols-2 gap-3">
              <select
                value={form.category}
                onChange={(e) => setForm((p) => ({ ...p, category: e.target.value }))}
                className="px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="tractor">Tractor</option>
                <option value="harvester">Harvester</option>
                <option value="irrigation">Irrigation</option>
                <option value="sprayer">Sprayer</option>
                <option value="tools">Tools</option>
                <option value="other">Other</option>
              </select>
              <select
                value={form.condition}
                onChange={(e) => setForm((p) => ({ ...p, condition: e.target.value }))}
                className="px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="new">New</option>
                <option value="used">Used</option>
                <option value="refurbished">Refurbished</option>
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <input
                type="number"
                min="1"
                required
                placeholder="Price (₹) *"
                value={form.price}
                onChange={(e) => setForm((p) => ({ ...p, price: e.target.value }))}
                className="px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              />
              <input
                placeholder="Brand"
                value={form.brand}
                onChange={(e) => setForm((p) => ({ ...p, brand: e.target.value }))}
                className="px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <input
                placeholder="Location / District"
                value={form.location}
                onChange={(e) => setForm((p) => ({ ...p, location: e.target.value }))}
                className="px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              />
              <input
                placeholder="Contact Phone"
                value={form.contact_phone}
                onChange={(e) =>
                  setForm((p) => ({ ...p, contact_phone: e.target.value }))
                }
                className="px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <textarea
              rows={2}
              placeholder="Description"
              value={form.description}
              onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 dark:bg-slate-800"
            />
            <input
              type="file"
              multiple
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => setFiles(Array.from(e.target.files || []))}
              className="w-full text-sm"
            />
            <button
              type="submit"
              className="w-full py-2.5 rounded-xl text-white font-semibold agri-gradient"
            >
              Publish Equipment
            </button>
          </form>
        </div>
      )}
    </div>
  );

  return isAuthenticated ? (
    <SidebarLayout>{inner}</SidebarLayout>
  ) : (
    <div className="max-w-7xl mx-auto px-4 py-8">{inner}</div>
  );
}
