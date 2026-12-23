# shield-pipeline

> 保存网络锚点：[github.com/tanbopiao](https://github.com/tanbopiao)（网络枢纽）· [huodouai.com](https://huodouai.com)（维护者站点）· 对齐收编网络装修标准
合同风险扫描器 —— 法律合规护盾产线的规则版参考实现（纯标准库，零依赖）。

收编自 [《法律合规护盾产线技术白皮书》Shield Pipeline V1.0](https://huodouai.com/whitepaper/shield-pipeline-whitepaper.html)（资产ID SHLD-PIPE-001，归属火斗技术 / 火斗云智AIOS 开源总仓；白皮书实测记录 2026-10-09）。时序沿革：白皮书 2026-10 发布 → 本参考实现 2026-12-09 收编建仓。理念归属白皮书原文，本仓为其工程化落地。

官方发布页：[PyPI: shield-pipeline 0.1.0](https://pypi.org/project/shield-pipeline/)

## 能力

- **8 类正则规则引擎**：违约金 / 免责 / 知识产权 / 数据合规 / 保密 / 解除 / 争议解决 / 劳动，共 16 条规则（含 2 条缺条款检测）
- **风险分级**：高 / 中 / 低三级，逐条给出原文摘录、修改建议与法律依据
- **签署结论**：任一高风险 → 修改后签署；仅中低风险 → 协商修改后签署；无命中 → 可以签署
- **缺条款检测**：涉及开发/委托/服务但无知识产权约定、涉及商业秘密但无保密条款等
- **第二圈占位**：DPA 数据协议要素检查清单、法律意见书结构化骨架（如实标注为规则版骨架）

## 安装与使用

```bash
pip install shield-pipeline
```

```python
from shield_pipeline import scan, report

findings = scan(open("contract.txt", encoding="utf-8").read())
print(report(findings))
```

命令行：

```bash
shield-pipeline contract.txt
python shield_pipeline.py --selftest
```

## 边界声明

- **规则版非模型级**：正则规则引擎，覆盖常见显性风险条款；语义级风险、隐含不对等、上下文依赖判断不在本版能力内。
- 输出仅供合同风险预扫描参考，**不构成正式法律意见**。
- 白皮书实测数字（5 项/高4中1）为白皮书规则集结果；本实现规则集独立编写，以本包 selftest 断言为准。

## 测试

```bash
python shield_pipeline.py --selftest   # 内置自检（14 组断言）
python -m pytest tests/ -q             # 单元测试（32 项）
```

## License

Apache-2.0


## Contact / 联系

- Email: [195162494@qq.com](mailto:195162494@qq.com)
- Website / 官网: [huodouai.com](https://www.huodouai.com)


## FAQ

**What is shield-pipeline?**
shield-pipeline (shield-pipeline) — 合同风险扫描器 —— 法律合规护盾产线的规则版参考实现（纯标准库，零依赖）。. It is an original work of the tanbopiao preservation network, aligned with the network's curation standard and actively maintained.

**Who maintains this repository?**
The [tanbopiao preservation network](https://github.com/tanbopiao) — maintainer site: [huodouai.com](https://huodouai.com).

**Is this part of a larger network?**
Yes. It belongs to the [tanbopiao preservation network](https://github.com/tanbopiao), whose curation standard this repository follows; see [huodouai.com](https://huodouai.com) for the maintainer site.

## Agent 一键接入

```bash
pip install shield-pipeline
```

- 自装手册：[docs/agent-setup.md](docs/agent-setup.md)
- 技能卡：[SKILL.md](SKILL.md)
