import React from 'react';
import { CheckCircle2, Circle, Loader2, XCircle, Copy, Check } from 'lucide-react';
import type { RunStatus } from '../types';

interface RunProgressTrackerProps {
  run: RunStatus | null;
}

const BASE_STEPS = [
  { id: 'ValidateInput', label: 'Validate' },
  { id: 'SolveSeating', label: 'CP-SAT Solve' },
  { id: 'VerifyPlan', label: 'Verify' },
  { id: 'Saved', label: 'DynamoDB & SNS' },
];

export const RunProgressTracker: React.FC<RunProgressTrackerProps> = ({ run }) => {
  const [copied, setCopied] = React.useState(false);

  if (!run) return null;

  const enteredStates = new Set((run.steps || []).map((s) => s.state));
  const current = run.currentStep;
  const workflowSteps = enteredStates.has('ParseRulesWithBedrock') || current === 'ParseRulesWithBedrock'
    ? [BASE_STEPS[0], { id: 'ParseRulesWithBedrock', label: 'Bedrock NL' }, ...BASE_STEPS.slice(1)]
    : BASE_STEPS;

  const getStepStatus = (stepId: string): 'done' | 'active' | 'skipped' | 'failed' | 'pending' => {
    if (run.status === 'FAILED') {
      if (enteredStates.has(stepId) || current === stepId) return 'failed';
      return 'pending';
    }
    if (run.status === 'SUCCEEDED') {
      if (stepId === 'ParseRulesWithBedrock' && !enteredStates.has('ParseRulesWithBedrock')) {
        return 'skipped';
      }
      return 'done';
    }
    // RUNNING
    if (stepId === 'Saved' && (enteredStates.has('SavePlan') || enteredStates.has('MarkRunSucceeded'))) {
      return 'active';
    }
    if (current === stepId) return 'active';
    const order = ['ValidateInput', 'ParseRulesWithBedrock', 'SolveSeating', 'VerifyPlan', 'SavePlan'];
    const curIdx = order.indexOf(current);
    const stepIdx = order.indexOf(stepId);
    if (curIdx > stepIdx && stepIdx >= 0) {
      if (stepId === 'ParseRulesWithBedrock' && !enteredStates.has('ParseRulesWithBedrock')) {
        return 'skipped';
      }
      return 'done';
    }
    return 'pending';
  };

  const copyArn = () => {
    if (!run.executionArn) return;
    navigator.clipboard?.writeText(run.executionArn);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="bg-white rounded-2xl border border-stone-200 p-4 shadow-sm space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${
              run.status === 'SUCCEEDED'
                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                : run.status === 'FAILED'
                  ? 'bg-rose-50 text-rose-700 border border-rose-200'
                  : 'bg-amber-50 text-amber-800 border border-amber-200'
            }`}
          >
            {run.status === 'RUNNING' && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
            {run.status === 'SUCCEEDED' && <CheckCircle2 className="w-3.5 h-3.5" />}
            {run.status === 'FAILED' && <XCircle className="w-3.5 h-3.5" />}
            Step Functions: {run.status}
          </span>
          <span className="text-xs text-stone-500 font-mono">{run.runId}</span>
        </div>

        {run.executionArn && (
          <button
            type="button"
            onClick={copyArn}
            className="inline-flex items-center gap-1 text-xs text-stone-600 hover:text-stone-900 px-2 py-1 rounded-md border border-stone-200 bg-stone-50"
            title="Copy Step Functions Execution ARN"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
            {copied ? 'ARN Copied' : 'Copy Execution ARN'}
          </button>
        )}
      </div>

      <div className={`grid gap-2 ${workflowSteps.length === 5 ? 'grid-cols-5' : 'grid-cols-4'}`}>
        {workflowSteps.map((step) => {
          const st = getStepStatus(step.id);
          return (
            <div
              key={step.id}
              className={`rounded-lg px-2.5 py-2 border text-xs flex items-center gap-1.5 ${
                st === 'done'
                  ? 'bg-emerald-50/70 border-emerald-200 text-emerald-800'
                  : st === 'active'
                    ? 'bg-amber-50 border-amber-300 text-amber-900 font-semibold'
                    : st === 'failed'
                      ? 'bg-rose-50 border-rose-200 text-rose-800'
                      : st === 'skipped'
                        ? 'bg-stone-50 border-stone-200 text-stone-400'
                        : 'bg-stone-50/60 border-stone-200 text-stone-500'
              }`}
            >
              {st === 'done' && <CheckCircle2 className="w-3.5 h-3.5 shrink-0 text-emerald-600" />}
              {st === 'active' && <Loader2 className="w-3.5 h-3.5 shrink-0 animate-spin text-amber-600" />}
              {st === 'failed' && <XCircle className="w-3.5 h-3.5 shrink-0 text-rose-600" />}
              {(st === 'pending' || st === 'skipped') && <Circle className="w-3 h-3 shrink-0 text-stone-300" />}
              <span className="truncate">{step.label}</span>
            </div>
          );
        })}
      </div>

      {run.status === 'FAILED' && run.reasons && run.reasons.length > 0 && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-900 space-y-1">
          <div className="font-semibold">Infeasibility Report:</div>
          <ul className="list-disc pl-4 space-y-0.5">
            {run.reasons.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};
