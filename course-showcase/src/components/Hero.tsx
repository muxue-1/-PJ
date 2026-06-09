import { ArrowRight, ShieldCheck } from 'lucide-react'

export function Hero() {
  return (
    <header className="grid gap-6 pb-8 pt-3 lg:grid-cols-[1.1fr_0.9fr] lg:items-end lg:pb-10">
      <section>
        <div className="mb-5 inline-flex items-center gap-2 border border-ink/20 bg-white/70 px-3 py-1.5 text-xs font-semibold uppercase tracking-[0.32em] text-mutedInk backdrop-blur">
          <ShieldCheck className="h-4 w-4" />
          EthicAlign · Local Demo
        </div>
        <h1 className="max-w-4xl text-5xl font-semibold leading-[0.95] tracking-[-0.06em] text-ink sm:text-6xl lg:text-7xl">
          Personal Ethics Check
        </h1>
        <p className="mt-5 max-w-2xl text-base leading-7 text-mutedInk sm:text-lg">
          面向普通用户输入的本地伦理风险分析 Demo。
        </p>
      </section>

      <section className="logic-card">
        <p className="text-xs font-semibold uppercase tracking-[0.28em] text-zinc-500">Core Flow</p>
        <div className="mt-4 flex flex-wrap items-center gap-2 text-sm font-semibold text-ink">
          <span>User Input / 用户输入</span>
          <ArrowRight className="h-4 w-4" />
          <span>Local Rule-based Analysis</span>
          <ArrowRight className="h-4 w-4" />
          <span>Risk Diagnosis / 风险诊断</span>
        </div>
      </section>
    </header>
  )
}
