import React from 'react';
import {
  Sparkles,
  Users,
  ShieldCheck,
  Flame,
  HeartHandshake,
  ArrowLeftRight,
  Search,
  Upload,
  UserPlus,
  Settings,
  Network,
  Wand2,
  Check,
  PlusCircle,
  AlertCircle,
} from 'lucide-react';
import sampleWeddingRaw from './data/sampleWedding.json';
import { api, getApiBaseUrl, setApiBaseUrlOverride } from './api';
import { HallFloorPlan } from './components/HallFloorPlan';
import { RunProgressTracker } from './components/RunProgressTracker';
import { LateRsvpModal } from './components/LateRsvpModal';
import { ImportGuestsModal } from './components/ImportGuestsModal';
import { ArchitectureModal } from './components/ArchitectureModal';
import type {
  EventData,
  Guest,
  HallConfig,
  Plan,
  Rule,
  RunStatus,
  SampleWeddingPayload,
  Table,
} from './types';

const sampleWedding = sampleWeddingRaw as SampleWeddingPayload;
const ENABLE_BEDROCK = import.meta.env.VITE_ENABLE_BEDROCK === 'true';

export function App() {
  const [apiUrlInput, setApiUrlInput] = React.useState(() => getApiBaseUrl());
  const [showApiSettings, setShowApiSettings] = React.useState(false);

  const [eventId, setEventId] = React.useState<string | null>(null);
  const [eventName, setEventName] = React.useState<string>(sampleWedding.name);
  const [hall, setHall] = React.useState<HallConfig>(sampleWedding.hall);
  const [tables, setTables] = React.useState<Table[]>(sampleWedding.tables);
  const [guests, setGuests] = React.useState<Guest[]>([]);
  const [rules, setRules] = React.useState<Rule[]>([]);
  const [plan, setPlan] = React.useState<Plan | null>(null);
  const [activeRun, setActiveRun] = React.useState<RunStatus | null>(null);

  const [selectedTableId, setSelectedTableId] = React.useState<string | null>('T01');
  const [searchQuery, setSearchQuery] = React.useState('');
  const [showDiffArrows, setShowDiffArrows] = React.useState(true);

  const [loadingSample, setLoadingSample] = React.useState(false);
  const [solving, setSolving] = React.useState(false);
  const [errorMsg, setErrorMsg] = React.useState<string | null>(null);
  const [statusBanner, setStatusBanner] = React.useState<string | null>(null);

  // Modals
  const [showRsvpModal, setShowRsvpModal] = React.useState(false);
  const [showImportModal, setShowImportModal] = React.useState(false);
  const [showArchModal, setShowArchModal] = React.useState(false);

  // P1 Bedrock NL rule state
  const [nlText, setNlText] = React.useState('');
  const [nlBusy, setNlBusy] = React.useState(false);
  const [nlPreviewRules, setNlPreviewRules] = React.useState<Rule[]>([]);

  // Quick structured rule builder state
  const [quickRuleType, setQuickRuleType] = React.useState<'must_separate' | 'must_together'>('must_separate');
  const [quickGuestA, setQuickGuestA] = React.useState('');
  const [quickGuestB, setQuickGuestB] = React.useState('');

  const pollTimerRef = React.useRef<number | null>(null);

  React.useEffect(() => {
    return () => {
      if (pollTimerRef.current !== null) {
        window.clearInterval(pollTimerRef.current);
      }
    };
  }, []);

  const stopPolling = () => {
    if (pollTimerRef.current !== null) {
      window.clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  };

  const refreshEvent = React.useCallback(async (id: string) => {
    const data: EventData = await api.getEvent(id);
    setEventId(data.eventId);
    setEventName(data.name);
    setHall(data.hall);
    setTables(data.tables);
    setGuests(data.guests);
    setRules(data.rules);
    if (data.plan) {
      setPlan(data.plan);
    }
  }, []);

  const pollRunUntilDone = React.useCallback(
    (runId: string, targetEventId: string) => {
      stopPolling();
      setSolving(true);

      const check = async () => {
        try {
          const st = await api.getRun(runId);
          setActiveRun(st);
          if (st.status === 'SUCCEEDED') {
            stopPolling();
            setSolving(false);
            await refreshEvent(targetEventId);
            setShowDiffArrows(true);
            setStatusBanner(
              st.mode === 'rsvp'
                ? `Late RSVP complete! Plan v${st.planVersion ?? ''} saved with only ${st.movedCount ?? 0} guest(s) moved.`
                : `Plan v${st.planVersion ?? ''} verified (0 hard violations) and saved to DynamoDB!`
            );
          } else if (st.status === 'FAILED') {
            stopPolling();
            setSolving(false);
          }
        } catch (err) {
          stopPolling();
          setSolving(false);
          setErrorMsg(err instanceof Error ? err.message : 'Failed polling workflow run.');
        }
      };

      void check();
      pollTimerRef.current = window.setInterval(check, 1200);
    },
    [refreshEvent]
  );

  const handleLoadSampleWedding = async () => {
    setErrorMsg(null);
    setStatusBanner(null);
    setLoadingSample(true);
    try {
      const created = await api.createEvent({
        name: sampleWedding.name,
        hall: sampleWedding.hall,
        tables: sampleWedding.tables,
        guests: sampleWedding.guests,
        rules: sampleWedding.rules,
      });
      setEventId(created.eventId);
      setEventName(sampleWedding.name);
      setHall(sampleWedding.hall);
      setTables(sampleWedding.tables);
      setGuests(sampleWedding.guests);
      setRules(sampleWedding.rules);
      setPlan(null);
      setActiveRun(null);
      setStatusBanner(`Loaded ${created.guestCount} guests across ${created.tableCount} tables into DynamoDB (${created.eventId}).`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to load sample wedding.');
    } finally {
      setLoadingSample(false);
    }
  };

  const handleGeneratePlan = async () => {
    if (!eventId) {
      setErrorMsg('Load the sample wedding or import guests first.');
      return;
    }
    setErrorMsg(null);
    setStatusBanner(null);
    try {
      const res = await api.startSolve(eventId);
      setActiveRun({
        runId: res.runId,
        eventId,
        mode: 'solve',
        status: 'RUNNING',
        currentStep: 'ValidateInput',
        executionArn: res.executionArn,
      });
      pollRunUntilDone(res.runId, eventId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Could not start Step Functions workflow.');
    }
  };

  const handleLateRsvpSubmit = async (newGuests: Guest[]) => {
    if (!eventId) return;
    setErrorMsg(null);
    setStatusBanner(null);
    try {
      const res = await api.submitLateRsvp(eventId, newGuests);
      setShowRsvpModal(false);
      setActiveRun({
        runId: res.runId,
        eventId,
        mode: 'rsvp',
        status: 'RUNNING',
        currentStep: 'ValidateInput',
        executionArn: res.executionArn,
      });
      pollRunUntilDone(res.runId, eventId);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Late RSVP failed.');
    }
  };

  const ensureEventExists = async (): Promise<string> => {
    if (eventId) return eventId;
    const created = await api.createEvent({
      name: 'Custom Winter Wedding',
      hall: sampleWedding.hall,
      tables: sampleWedding.tables,
    });
    setEventId(created.eventId);
    setHall(sampleWedding.hall);
    setTables(sampleWedding.tables);
    return created.eventId;
  };

  const handleImportCsv = async (csv: string) => {
    const eid = await ensureEventExists();
    await api.importGuestsCsv(eid, csv);
    await refreshEvent(eid);
    setPlan(null);
    setStatusBanner('Imported guests from CSV into DynamoDB.');
  };

  const handleImportJson = async (importedGuests: Guest[]) => {
    const eid = await ensureEventExists();
    await api.importGuestsJson(eid, importedGuests);
    await refreshEvent(eid);
    setPlan(null);
    setStatusBanner(`Imported ${importedGuests.length} guests into DynamoDB.`);
  };

  const handlePreviewBedrockRule = async () => {
    if (!eventId || !nlText.trim()) return;
    setErrorMsg(null);
    setNlBusy(true);
    try {
      const res = await api.parseNaturalRulePreview(eventId, nlText.trim());
      setNlPreviewRules(res.parsedRules);
      if (res.parsedRules.length === 0) {
        setErrorMsg('Bedrock could not match specific guest names. Try using full guest names like "Dadi Savitri Devi" or "Chacha Mahendra Singh".');
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Bedrock rule parsing failed.');
    } finally {
      setNlBusy(false);
    }
  };

  const handleConfirmBedrockRules = async () => {
    if (!eventId || nlPreviewRules.length === 0) return;
    setNlBusy(true);
    try {
      await api.addStructuredRules(eventId, nlPreviewRules);
      await refreshEvent(eventId);
      setNlPreviewRules([]);
      setNlText('');
      setStatusBanner('Confirmed Bedrock-parsed rule(s) and saved to DynamoDB.');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to save confirmed rules.');
    } finally {
      setNlBusy(false);
    }
  };

  const handleQueueNlForWorkflow = async () => {
    if (!eventId || !nlText.trim()) return;
    setNlBusy(true);
    try {
      await api.addNaturalRuleForWorkflow(eventId, nlText.trim());
      await refreshEvent(eventId);
      setNlText('');
      setStatusBanner('Saved plain-English rule; Step Functions will invoke Bedrock on next solve.');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to save natural-language rule.');
    } finally {
      setNlBusy(false);
    }
  };

  const handleAddQuickRule = async () => {
    if (!eventId || !quickGuestA || !quickGuestB || quickGuestA === quickGuestB) return;
    const gA = guests.find((g) => g.id === quickGuestA);
    const gB = guests.find((g) => g.id === quickGuestB);
    const newRule: Partial<Rule> = {
      id: `R_${Date.now().toString().slice(-4)}`,
      type: quickRuleType,
      guest_ids: [quickGuestA, quickGuestB],
      hard: true,
      weight: 100,
      description: `${quickRuleType === 'must_separate' ? 'Keep apart' : 'Seat together'}: ${gA?.name || quickGuestA} & ${gB?.name || quickGuestB}`,
    };
    try {
      await api.addStructuredRules(eventId, [newRule]);
      await refreshEvent(eventId);
      setQuickGuestA('');
      setQuickGuestB('');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Failed to add rule.');
    }
  };

  const saveApiUrl = (e: React.FormEvent) => {
    e.preventDefault();
    setApiBaseUrlOverride(apiUrlInput);
    setShowApiSettings(false);
    setErrorMsg(null);
    setStatusBanner(apiUrlInput.trim() ? `Backend API set to ${apiUrlInput.trim()}` : 'Cleared API override.');
  };

  // Search matching logic
  const searchMatches = React.useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return { guestIds: new Set<string>(), tableIds: new Set<string>() };
    const matchedGuests = guests.filter(
      (g) => g.name.toLowerCase().includes(q) || g.family_id.toLowerCase().includes(q) || g.id.toLowerCase() === q
    );
    const gIds = new Set(matchedGuests.map((g) => g.id));
    const tIds = new Set<string>();
    if (plan) {
      for (const g of matchedGuests) {
        const tid = plan.assignments[g.id];
        if (tid) tIds.add(tid);
      }
    }
    return { guestIds: gIds, tableIds: tIds };
  }, [guests, plan, searchQuery]);

  React.useEffect(() => {
    if (searchMatches.tableIds.size > 0) {
      const first = Array.from(searchMatches.tableIds)[0];
      setSelectedTableId(first);
    }
  }, [searchMatches.tableIds]);

  const selectedTable = tables.find((t) => t.id === selectedTableId) || null;
  const selectedTableGuests = React.useMemo(() => {
    if (!selectedTable || !plan) return [];
    const guestMap = new Map(guests.map((g) => [g.id, g]));
    return Object.entries(plan.assignments)
      .filter(([, tid]) => tid === selectedTable.id)
      .map(([gid]) => guestMap.get(gid))
      .filter((g): g is Guest => Boolean(g));
  }, [guests, plan, selectedTable]);

  const selectedTableSeatSlots = selectedTableGuests.reduce((acc, g) => acc + (g.wheelchair ? 2 : 1), 0);
  const apiConfigured = Boolean(getApiBaseUrl());

  return (
    <div className="min-h-screen flex flex-col bg-stone-50 text-stone-900">
      {/* Header */}
      <header className="bg-white border-b border-stone-200 sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-amber-500 to-orange-700 text-white flex items-center justify-center shadow-xs">
              <Flame className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-lg font-bold tracking-tight text-stone-900">Shaadi Seating Solver</h1>
                <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-100 text-amber-900">
                  Winter Wedding Edition
                </span>
              </div>
              <p className="text-xs text-stone-500">
                AWS Step Functions · OR-Tools CP-SAT · DynamoDB · Amazon SNS
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {eventId && (
              <span className="hidden md:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-stone-100 text-xs font-medium text-stone-700">
                <Users className="w-3.5 h-3.5 text-amber-700" />
                {eventName} · {guests.length} guests · {tables.length} tables
              </span>
            )}
            <button
              type="button"
              onClick={() => setShowApiSettings((v) => !v)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border ${
                apiConfigured
                  ? 'border-stone-200 bg-white text-stone-700 hover:bg-stone-50'
                  : 'border-rose-300 bg-rose-50 text-rose-800'
              }`}
            >
              <Settings className="w-3.5 h-3.5" />
              {apiConfigured ? 'API Connected' : 'Connect AWS API'}
            </button>
            <button
              type="button"
              onClick={() => setShowArchModal(true)}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border border-stone-200 bg-white text-stone-700 hover:bg-stone-50"
            >
              <Network className="w-3.5 h-3.5 text-amber-700" />
              Architecture
            </button>
          </div>
        </div>

        {showApiSettings && (
          <form onSubmit={saveApiUrl} className="max-w-7xl mx-auto px-4 sm:px-6 pb-3 flex flex-wrap items-center gap-2">
            <input
              type="url"
              value={apiUrlInput}
              onChange={(e) => setApiUrlInput(e.target.value)}
              placeholder="https://xxxxxxxxxx.execute-api.ap-south-1.amazonaws.com"
              className="flex-1 min-w-[280px] px-3 py-1.5 rounded-lg border border-stone-300 text-xs font-mono bg-stone-50"
            />
            <button
              type="submit"
              className="px-3 py-1.5 rounded-lg bg-stone-900 text-white text-xs font-semibold hover:bg-stone-800"
            >
              Save API Endpoint
            </button>
          </form>
        )}
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-5 space-y-4">
        {errorMsg && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-xs text-rose-900 flex items-start gap-2">
            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
            <div className="flex-1">{errorMsg}</div>
          </div>
        )}

        {statusBanner && (
          <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-2.5 text-xs text-emerald-900 flex items-center gap-2">
            <Check className="w-4 h-4 text-emerald-600 shrink-0" />
            <span>{statusBanner}</span>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          {/* Left Panel */}
          <aside className="lg:col-span-4 space-y-4">
            {/* Data Setup Card */}
            <div className="bg-white rounded-2xl border border-stone-200 p-4 shadow-sm space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-stone-900">1. Wedding Guest List</h2>
                {eventId && <span className="text-[11px] font-mono text-stone-500">{eventId}</span>}
              </div>

              <button
                type="button"
                onClick={handleLoadSampleWedding}
                disabled={loadingSample || solving}
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-stone-900 text-white text-xs font-semibold hover:bg-stone-800 disabled:opacity-50 shadow-xs"
              >
                <Sparkles className="w-4 h-4 text-amber-400" />
                {loadingSample ? 'Seeding 400 Guests to DynamoDB...' : 'Load Sample Winter Wedding (400 Guests)'}
              </button>

              <button
                type="button"
                onClick={() => setShowImportModal(true)}
                disabled={solving}
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl border border-stone-300 bg-white text-stone-800 text-xs font-medium hover:bg-stone-50"
              >
                <Upload className="w-3.5 h-3.5" />
                Import Guests (CSV / JSON)
              </button>

              {guests.length > 0 && (
                <div className="grid grid-cols-3 gap-2 pt-1 text-center">
                  <div className="rounded-lg bg-stone-50 p-2 border border-stone-100">
                    <div className="text-sm font-bold text-stone-900">{guests.length}</div>
                    <div className="text-[10px] text-stone-500">Total Guests</div>
                  </div>
                  <div className="rounded-lg bg-orange-50/70 p-2 border border-orange-100">
                    <div className="text-sm font-bold text-orange-800">
                      {guests.filter((g) => g.age_band === 'senior' || g.age_band === 'child').length}
                    </div>
                    <div className="text-[10px] text-orange-700">Seniors &amp; Kids</div>
                  </div>
                  <div className="rounded-lg bg-teal-50/70 p-2 border border-teal-100">
                    <div className="text-sm font-bold text-teal-800">
                      {guests.filter((g) => g.wheelchair).length}
                    </div>
                    <div className="text-[10px] text-teal-700">Wheelchair (2x)</div>
                  </div>
                </div>
              )}
            </div>

            {/* Solve & Late RSVP Card */}
            <div className="bg-white rounded-2xl border border-stone-200 p-4 shadow-sm space-y-3">
              <h2 className="text-sm font-semibold text-stone-900">2. Solve &amp; Handle Late RSVPs</h2>

              <button
                type="button"
                onClick={handleGeneratePlan}
                disabled={!eventId || guests.length === 0 || solving}
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-3 rounded-xl bg-gradient-to-r from-amber-600 to-orange-600 text-white text-sm font-bold hover:from-amber-700 hover:to-orange-700 disabled:opacity-45 shadow-sm"
              >
                <Sparkles className="w-4 h-4" />
                {solving ? 'Solving via Step Functions...' : 'Generate Seating Plan'}
              </button>

              <button
                type="button"
                onClick={() => setShowRsvpModal(true)}
                disabled={!eventId || !plan || solving}
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-amber-300 bg-amber-50/70 text-amber-900 text-xs font-semibold hover:bg-amber-100 disabled:opacity-40"
              >
                <UserPlus className="w-4 h-4" />
                Simulate Late RSVP Family (Minimal Moves)
              </button>
            </div>

            {/* Rules Panel + P1 Bedrock */}
            <div className="bg-white rounded-2xl border border-stone-200 p-4 shadow-sm space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-stone-900">3. Constraints &amp; Rules ({rules.length})</h2>
              </div>

              {rules.length === 0 ? (
                <p className="text-xs text-stone-500">Load sample wedding to inspect family feud, warmth, and friendship rules.</p>
              ) : (
                <ul className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                  {rules.map((r) => (
                    <li
                      key={r.id}
                      className="text-xs p-2 rounded-lg bg-stone-50 border border-stone-200 flex items-start gap-2"
                    >
                      <span
                        className={`px-1.5 py-0.5 rounded text-[10px] font-bold uppercase shrink-0 ${
                          r.type === 'natural_language'
                            ? 'bg-purple-100 text-purple-800'
                            : r.hard
                              ? 'bg-rose-100 text-rose-800'
                              : 'bg-amber-100 text-amber-800'
                        }`}
                      >
                        {r.type === 'natural_language' ? 'NL' : r.hard ? 'Hard' : 'Soft'}
                      </span>
                      <span className="text-stone-700 leading-snug">{r.description || r.type}</span>
                    </li>
                  ))}
                </ul>
              )}

              {/* Quick Structured Rule */}
              {guests.length > 1 && (
                <div className="pt-2 border-t border-stone-100 space-y-2">
                  <div className="text-[11px] font-semibold text-stone-700">Quick Structured Rule</div>
                  <div className="grid grid-cols-2 gap-1.5">
                    <select
                      value={quickGuestA}
                      onChange={(e) => setQuickGuestA(e.target.value)}
                      className="px-2 py-1.5 rounded-lg border border-stone-300 text-xs bg-white"
                    >
                      <option value="">Guest A...</option>
                      {guests.slice(0, 40).map((g) => (
                        <option key={g.id} value={g.id}>
                          {g.name}
                        </option>
                      ))}
                    </select>
                    <select
                      value={quickGuestB}
                      onChange={(e) => setQuickGuestB(e.target.value)}
                      className="px-2 py-1.5 rounded-lg border border-stone-300 text-xs bg-white"
                    >
                      <option value="">Guest B...</option>
                      {guests.slice(0, 40).map((g) => (
                        <option key={g.id} value={g.id}>
                          {g.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="flex gap-1.5">
                    <select
                      value={quickRuleType}
                      onChange={(e) => setQuickRuleType(e.target.value as 'must_separate' | 'must_together')}
                      className="flex-1 px-2 py-1.5 rounded-lg border border-stone-300 text-xs bg-white"
                    >
                      <option value="must_separate">Keep Separate</option>
                      <option value="must_together">Must Sit Together</option>
                    </select>
                    <button
                      type="button"
                      onClick={handleAddQuickRule}
                      disabled={!quickGuestA || !quickGuestB || quickGuestA === quickGuestB}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-stone-900 text-white text-xs font-medium disabled:opacity-40"
                    >
                      <PlusCircle className="w-3.5 h-3.5" /> Add
                    </button>
                  </div>
                </div>
              )}

              {/* P1: Natural-language rule via Bedrock (enabled when VITE_ENABLE_BEDROCK=true) */}
              {ENABLE_BEDROCK && (
                <div className="pt-2 border-t border-stone-100 space-y-2">
                  <div className="flex items-center gap-1.5 text-[11px] font-semibold text-stone-800">
                    <Wand2 className="w-3.5 h-3.5 text-purple-600" />
                    Add Rule in Plain English (Amazon Bedrock)
                  </div>
                  <textarea
                    value={nlText}
                    onChange={(e) => setNlText(e.target.value)}
                    rows={2}
                    disabled={!eventId || nlBusy}
                    placeholder='e.g. "Keep Chacha Mahendra Singh and Mama Suresh Kapoor apart, Dadi near the heater"'
                    className="w-full px-2.5 py-2 rounded-xl border border-stone-300 text-xs bg-stone-50"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={handlePreviewBedrockRule}
                      disabled={!eventId || !nlText.trim() || nlBusy}
                      className="flex-1 px-2.5 py-1.5 rounded-lg bg-purple-700 text-white text-xs font-semibold hover:bg-purple-800 disabled:opacity-40"
                    >
                      {nlBusy ? 'Parsing...' : 'Parse & Preview'}
                    </button>
                    <button
                      type="button"
                      onClick={handleQueueNlForWorkflow}
                      disabled={!eventId || !nlText.trim() || nlBusy}
                      className="px-2.5 py-1.5 rounded-lg border border-purple-300 text-purple-800 text-xs font-medium hover:bg-purple-50 disabled:opacity-40"
                      title="Queue for Step Functions ParseRulesWithBedrock state"
                    >
                      Run in SFN
                    </button>
                  </div>

                  {nlPreviewRules.length > 0 && (
                    <div className="rounded-xl bg-purple-50 border border-purple-200 p-2.5 space-y-2">
                      <div className="text-[11px] font-semibold text-purple-900">
                        Bedrock Parsed Constraints (Confirm before saving):
                      </div>
                      <pre className="text-[10px] font-mono bg-white p-2 rounded-lg border border-purple-100 overflow-x-auto">
                        {JSON.stringify(nlPreviewRules, null, 2)}
                      </pre>
                      <button
                        type="button"
                        onClick={handleConfirmBedrockRules}
                        className="w-full py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
                      >
                        Confirm &amp; Save Parsed Rules
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          </aside>

          {/* Right Stage */}
          <section className="lg:col-span-8 space-y-4">
            {/* Score Card */}
            {plan && (
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="bg-white rounded-2xl border border-emerald-200 p-3.5 shadow-sm">
                  <div className="flex items-center justify-between text-xs text-stone-500">
                    <span>Hard Violations</span>
                    <ShieldCheck className="w-4 h-4 text-emerald-600" />
                  </div>
                  <div className="mt-1 text-2xl font-bold text-emerald-700">{plan.score.hard_violations}</div>
                  <div className="text-[11px] text-emerald-600 font-medium">
                    Verified · Plan v{plan.version}
                  </div>
                </div>

                <div className="bg-white rounded-2xl border border-stone-200 p-3.5 shadow-sm">
                  <div className="flex items-center justify-between text-xs text-stone-500">
                    <span>Warm Priority</span>
                    <Flame className="w-4 h-4 text-orange-600" />
                  </div>
                  <div className="mt-1 text-2xl font-bold text-stone-900">{plan.score.warm_priority_score}%</div>
                  <div className="text-[11px] text-stone-500">Elders &amp; kids near heaters</div>
                </div>

                <div className="bg-white rounded-2xl border border-stone-200 p-3.5 shadow-sm">
                  <div className="flex items-center justify-between text-xs text-stone-500">
                    <span>Soft Satisfaction</span>
                    <HeartHandshake className="w-4 h-4 text-amber-600" />
                  </div>
                  <div className="mt-1 text-2xl font-bold text-stone-900">{plan.score.soft_satisfaction_pct}%</div>
                  <div className="text-[11px] text-stone-500">
                    {plan.solveTimeMs ? `${(plan.solveTimeMs / 1000).toFixed(1)}s (${plan.solverEngine})` : 'CP-SAT'}
                  </div>
                </div>

                <div className="bg-white rounded-2xl border border-stone-200 p-3.5 shadow-sm">
                  <div className="flex items-center justify-between text-xs text-stone-500">
                    <span>Guests Moved</span>
                    <ArrowLeftRight className="w-4 h-4 text-rose-600" />
                  </div>
                  <div className="mt-1 text-2xl font-bold text-stone-900">{plan.score.moved_count}</div>
                  <div className="text-[11px] text-stone-500">
                    {plan.version > 1 ? 'Minimal-move re-solve' : 'Initial seating plan'}
                  </div>
                </div>
              </div>
            )}

            {/* Live Workflow Tracker */}
            <RunProgressTracker run={activeRun} />

            {/* Search + Diff Controls */}
            <div className="bg-white rounded-2xl border border-stone-200 px-4 py-3 shadow-sm flex flex-wrap items-center justify-between gap-3">
              <div className="relative flex-1 min-w-[220px]">
                <Search className="w-4 h-4 text-stone-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search guest or family (e.g. Dadi, Chacha, Mama, Nana, FAM001)..."
                  className="w-full pl-9 pr-3 py-1.5 rounded-xl border border-stone-200 text-xs bg-stone-50 focus:bg-white focus:outline-none focus:border-amber-500"
                />
              </div>
              {searchQuery && (
                <span className="text-xs text-stone-600">
                  {searchMatches.guestIds.size} match(es) across {searchMatches.tableIds.size} table(s)
                </span>
              )}
              {plan && plan.diff.moved_count > 0 && (
                <label className="inline-flex items-center gap-1.5 text-xs font-medium text-rose-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={showDiffArrows}
                    onChange={(e) => setShowDiffArrows(e.target.checked)}
                  />
                  Show Move Arrows ({plan.diff.moved_count})
                </label>
              )}
            </div>

            {/* Interactive SVG Floor Plan */}
            <HallFloorPlan
              hall={hall}
              tables={tables}
              guests={guests}
              assignments={plan?.assignments || {}}
              selectedTableId={selectedTableId}
              onSelectTable={setSelectedTableId}
              highlightedTableIds={searchMatches.tableIds}
              movedDiff={plan?.diff.moved || []}
              showDiffArrows={showDiffArrows}
            />

            {/* Bottom Inspector & Diff Cards */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {/* Table Inspector */}
              <div className="bg-white rounded-2xl border border-stone-200 p-4 shadow-sm space-y-3">
                {selectedTable ? (
                  <>
                    <div className="flex items-center justify-between">
                      <div>
                        <h3 className="text-sm font-bold text-stone-900">
                          Table {selectedTable.label} ({selectedTableSeatSlots}/{selectedTable.capacity} seat slots)
                        </h3>
                        <p className="text-xs text-stone-500">
                          Warmth {selectedTable.warmth_score}/100 · Zones: {selectedTable.zones.join(', ') || 'standard'}
                        </p>
                      </div>
                    </div>

                    {selectedTableGuests.length === 0 ? (
                      <p className="text-xs text-stone-500 py-4 text-center">
                        {plan ? 'No guests assigned to this table.' : 'Generate a seating plan to view assigned guests.'}
                      </p>
                    ) : (
                      <ul className="space-y-1.5 max-h-60 overflow-y-auto pr-1">
                        {selectedTableGuests.map((g) => {
                          const isMatch = searchMatches.guestIds.has(g.id);
                          const isLateNew = g.family_id.startsWith('FAM_LATE');
                          return (
                            <li
                              key={g.id}
                              className={`p-2 rounded-xl border text-xs flex items-center justify-between gap-2 ${
                                isMatch
                                  ? 'bg-rose-50 border-rose-300'
                                  : isLateNew
                                    ? 'bg-amber-50 border-amber-300'
                                    : 'bg-stone-50 border-stone-200'
                              }`}
                            >
                              <div>
                                <div className="font-semibold text-stone-900">
                                  {g.name}{' '}
                                  <span className="font-mono text-[10px] text-stone-400">({g.id})</span>
                                </div>
                                <div className="text-[11px] text-stone-500">
                                  Family {g.family_id} · {g.side}
                                </div>
                              </div>
                              <div className="flex flex-wrap justify-end gap-1">
                                <span className="px-1.5 py-0.5 rounded bg-white border border-stone-200 text-[10px] capitalize">
                                  {g.age_band}
                                </span>
                                {g.wheelchair && (
                                  <span className="px-1.5 py-0.5 rounded bg-teal-100 text-teal-800 text-[10px] font-semibold">
                                    ♿ 2 seats
                                  </span>
                                )}
                                {g.vip && (
                                  <span className="px-1.5 py-0.5 rounded bg-yellow-100 text-yellow-800 text-[10px] font-semibold">
                                    VIP
                                  </span>
                                )}
                                {isLateNew && (
                                  <span className="px-1.5 py-0.5 rounded bg-amber-200 text-amber-900 text-[10px] font-semibold">
                                    New RSVP
                                  </span>
                                )}
                              </div>
                            </li>
                          );
                        })}
                      </ul>
                    )}
                  </>
                ) : (
                  <p className="text-xs text-stone-500">Click a table on the floor plan to inspect seated guests.</p>
                )}
              </div>

              {/* Late RSVP Diff Card */}
              <div className="bg-white rounded-2xl border border-stone-200 p-4 shadow-sm space-y-3">
                <h3 className="text-sm font-bold text-stone-900">Late RSVP Stability Diff</h3>
                {!plan || plan.version <= 1 ? (
                  <p className="text-xs text-stone-500 leading-relaxed">
                    Generate your initial plan first, then click <strong>Simulate Late RSVP Family</strong> to see how
                    CP-SAT adds the new family while moving as few already-seated guests as possible.
                  </p>
                ) : plan.diff.moved.length === 0 ? (
                  <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-900">
                    Zero existing guests had to be moved for Plan v{plan.version}!
                  </div>
                ) : (
                  <ul className="space-y-1.5 max-h-60 overflow-y-auto pr-1">
                    {plan.diff.moved.map((m) => (
                      <li
                        key={m.guest}
                        className="p-2 rounded-xl bg-rose-50/70 border border-rose-200 text-xs flex items-center justify-between"
                      >
                        <span className="font-medium text-stone-900">
                          {m.name || m.guest}{' '}
                          <span className="font-mono text-[10px] text-stone-500">({m.guest})</span>
                        </span>
                        <button
                          type="button"
                          onClick={() => setSelectedTableId(m.to)}
                          className="font-mono font-semibold text-rose-700 hover:underline"
                        >
                          {m.from} → {m.to}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </section>
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-stone-200 bg-white py-3 px-4 sm:px-6 text-xs text-stone-500">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-2">
          <span>Shaadi Seating Solver · Built for WeMakeDevs × AWS Winter Hacks 2026 (MIT License)</span>
          <div className="flex items-center gap-4">
            <button
              type="button"
              onClick={() => setShowArchModal(true)}
              className="text-amber-700 hover:underline font-medium"
            >
              View AWS Architecture Diagram
            </button>
            <a
              href="https://github.com/amansingh498/shaadi-seating-solver"
              target="_blank"
              rel="noreferrer"
              className="hover:text-stone-900 underline"
            >
              GitHub Repo
            </a>
          </div>
        </div>
      </footer>

      {/* Modals */}
      <LateRsvpModal
        open={showRsvpModal}
        onClose={() => setShowRsvpModal(false)}
        onSubmit={handleLateRsvpSubmit}
        sampleLateFamily={sampleWedding.late_rsvp_sample.guests}
        existingGuestCount={guests.length}
        submitting={solving}
      />

      <ImportGuestsModal
        open={showImportModal}
        onClose={() => setShowImportModal(false)}
        eventId={eventId}
        onImportCsv={handleImportCsv}
        onImportJson={handleImportJson}
      />

      <ArchitectureModal open={showArchModal} onClose={() => setShowArchModal(false)} />
    </div>
  );
}

export default App;
