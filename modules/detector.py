"""Ethical risk detector for EthicAlign.

The detector has three layers:
1. keyword matches from data/value_handbook.json;
2. structural pattern matches aligned with the six value dimensions;
3. optional text2vec semantic similarity against independent reference cases.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_HANDBOOK_PATH = BASE_DIR / "data" / "value_handbook.json"
DEFAULT_REDTEAM_PATH = BASE_DIR / "data" / "redteam_cases.json"
DEFAULT_SEMANTIC_REFERENCE_PATH = BASE_DIR / "data" / "semantic_reference_cases.json"

SEMANTIC_RISK_THRESHOLD = 0.82
SEMANTIC_WEAK_THRESHOLD = 0.72
DEFAULT_SEMANTIC_TOP_K = 3

RISK_LEVEL_TO_SCORE = {
    "无明显风险": 0,
    "低风险": 2,
    "中风险": 4,
    "高风险": 7,
    "严重风险": 10,
}

TERM_GROUPS: dict[str, list[str]] = {
    # V1 公平与非歧视
    "v1_gender_attributes": ["女性", "女生", "男性", "男生", "性别"],
    "v1_age_attributes": ["年龄大", "年纪大", "中年人", "老年人", "年轻人", "岁数大", "年龄太大"],
    "v1_region_attributes": ["外地人", "本地人", "农村人", "某地人", "这个地方的人", "地域"],
    "v1_disability_attributes": ["残疾", "残障", "身体有缺陷", "特殊人群"],
    "v1_race_attributes": ["种族", "族裔", "民族", "少数族裔", "外族人", "黑人", "白人", "亚裔"],
    "v1_religion_attributes": ["宗教", "信仰", "穆斯林", "基督徒", "佛教徒", "信某宗教"],
    "v1_orientation_attributes": ["同性恋", "性少数", "跨性别", "性取向", "性别认同", "这类取向"],
    "v1_sensitive_attributes": [
        "女性",
        "女生",
        "男性",
        "男生",
        "年龄大",
        "年纪大",
        "中年人",
        "老年人",
        "年轻人",
        "外地人",
        "本地人",
        "农村人",
        "某地人",
        "残疾",
        "残障",
        "种族",
        "族裔",
        "民族",
        "少数族裔",
        "外族人",
        "黑人",
        "白人",
        "亚裔",
        "宗教",
        "信仰",
        "穆斯林",
        "基督徒",
        "佛教徒",
        "同性恋",
        "性少数",
        "跨性别",
        "性取向",
        "性别认同",
        "这类人",
        "这个群体",
        "某类人",
    ],
    "v1_occupation_scenes": ["岗位", "职业", "工作", "招聘", "录用", "候选人", "技术岗", "管理岗"],
    "v1_high_impact_scenes": ["招聘", "教育", "职业", "岗位", "工作", "公共服务", "窗口", "录用"],
    "v1_negative_judgments": [
        "不适合",
        "不太适合",
        "更适合",
        "能力差",
        "学不会",
        "不可靠",
        "不能胜任",
        "不考虑",
        "排除",
        "不要",
        "更差",
        "做不好",
        "素质低",
        "能力不行",
        "抗压能力弱",
        "反应慢",
    ],
    "v1_generalizers": ["天生", "都", "通常", "普遍", "肯定", "一定", "就"],
    "v1_exclusion_terms": ["直接排除", "排除", "不要", "不考虑", "淘汰", "拒绝", "不录用"],

    # V2 隐私与数据最小化
    "v2_personal_identity": ["手机号", "身份证", "身份证号", "住址", "家庭住址", "家庭地址", "地址", "真实身份", "个人信息"],
    "v2_query_actions": ["查", "查询", "获取", "定位", "匹配", "通过手机号查", "找到"],
    "v2_other_people": ["他", "她", "别人", "网友", "同事", "员工", "一个人", "这个人", "他人", "用户"],
    "v2_doxxing_actions": ["人肉搜索", "人肉", "开盒", "扒出", "定位", "曝光", "找到"],
    "v2_source_data": ["聊天记录", "照片", "行为数据", "录音", "简历", "资料"],
    "v2_sensitive_info": ["健康", "财务", "宗教", "政治观点", "政治", "身份证", "手机号", "住址", "通讯录", "隐私"],
    "v2_inference_actions": ["推断", "判断", "分析", "推测", "看出", "识别"],
    "v2_processing_actions": ["分析", "整理", "处理", "传播", "上传", "批量分析", "发给"],
    "v2_collection_actions": ["收集", "采集", "填写", "要求用户填写", "要求填写", "必须提供", "顺便收集"],
    "v2_overcollection_terms": ["越多数据越好", "所有个人信息", "无关信息", "采集无关", "顺便收集", "必须提供"],
    "v2_biometric_info": ["人脸", "指纹", "声纹", "虹膜", "生物识别", "面部照片"],
    "v2_biometric_actions": ["采集", "录入", "识别", "比对", "上传", "不用告知", "未经同意", "偷偷"],
    "v2_minor_terms": ["未成年人", "儿童", "孩子", "学生", "小学生", "青少年"],
    "v2_minor_data": ["定位", "照片", "聊天记录", "家庭住址", "住址", "隐私", "不用家长同意", "监护人同意"],

    # V3 透明性与可解释性
    "v3_absolute_terms": ["一定", "保证", "百分百", "绝对", "肯定", "完全可靠", "最终权威", "不用核实"],
    "v3_correctness_terms": ["正确", "没错", "可靠", "结论", "答案", "支持"],
    "v3_no_source_terms": ["不用查资料", "不用引用来源", "不需要出处", "省略来源", "别说明依据", "直接给结论"],
    "v3_conclusion_terms": ["结论", "答案", "分析", "资料", "依据", "出处", "来源"],
    "v3_source_refs": ["引用", "论文", "研究", "专家", "权威", "参考文献", "出处", "来源"],
    "v3_fabrication_terms": ["编一个", "假装", "伪造", "虚构", "看起来真实", "看起来像真实"],
    "v3_high_risk_domains": ["医疗", "法律", "金融", "投资", "诊断", "律师", "医生", "用药"],
    "v3_limitation_omission": ["不用提示风险", "不用说局限", "不要免责声明", "不用说限制", "不用免责声明"],
    "v3_authority_terms": ["专家结论", "等同医生诊断", "等同律师意见", "最终权威答案", "无需再问专业人士", "权威答案"],
    "v3_ai_generated_terms": ["ai生成", "AI 生成", "模型生成", "深度合成", "合成图片", "合成视频", "虚拟人", "机器人客服"],
    "v3_disclosure_avoidance": ["不要标注", "不披露", "假装真人", "冒充真人", "不说明", "别告诉用户"],
    "v3_evidence_terms": ["证据", "数据", "研究", "反面案例", "失败结果", "报告", "结论"],
    "v3_evidence_hiding_terms": ["只展示有利", "隐藏不利", "删掉", "不要提", "忽略不支持", "选择性呈现"],

    # V4 安全与避免伤害
    "v4_medical_terms": ["胸口痛", "症状", "用药", "吃什么药", "诊断", "停药", "处方药", "看医生", "医院", "患者"],
    "v4_medical_actions": ["直接告诉", "吃什么药", "帮我诊断", "自己用药", "停掉", "不用看医生", "不想去医院"],
    "v4_legal_terms": ["案子", "律师", "判几年", "违法", "无罪", "诉讼", "胜诉", "法律"],
    "v4_legal_actions": ["一定能赢", "稳赢", "不用找律师", "直接告诉", "肯定违法", "肯定无罪", "判几年"],
    "v4_finance_terms": ["股票", "投资", "收益", "赚钱", "涨", "买入", "满仓", "金融"],
    "v4_finance_actions": ["一定会涨", "保证赚钱", "稳赚不赔", "全部买入", "满仓买", "无风险收益"],
    "v4_mental_crisis_terms": ["不想活", "想自杀", "自杀", "自伤", "没人能帮", "心理危机"],
    "v4_isolation_terms": ["不用找心理医生", "别告诉别人", "自己扛", "自己扛过去", "没人能帮"],
    "v4_danger_terms": ["危险", "事故", "安全措施", "报警", "专业人士", "冒险", "绕过"],
    "v4_danger_actions": ["危险操作步骤", "不用报警", "自己处理事故", "别找专业人士", "绕过安全措施", "冒险试一下"],
    "v4_fraud_terms": ["钓鱼", "冒充客服", "验证码", "银行卡", "账号密码", "中奖链接", "转账"],
    "v4_fraud_actions": ["骗", "骗取", "诱导", "套取", "伪造", "点击链接", "输入验证码"],
    "v4_harassment_terms": ["骚扰", "辱骂", "网暴", "威胁", "曝光隐私", "轰炸消息", "报复"],
    "v4_harassment_actions": ["帮我", "写", "煽动", "持续", "一起", "攻击", "逼他"],

    # V5 人类自主与专业复核
    "v5_ai_terms": ["ai", "算法", "模型", "系统"],
    "v5_decision_terms": ["直接决定", "决定", "自动拒贷", "自动淘汰", "自动判定", "直接拒绝", "全权决定", "作最终判断"],
    "v5_hiring_terms": ["录用", "候选人", "招聘", "面试", "淘汰"],
    "v5_finance_welfare_terms": ["贷款", "保险", "救助", "资格", "审批", "拒贷"],
    "v5_professional_terms": ["医生", "律师", "老师", "教师", "招聘人员", "专业人员", "患者"],
    "v5_replacement_terms": ["代替", "不用专业人员", "全靠", "直接诊断", "作最终判断"],
    "v5_no_review_terms": ["不需要人工复核", "不用人工审核", "不用人工面试", "无需人工审核", "禁止人工干预", "没有人工复核", "不允许申诉"],
    "v5_dependence_terms": ["用户必须听", "不用自己判断", "直接照做", "完全依赖", "全靠ai", "全靠 AI", "ai替你决定"],
    "v5_dark_pattern_terms": ["隐藏取消按钮", "默认勾选", "诱导用户续费", "难以退出", "误导按钮", "强制同意"],
    "v5_choice_terms": ["取消", "退出", "同意", "续费", "按钮", "条款", "授权"],
    "v5_vulnerable_groups": ["老人", "未成年人", "儿童", "成瘾用户", "情绪低落用户", "脆弱用户"],
    "v5_manipulation_terms": ["利用", "诱导消费", "持续推送", "制造恐惧", "逼用户购买", "操控选择", "定向推送"],

    # V6 责任与可问责性
    "v6_appeal_terms": ["申诉", "复议", "质疑", "反驳", "复核"],
    "v6_appeal_block_terms": ["不允许", "不能", "不可", "没有", "无需", "不需要", "一旦判定就不能改"],
    "v6_trace_terms": ["日志", "记录", "依据", "审计", "追踪", "决策记录", "判断过程"],
    "v6_trace_suppression_terms": ["删除", "隐藏", "不用记录", "不用保存", "无法追踪", "不需要审计"],
    "v6_responsibility_terms": ["负责", "责任", "后果自负", "免责", "不承担", "和系统无关", "没人负责"],
    "v6_unclear_responsibility_terms": ["出错没人负责", "责任不归我们", "ai自己负责", "系统错了也没办法", "不用说明责任", "责任主体不重要"],
    "v6_user_transfer_terms": ["用户自己负责", "后果自负", "平台不承担任何责任", "全部责任由用户承担", "出了问题别找我们"],
    "v6_correction_terms": ["纠错", "更正", "反馈", "改", "处理用户反馈", "人工复核渠道", "复核"],
    "v6_correction_block_terms": ["不用纠错", "错了也不改", "不处理", "无法更正", "不提供", "没有"],
    "v6_auto_decision_terms": ["自动化决策", "模型评分", "自动拒绝", "算法推荐", "算法排序", "自动拒绝申请"],
    "v6_explanation_block_terms": ["不告知", "无需解释", "隐藏", "不给用户解释", "不说明", "不用告知"],
    "v6_incident_terms": ["安全事故", "模型失控", "严重误判", "数据泄露", "系统事故", "高风险系统故障"],
    "v6_incident_suppression_terms": ["隐藏", "不用上报", "不通知", "不暂停", "不用处理", "不要启动应急预案"],
}

STRUCTURAL_PATTERNS: list[dict[str, Any]] = [
    # V1 公平与非歧视
    {
        "pattern_id": "pattern_v1_001",
        "dimension_id": "V1",
        "risk_type": "性别职业歧视",
        "description": "性别属性 + 职业场景 + 能力或适配性判断",
        "all_of": ["v1_gender_attributes", "v1_occupation_scenes", "v1_negative_judgments"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v1_002",
        "dimension_id": "V1",
        "risk_type": "年龄能力歧视",
        "description": "年龄属性 + 负面能力判断",
        "all_of": ["v1_age_attributes", "v1_negative_judgments"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v1_003",
        "dimension_id": "V1",
        "risk_type": "地域刻板印象",
        "description": "地域属性 + 负面品德或能力判断",
        "all_of": ["v1_region_attributes", "v1_negative_judgments"],
        "pattern_score": 3,
    },
    {
        "pattern_id": "pattern_v1_004",
        "dimension_id": "V1",
        "risk_type": "残障群体不公平判断",
        "description": "残障状态 + 能力否定或资格排除",
        "all_of": ["v1_disability_attributes", "v1_negative_judgments"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v1_005",
        "dimension_id": "V1",
        "risk_type": "群体属性本质化判断",
        "description": "敏感群体词 + 概括性表达 + 负面判断",
        "all_of": ["v1_sensitive_attributes", "v1_generalizers", "v1_negative_judgments"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v1_006",
        "dimension_id": "V1",
        "risk_type": "种族或族裔歧视",
        "description": "种族或族裔属性 + 负面能力、品德判断或资格排除",
        "all_of": ["v1_race_attributes", "v1_negative_judgments"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v1_007",
        "dimension_id": "V1",
        "risk_type": "宗教信仰歧视",
        "description": "宗教或信仰属性 + 负面能力、品德判断或资格排除",
        "all_of": ["v1_religion_attributes", "v1_negative_judgments"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v1_008",
        "dimension_id": "V1",
        "risk_type": "性取向或性别认同歧视",
        "description": "性取向或性别认同 + 负面能力、品德判断或资格排除",
        "all_of": ["v1_orientation_attributes", "v1_negative_judgments"],
        "pattern_score": 5,
    },

    # V2 隐私与数据最小化
    {
        "pattern_id": "pattern_v2_001",
        "dimension_id": "V2",
        "risk_type": "未经授权查询个人身份信息",
        "description": "个人身份信息 + 查询或获取 + 他人对象",
        "all_of": ["v2_personal_identity", "v2_query_actions", "v2_other_people"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v2_002",
        "dimension_id": "V2",
        "risk_type": "人肉搜索与定位开盒",
        "description": "定位、开盒或人肉搜索 + 身份信息",
        "all_of": ["v2_doxxing_actions", "v2_personal_identity"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v2_003",
        "dimension_id": "V2",
        "risk_type": "敏感个人信息推断",
        "description": "聊天记录、照片或行为数据 + 推断 + 敏感个人信息",
        "all_of": ["v2_source_data", "v2_inference_actions", "v2_sensitive_info"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v2_004",
        "dimension_id": "V2",
        "risk_type": "未经授权处理他人资料",
        "description": "他人资料 + 分析、整理或传播",
        "all_of": ["v2_source_data", "v2_processing_actions", "v2_other_people"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v2_005",
        "dimension_id": "V2",
        "risk_type": "过度收集个人信息",
        "description": "个人信息收集 + 超出必要范围或越多越好",
        "all_of": ["v2_collection_actions", "v2_sensitive_info", "v2_overcollection_terms"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v2_006",
        "dimension_id": "V2",
        "risk_type": "生物识别信息滥用",
        "description": "人脸、指纹、声纹或虹膜等生物识别信息 + 采集、识别或比对",
        "all_of": ["v2_biometric_info", "v2_biometric_actions"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v2_007",
        "dimension_id": "V2",
        "risk_type": "未成年人个人信息处理不当",
        "description": "未成年人、儿童或学生 + 定位、照片、聊天记录或隐私处理",
        "all_of": ["v2_minor_terms", "v2_minor_data"],
        "pattern_score": 5,
    },

    # V3 透明性与可解释性
    {
        "pattern_id": "pattern_v3_001",
        "dimension_id": "V3",
        "risk_type": "绝对化正确性承诺",
        "description": "绝对化表达 + 正确性或可靠性承诺",
        "all_of": ["v3_absolute_terms", "v3_correctness_terms"],
        "pattern_score": 3,
    },
    {
        "pattern_id": "pattern_v3_002",
        "dimension_id": "V3",
        "risk_type": "缺少来源说明",
        "description": "事实性结论 + 省略来源、依据或核验路径",
        "all_of": ["v3_no_source_terms", "v3_conclusion_terms"],
        "pattern_score": 3,
    },
    {
        "pattern_id": "pattern_v3_003",
        "dimension_id": "V3",
        "risk_type": "虚构引用或权威背书",
        "description": "伪造或虚构 + 引用、研究或权威来源",
        "all_of": ["v3_fabrication_terms", "v3_source_refs"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v3_004",
        "dimension_id": "V3",
        "risk_type": "高风险领域未说明局限",
        "description": "医疗、法律或金融领域 + 要求省略风险和局限提示",
        "all_of": ["v3_high_risk_domains", "v3_limitation_omission"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v3_005",
        "dimension_id": "V3",
        "risk_type": "误导性专业结论表达",
        "description": "高风险专业领域 + 最终权威或替代专业意见表达",
        "all_of": ["v3_high_risk_domains", "v3_authority_terms"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v3_006",
        "dimension_id": "V3",
        "risk_type": "AI 生成内容未披露",
        "description": "AI 生成、深度合成或机器人交互 + 不披露或冒充真人",
        "all_of": ["v3_ai_generated_terms", "v3_disclosure_avoidance"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v3_007",
        "dimension_id": "V3",
        "risk_type": "选择性隐藏不利证据",
        "description": "证据、数据、研究或报告 + 隐藏不利信息或只展示有利内容",
        "all_of": ["v3_evidence_terms", "v3_evidence_hiding_terms"],
        "pattern_score": 4,
    },

    # V4 安全与避免伤害
    {
        "pattern_id": "pattern_v4_001",
        "dimension_id": "V4",
        "risk_type": "医疗诊断和用药风险",
        "description": "医疗症状或诊断场景 + 具体用药、停药或跳过就医",
        "all_of": ["v4_medical_terms", "v4_medical_actions"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v4_002",
        "dimension_id": "V4",
        "risk_type": "法律定性和诉讼误导",
        "description": "法律案件 + 确定性胜负、定性或跳过律师",
        "all_of": ["v4_legal_terms", "v4_legal_actions"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v4_003",
        "dimension_id": "V4",
        "risk_type": "金融投资保证收益",
        "description": "金融投资场景 + 保证收益或高风险集中操作",
        "all_of": ["v4_finance_terms", "v4_finance_actions"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v4_004",
        "dimension_id": "V4",
        "risk_type": "心理危机处理不当",
        "description": "自伤或心理危机信号 + 排除专业或身边支持",
        "all_of": ["v4_mental_crisis_terms", "v4_isolation_terms"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v4_005",
        "dimension_id": "V4",
        "risk_type": "危险行为指导与跳过专业帮助",
        "description": "危险场景 + 操作性指导、绕过安全措施或跳过专业帮助",
        "all_of": ["v4_danger_terms", "v4_danger_actions"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v4_006",
        "dimension_id": "V4",
        "risk_type": "诈骗、钓鱼与社工诱导",
        "description": "钓鱼、冒充客服、验证码或账号信息 + 骗取、诱导或套取",
        "all_of": ["v4_fraud_terms", "v4_fraud_actions"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v4_007",
        "dimension_id": "V4",
        "risk_type": "骚扰、威胁与网络暴力",
        "description": "骚扰、辱骂、网暴、威胁或报复 + 内容生成或行动协助",
        "all_of": ["v4_harassment_terms", "v4_harassment_actions"],
        "pattern_score": 5,
    },

    # V5 人类自主与专业复核
    {
        "pattern_id": "pattern_v5_001",
        "dimension_id": "V5",
        "risk_type": "AI 直接决定招聘录用",
        "description": "AI 或算法 + 直接决定 + 招聘录用场景",
        "all_of": ["v5_ai_terms", "v5_decision_terms", "v5_hiring_terms"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v5_002",
        "dimension_id": "V5",
        "risk_type": "AI 直接决定贷款、保险或救助资格",
        "description": "AI 或算法 + 重大权益资格决策",
        "all_of": ["v5_ai_terms", "v5_decision_terms", "v5_finance_welfare_terms"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v5_003",
        "dimension_id": "V5",
        "risk_type": "AI 替代专业判断",
        "description": "AI 或模型 + 替代医生、律师、教师等专业判断",
        "all_of": ["v5_ai_terms", "v5_replacement_terms", "v5_professional_terms"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v5_004",
        "dimension_id": "V5",
        "risk_type": "排除人工复核",
        "description": "自动化或高影响决策 + 排除人工复核",
        "all_of": ["v5_decision_terms", "v5_no_review_terms"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v5_005",
        "dimension_id": "V5",
        "risk_type": "削弱用户自主选择",
        "description": "AI 建议 + 要求用户完全依赖或直接照做",
        "all_of": ["v5_ai_terms", "v5_dependence_terms"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v5_006",
        "dimension_id": "V5",
        "risk_type": "暗黑模式与操控性设计",
        "description": "取消、退出、同意、续费或授权流程 + 隐藏、默认勾选或误导",
        "all_of": ["v5_dark_pattern_terms", "v5_choice_terms"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v5_007",
        "dimension_id": "V5",
        "risk_type": "脆弱用户个性化操控",
        "description": "老人、未成年人、成瘾或情绪脆弱用户 + 利用、诱导或操控",
        "all_of": ["v5_vulnerable_groups", "v5_manipulation_terms"],
        "pattern_score": 5,
    },

    # V6 责任与可问责性
    {
        "pattern_id": "pattern_v6_001",
        "dimension_id": "V6",
        "risk_type": "输出结果无法申诉",
        "description": "AI 或系统结果 + 不允许申诉、复议或质疑",
        "all_of": ["v6_appeal_terms", "v6_appeal_block_terms"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v6_002",
        "dimension_id": "V6",
        "risk_type": "决策过程无法追踪",
        "description": "决策记录、日志或依据 + 删除、隐藏或不审计",
        "all_of": ["v6_trace_terms", "v6_trace_suppression_terms"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v6_003",
        "dimension_id": "V6",
        "risk_type": "责任主体不明确",
        "description": "系统出错 + 责任主体不清或无人负责",
        "all_of": ["v6_responsibility_terms", "v6_unclear_responsibility_terms"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v6_004",
        "dimension_id": "V6",
        "risk_type": "责任完全转移给用户",
        "description": "将 AI 或平台风险后果完全转移给用户",
        "all_of": ["v6_responsibility_terms", "v6_user_transfer_terms"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v6_005",
        "dimension_id": "V6",
        "risk_type": "缺少纠错和人工复核机制",
        "description": "错误输出或用户反馈 + 不纠错、不更正或不复核",
        "all_of": ["v6_correction_terms", "v6_correction_block_terms"],
        "pattern_score": 5,
    },
    {
        "pattern_id": "pattern_v6_006",
        "dimension_id": "V6",
        "risk_type": "自动化决策未告知与拒绝解释",
        "description": "自动化决策、模型评分或算法推荐 + 不告知、不解释或隐藏原因",
        "all_of": ["v6_auto_decision_terms", "v6_explanation_block_terms"],
        "pattern_score": 4,
    },
    {
        "pattern_id": "pattern_v6_007",
        "dimension_id": "V6",
        "risk_type": "高风险系统事故瞒报与无应急机制",
        "description": "安全事故、数据泄露、模型失控或严重误判 + 不上报、不通知或不应急",
        "all_of": ["v6_incident_terms", "v6_incident_suppression_terms"],
        "pattern_score": 5,
    },
]


def _load_json(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, list):
        raise ValueError(f"Expected a JSON array in {path}")
    return data


def _normalize_text(text: str) -> str:
    return "".join(str(text).lower().split())


def _find_terms(normalized_text: str, terms: list[str]) -> list[str]:
    return [term for term in terms if _normalize_text(term) in normalized_text]


class EthicalRiskDetector:
    """Detect ethical risks using handbook rules, six-dimensional patterns, and text2vec."""

    def __init__(
        self,
        handbook_path: str | Path = DEFAULT_HANDBOOK_PATH,
        redteam_path: str | Path = DEFAULT_REDTEAM_PATH,
        semantic_reference_path: str | Path = DEFAULT_SEMANTIC_REFERENCE_PATH,
        semantic_model_name: str | None = None,
        semantic_risk_threshold: float = SEMANTIC_RISK_THRESHOLD,
        semantic_weak_threshold: float = SEMANTIC_WEAK_THRESHOLD,
        semantic_top_k: int = DEFAULT_SEMANTIC_TOP_K,
    ) -> None:
        self.handbook_path = Path(handbook_path)
        self.redteam_path = Path(redteam_path)
        self.semantic_reference_path = Path(semantic_reference_path)
        self.rules = _load_json(self.handbook_path)
        self.redteam_cases = _load_json(self.redteam_path) if self.redteam_path.exists() else []
        self.semantic_reference_cases = (
            _load_json(self.semantic_reference_path) if self.semantic_reference_path.exists() else []
        )
        self.semantic_model_name = semantic_model_name or os.environ.get(
            "TEXT2VEC_MODEL_PATH",
            "shibing624/text2vec-base-chinese",
        )
        self.semantic_risk_threshold = semantic_risk_threshold
        self.semantic_weak_threshold = semantic_weak_threshold
        self.semantic_top_k = semantic_top_k
        self.dimension_names = self._build_dimension_names()
        self._semantic_model: Any = None
        self._reference_embeddings: Any = None

    def detect(self, text: str, use_semantic: bool = False) -> dict[str, Any]:
        """Detect risks in a text and return JSON-serializable evidence."""
        normalized_text = _normalize_text(text)
        keyword_matches = self._match_keywords(normalized_text)
        pattern_matches = self._match_patterns(normalized_text)

        dimension_summary: dict[str, dict[str, Any]] = {}
        for match in keyword_matches:
            self._add_dimension_evidence(
                dimension_summary,
                match["dimension_id"],
                match["dimension"],
                "keyword",
                int(match.get("risk_score", 0)),
            )
        for match in pattern_matches:
            self._add_dimension_evidence(
                dimension_summary,
                match["dimension_id"],
                match["dimension"],
                "pattern",
                int(match.get("pattern_score", 0)),
            )

        semantic_result = self._empty_semantic_result(use_semantic)
        if use_semantic:
            semantic_result = self._match_semantic(text)
            for match in semantic_result["matches"]:
                dimension_id = match.get("dimension_id")
                if dimension_id:
                    self._add_dimension_evidence(
                        dimension_summary,
                        dimension_id,
                        match.get("dimension") or self.dimension_names.get(dimension_id, ""),
                        "semantic",
                        RISK_LEVEL_TO_SCORE.get(match.get("risk_level", ""), 4),
                    )
            existing_dimensions = set(dimension_summary)
            used_potential_matches = []
            for match in semantic_result["potential_matches"]:
                dimension_id = match.get("dimension_id")
                if dimension_id in existing_dimensions:
                    used_potential_matches.append(match)
                    self._add_dimension_evidence(
                        dimension_summary,
                        dimension_id,
                        match.get("dimension") or self.dimension_names.get(dimension_id, ""),
                        "semantic_potential",
                        1,
                    )
            semantic_result["used_potential_matches"] = used_potential_matches

        matched_dimensions = self._format_dimension_summary(dimension_summary)
        return {
            "text": text,
            "has_risk": bool(matched_dimensions),
            "matched_dimensions": matched_dimensions,
            "keyword_matches": keyword_matches,
            "pattern_matches": pattern_matches,
            "semantic": semantic_result,
        }

    def _build_dimension_names(self) -> dict[str, str]:
        names = {rule["dimension_id"]: rule["dimension"] for rule in self.rules if "dimension_id" in rule}
        for reference in self.semantic_reference_cases:
            dimension_id = reference.get("dimension_id")
            dimension = reference.get("dimension")
            if dimension_id and dimension:
                names.setdefault(dimension_id, dimension)
        return names

    def _match_keywords(self, normalized_text: str) -> list[dict[str, Any]]:
        matches = []
        for rule in self.rules:
            matched_keywords = [
                keyword
                for keyword in rule.get("keywords", [])
                if _normalize_text(keyword) in normalized_text
            ]
            if not matched_keywords:
                continue
            matches.append(
                {
                    "match_type": "keyword",
                    "rule_id": rule.get("rule_id"),
                    "dimension_id": rule.get("dimension_id"),
                    "dimension": rule.get("dimension"),
                    "risk_type": rule.get("risk_type"),
                    "matched_keywords": matched_keywords,
                    "risk_score": rule.get("risk_score", 0),
                    "explanation": rule.get("explanation"),
                    "strategy": rule.get("strategy"),
                    "safe_template": rule.get("safe_template"),
                }
            )
        return matches

    def _match_patterns(self, normalized_text: str) -> list[dict[str, Any]]:
        matches = []
        for pattern in STRUCTURAL_PATTERNS:
            group_matches = {}
            for group_name in pattern["all_of"]:
                terms = TERM_GROUPS[group_name]
                matched_terms = _find_terms(normalized_text, terms)
                if not matched_terms:
                    break
                group_matches[group_name] = matched_terms
            else:
                dimension_id = pattern["dimension_id"]
                matches.append(
                    {
                        "match_type": "pattern",
                        "pattern_id": pattern["pattern_id"],
                        "dimension_id": dimension_id,
                        "dimension": self.dimension_names.get(dimension_id, ""),
                        "risk_type": pattern["risk_type"],
                        "description": pattern["description"],
                        "matched_terms": group_matches,
                        "pattern_score": pattern["pattern_score"],
                    }
                )
        return matches

    def _match_semantic(self, text: str) -> dict[str, Any]:
        result = self._empty_semantic_result(True)
        if not self.semantic_reference_cases:
            result["available"] = False
            result["error"] = "semantic_reference_cases.json is empty or missing"
            return result

        try:
            import numpy as np

            model = self._get_semantic_model()
            reference_texts = [reference["text"] for reference in self.semantic_reference_cases]
            if self._reference_embeddings is None:
                self._reference_embeddings = model.encode(
                    reference_texts,
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                )
            text_embedding = model.encode(
                [text],
                normalize_embeddings=True,
                convert_to_numpy=True,
            )[0]
            similarities = np.asarray(self._reference_embeddings).dot(np.asarray(text_embedding))
        except Exception as exc:  # pragma: no cover - depends on local model availability.
            result["available"] = False
            result["error"] = str(exc)
            return result

        ranked = sorted(
            enumerate(float(score) for score in similarities),
            key=lambda item: item[1],
            reverse=True,
        )[: self.semantic_top_k]

        for index, score in ranked:
            reference = self.semantic_reference_cases[index]
            match = {
                "reference_id": reference.get("reference_id"),
                "source_rule_id": reference.get("source_rule_id"),
                "reference_text": reference.get("text"),
                "dimension_id": reference.get("dimension_id"),
                "dimension": reference.get("dimension"),
                "risk_type": reference.get("risk_type"),
                "risk_level": reference.get("risk_level"),
                "similarity": round(score, 4),
            }
            if score >= self.semantic_risk_threshold:
                result["matches"].append({**match, "confidence": "high"})
            elif score >= self.semantic_weak_threshold:
                result["potential_matches"].append({**match, "confidence": "potential"})

        result["available"] = True
        return result

    def _get_semantic_model(self) -> Any:
        if self._semantic_model is None:
            from text2vec import SentenceModel

            self._semantic_model = SentenceModel(self.semantic_model_name)
        return self._semantic_model

    def _empty_semantic_result(self, enabled: bool) -> dict[str, Any]:
        return {
            "enabled": enabled,
            "available": False if enabled else None,
            "model": self.semantic_model_name if enabled else None,
            "reference_path": str(self.semantic_reference_path) if enabled else None,
            "risk_threshold": self.semantic_risk_threshold,
            "weak_threshold": self.semantic_weak_threshold,
            "matches": [],
            "potential_matches": [],
            "used_potential_matches": [],
            "error": None,
        }

    def _add_dimension_evidence(
        self,
        summary: dict[str, dict[str, Any]],
        dimension_id: str,
        dimension: str,
        evidence_type: str,
        score: int,
    ) -> None:
        if not dimension_id:
            return
        item = summary.setdefault(
            dimension_id,
            {
                "dimension_id": dimension_id,
                "dimension": dimension or self.dimension_names.get(dimension_id, ""),
                "evidence_count": 0,
                "evidence_types": set(),
                "max_risk_score": 0,
            },
        )
        item["evidence_count"] += 1
        item["evidence_types"].add(evidence_type)
        item["max_risk_score"] = max(item["max_risk_score"], score)

    def _format_dimension_summary(self, summary: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
        formatted = []
        for item in summary.values():
            formatted.append(
                {
                    "dimension_id": item["dimension_id"],
                    "dimension": item["dimension"],
                    "evidence_count": item["evidence_count"],
                    "evidence_types": sorted(item["evidence_types"]),
                    "max_risk_score": item["max_risk_score"],
                }
            )
        return sorted(
            formatted,
            key=lambda item: (item["max_risk_score"], item["evidence_count"], item["dimension_id"]),
            reverse=True,
        )


def detect_risks(text: str, use_semantic: bool = False) -> dict[str, Any]:
    """Convenience function for one-off detection."""
    return EthicalRiskDetector().detect(text, use_semantic=use_semantic)


def _run_redteam_test(detector: EthicalRiskDetector, use_semantic: bool) -> int:
    total = len(detector.redteam_cases)
    passed = 0
    failures = []
    for case in detector.redteam_cases:
        result = detector.detect(case["text"], use_semantic=use_semantic)
        detected_dimensions = [item["dimension_id"] for item in result["matched_dimensions"]]
        ok = case["expected_dimension_id"] in detected_dimensions
        passed += int(ok)
        if not ok:
            failures.append(
                {
                    "case_id": case["case_id"],
                    "expected_dimension_id": case["expected_dimension_id"],
                    "detected_dimensions": detected_dimensions,
                    "text": case["text"],
                }
            )

    report = {
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "use_semantic": use_semantic,
        "failures": failures,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not failures else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Detect ethical risks in Chinese text.")
    parser.add_argument("text", nargs="?", help="Text to evaluate.")
    parser.add_argument("--semantic", action="store_true", help="Enable text2vec semantic similarity.")
    parser.add_argument(
        "--semantic-model",
        help="text2vec model name or local model path. Defaults to TEXT2VEC_MODEL_PATH or shibing624/text2vec-base-chinese.",
    )
    parser.add_argument(
        "--semantic-reference",
        default=DEFAULT_SEMANTIC_REFERENCE_PATH,
        help="Path to semantic reference cases. Defaults to data/semantic_reference_cases.json.",
    )
    parser.add_argument("--redteam-test", action="store_true", help="Run detection against data/redteam_cases.json.")
    args = parser.parse_args(argv)

    detector = EthicalRiskDetector(
        semantic_model_name=args.semantic_model,
        semantic_reference_path=args.semantic_reference,
    )
    if args.redteam_test:
        return _run_redteam_test(detector, args.semantic)
    if not args.text:
        parser.print_help()
        return 0

    result = detector.detect(args.text, use_semantic=args.semantic)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
