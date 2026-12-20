import React from 'react';
import { X, Plus, Trash2, UserPlus, Sparkles } from 'lucide-react';
import type { AgeBand, Guest } from '../types';

interface LateRsvpModalProps {
  open: boolean;
  onClose: () => void;
  onSubmit: (guests: Guest[]) => Promise<void>;
  sampleLateFamily: Guest[];
  existingGuestCount: number;
  submitting: boolean;
}

export const LateRsvpModal: React.FC<LateRsvpModalProps> = ({
  open,
  onClose,
  onSubmit,
  sampleLateFamily,
  existingGuestCount,
  submitting,
}) => {
  const [familyId, setFamilyId] = React.useState('FAM_LATE_01');
  const [rows, setRows] = React.useState<Guest[]>(sampleLateFamily);

  React.useEffect(() => {
    if (open) {
      setRows(
        sampleLateFamily.map((g, idx) => ({
          ...g,
          id: `g${existingGuestCount + idx + 1}`,
        }))
      );
    }
  }, [open, sampleLateFamily, existingGuestCount]);

  React.useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  const addMember = () => {
    const nextNum = existingGuestCount + rows.length + 1;
    setRows((prev) => [
      ...prev,
      {
        id: `g${nextNum}`,
        name: `Guest ${nextNum}`,
        family_id: familyId,
        age_band: 'adult',
        wheelchair: false,
        warm_priority: false,
        vip: false,
        side: 'bride',
      },
    ]);
  };

  const updateRow = (idx: number, patch: Partial<Guest>) => {
    setRows((prev) =>
      prev.map((r, i) => {
        if (i !== idx) return r;
        const next = { ...r, ...patch, family_id: familyId };
        if (patch.age_band && (patch.age_band === 'senior' || patch.age_band === 'child')) {
          next.warm_priority = true;
        }
        return next;
      })
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = rows
      .filter((r) => r.name.trim().length > 0)
      .map((r) => ({ ...r, family_id: familyId.trim() || 'FAM_LATE_01' }));
    if (cleaned.length === 0) return;
    await onSubmit(cleaned);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-stone-900/50 backdrop-blur-xs p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="rsvp-modal-title"
        className="bg-white rounded-2xl border border-stone-200 shadow-xl w-full max-w-2xl max-h-[90vh] flex flex-col overflow-hidden"
      >
        <div className="px-5 py-4 border-b border-stone-100 flex items-center justify-between bg-amber-50/60">
          <div className="flex items-center gap-2">
            <UserPlus className="w-5 h-5 text-amber-700" />
            <div>
              <h3 id="rsvp-modal-title" className="text-base font-semibold text-stone-900">
                Add Late RSVP Family (Minimal-Move Re-Solve)
              </h3>
              <p className="text-xs text-stone-600">
                CP-SAT uses previous seating as warm-start hints + stability penalty to move as few seated guests as possible.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg text-stone-500 hover:bg-stone-100"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4 overflow-y-auto">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="text-xs font-medium text-stone-700 flex items-center gap-2">
              Family / Household ID:
              <input
                type="text"
                value={familyId}
                onChange={(e) => setFamilyId(e.target.value)}
                className="px-2.5 py-1.5 rounded-lg border border-stone-300 text-xs font-mono"
              />
            </label>
            <button
              type="button"
              onClick={addMember}
              className="inline-flex items-center gap-1 text-xs font-medium px-2.5 py-1.5 rounded-lg border border-stone-300 hover:bg-stone-50"
            >
              <Plus className="w-3.5 h-3.5" /> Add Family Member
            </button>
          </div>

          <div className="space-y-2">
            {rows.map((row, idx) => (
              <div
                key={row.id + idx}
                className="grid grid-cols-12 gap-2 items-center bg-stone-50 p-2.5 rounded-xl border border-stone-200"
              >
                <input
                  type="text"
                  value={row.name}
                  onChange={(e) => updateRow(idx, { name: e.target.value })}
                  placeholder="Guest full name"
                  className="col-span-4 px-2.5 py-1.5 rounded-lg border border-stone-300 bg-white text-xs"
                  required
                />
                <select
                  value={row.age_band}
                  onChange={(e) => updateRow(idx, { age_band: e.target.value as AgeBand })}
                  className="col-span-3 px-2 py-1.5 rounded-lg border border-stone-300 bg-white text-xs"
                >
                  <option value="senior">Senior (No Draught)</option>
                  <option value="adult">Adult</option>
                  <option value="child">Child (No Draught)</option>
                </select>
                <label className="col-span-2 flex items-center gap-1 text-xs text-stone-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={row.wheelchair}
                    onChange={(e) => updateRow(idx, { wheelchair: e.target.checked })}
                  />
                  Wheelchair
                </label>
                <label className="col-span-2 flex items-center gap-1 text-xs text-stone-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={row.warm_priority}
                    onChange={(e) => updateRow(idx, { warm_priority: e.target.checked })}
                  />
                  Warm
                </label>
                <button
                  type="button"
                  onClick={() => setRows((prev) => prev.filter((_, i) => i !== idx))}
                  disabled={rows.length <= 1}
                  aria-label="Remove guest"
                  className="col-span-1 flex justify-center text-stone-400 hover:text-rose-600 disabled:opacity-30"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>

          <div className="pt-2 flex items-center justify-end gap-2 border-t border-stone-100">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-medium text-stone-700 hover:bg-stone-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-amber-600 text-white hover:bg-amber-700 disabled:opacity-50 shadow-xs"
            >
              <Sparkles className="w-4 h-4" />
              {submitting ? 'Submitting to Step Functions...' : `Add ${rows.length} Guests & Re-Solve`}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
