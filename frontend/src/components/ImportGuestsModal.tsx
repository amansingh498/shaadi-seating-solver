import React from 'react';
import { X, Upload, FileText } from 'lucide-react';
import { api } from '../api';
import type { Guest } from '../types';

interface ImportGuestsModalProps {
  open: boolean;
  onClose: () => void;
  eventId: string | null;
  onImportCsv: (csv: string) => Promise<void>;
  onImportJson: (guests: Guest[]) => Promise<void>;
}

const ENABLE_TEXTRACT = import.meta.env.VITE_ENABLE_TEXTRACT === 'true';

const SAMPLE_CSV = `id,name,family_id,age_band,wheelchair,warm_priority,vip,side
g001,Dadi Savitri Devi,FAM01,senior,false,true,true,groom
g002,Dada Harishankar,FAM01,senior,false,true,true,groom
g003,Nana Raghavendra,FAM02,senior,true,true,true,bride
g004,Chacha Mahendra,FAM03,adult,false,false,true,groom
g005,Mama Suresh,FAM04,adult,false,false,true,bride`;

export const ImportGuestsModal: React.FC<ImportGuestsModalProps> = ({
  open,
  onClose,
  eventId,
  onImportCsv,
  onImportJson,
}) => {
  const [text, setText] = React.useState(SAMPLE_CSV);
  const [busy, setBusy] = React.useState(false);
  const [err, setErr] = React.useState<string | null>(null);

  if (!open) return null;

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setErr(null);

    if (file.name.endsWith('.csv') || file.name.endsWith('.json')) {
      const content = await file.text();
      setText(content);
      return;
    }

    // P1: S3 + Textract for PDF or image guest list
    if (!eventId) {
      setErr('Create or load an event first before uploading a PDF/image for Textract.');
      return;
    }
    try {
      setBusy(true);
      const { uploadUrl, key } = await api.getUploadUrl(eventId, file.name, file.type || 'application/octet-stream');
      const putResp = await fetch(uploadUrl, {
        method: 'PUT',
        headers: { 'Content-Type': file.type || 'application/octet-stream' },
        body: file,
      });
      if (!putResp.ok) throw new Error('Failed to upload file to S3.');
      const { extractedGuests } = await api.extractGuestsFromUpload(eventId, key);
      setText(JSON.stringify(extractedGuests, null, 2));
    } catch (uploadErr) {
      setErr(uploadErr instanceof Error ? uploadErr.message : 'Textract extraction failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    setBusy(true);
    try {
      const trimmed = text.trim();
      if (trimmed.startsWith('[')) {
        const parsed = JSON.parse(trimmed) as Guest[];
        await onImportJson(parsed);
      } else {
        await onImportCsv(trimmed);
      }
      onClose();
    } catch (submitErr) {
      setErr(submitErr instanceof Error ? submitErr.message : 'Import failed.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-stone-900/50 backdrop-blur-xs p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="import-modal-title"
        className="bg-white rounded-2xl border border-stone-200 shadow-xl w-full max-w-xl overflow-hidden"
      >
        <div className="px-5 py-4 border-b border-stone-100 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Upload className="w-5 h-5 text-amber-700" />
            <h3 id="import-modal-title" className="text-base font-semibold text-stone-900">
              {ENABLE_TEXTRACT
                ? 'Import Guest List (CSV, JSON, or Photo/PDF via Textract)'
                : 'Import Guest List (CSV or JSON)'}
            </h3>
          </div>
          <button type="button" onClick={onClose} className="p-1.5 rounded-lg text-stone-500 hover:bg-stone-100">
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          <label className="flex items-center justify-center gap-2 px-4 py-3 rounded-xl border-2 border-dashed border-stone-300 bg-stone-50 hover:bg-stone-100 cursor-pointer text-xs font-medium text-stone-700">
            <FileText className="w-4 h-4 text-amber-700" />
            {ENABLE_TEXTRACT
              ? 'Choose .csv, .json, or image/PDF (AWS S3 + Textract)'
              : 'Choose a .csv or .json guest list file'}
            <input
              type="file"
              accept={ENABLE_TEXTRACT ? '.csv,.json,.pdf,.png,.jpg,.jpeg' : '.csv,.json'}
              onChange={handleFile}
              className="hidden"
            />
          </label>

          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={8}
            className="w-full p-3 rounded-xl border border-stone-300 font-mono text-xs bg-stone-50"
            placeholder="Paste CSV rows or JSON array of guests..."
          />

          {err && (
            <div className="rounded-lg bg-rose-50 border border-rose-200 p-2.5 text-xs text-rose-800">{err}</div>
          )}

          <div className="flex justify-end gap-2">
            <button type="button" onClick={onClose} className="px-4 py-2 rounded-xl text-xs font-medium text-stone-700 hover:bg-stone-100">
              Cancel
            </button>
            <button
              type="submit"
              disabled={busy}
              className="px-4 py-2 rounded-xl text-xs font-semibold bg-stone-900 text-white hover:bg-stone-800 disabled:opacity-50"
            >
              {busy ? 'Importing...' : 'Import Guests'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
