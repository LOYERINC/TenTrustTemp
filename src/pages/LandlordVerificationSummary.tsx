import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { formatVerificationError, getLandlordSummary, LandlordSummary } from '../lib/verificationApi';

export default function LandlordVerificationSummary() {
  const { caseId = '' } = useParams<{ caseId: string }>();
  const [summary, setSummary] = useState<LandlordSummary | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;
    getLandlordSummary(caseId)
      .then(result => { if (active) setSummary(result); })
      .catch(cause => { if (active) setError(formatVerificationError(cause)); });
    return () => { active = false; };
  }, [caseId]);

  return <main className="mx-auto max-w-3xl px-5 py-10 text-slate-900">
    <Link to="/dashboard" className="text-sm font-semibold text-blue-700 underline">Back to dashboard</Link>
    <h1 className="mt-6 text-3xl font-bold">Tenant verification summary</h1>
    <p className="mt-2 text-slate-600">This summary excludes identity numbers, raw credit reports, and uploaded evidence.</p>
    {error && <p role="alert" className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-red-800">{error}</p>}
    {!summary && !error && <p role="status" className="mt-6">Loading summary…</p>}
    {summary && <section className="mt-6 space-y-6 rounded-2xl border border-slate-200 bg-white p-6">
      <div>
        <h2 className="text-xl font-semibold">{summary.tenantFirstName}</h2>
        <p className="mt-1">Assessment: <strong>{summary.overallResult === 'review' ? 'Needs review' : summary.overallResult}</strong></p>
        {summary.verifiedAt && <p className="text-sm text-slate-500">Reviewed {new Date(summary.verifiedAt).toLocaleString()}</p>}
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        {summary.checks.map(check => <div key={check.name} className="rounded-lg bg-slate-50 p-3">
          <h3 className="font-semibold">{check.name}</h3><p className="text-sm text-slate-700">{check.status}</p>
        </div>)}
      </div>
      <div><h3 className="font-semibold">Reviewer context</h3><ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
        {summary.reasons.map((reason, index) => <li key={`${index}-${reason}`}>{reason}</li>)}
      </ul></div>
    </section>}
  </main>;
}
