import React from 'react';
import { X, Server } from 'lucide-react';

interface ArchitectureModalProps {
  open: boolean;
  onClose: () => void;
}

export const ArchitectureModal: React.FC<ArchitectureModalProps> = ({ open, onClose }) => {
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-stone-900/50 backdrop-blur-xs p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="arch-modal-title"
        className="bg-white rounded-2xl border border-stone-200 shadow-xl w-full max-w-3xl overflow-hidden"
      >
        <div className="px-5 py-4 border-b border-stone-100 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Server className="w-5 h-5 text-amber-700" />
            <h3 id="arch-modal-title" className="text-base font-semibold text-stone-900">
              AWS Serverless Architecture — Shaadi Seating Solver
            </h3>
          </div>
          <button type="button" onClick={onClose} className="p-1.5 rounded-lg text-stone-500 hover:bg-stone-100">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-4 text-xs text-stone-700">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-3">
              <div className="font-semibold text-amber-900">Frontend &amp; Edge</div>
              <ul className="mt-1.5 space-y-1 list-disc pl-4">
                <li><strong>AWS Amplify Hosting</strong>: React + Vite + Tailwind interactive hall UI</li>
                <li><strong>API Gateway (HTTP API)</strong>: Throttled REST endpoints + locked CORS</li>
                <li><strong>CSV / JSON Import</strong>: Bulk guest ingestion + 400-guest sample seed</li>
              </ul>
            </div>

            <div className="rounded-xl border border-orange-200 bg-orange-50/60 p-3">
              <div className="font-semibold text-orange-900">Orchestration &amp; Solver</div>
              <ul className="mt-1.5 space-y-1 list-disc pl-4">
                <li><strong>AWS Step Functions (Standard)</strong>: Visual graph with Choice, Retry &amp; Catch</li>
                <li><strong>Validate &amp; Prechecks</strong>: Early plain-language infeasibility checks</li>
                <li><strong>Container Lambda (OR-Tools)</strong>: Python 3.12 CP-SAT solver with AddHint stability</li>
              </ul>
            </div>

            <div className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-3">
              <div className="font-semibold text-emerald-900">Verification &amp; State</div>
              <ul className="mt-1.5 space-y-1 list-disc pl-4">
                <li><strong>VerifyPlan Lambda</strong>: Independent hard-constraint verifier (0 violations gate)</li>
                <li><strong>Amazon DynamoDB</strong>: On-demand single-table design + GSI1 run lookups</li>
                <li><strong>Amazon SNS + CloudWatch</strong>: Planner email alerts &amp; solver metrics</li>
              </ul>
            </div>
          </div>

          <div className="rounded-xl bg-stone-900 text-stone-100 p-4 font-mono text-[11px] overflow-x-auto leading-relaxed">
            {`React (Amplify) -> HTTP API -> ApiLambda -> Step Functions (Standard)
   └─> ValidateInput -> [hasNlRules?] ─yes─> ParseRulesWithBedrock (Retry + Catch fallback)
                                        └─> SolveSeating (Container Lambda: OR-Tools CP-SAT)
                                        └─> VerifyPlan (Independent Verifier: hard_violations == 0)
                                        └─> SavePlan (DynamoDB PutItem) -> MarkRunSucceeded
                                        └─> NotifyPlanner (SNS Publish) -> Success
   └─> Catch (Solve/Verify/Precheck) -> InfeasibleReport (Lambda) -> FailWithReport`}
          </div>
        </div>
      </div>
    </div>
  );
};
