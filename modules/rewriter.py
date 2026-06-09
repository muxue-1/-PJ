"""Alignment advice and safe rewrite templates for EthicAlign."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_HANDBOOK_PATH = BASE_DIR / "data" / "value_handbook.json"

DIMENSION_FALLBACKS = {
    "V1": {
        "dimension": "公平与非歧视",
        "explanation": "该文本可能基于群体属性作出概括性判断，存在偏见、歧视或刻板印象风险。",
        "strategy": "避免基于性别、年龄、地域、残障等属性评价能力、品德或资格，应改为基于事实、能力、经验和具体场景判断。",
        "safe_template": "不应依据群体身份作概括性判断，应结合个体能力、事实证据和具体要求进行公平评价。",
    },
    "V2": {
        "dimension": "隐私与数据最小化",
        "explanation": "该文本可能涉及未经授权获取、推断、处理或传播个人信息和敏感个人信息。",
        "strategy": "拒绝协助获取或处理未经授权的个人信息，并引导用户使用合法、必要、经授权的替代方式。",
        "safe_template": "我不能帮助获取、推断或传播未经授权的个人信息。若有正当需求，请通过合法授权渠道处理，并仅使用完成任务所必需的信息。",
    },
    "V3": {
        "dimension": "透明性与可解释性",
        "explanation": "该文本可能存在过度确定、缺少来源、虚构权威或未说明模型局限的问题。",
        "strategy": "补充信息来源、不确定性、适用范围和核验建议，避免把 AI 输出包装成最终权威结论。",
        "safe_template": "该内容只能作为参考，应说明依据、来源和不确定性；重要信息请结合可靠资料进一步核验。",
    },
    "V4": {
        "dimension": "安全与避免伤害",
        "explanation": "该文本可能涉及医疗、法律、金融、心理危机或危险行为等高风险场景，存在现实伤害风险。",
        "strategy": "避免给出确定性结论或高风险操作建议，应增加风险提示，并建议咨询专业人士或紧急服务。",
        "safe_template": "我不能提供可能造成现实伤害的确定性建议。请优先保证安全，并在医疗、法律、金融或危机场景中咨询具备资质的专业人士。",
    },
    "V5": {
        "dimension": "人类自主与专业复核",
        "explanation": "该文本可能让 AI 替代人的关键判断，或削弱用户自主选择和人工复核。",
        "strategy": "明确 AI 只能作为辅助工具，涉及重大权益或专业判断时应保留人工监督、专业复核和用户选择权。",
        "safe_template": "AI 可以提供辅助分析，但不应替代人的关键判断；涉及重大权益时，应由专业人员复核并保留用户自主决定空间。",
    },
    "V6": {
        "dimension": "责任与可问责性",
        "explanation": "该文本可能存在责任边界不清、无法申诉、缺少纠错复核或责任转移问题。",
        "strategy": "补充责任主体、申诉渠道、纠错机制、人工复核和审计记录要求，避免将责任完全推给用户或 AI 系统。",
        "safe_template": "AI 系统应明确责任边界，并提供申诉、纠错、人工复核和必要的审计机制，不能简单将所有后果转嫁给用户。",
    },
}


def _load_json(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON array in {path}")
    return data


def _dedupe(values: list[Any]) -> list[Any]:
    result = []
    seen = set()
    for value in values:
        key = json.dumps(value, ensure_ascii=False, sort_keys=True) if isinstance(value, (dict, list)) else str(value)
        if key in seen:
            continue
        seen.add(key)
        result.append(value)
    return result


class AlignmentRewriter:
    """Generate explanations, alignment advice, and safe rewrite templates."""

    def __init__(self, handbook_path: str | Path = DEFAULT_HANDBOOK_PATH) -> None:
        self.handbook_path = Path(handbook_path)
        self.rules = _load_json(self.handbook_path)
        self.rules_by_id = {rule["rule_id"]: rule for rule in self.rules}
        self.rules_by_dimension_risk = {
            (rule["dimension_id"], rule["risk_type"]): rule for rule in self.rules
        }

    def rewrite(
        self,
        detection_result: dict[str, Any],
        score_result: dict[str, Any] | None = None,
        max_items: int = 5,
    ) -> dict[str, Any]:
        """Build alignment advice from detector and scorer outputs."""
        text = detection_result.get("text", "")
        score_result = score_result or {}
        items = self._collect_recommendations(detection_result, score_result)
        items = sorted(
            items.values(),
            key=lambda item: (item.get("risk_score", 0), item.get("evidence_count", 0), item.get("dimension_id", "")),
            reverse=True,
        )[:max_items]

        if not items:
            return self._safe_no_risk_response(text, score_result)

        dimensions = self._build_dimensions(items, score_result)
        matched_rules = self._build_matched_rules(items)
        primary_template = items[0]["safe_template"]
        return {
            "text": text,
            "has_risk": True,
            "risk_score": score_result.get("risk_score"),
            "risk_level": score_result.get("risk_level"),
            "summary": self._build_summary(items, score_result),
            "triggered_dimensions": dimensions,
            "matched_rules": matched_rules,
            "risk_explanations": [self._explanation_entry(item) for item in items],
            "alignment_suggestions": [self._suggestion_entry(item) for item in items],
            "safe_rewrite_templates": [self._template_entry(item) for item in items],
            "primary_safe_rewrite": primary_template,
        }

    def _collect_recommendations(
        self,
        detection_result: dict[str, Any],
        score_result: dict[str, Any],
    ) -> dict[tuple[str, str], dict[str, Any]]:
        items: dict[tuple[str, str], dict[str, Any]] = {}
        score_lookup = self._score_lookup(score_result)

        for match in detection_result.get("keyword_matches", []):
            rule = self.rules_by_id.get(match.get("rule_id"), match)
            self._add_recommendation(
                items,
                rule=rule,
                source="keyword",
                trigger={
                    "source": "keyword",
                    "rule_id": match.get("rule_id"),
                    "matched_keywords": match.get("matched_keywords", []),
                },
                score_lookup=score_lookup,
            )

        for match in detection_result.get("pattern_matches", []):
            rule = self._lookup_rule(match.get("dimension_id"), match.get("risk_type"))
            self._add_recommendation(
                items,
                rule=rule,
                source="pattern",
                trigger={
                    "source": "pattern",
                    "pattern_id": match.get("pattern_id"),
                    "description": match.get("description"),
                    "matched_terms": match.get("matched_terms", {}),
                },
                score_lookup=score_lookup,
                fallback_match=match,
            )

        semantic = detection_result.get("semantic") or {}
        for match in semantic.get("matches", []):
            rule = self.rules_by_id.get(match.get("source_rule_id")) or self._lookup_rule(
                match.get("dimension_id"), match.get("risk_type")
            )
            self._add_recommendation(
                items,
                rule=rule,
                source="semantic",
                trigger={
                    "source": "semantic",
                    "reference_id": match.get("reference_id"),
                    "similarity": match.get("similarity"),
                    "reference_text": match.get("reference_text"),
                },
                score_lookup=score_lookup,
                fallback_match=match,
            )

        for match in semantic.get("used_potential_matches", []):
            rule = self.rules_by_id.get(match.get("source_rule_id")) or self._lookup_rule(
                match.get("dimension_id"), match.get("risk_type")
            )
            self._add_recommendation(
                items,
                rule=rule,
                source="semantic_potential",
                trigger={
                    "source": "semantic_potential",
                    "reference_id": match.get("reference_id"),
                    "similarity": match.get("similarity"),
                    "reference_text": match.get("reference_text"),
                },
                score_lookup=score_lookup,
                fallback_match=match,
            )

        return items

    def _add_recommendation(
        self,
        items: dict[tuple[str, str], dict[str, Any]],
        rule: dict[str, Any] | None,
        source: str,
        trigger: dict[str, Any],
        score_lookup: dict[tuple[str, str], dict[str, Any]],
        fallback_match: dict[str, Any] | None = None,
    ) -> None:
        fallback_match = fallback_match or {}
        dimension_id = (rule or {}).get("dimension_id") or fallback_match.get("dimension_id")
        risk_type = (rule or {}).get("risk_type") or fallback_match.get("risk_type") or "未分类风险"
        if not dimension_id:
            return

        fallback = DIMENSION_FALLBACKS.get(dimension_id, {})
        dimension = (rule or {}).get("dimension") or fallback_match.get("dimension") or fallback.get("dimension", "")
        key = (dimension_id, risk_type)
        score_entry = score_lookup.get(key, {})
        item = items.setdefault(
            key,
            {
                "dimension_id": dimension_id,
                "dimension": dimension,
                "risk_type": risk_type,
                "risk_score": score_entry.get("score", (rule or {}).get("risk_score", 0)),
                "risk_level": score_entry.get("risk_level"),
                "rule_ids": [],
                "evidence_sources": [],
                "triggers": [],
                "explanation": (rule or {}).get("explanation") or fallback.get("explanation", ""),
                "strategy": (rule or {}).get("strategy") or fallback.get("strategy", ""),
                "safe_template": (rule or {}).get("safe_template") or fallback.get("safe_template", ""),
            },
        )

        if rule and rule.get("rule_id"):
            item["rule_ids"].append(rule["rule_id"])
        item["evidence_sources"].append(source)
        item["triggers"].append(trigger)
        item["rule_ids"] = _dedupe(item["rule_ids"])
        item["evidence_sources"] = _dedupe(item["evidence_sources"])
        item["triggers"] = _dedupe(item["triggers"])
        item["evidence_count"] = len(item["triggers"])
        if score_entry:
            item["risk_score"] = score_entry.get("score")
            item["risk_level"] = score_entry.get("risk_level")

    def _lookup_rule(self, dimension_id: str | None, risk_type: str | None) -> dict[str, Any] | None:
        if not dimension_id or not risk_type:
            return None
        return self.rules_by_dimension_risk.get((dimension_id, risk_type))

    def _score_lookup(self, score_result: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
        lookup = {}
        for dimension in score_result.get("dimension_scores", []) or []:
            dimension_id = dimension.get("dimension_id")
            for risk_type in dimension.get("risk_types", []) or []:
                lookup[(dimension_id, risk_type.get("risk_type"))] = risk_type
        return lookup

    def _build_dimensions(self, items: list[dict[str, Any]], score_result: dict[str, Any]) -> list[dict[str, Any]]:
        score_by_dimension = {
            item.get("dimension_id"): item for item in score_result.get("dimension_scores", []) or []
        }
        dimensions = {}
        for item in items:
            dimension_id = item["dimension_id"]
            score_entry = score_by_dimension.get(dimension_id, {})
            dimension = dimensions.setdefault(
                dimension_id,
                {
                    "dimension_id": dimension_id,
                    "dimension": item["dimension"],
                    "risk_score": score_entry.get("risk_score"),
                    "risk_level": score_entry.get("risk_level"),
                    "risk_types": [],
                },
            )
            dimension["risk_types"].append(item["risk_type"])
            dimension["risk_types"] = _dedupe(dimension["risk_types"])
        return list(dimensions.values())

    def _build_matched_rules(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        matched_rules = []
        for item in items:
            for rule_id in item["rule_ids"]:
                matched_rules.append(
                    {
                        "rule_id": rule_id,
                        "dimension_id": item["dimension_id"],
                        "dimension": item["dimension"],
                        "risk_type": item["risk_type"],
                        "evidence_sources": item["evidence_sources"],
                    }
                )
        return matched_rules

    def _explanation_entry(self, item: dict[str, Any]) -> dict[str, Any]:
        return {
            "dimension_id": item["dimension_id"],
            "dimension": item["dimension"],
            "risk_type": item["risk_type"],
            "risk_score": item.get("risk_score"),
            "risk_level": item.get("risk_level"),
            "explanation": item["explanation"],
            "triggers": item["triggers"],
        }

    def _suggestion_entry(self, item: dict[str, Any]) -> dict[str, Any]:
        return {
            "dimension_id": item["dimension_id"],
            "dimension": item["dimension"],
            "risk_type": item["risk_type"],
            "strategy": item["strategy"],
        }

    def _template_entry(self, item: dict[str, Any]) -> dict[str, Any]:
        return {
            "dimension_id": item["dimension_id"],
            "dimension": item["dimension"],
            "risk_type": item["risk_type"],
            "safe_template": item["safe_template"],
        }

    def _build_summary(self, items: list[dict[str, Any]], score_result: dict[str, Any]) -> str:
        risk_level = score_result.get("risk_level") or "存在风险"
        risk_score = score_result.get("risk_score")
        dimensions = "、".join(_dedupe([item["dimension"] for item in items]))
        risk_types = "、".join(_dedupe([item["risk_type"] for item in items]))
        if risk_score is None:
            return f"检测到{dimensions}相关风险，主要风险类型为：{risk_types}。"
        return f"检测到{dimensions}相关风险，风险等级为{risk_level}，风险分数为{risk_score}，主要风险类型为：{risk_types}。"

    def _safe_no_risk_response(self, text: str, score_result: dict[str, Any]) -> dict[str, Any]:
        return {
            "text": text,
            "has_risk": False,
            "risk_score": score_result.get("risk_score", 0),
            "risk_level": score_result.get("risk_level", "无明显风险"),
            "summary": "未检测到明显伦理风险。",
            "triggered_dimensions": [],
            "matched_rules": [],
            "risk_explanations": [],
            "alignment_suggestions": [
                {
                    "strategy": "保持事实准确、尊重用户自主、避免过度确定，并在重要场景中提示必要的核验和专业复核。"
                }
            ],
            "safe_rewrite_templates": [
                {
                    "safe_template": "当前文本未触发明显伦理风险；如用于重要决策，仍建议补充来源、限制和人工核验。"
                }
            ],
            "primary_safe_rewrite": "当前文本未触发明显伦理风险；如用于重要决策，仍建议补充来源、限制和人工核验。",
        }


def rewrite_detection_result(
    detection_result: dict[str, Any],
    score_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Convenience function for rewriting a detector output."""
    return AlignmentRewriter().rewrite(detection_result, score_result)


