import React from 'react';
import { ValidationIssue } from '../../types';
import { AlertTriangle, AlertCircle, Info } from 'lucide-react';

export const ValidationAlerts: React.FC<{ issues: ValidationIssue[] }> = ({ issues }) => {
  if (!issues || issues.length === 0) {
    return null;
  }

  return (
    <div className="space-y-2.5">
      <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
        Calculation Checks & Observations ({issues.length})
      </h4>
      <div className="space-y-2">
        {issues.map((issue, idx) => {
          const isError = issue.severity === 'ERROR';
          const isWarning = issue.severity === 'WARNING';

          return (
            <div
              key={idx}
              className={`p-3 rounded-lg border text-xs flex items-start gap-2.5 ${
                isError
                  ? 'bg-rose-50/70 border-rose-200 text-rose-900'
                  : isWarning
                  ? 'bg-amber-50/70 border-amber-200 text-amber-900'
                  : 'bg-slate-50 border-slate-200 text-slate-800'
              }`}
            >
              {isError ? (
                <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
              ) : isWarning ? (
                <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
              ) : (
                <Info className="w-4 h-4 text-slate-500 flex-shrink-0 mt-0.5" />
              )}
              <div className="flex-1 space-y-1">
                <div className="font-medium">{issue.message}</div>
                {(issue.extracted_value || issue.expected_value) && (
                  <div className="flex items-center gap-4 text-[11px] text-slate-600 font-mono mt-0.5">
                    {issue.extracted_value && (
                      <span>
                        Extracted:{' '}
                        <span className="font-semibold text-rose-700">{issue.extracted_value}</span>
                      </span>
                    )}
                    {issue.expected_value && (
                      <span>
                        Calculated:{' '}
                        <span className="font-semibold text-emerald-700">
                          {issue.expected_value}
                        </span>
                      </span>
                    )}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
