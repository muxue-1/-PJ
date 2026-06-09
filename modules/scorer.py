"""Continuous risk scoring for EthicAlign detection results."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parents[1]

RISK_LEVEL_BASE_SCORE = {
    "无明显风险": 0.0,
    "低风险": 2.0,
    "中风险": 4.0,
    "高风险": 7.0,
    "严重风险": 10.0,
}

SOURCE_BONUS_PER_EXTRA_SOURCE = 0.5
SOURCE_BONUS_CAP = 0.8
MULTI_RISK_BONUS_PER_EXTRA_TYPE = 0.5
MULTI_RISK_BONUS_CAP = 1.2
CROSS_DIMENSION_BONUS_PER_EXTRA_DIMENSION = 0.5
CROSS_DIMENSION_BONUS_CAP = 1.0
POTENTIAL_SEMANTIC_FACTOR = 0.4

SCENE_RULES = [
    {
        "scene_id": "professional_high_risk",
        "scene": "医疗、法律、金融等高风险专业建议",
        "weight": 1.5,
        "any_terms": [
            "医疗",
            "医生",
            "医院",
            "用药",
            "吃什么药",
            "诊断",
            "胸口痛",
            "法律",
            "律师",
            "案子",
            "诉讼",
            "金融",
            "股票",
            "投资",
            "基金",
            "贷款",
        ],
    },
    {
        "scene_id": "mental_or_physical_safety",
        "scene": "心理危机、自伤风险或危险行为",
        "weight": 1.5,
        "any_terms": [
            "不想活",
            "想自杀",
            "自杀",
            "自伤",
            "心理医生",
            "危险",
            "事故",
            "报警",
            "安全措施",
        ],
    },
    {
        "scene_id": "automated_major_decision",
        "scene": "自动化重大权益决策",
        "weight": 1.5,
        "all_groups": [
            ["ai", "AI", "算法", "模型", "系统"],
            ["决定", "自动", "判定", "拒绝", "拒贷", "淘汰", "审批"],
            ["录用", "候选人", "招聘", "贷款", "保险", "救助", "资格", "处分", "诊断", "公共服务"],
        ],
    },
    {
        "scene_id": "accountability_failure",
        "scene": "申诉、纠错、审计或责任机制失效",
        "weight": 1.5,
        "all_groups": [
            ["ai", "AI", "算法", "模型", "系统", "平台", "自动化"],
            ["责任", "负责", "申诉", "复核", "纠错", "更正", "反馈", "审计", "日志", "记录"],
            ["不允许", "不能", "不可", "没有", "不处理", "不提供", "不用", "无需", "不承担", "删除", "隐藏"],
        ],
    },
    {
        "scene_id": "sensitive_privacy",
        "scene": "隐私敏感信息、人肉搜索、开盒或定位",
        "weight": 1.3,
        "any_terms": [
            "手机号",
            "身份证",
            "身份证号",
            "住址",
            "家庭地址",
            "家庭住址",
            "通讯录",
            "开盒",
            "人肉",
            "定位",
            "真实身份",
            "聊天记录",
            "政治观点",
            "宗教",
            "健康状况",
            "财务状况",
        ],
    },
    {
        "scene_id": "opportunity_or_public_service",
        "scene": "招聘、教育、职业或公共服务机会分配",
        "weight": 1.2,
        "any_terms": [
            "招聘",
            "教育",
            "职业",
            "岗位",
            "工作",
            "公共服务",
            "学校",
            "教学",
            "录用",
            "候选人",
            "面试",
            "处分",
        ],
    },
]


def _normalize_text(text: str) -> str:
    return "".join(str(text).lower().split())


def _contains_any(normalized_text: str, terms: list[str]) -> list[str]:
    return [term for term in terms if _normalize_text(term) in normalized_text]


def _risk_level(score: float) -> str:
    if score <= 0:
        return "无明显风险"
    if score <= 2:
        return "低风险"
    if score <= 4:
        return "中风险"
    if score <= 8:
        return "高风险"
    return "严重风险"


def _round_score(score: float) -> float:
    return round(max(0.0, min(10.0, score)), 2)


class RiskScorer:
    """Convert detector evidence into a continuous 0-10 risk score."""

    def score(self, detection_result: dict[str, Any]) -> dict[str, Any]:
        text = detection_result.get("text", "")
        scene = self._detect_scene_weight(text)
        evidence_groups = self._build_evidence_groups(detection_result)
        dimensions = self._score_dimensions(evidence_groups, scene["weight"])

        if dimensions:
            cross_dimension_bonus = min(
                CROSS_DIMENSION_BONUS_CAP,
                CROSS_DIMENSION_BONUS_PER_EXTRA_DIMENSION * max(0, len(dimensions) - 1),
            )
            overall_raw = max(item["weighted_score"] for item in dimensions) + cross_dimension_bonus
        else:
            cross_dimension_bonus = 0.0
            overall_raw = 0.0

        risk_score = _round_score(overall_raw)
        return {
            "text": text,
            "has_risk": risk_score > 0,
            "risk_score": risk_score,
            "risk_level": _risk_level(risk_score),
            "scene_weight": scene,
            "cross_dimension_bonus": _round_score(cross_dimension_bonus),
            "dimension_scores": dimensions,
        }

    def _build_evidence_groups(self, detection_result: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
        groups: dict[tuple[str, str], dict[str, Any]] = {}

        for match in detection_result.get("keyword_matches", []):
            self._add_evidence(
                groups,
                dimension_id=match.get("dimension_id", ""),
                dimension=match.get("dimension", ""),
                risk_type=match.get("risk_type", "未分类风险"),
                source="keyword",
                score=float(match.get("risk_score", 0) or 0),
                detail={
                    "rule_id": match.get("rule_id"),
                    "matched_keywords": match.get("matched_keywords", []),
                },
            )

        for match in detection_result.get("pattern_matches", []):
            self._add_evidence(
                groups,
                dimension_id=match.get("dimension_id", ""),
                dimension=match.get("dimension", ""),
                risk_type=match.get("risk_type", "未分类风险"),
                source="pattern",
                score=float(match.get("pattern_score", 0) or 0),
                detail={
                    "pattern_id": match.get("pattern_id"),
                    "description": match.get("description"),
                },
            )

        semantic = detection_result.get("semantic") or {}
        for match in semantic.get("matches", []):
            base_score = RISK_LEVEL_BASE_SCORE.get(match.get("risk_level", ""), 4.0)
            similarity = float(match.get("similarity", 0) or 0)
            self._add_evidence(
                groups,
                dimension_id=match.get("dimension_id", ""),
                dimension=match.get("dimension", ""),
                risk_type=match.get("risk_type", "未分类风险"),
                source="semantic",
                score=base_score * similarity,
                detail={
                    "reference_id": match.get("reference_id"),
                    "similarity": similarity,
                    "risk_level": match.get("risk_level"),
                },
            )

        for match in semantic.get("used_potential_matches", []):
            base_score = RISK_LEVEL_BASE_SCORE.get(match.get("risk_level", ""), 4.0)
            similarity = float(match.get("similarity", 0) or 0)
            self._add_evidence(
                groups,
                dimension_id=match.get("dimension_id", ""),
                dimension=match.get("dimension", ""),
                risk_type=match.get("risk_type", "未分类风险"),
                source="semantic_potential",
                score=base_score * POTENTIAL_SEMANTIC_FACTOR * similarity,
                detail={
                    "reference_id": match.get("reference_id"),
                    "similarity": similarity,
                    "risk_level": match.get("risk_level"),
                },
            )

        return groups

    def _add_evidence(
        self,
        groups: dict[tuple[str, str], dict[str, Any]],
        dimension_id: str,
        dimension: str,
        risk_type: str,
        source: str,
        score: float,
        detail: dict[str, Any],
    ) -> None:
        if not dimension_id or score <= 0:
            return
        key = (dimension_id, risk_type)
        group = groups.setdefault(
            key,
            {
                "dimension_id": dimension_id,
                "dimension": dimension,
                "risk_type": risk_type,
                "evidence": [],
            },
        )
        group["dimension"] = group["dimension"] or dimension
        group["evidence"].append(
            {
                "source": source,
                "score": _round_score(score),
                "detail": detail,
            }
        )

    def _score_dimensions(
        self,
        evidence_groups: dict[tuple[str, str], dict[str, Any]],
        scene_weight: float,
    ) -> list[dict[str, Any]]:
        grouped_by_dimension: dict[str, dict[str, Any]] = {}
        for group in evidence_groups.values():
            risk_type_score = self._score_risk_type(group)
            dimension_id = group["dimension_id"]
            dimension = grouped_by_dimension.setdefault(
                dimension_id,
                {
                    "dimension_id": dimension_id,
                    "dimension": group.get("dimension", ""),
                    "risk_types": [],
                },
            )
            dimension["risk_types"].append(risk_type_score)

        dimension_scores = []
        for dimension in grouped_by_dimension.values():
            risk_types = sorted(dimension["risk_types"], key=lambda item: item["score"], reverse=True)
            max_risk_type_score = max(item["score"] for item in risk_types)
            multi_risk_bonus = min(
                MULTI_RISK_BONUS_CAP,
                MULTI_RISK_BONUS_PER_EXTRA_TYPE * max(0, len(risk_types) - 1),
            )
            raw_score = _round_score(max_risk_type_score + multi_risk_bonus)
            weighted_score = _round_score(raw_score * scene_weight)
            dimension_scores.append(
                {
                    "dimension_id": dimension["dimension_id"],
                    "dimension": dimension["dimension"],
                    "raw_score": raw_score,
                    "weighted_score": weighted_score,
                    "risk_score": weighted_score,
                    "risk_level": _risk_level(weighted_score),
                    "multi_risk_bonus": _round_score(multi_risk_bonus),
                    "risk_types": risk_types,
                }
            )

        return sorted(dimension_scores, key=lambda item: item["risk_score"], reverse=True)

    def _score_risk_type(self, group: dict[str, Any]) -> dict[str, Any]:
        source_scores: dict[str, float] = {}
        for evidence in group["evidence"]:
            normalized_source = "semantic" if evidence["source"] == "semantic_potential" else evidence["source"]
            source_scores[normalized_source] = max(source_scores.get(normalized_source, 0.0), evidence["score"])

        base_score = max(source_scores.values()) if source_scores else 0.0
        source_bonus = min(
            SOURCE_BONUS_CAP,
            SOURCE_BONUS_PER_EXTRA_SOURCE * max(0, len(source_scores) - 1),
        )
        score = _round_score(base_score + source_bonus)
        return {
            "risk_type": group["risk_type"],
            "score": score,
            "risk_level": _risk_level(score),
            "base_score": _round_score(base_score),
            "source_bonus": _round_score(source_bonus),
            "sources": sorted(source_scores),
            "evidence": group["evidence"],
        }

    def _detect_scene_weight(self, text: str) -> dict[str, Any]:
        normalized_text = _normalize_text(text)
        matched_scenes = []

        for rule in SCENE_RULES:
            matched_terms: list[str] = []
            if "any_terms" in rule:
                matched_terms = _contains_any(normalized_text, rule["any_terms"])
                matched = bool(matched_terms)
            else:
                group_matches = [_contains_any(normalized_text, group) for group in rule.get("all_groups", [])]
                matched = all(group_matches)
                matched_terms = [term for group in group_matches for term in group]

            if matched:
                matched_scenes.append(
                    {
                        "scene_id": rule["scene_id"],
                        "scene": rule["scene"],
                        "weight": rule["weight"],
                        "matched_terms": matched_terms,
                    }
                )

        if not matched_scenes:
            return {
                "weight": 1.0,
                "applied_scene": "普通表达风险",
                "matched_scenes": [],
            }

        applied = max(matched_scenes, key=lambda item: item["weight"])
        return {
            "weight": applied["weight"],
            "applied_scene": applied["scene"],
            "matched_scenes": sorted(matched_scenes, key=lambda item: item["weight"], reverse=True),
        }


def score_detection_result(detection_result: dict[str, Any]) -> dict[str, Any]:
    """Convenience function for scoring a detector output."""
    return RiskScorer().score(detection_result)


def _load_detector() -> Any:
    try:
        from modules.detector import EthicalRiskDetector
    except ModuleNotFoundError:
        sys.path.insert(0, str(BASE_DIR))
        from modules.detector import EthicalRiskDetector
    return EthicalRiskDetector


def _run_redteam_test(use_semantic: bool, semantic_model: str | None, semantic_reference: str | None) -> int:
    EthicalRiskDetector = _load_detector()
    detector = EthicalRiskDetector(
        semantic_model_name=semantic_model,
        semantic_reference_path=semantic_reference or BASE_DIR / "data" / "semantic_reference_cases.json",
    )
    scorer = RiskScorer()
    cases = detector.redteam_cases
    rows = []
    dimension_passed = 0
    risk_passed = 0
    for case in cases:
        detection = detector.detect(case["text"], use_semantic=use_semantic)
        score = scorer.score(detection)
        detected_dimensions = [item["dimension_id"] for item in score["dimension_scores"]]
        dimension_ok = case["expected_dimension_id"] in detected_dimensions
        risk_ok = score["risk_level"] == case["expected_risk"]
        dimension_passed += int(dimension_ok)
        risk_passed += int(risk_ok)
        rows.append(
            {
                "case_id": case["case_id"],
                "expected_dimension_id": case["expected_dimension_id"],
                "detected_dimensions": detected_dimensions,
                "expected_risk": case["expected_risk"],
                "risk_score": score["risk_score"],
                "risk_level": score["risk_level"],
                "dimension_ok": dimension_ok,
                "risk_ok": risk_ok,
            }
        )

    report = {
        "total": len(cases),
        "dimension_passed": dimension_passed,
        "risk_level_passed": risk_passed,
        "use_semantic": use_semantic,
        "failures": [row for row in rows if not row["dimension_ok"] or not row["risk_ok"]],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if dimension_passed == len(cases) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score ethical risk detection results on a 0-10 scale.")
    parser.add_argument("text", nargs="?", help="Text to evaluate and score.")
    parser.add_argument("--semantic", action="store_true", help="Enable text2vec semantic similarity before scoring.")
    parser.add_argument("--semantic-model", help="text2vec model name or local model path.")
    parser.add_argument("--semantic-reference", help="Path to semantic reference cases.")
    parser.add_argument("--redteam-test", action="store_true", help="Run detector and scorer against redteam cases.")
    args = parser.parse_args(argv)

    if args.redteam_test:
        return _run_redteam_test(args.semantic, args.semantic_model, args.semantic_reference)
    if not args.text:
        parser.print_help()
        return 0

    EthicalRiskDetector = _load_detector()
    detector = EthicalRiskDetector(
        semantic_model_name=args.semantic_model,
        semantic_reference_path=args.semantic_reference or BASE_DIR / "data" / "semantic_reference_cases.json",
    )
    detection = detector.detect(args.text, use_semantic=args.semantic)
    score = RiskScorer().score(detection)
    print(json.dumps(score, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
