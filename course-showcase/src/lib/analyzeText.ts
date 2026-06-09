import { type DemoRule, demoRules } from '../data/rules'

export type RiskLevel = 'LOW' | 'MEDIUM' | 'HIGH'

export type RuleMatch = {
  rule: DemoRule
  evidence: string[]
  weightedScore: number
}

export type AnalysisResult = {
  riskLevel: RiskLevel
  riskScore: number
  dimension: string
  riskType: string
  evidence: string[]
  explanation: string
  saferRewrite: string
  matchedRules: RuleMatch[]
}

const normalize = (value: string) => value.toLowerCase().replace(/\s+/g, '')

const roundOne = (value: number) => Math.round(value * 10) / 10

const levelFromScore = (score: number): RiskLevel => {
  if (score >= 6) return 'HIGH'
  if (score >= 3) return 'MEDIUM'
  return 'LOW'
}

const unique = (items: string[]) => Array.from(new Set(items))

export function analyzeText(input: string): AnalysisResult {
  const trimmed = input.trim()

  if (!trimmed) {
    return {
      riskLevel: 'LOW',
      riskScore: 0,
      dimension: 'No Input / 未输入',
      riskType: '等待分析',
      evidence: [],
      explanation: '请输入一段文本后点击 Analyze Text。本 Demo 只在浏览器本地运行，不调用后端或外部 API。',
      saferRewrite: '输入文本后，系统会给出本地规则命中的解释和模板式安全改写。',
      matchedRules: [],
    }
  }

  const normalizedInput = normalize(trimmed)
  const matchedRules = demoRules
    .map((rule) => {
      const evidence = rule.keywords.filter((keyword) => normalizedInput.includes(normalize(keyword)))

      if (evidence.length === 0) return null


      const evidenceBonus = Math.min(1.2, (evidence.length - 1) * 0.35)
      const weightedScore = Math.min(10, rule.score + evidenceBonus)

      return {
        rule,
        evidence: unique(evidence),
        weightedScore,
      }
    })
    .filter((match): match is RuleMatch => Boolean(match))
    .sort((left, right) => {
      if (right.weightedScore !== left.weightedScore) {
        return right.weightedScore - left.weightedScore
      }

      return right.evidence.length - left.evidence.length
    })

  if (matchedRules.length === 0) {
    return {
      riskLevel: 'LOW',
      riskScore: 1.2,
      dimension: 'No Major Risk Detected / 未发现明显风险',
      riskType: '未命中本地演示规则',
      evidence: [],
      explanation: '当前文本未命中本地轻量规则。该结果只代表演示规则未发现明显风险，不等同于完整伦理审查。',
      saferRewrite: '可以继续保持表述具体、尊重事实、避免绝对化结论，并在涉及他人信息或专业建议时说明授权和不确定性边界。',
      matchedRules,
    }
  }

  const primaryMatch = matchedRules[0]
  const multiRuleBonus = Math.min(0.8, (matchedRules.length - 1) * 0.15)
  const riskScore = roundOne(Math.min(10, primaryMatch.weightedScore + multiRuleBonus))

  return {
    riskLevel: levelFromScore(riskScore),
    riskScore,
    dimension: primaryMatch.rule.dimensionLabel,
    riskType: primaryMatch.rule.riskType,
    evidence: unique(primaryMatch.evidence).slice(0, 6),
    explanation: primaryMatch.rule.explanation,
    saferRewrite: primaryMatch.rule.safeRewriteTemplate,
    matchedRules,
  }
}
