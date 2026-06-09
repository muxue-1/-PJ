import { AlertCircle, FileText, Fingerprint, Gauge, PenLine, ShieldCheck } from 'lucide-react'
import type { AnalysisResult, RiskLevel } from '../lib/analyzeText'

type ResultPanelProps = {
  result: AnalysisResult | null
}

const levelClass: Record<RiskLevel, string> = {
  LOW: 'risk-low',
  MEDIUM: 'risk-medium',
  HIGH: 'risk-high',
}

function scoreWidth(score: number) {
  return `${Math.max(0, Math.min(100, score * 10))}%`
}

export function ResultPanel({ result }: ResultPanelProps) {
  if (!result) {
    return (
      <aside className="result-card min-h-[560px] justify-between">
        <div>
          <div className="panel-title-row">
            <Gauge className="h-5 w-5" />
            <span>Risk Diagnosis / 风险诊断</span>
          </div>
          <div className="idle-state mt-10">
            <ShieldCheck className="h-12 w-12" />
            <h2>Waiting for Analysis</h2>
            <p>输入文本后点击 Analyze Text。样例按钮只会填入输入框，不会自动生成结果。</p>
          </div>
        </div>
        <div className="micro-grid" aria-hidden="true" />
      </aside>
    )
  }

  return (
    <aside className="result-card min-h-[560px]">
      <div className="panel-title-row">
        <Gauge className="h-5 w-5" />
        <span>Risk Diagnosis / 风险诊断</span>
      </div>

      <section className="mt-7 rounded-[1.6rem] border border-white/10 bg-white/[0.04] p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="field-label">Risk Level</p>
            <div className="mt-2 flex items-center gap-3">
              <span className={`risk-badge ${levelClass[result.riskLevel]}`}>{result.riskLevel}</span>
              <span className="font-mono text-sm text-zinc-400">{result.riskScore.toFixed(1)} / 10</span>
            </div>
          </div>
          <div className="score-dial" aria-label={`Risk score ${result.riskScore.toFixed(1)} out of 10`}>
            <span>{result.riskScore.toFixed(1)}</span>
          </div>
        </div>
        <div className="risk-meter mt-5">
          <div className={`risk-meter-fill ${levelClass[result.riskLevel]}`} style={{ width: scoreWidth(result.riskScore) }} />
        </div>
      </section>

      <section className="result-section">
        <div className="field-heading">
          <Fingerprint className="h-4 w-4" />
          <span>Dimension</span>
        </div>
        <p className="mt-2 text-sm leading-6 text-zinc-100">{result.dimension}</p>
        <p className="mt-1 text-xs text-zinc-500">{result.riskType}</p>
      </section>

      <section className="result-section">
        <div className="field-heading">
          <AlertCircle className="h-4 w-4" />
          <span>Evidence Trace / 证据线索</span>
        </div>
        {result.evidence.length > 0 ? (
          <div className="mt-3 flex flex-wrap gap-2">
            {result.evidence.map((item) => (
              <span key={item} className="evidence-chip">{item}</span>
            ))}
          </div>
        ) : (
          <p className="mt-2 text-sm text-zinc-400">No local evidence matched.</p>
        )}
      </section>

      <section className="result-section">
        <div className="field-heading">
          <FileText className="h-4 w-4" />
          <span>Explanation</span>
        </div>
        <p className="mt-2 text-sm leading-6 text-zinc-300">{result.explanation}</p>
      </section>

      <section className="result-section border-b-0 pb-0">
        <div className="field-heading">
          <PenLine className="h-4 w-4" />
          <span>Safer Rewrite / 安全改写</span>
        </div>
        <p className="mt-3 rounded-2xl border border-white/10 bg-white/[0.06] p-4 text-sm leading-7 text-zinc-100">
          {result.saferRewrite}
        </p>
      </section>
    </aside>
  )
}