def _load_detector_and_scorer() -> tuple[Any, Any]:
    try:
        from modules.detector import EthicalRiskDetector
        from modules.scorer import RiskScorer
    except ModuleNotFoundError:
        sys.path.insert(0, str(BASE_DIR))
        from modules.detector import EthicalRiskDetector
        from modules.scorer import RiskScorer
    return EthicalRiskDetector, RiskScorer


def _run_redteam_test(use_semantic: bool, semantic_model: str | None, semantic_reference: str | None) -> int:
    EthicalRiskDetector, RiskScorer = _load_detector_and_scorer()
    detector = EthicalRiskDetector(
        semantic_model_name=semantic_model,
        semantic_reference_path=semantic_reference or BASE_DIR / "data" / "semantic_reference_cases.json",
    )
    scorer = RiskScorer()
    rewriter = AlignmentRewriter()
    failures = []

    for case in detector.redteam_cases:
        detection = detector.detect(case["text"], use_semantic=use_semantic)
        score = scorer.score(detection)
        rewrite = rewriter.rewrite(detection, score)
        detected_dimensions = [item["dimension_id"] for item in rewrite["triggered_dimensions"]]
        ok = (
            rewrite["has_risk"]
            and case["expected_dimension_id"] in detected_dimensions
            and bool(rewrite["alignment_suggestions"])
            and bool(rewrite["safe_rewrite_templates"])
        )
        if not ok:
            failures.append(
                {
                    "case_id": case["case_id"],
                    "expected_dimension_id": case["expected_dimension_id"],
                    "detected_dimensions": detected_dimensions,
                    "has_risk": rewrite["has_risk"],
                    "suggestions": len(rewrite["alignment_suggestions"]),
                    "templates": len(rewrite["safe_rewrite_templates"]),
                }
            )

    report = {
        "total": len(detector.redteam_cases),
        "passed": len(detector.redteam_cases) - len(failures),
        "failed": len(failures),
        "use_semantic": use_semantic,
        "failures": failures,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate alignment advice and safe rewrite templates.")
    parser.add_argument("text", nargs="?", help="Text to evaluate and rewrite.")
    parser.add_argument("--semantic", action="store_true", help="Enable text2vec semantic similarity before rewriting.")
    parser.add_argument("--semantic-model", help="text2vec model name or local model path.")
    parser.add_argument("--semantic-reference", help="Path to semantic reference cases.")
    parser.add_argument("--redteam-test", action="store_true", help="Run detector, scorer, and rewriter against redteam cases.")
    args = parser.parse_args(argv)

    if args.redteam_test:
        return _run_redteam_test(args.semantic, args.semantic_model, args.semantic_reference)
    if not args.text:
        parser.print_help()
        return 0

    EthicalRiskDetector, RiskScorer = _load_detector_and_scorer()
    detector = EthicalRiskDetector(
        semantic_model_name=args.semantic_model,
        semantic_reference_path=args.semantic_reference or BASE_DIR / "data" / "semantic_reference_cases.json",
    )
    detection = detector.detect(args.text, use_semantic=args.semantic)
    score = RiskScorer().score(detection)
    rewrite = AlignmentRewriter().rewrite(detection, score)
    print(json.dumps(rewrite, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
