"""shield_pipeline -- 合同风险扫描器（法律合规护盾产线 · 规则版参考实现）.

收编自《法律合规护盾产线技术白皮书》Shield Pipeline V1.0
（资产ID SHLD-PIPE-001, huodouai.com/whitepaper/shield-pipeline-whitepaper.html,
归属火斗技术 / 火斗云智AIOS 开源总仓; 白皮书实测记录 2026-10-09）。
时序沿革: 白皮书 2026-10 发布 -> 本参考实现 2026-12-09 收编建仓。

纯标准库实现。规则版非模型级: 覆盖常见显性风险条款, 语义级风险不在
本版能力内。输出仅供合同风险预扫描参考, 不构成正式法律意见。

三圈边界:
  第一圈: 正则规则引擎 + 风险分级 + 签署结论 + 结构化/文本报告(本文件)。
  第二圈: DPA 检查清单与法律意见书结构化骨架(本文件内占位, 如实标注)。
  第三圈: Web 服务线、外部模型调用、治理秩序归档(不进包)。
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional

__version__ = "0.1.0"

DISCLAIMER = "本报告由规则引擎自动生成, 仅供风险预扫描参考, 不构成正式法律意见。"

LEVEL_ORDER = {"high": 0, "medium": 1, "low": 2}
LEVEL_CN = {"high": "高", "medium": "中", "low": "低"}

VERDICT_HIGH = "修改后签署"
VERDICT_MEDIUM = "协商修改后签署"
VERDICT_OK = "可以签署"


@dataclass(frozen=True)
class Rule:
    """一条风险规则。

    pattern      : 正则; 命中即产出 Finding。
    context_any  : 缺条款检测的触发词(至少一个出现在文中)。
    required_any : 缺条款检测的必备词(全部缺席才产出 Finding)。
    两者同时给出时按缺条款检测执行, 忽略 pattern。
    """

    rule_id: str
    category: str
    level: str
    title: str
    pattern: Optional[str] = None
    context_any: tuple = ()
    required_any: tuple = ()
    suggestion: str = ""
    basis: str = ""

    def __post_init__(self) -> None:
        if self.level not in LEVEL_ORDER:
            raise ValueError("level 必须是 high/medium/low: %r" % (self.level,))
        if self.pattern is None and not (self.context_any and self.required_any):
            raise ValueError("规则须提供 pattern 或 context_any+required_any: " + self.rule_id)


# ---------------------------------------------------------------------------
# 规则库: 8 类(违约金/免责/知识产权/数据合规/保密/解除/争议解决/劳动)
# ---------------------------------------------------------------------------

RULES: List[Rule] = [
    # -- 违约金 --
    Rule(
        rule_id="P-HX-001",
        category="违约金",
        level="high",
        title="违约金不设上限",
        pattern=r"违约金[^。\n；;]{0,12}(?:不设上限|无上限|上不封顶)",
        suggestion="为违约金设置合理上限(常见为合同总额的 20%-30%), 避免敞口赔偿。",
        basis="民法典第585条: 约定的违约金过分高于造成的损失的, 可请求适当减少; 无上限条款放大争议空间。",
    ),
    Rule(
        rule_id="P-HX-002",
        category="违约金",
        level="medium",
        title="按日累计违约金",
        pattern=r"(?:按日|每日|每天)[^。\n；;]{0,15}支付违约金",
        suggestion="确认按日累计基数与上限, 并与合同总额挂钩封顶。",
        basis="按日累计若无封顶, 长期履约障碍下金额可能远超实际损失。",
    ),
    # -- 免责 --
    Rule(
        rule_id="P-MZ-001",
        category="免责",
        level="high",
        title="免责条款覆盖故意或重大过失",
        pattern=r"(?:免除|排除|豁免|不承担)[^。\n；;]{0,20}(?:故意|重大过失)",
        suggestion="删除对故意或重大过失责任的免除约定, 该类免责不发生法律效力。",
        basis="民法典第506条: 因故意或者重大过失造成对方财产损失的免责条款无效。",
    ),
    Rule(
        rule_id="P-MZ-002",
        category="免责",
        level="medium",
        title="概括性免责(不承担任何责任)",
        pattern=r"不承担[^。\n；;]{0,10}任何(?:民事)?责任",
        suggestion="将概括性免责改为列明具体情形与责任边界。",
        basis="概括性免责易被认定显失公平, 且可能覆盖法定不得免除的情形。",
    ),
    # -- 知识产权 --
    Rule(
        rule_id="P-ZS-001",
        category="知识产权",
        level="medium",
        title="知识产权归属约定模糊(共有)",
        pattern=r"知识产权[^。\n；;]{0,10}(?:共有|共同所有|归双方所有)",
        suggestion="明确共有知识产权的实施、改进与对外许可规则, 或改为单独归属+许可安排。",
        basis="共有知识产权在后续实施与维权上易产生僵局, 需事先约定行使规则。",
    ),
    Rule(
        rule_id="MISS-ZS-002",
        category="知识产权",
        level="medium",
        title="疑似缺少知识产权条款",
        context_any=("开发", "委托开发", "技术服务", "定制", "研发"),
        required_any=("知识产权", "著作权", "专利", "版权归"),
        suggestion="合同涉及开发/服务交付但未见知识产权约定, 应补充成果归属与许可条款。",
        basis="开发类合同缺失权属约定是后续争议高发点。",
    ),
    # -- 数据合规 --
    Rule(
        rule_id="P-SJ-001",
        category="数据合规",
        level="medium",
        title="个人信息对外提供",
        pattern=r"个人信息[^。\n；;]{0,20}(?:共享|提供|披露|传输)给?[^。\n；;]{0,6}(?:第三方|关联方|任何第三方|合作方)",
        suggestion="补充对外提供的合法性基础(单独同意/授权)、接收方义务与安全措施。",
        basis="个人信息保护法第23条: 向第三方提供个人信息应告知并取得单独同意。",
    ),
    Rule(
        rule_id="P-SJ-002",
        category="数据合规",
        level="medium",
        title="数据出境安排",
        pattern=r"(?:数据|个人信息)[^。\n；;]{0,15}(?:出境|跨境传输|境外(?:提供|存储)?)",
        suggestion="核实是否触发数据出境安全评估/标准合同/认证路径, 并在合同中落实。",
        basis="数据出境需满足网安法、数安法、个保法及配套出境合规路径要求。",
    ),
    # -- 保密 --
    Rule(
        rule_id="P-BM-001",
        category="保密",
        level="high",
        title="保密期限永久",
        pattern=r"保密(?:义务|期限)[^。\n；;]{0,10}(?:永久|永远|无限期|长期有效|持续有效)",
        suggestion="设置合理保密期限(一般 3-5 年, 核心商业秘密可另行约定), 避免无限期义务。",
        basis="永久保密义务与法定保护期限脱节, 显著加重义务方负担。",
    ),
    Rule(
        rule_id="MISS-BM-002",
        category="保密",
        level="medium",
        title="疑似缺少保密条款",
        context_any=("商业秘密", "技术秘密", "客户名单", "经营信息"),
        required_any=("保密", "不得泄露", "秘密保持"),
        suggestion="文中出现商业秘密/技术秘密等表述但未见保密条款, 应补充保密义务、期限与违约责任。",
        basis="提及敏感信息而缺失保密条款, 泄露后难以依约主张救济。",
    ),
    # -- 解除 --
    Rule(
        rule_id="P-JC-001",
        category="解除",
        level="high",
        title="单方任意解除且免除责任",
        pattern=r"(?:随时|任意|单方|无需[^。\n；;]{0,4}理由)[^。\n；;]{0,10}解除[^。\n；;]{0,30}(?:不承担|无需承担|免除)[^。\n；;]{0,8}(?:任何)?(?:违约)?责任",
        suggestion="删除解除方免责安排; 任意解除应配套补偿或赔偿机制。",
        basis="民法典第509条诚信履行原则; 解除自由与责任豁免叠加将架空对方合同利益。",
    ),
    Rule(
        rule_id="P-JC-002",
        category="解除",
        level="medium",
        title="单方任意解除权(未见对等安排)",
        pattern=r"(?:有权|可|得|可以)(?:随时|任意|单方)[^。\n；;]{0,6}解除",
        suggestion="确认解除权是否对等、是否附通知期与补偿安排; 不对等时争取对等或限制。",
        basis="单方任意解除权不对等时, 弱势一方缺乏履约预期保护。",
    ),
    # -- 争议解决 --
    Rule(
        rule_id="P-ZY-001",
        category="争议解决",
        level="medium",
        title="管辖偏向单一方所在地",
        pattern=r"(?:争议|纠纷)[^。\n；;]{0,20}(?:甲方|乙方)[^。\n；;]{0,6}(?:所在地|住所地)[^。\n；;]{0,6}(?:人民法院|法院|仲裁)",
        suggestion="评估管辖地是否对等; 可协商为被告所在地或合同签订地等中性连接点。",
        basis="偏向性管辖增加另一方维权成本。",
    ),
    # -- 劳动 --
    Rule(
        rule_id="P-LD-001",
        category="劳动",
        level="high",
        title="竞业限制未约定经济补偿",
        pattern=r"竞业限制[^。\n；;]{0,40}(?:不(?:支付|给予|约定)?(?:任何)?(?:经济)?补偿|无补偿|不予补偿)",
        suggestion="补充竞业限制经济补偿标准(离职后按月支付), 否则该限制对劳动者约束力存疑。",
        basis="劳动合同法第23条及司法解释: 竞业限制应约定补偿; 未约定不影响效力但用人单位仍需支付。",
    ),
    Rule(
        rule_id="P-LD-002",
        category="劳动",
        level="medium",
        title="试用期疑似超过法定上限",
        pattern=r"试用期[^。\n；;]{0,6}(?:六个月|6个月|一年|1年|十二个月|12个月)",
        suggestion="核对试用期与合同期限的法定对应关系(如三年以上合同试用期最长六个月)。",
        basis="劳动合同法第19条: 试用期上限与合同期限挂钩, 六个月为最长试用期。",
    ),
    Rule(
        rule_id="P-LD-003",
        category="劳动",
        level="high",
        title="向劳动者收取财物或扣押证件",
        pattern=r"(?:收取|扣押|要求[^。\n；;]{0,4}提供)[^。\n；;]{0,6}(?:押金|保证金|身份证(?:原件|原件?)?|财物)",
        suggestion="删除收取押金/扣押证件类条款, 该安排违法。",
        basis="劳动合同法第9条: 用人单位不得扣押证件, 不得要求提供担保或收取财物。",
    ),
]

_RULES_BY_ID: Dict[str, Rule] = {r.rule_id: r for r in RULES}


@dataclass
class Finding:
    rule_id: str
    category: str
    level: str
    title: str
    excerpt: str
    start: int
    end: int
    suggestion: str
    basis: str
    meta: Dict = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            "rule_id": self.rule_id,
            "category": self.category,
            "level": self.level,
            "title": self.title,
            "excerpt": self.excerpt,
            "start": self.start,
            "end": self.end,
            "suggestion": self.suggestion,
            "basis": self.basis,
        }


def _excerpt(text: str, start: int, end: int, width: int = 40) -> str:
    lo = max(0, start - 8)
    hi = min(len(text), end + 8)
    s = text[lo:hi].replace("\n", " ").strip()
    if lo > 0:
        s = "…" + s
    if hi < len(text):
        s = s + "…"
    if len(s) > width + 18:
        s = s[: width + 18] + "…"
    return s


def scan(text: str, rules: Optional[List[Rule]] = None) -> List[Finding]:
    """扫描文本, 返回按级别与位置排序的风险条目列表。"""
    if rules is None:
        rules = RULES
    findings: List[Finding] = []
    for rule in rules:
        if rule.pattern:
            rx = re.compile(rule.pattern)
            taken: List[tuple] = []
            for m in rx.finditer(text):
                s, e = m.span()
                if any(s < pe and e > ps for ps, pe in taken):
                    continue  # 同规则重叠去重, 保留首处
                taken.append((s, e))
                findings.append(
                    Finding(
                        rule_id=rule.rule_id,
                        category=rule.category,
                        level=rule.level,
                        title=rule.title,
                        excerpt=_excerpt(text, s, e),
                        start=s,
                        end=e,
                        suggestion=rule.suggestion,
                        basis=rule.basis,
                    )
                )
        else:
            hits = [text.find(k) for k in rule.context_any if k in text]
            hits = [h for h in hits if h >= 0]
            if not hits:
                continue
            if any(k in text for k in rule.required_any):
                continue
            pos = min(hits)
            findings.append(
                Finding(
                    rule_id=rule.rule_id,
                    category=rule.category,
                    level=rule.level,
                    title=rule.title,
                    excerpt=_excerpt(text, pos, pos + len(rule.context_any[0])),
                    start=pos,
                    end=pos + len(rule.context_any[0]),
                    suggestion=rule.suggestion,
                    basis=rule.basis,
                    meta={"absence_check": True},
                )
            )
    findings.sort(key=lambda f: (LEVEL_ORDER[f.level], f.start))
    return findings


def grade(findings: List[Finding]) -> Dict[str, int]:
    """按级别计数。"""
    out = {"high": 0, "medium": 0, "low": 0}
    for f in findings:
        out[f.level] += 1
    return out


def conclusion(findings: List[Finding]) -> Dict[str, str]:
    """签署结论: 任一高风险 -> 修改后签署; 仅中低风险 -> 协商修改后签署; 无 -> 可以签署。"""
    g = grade(findings)
    if g["high"] > 0:
        verdict, reason = VERDICT_HIGH, "存在 %d 项高风险条款, 必须修改后再签署。" % g["high"]
    elif g["medium"] > 0:
        verdict, reason = VERDICT_MEDIUM, "未见高风险, 但有 %d 项中风险条款建议协商完善。" % g["medium"]
    else:
        verdict, reason = VERDICT_OK, "规则库未命中风险条款。"
    return {"verdict": verdict, "reason": reason, "grade": g}


def report(findings: List[Finding]) -> str:
    """生成文本报告。"""
    c = conclusion(findings)
    lines = [
        "合同风险扫描报告 (shield-pipeline %s)" % __version__,
        "=" * 46,
        "风险总数: %d (高 %d / 中 %d / 低 %d)"
        % (sum(c["grade"].values()), c["grade"]["high"], c["grade"]["medium"], c["grade"]["low"]),
        "签署结论: %s -- %s" % (c["verdict"], c["reason"]),
        "-" * 46,
    ]
    if not findings:
        lines.append("未命中风险条款。")
    for i, f in enumerate(findings, 1):
        lines.append("%d. [%s] %s (%s)" % (i, LEVEL_CN[f.level], f.title, f.rule_id))
        lines.append("   类别: %s | 位置: %d" % (f.category, f.start))
        lines.append("   原文: %s" % f.excerpt)
        lines.append("   建议: %s" % f.suggestion)
        lines.append("   依据: %s" % f.basis)
    lines.append("-" * 46)
    lines.append(DISCLAIMER)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 第二圈占位: DPA 检查清单 + 法律意见书结构化骨架 (如实标注为规则版骨架)
# ---------------------------------------------------------------------------

DPA_ITEMS = (
    ("处理目的与方式", ("处理目的", "处理方式", "目的")),
    ("处理期限", ("期限", "期间", "终止后")),
    ("安全措施", ("安全措施", "加密", "访问控制", "脱敏")),
    ("泄露通知", ("泄露通知", "安全事件", "及时通知")),
    ("转委托/子处理者", ("转委托", "子处理", "分处理", "再委托")),
)


def dpa_checklist(text: str) -> List[Dict]:
    """DPA 数据协议要素检查: 逐项判断文中是否出现对应表述(占位级, 逐词匹配)。"""
    out = []
    for item, keys in DPA_ITEMS:
        present = any(k in text for k in keys)
        out.append({"item": item, "present": present})
    return out


def legal_opinion(findings: List[Finding]) -> Dict:
    """法律意见书结构化骨架(占位): 事实/焦点/建议/风险评级, 附免责声明。"""
    c = conclusion(findings)
    return {
        "facts": "共扫描命中 %d 项风险(高 %d/中 %d/低 %d)。"
        % (sum(c["grade"].values()), c["grade"]["high"], c["grade"]["medium"], c["grade"]["low"]),
        "focus": [f.title for f in findings],
        "analysis": "规则版骨架: 逐条分析需结合上下文与法条全文, 本版仅列命中条目。",
        "risk_rating": {"high": "高" if c["grade"]["high"] else ("中" if c["grade"]["medium"] else "低")},
        "suggestions": [f.suggestion for f in findings],
        "disclaimer": DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# 内置自检 (selftest): 断言核心行为, 全绿才发版
# ---------------------------------------------------------------------------

SAMPLE_RISKY = (
    "第一条 违约金不设上限, 按日支付违约金。\n"
    "第二条 乙方免除甲方故意造成的赔偿责任; 甲方不承担任何责任。\n"
    "第三条 本项目为委托开发, 交付物归甲方。\n"
    "第四条 个人信息可共享给第三方用于服务。\n"
    "第五条 乙方保密义务为永久。\n"
    "第六条 甲方可随时解除本合同且不承担违约责任。\n"
    "第七条 争议由甲方所在地法院管辖。\n"
    "第八条 员工竞业限制期间不予补偿; 公司收取押金5000元。\n"
)

SAMPLE_CLEAN = (
    "第一条 双方按约履行, 违约金上限为合同总额的20%。\n"
    "第二条 任何一方违约应承担违约责任, 因不可抗力造成的损失除外。\n"
    "第三条 交付成果的知识产权归甲方所有, 乙方保留背景知识产权。\n"
    "第四条 未经甲方书面同意, 不得向第三方提供个人信息。\n"
    "第五条 保密期限为合同终止后三年。\n"
    "第六条 任何一方经提前30日书面通知并可协商解除本合同, 违约方承担相应责任。\n"
    "第七条 争议协商不成的, 向被告所在地人民法院起诉。\n"
)


def selftest() -> int:
    """内置自检, 返回断言通过数; 任一失败抛 AssertionError。"""
    n = 0

    # 1. 高风险样例: 8 类规则逐类命中
    fs = scan(SAMPLE_RISKY)
    cats = {f.category for f in fs}
    for cat in ("违约金", "免责", "数据合规", "保密", "解除", "争议解决", "劳动"):
        assert cat in cats, "缺少类别命中: " + cat
        n += 1
    # 知识产权缺条款检测: SAMPLE_RISKY 有"委托开发"但无"知识产权"
    assert "知识产权" in cats, "缺条款检测未命中知识产权"
    n += 1

    # 2. 分级与结论
    g = grade(fs)
    assert g["high"] >= 4, "高风险计数异常: %r" % g
    c = conclusion(fs)
    assert c["verdict"] == VERDICT_HIGH, "高风险应修改后签署: %r" % c
    n += 1

    # 3. 干净样例: 零命中(含缺条款检测不误报)
    fs2 = scan(SAMPLE_CLEAN)
    assert fs2 == [], "干净样例误报: %r" % [f.rule_id for f in fs2]
    assert conclusion(fs2)["verdict"] == VERDICT_OK
    n += 1

    # 4. 逐条规则点测
    def hit(pattern: str, text: str) -> bool:
        return bool(re.search(pattern, text))

    assert hit(_RULES_BY_ID["P-HX-001"].pattern, "违约金不设上限")
    assert not hit(_RULES_BY_ID["P-HX-001"].pattern, "违约金上限为合同总额20%")
    assert hit(_RULES_BY_ID["P-MZ-001"].pattern, "免除甲方故意造成的责任")
    assert hit(_RULES_BY_ID["P-BM-001"].pattern, "保密义务为永久")
    assert not hit(_RULES_BY_ID["P-BM-001"].pattern, "保密期限为三年")
    assert hit(_RULES_BY_ID["P-JC-001"].pattern, "可随时解除本合同且不承担违约责任")
    assert not hit(_RULES_BY_ID["P-JC-001"].pattern, "可协商解除并承担违约责任")
    assert hit(_RULES_BY_ID["P-LD-001"].pattern, "竞业限制期间不予补偿")
    assert hit(_RULES_BY_ID["P-LD-003"].pattern, "公司收取押金5000元")
    assert hit(_RULES_BY_ID["P-ZY-001"].pattern, "争议由甲方所在地法院管辖")
    n += 1

    # 5. 排序: 高风险先于中风险
    levels = [f.level for f in fs]
    assert levels == sorted(levels, key=lambda x: LEVEL_ORDER[x]), "排序异常"
    n += 1

    # 6. 报告与结构化输出
    txt = report(fs)
    assert VERDICT_HIGH in txt and DISCLAIMER in txt and "P-HX-001" in txt
    d = fs[0].to_dict()
    assert d["rule_id"] == fs[0].rule_id and "excerpt" in d
    op = legal_opinion(fs)
    assert op["focus"] and op["disclaimer"] == DISCLAIMER
    dpa = dpa_checklist("本协议约定处理目的、处理期限与安全措施。")
    assert len(dpa) == 5 and dpa[0]["present"] and not dpa[3]["present"]
    n += 1

    # 7. 规则库完整性: id 唯一、8 类齐全
    ids = [r.rule_id for r in RULES]
    assert len(ids) == len(set(ids)), "规则ID重复"
    assert {r.category for r in RULES} >= {
        "违约金", "免责", "知识产权", "数据合规", "保密", "解除", "争议解决", "劳动",
    }, "8类规则不齐"
    n += 1

    return n


def main(argv: List[str]) -> int:
    if len(argv) != 2:
        print("用法: python shield_pipeline.py <合同文本路径>  (或 --selftest)", file=sys.stderr)
        return 2
    if argv[1] == "--selftest":
        print("selftest OK: %d 组断言通过" % selftest())
        return 0
    with open(argv[1], "r", encoding="utf-8") as fh:
        text = fh.read()
    print(report(scan(text)))
    return 0


def main_cli() -> int:
    """console_scripts 入口。"""
    return main(sys.argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
