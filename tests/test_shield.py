"""shield-pipeline 单元测试 (pytest 套件)。"""

import pytest

import shield_pipeline as sp


@pytest.fixture(scope="module")
def risky_findings():
    return sp.scan(sp.SAMPLE_RISKY)


def test_version():
    assert sp.__version__ == "0.1.0"


def test_selftest_runs():
    assert sp.selftest() >= 7


def test_rules_count_and_categories():
    cats = {r.category for r in sp.RULES}
    assert cats == {
        "违约金", "免责", "知识产权", "数据合规", "保密", "解除", "争议解决", "劳动",
    }
    assert len(sp.RULES) >= 15


def test_risky_sample_categories(risky_findings):
    cats = {f.category for f in risky_findings}
    assert {"违约金", "免责", "知识产权", "数据合规", "保密", "解除", "争议解决", "劳动"} <= cats


def test_risky_sample_high_verdict(risky_findings):
    c = sp.conclusion(risky_findings)
    assert c["verdict"] == sp.VERDICT_HIGH
    assert c["grade"]["high"] >= 4


def test_clean_sample_zero_findings():
    assert sp.scan(sp.SAMPLE_CLEAN) == []
    assert sp.conclusion([])["verdict"] == sp.VERDICT_OK


def test_medium_only_verdict():
    text = "第三条 争议由甲方所在地法院管辖。"
    c = sp.conclusion(sp.scan(text))
    assert c["verdict"] == sp.VERDICT_MEDIUM


@pytest.mark.parametrize(
    "rule_id,text,expected",
    [
        ("P-HX-001", "违约金不设上限", True),
        ("P-HX-001", "违约金上限为合同总额的20%", False),
        ("P-HX-002", "每日支付违约金1000元", True),
        ("P-MZ-001", "免除故意造成的赔偿责任", True),
        ("P-MZ-001", "免除因不可抗力造成的损失", False),
        ("P-MZ-002", "乙方不承担任何责任", True),
        ("P-ZS-001", "知识产权归双方共有", True),
        ("P-SJ-001", "个人信息可共享给第三方", True),
        ("P-SJ-002", "数据跨境传输需合规评估", True),
        ("P-BM-001", "保密义务无限期", True),
        ("P-BM-001", "保密期限为三年", False),
        ("P-JC-001", "甲方可随时解除且不承担任何违约责任", True),
        ("P-JC-002", "乙方有权任意解除本合同", True),
        ("P-ZY-001", "争议由乙方所在地法院管辖", True),
        ("P-LD-001", "竞业限制期间无补偿", True),
        ("P-LD-002", "试用期为六个月", True),
        ("P-LD-003", "入职收取押金2000元", True),
    ],
)
def test_rule_patterns(rule_id, text, expected):
    rule = next(r for r in sp.RULES if r.rule_id == rule_id)
    assert bool(__import__("re").search(rule.pattern, text)) is expected


def test_absence_check_ip():
    text = "本项目为定制开发, 乙方按需求交付。"
    fs = sp.scan(text)
    assert any(f.rule_id == "MISS-ZS-002" for f in fs)
    text2 = "本项目为定制开发, 交付成果的知识产权归甲方。"
    assert not any(f.rule_id == "MISS-ZS-002" for f in sp.scan(text2))


def test_absence_check_confidential():
    text = "乙方在服务中可能接触甲方的商业秘密。"
    assert any(f.rule_id == "MISS-BM-002" for f in sp.scan(text))


def test_sort_order(risky_findings):
    levels = [f.level for f in risky_findings]
    assert levels == sorted(levels, key=lambda x: sp.LEVEL_ORDER[x])


def test_report_content(risky_findings):
    txt = sp.report(risky_findings)
    assert sp.VERDICT_HIGH in txt
    assert sp.DISCLAIMER in txt
    assert "风险总数" in txt


def test_finding_to_dict(risky_findings):
    d = risky_findings[0].to_dict()
    for key in ("rule_id", "category", "level", "title", "excerpt", "start", "end", "suggestion", "basis"):
        assert key in d


def test_legal_opinion_skeleton(risky_findings):
    op = sp.legal_opinion(risky_findings)
    assert op["focus"] == [f.title for f in risky_findings]
    assert op["disclaimer"] == sp.DISCLAIMER


def test_dpa_checklist():
    dpa = sp.dpa_checklist("约定处理目的、处理期限、安全措施、泄露通知与转委托规则。")
    assert len(dpa) == 5
    assert all(item["present"] for item in dpa)
    empty = sp.dpa_checklist("本协议无相关内容。")
    assert not any(item["present"] for item in empty)


def test_invalid_rule_rejected():
    with pytest.raises(ValueError):
        sp.Rule(rule_id="X", category="测试", level="bad", title="t", pattern="a")
    with pytest.raises(ValueError):
        sp.Rule(rule_id="X", category="测试", level="high", title="t")
