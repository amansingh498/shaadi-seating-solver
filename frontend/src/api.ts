import type { EventData, Guest, Plan, Rule, RunStatus } from './types';

const STORAGE_KEY = 'shaadi_api_url';

export function getApiBaseUrl(): string {
  const fromEnv = (import.meta.env.VITE_API_URL as string | undefined)?.trim();
  const fromStorage = typeof window !== 'undefined' ? window.localStorage.getItem(STORAGE_KEY)?.trim() : '';
  return (fromEnv || fromStorage || '').replace(/\/+$/, '');
}

export function setApiBaseUrlOverride(url: string): void {
  if (typeof window !== 'undefined') {
    const clean = url.trim().replace(/\/+$/, '');
    if (clean) {
      window.localStorage.setItem(STORAGE_KEY, clean);
    } else {
      window.localStorage.removeItem(STORAGE_KEY);
    }
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const base = getApiBaseUrl();
  if (!base) {
    throw new Error('Backend API URL is not configured. Click "API Settings" in the header to set your API Gateway URL.');
  }
  const resp = await fetch(`${base}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
  });
  const text = await resp.text();
  const data = text ? JSON.parse(text) : {};
  if (!resp.ok) {
    throw new Error(data.error || `API request failed (${resp.status})`);
  }
  return data as T;
}

export const api = {
  health: () => request<{ ok: boolean }>('/health'),

  listEvents: () =>
    request<{ events: { eventId: string; name: string; tableCount: number; createdAt: string }[] }>('/events'),

  createEvent: (payload: {
    name: string;
    hall: unknown;
    tables: unknown[];
    guests?: Guest[];
    rules?: Rule[];
    notificationEmail?: string;
  }) => request<{ eventId: string; name: string; tableCount: number; guestCount: number }>('/events', {
    method: 'POST',
    body: JSON.stringify(payload),
  }),

  getEvent: (eventId: string) => request<EventData>(`/events/${encodeURIComponent(eventId)}`),

  importGuestsJson: (eventId: string, guests: Guest[]) =>
    request<{ eventId: string; imported: number }>(`/events/${encodeURIComponent(eventId)}/guests`, {
      method: 'POST',
      body: JSON.stringify({ guests }),
    }),

  importGuestsCsv: (eventId: string, csv: string) =>
    request<{ eventId: string; imported: number }>(`/events/${encodeURIComponent(eventId)}/guests`, {
      method: 'POST',
      body: JSON.stringify({ csv }),
    }),

  addStructuredRules: (eventId: string, rules: Partial<Rule>[]) =>
    request<{ saved: Rule[]; count: number }>(`/events/${encodeURIComponent(eventId)}/rules`, {
      method: 'POST',
      body: JSON.stringify({ rules }),
    }),

  parseNaturalRulePreview: (eventId: string, naturalLanguage: string) =>
    request<{ parsedRules: Rule[]; source: string }>(`/events/${encodeURIComponent(eventId)}/rules`, {
      method: 'POST',
      body: JSON.stringify({ naturalLanguage, previewOnly: true }),
    }),

  addNaturalRuleForWorkflow: (eventId: string, naturalLanguage: string) =>
    request<{ saved: Rule[] }>(`/events/${encodeURIComponent(eventId)}/rules`, {
      method: 'POST',
      body: JSON.stringify({ naturalLanguage, previewOnly: false }),
    }),

  startSolve: (eventId: string, nlRules?: string[]) =>
    request<{ runId: string; eventId: string; status: string; executionArn: string }>(
      `/events/${encodeURIComponent(eventId)}/solve`,
      {
        method: 'POST',
        body: JSON.stringify({ nlRules: nlRules || [] }),
      }
    ),

  submitLateRsvp: (eventId: string, guests: Guest[], rules?: Partial<Rule>[]) =>
    request<{ runId: string; eventId: string; status: string; executionArn: string; addedGuests: number }>(
      `/events/${encodeURIComponent(eventId)}/rsvp`,
      {
        method: 'POST',
        body: JSON.stringify({ guests, rules: rules || [] }),
      }
    ),

  getPlan: (eventId: string) => request<Plan>(`/events/${encodeURIComponent(eventId)}/plan`),

  getRun: (runId: string) => request<RunStatus>(`/runs/${encodeURIComponent(runId)}`),

  getUploadUrl: (eventId: string, filename: string, contentType: string) =>
    request<{ uploadUrl: string; key: string; bucket: string }>(
      `/events/${encodeURIComponent(eventId)}/upload-url`,
      {
        method: 'POST',
        body: JSON.stringify({ filename, contentType }),
      }
    ),

  extractGuestsFromUpload: (eventId: string, key: string) =>
    request<{ extractedGuests: Guest[]; rawLines: string[] }>(
      `/events/${encodeURIComponent(eventId)}/extract-guests`,
      {
        method: 'POST',
        body: JSON.stringify({ key }),
      }
    ),
};
