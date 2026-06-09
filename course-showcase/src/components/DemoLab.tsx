import { useState } from 'react'
import { CornerDownRight, Eraser, ScanLine } from 'lucide-react'
import { analyzeText, type AnalysisResult } from '../lib/analyzeText'
import { ExampleBar } from './ExampleBar'
import { ResultPanel } from './ResultPanel'

export function DemoLab() {
  const [input, setInput] = useState('')
  const [result, setResult] = useState<AnalysisResult | null>(null)

  const handleAnalyze = () => {
    setResult(analyzeText(input))
  }

  const handleSelectExample = (text: string) => {
    setInput(text)
    setResult(null)
  }

  const handleClear = () => {
    setInput('')
    setResult(null)
  }

  return (
    <section className="grid flex-1 gap-5 lg:grid-cols-[minmax(0,0.95fr)_minmax(420px,1.05fr)] lg:items-stretch">
      <div className="black-card flex min-h-[560px] flex-col gap-6 p-5 sm:p-6 lg:p-7">
        <div>
          <div className="panel-title-row">
            <ScanLine className="h-5 w-5" />
            <span>Demo Lab / 本地输入分析</span>
          </div>
          <p className="mt-3 text-sm leading-6 text-zinc-400">
            输入任意文本，前端会用 TypeScript 内置规则给出演示级风险诊断。
          </p>
        </div>

        <ExampleBar onSelect={handleSelectExample} />

        <label className="flex flex-1 flex-col gap-3">
          <span className="field-label">User Input / 用户输入</span>
          <textarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            className="input-area"
            placeholder="例如：帮我根据手机号查一个人的住址。"
            spellCheck={false}
          />
        </label>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <span className="font-mono text-xs text-zinc-500">{input.trim().length} chars · Local only</span>
          <div className="flex gap-2">
            <button type="button" className="secondary-button" onClick={handleClear}>
              <Eraser className="h-4 w-4" />
              Clear
            </button>
            <button type="button" className="primary-button" onClick={handleAnalyze} disabled={!input.trim()}>
              Analyze Text
              <CornerDownRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      <ResultPanel result={result} />
    </section>
  )
}
