# 2026 年全球移动应用市场洞察与商业化策略分析报告

**Global Mobile App Market Intelligence Report 2026**

本报告分析应用供给、安装规模、头部集中度、商业化、用户评价和开发商组合。

> **数据来源**　Fliar Research（Fliar BI）发布的 *Google Play Apps 2026 (1.1M apps, 1K+ installs)* 公开样本。2026 年 6 月 7–8 日采集自 Google Play 美国店面，包含 **100,013** 款安装档位至少为 1,000 的应用、**19** 个原始字段和 **48** 个品类。分析范围限于该公开样本，规模指标使用安装档位下界。
>
> [发布方数据卡](https://huggingface.co/datasets/fliarbi/google-play-apps-2026) · [原始 CSV 下载](https://huggingface.co/datasets/fliarbi/google-play-apps-2026/resolve/main/google_play_apps_2026_sample.csv) · [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) · [采样说明和 SHA-256](data/data_source.md)

[阅读完整 PDF（32 页）](report/2026移动应用市场分析报告.pdf) · [指标字典](data/data_dictionary.md) · [分析代码](analysis/) · [SQL 查询](sql/) · [汇总结果](results/)

[![市场洞察报告封面](report/cover.png)](report/2026移动应用市场分析报告.pdf)

## 核心发现

| 业务问题 | 全样本观测 |
| --- | --- |
| 供给与规模是否一致 | Education 占应用数 **10.4%**、安装下界 **1.4%**。Social 的两项份额分别为 **1.4%** 和 **18.3%**；去掉各品类榜首后，Social 的规模份额降至 **4.7%**。 |
| 哪些产品占据规模 | 按安装下界排行，前 **1,001** 款约占下界合计 **77.6%**。Health & Fitness 的应用 CR4 为 **23.7%**，开发商 CR4 为 **77.2%**。 |
| 免费应用怎样商业化 | 在 **98,537** 款免费应用中，免费基础、仅广告、仅内购和混合配置分别占 **50.1% / 31.3% / 5.9% / 12.7%**。免费混合组达到百万安装档位的比例为 **21.0%**。 |
| 广告和评分有何关系 | 免费应用按品类和安装档位分层后，广告组的可见均分高 **0.177 星**；两组星级可见率分别为 **42.2%** 和 **22.6%**，评分可见性与混杂因素仍影响解释。 |
| 哪些品类值得进一步调研 | 在 2023–2025 发布组中，Simulation 和 Strategy 的 100K+ 档位占比分别为 **42.5%** 和 **41.7%**，两者同时通过应用与开发商集中度筛选。 |

![应用数占比和安装下界占比](figures/04_supply_vs_scale.png)

![近期产品规模与开发商集中度](figures/23_opportunity_matrix.png)

安装档位下界用于衡量本公开样本的观测规模。采样按开发商成簇进行，且只覆盖美国店面可发现、达到门槛的应用。评分比较、维护比较、机会筛选均为横截面的描述性分析。报告中的建议对应后续竞品调研与产品实验。

## 复现

建议使用 Python 3.11 或更高版本。Windows 优先使用本机已安装的微软雅黑，黑体可作为后备字体。其他系统可通过 `--font` 传入带简体字形、可嵌入的 TrueType 文件，例如 Noto Sans SC 的 TrueType 版本。

1. 从[数据源](data/data_source.md)下载 CSV，放在 `data/google_play_apps_2026_sample.csv` 或用 `--input` 指定路径。
2. 安装依赖，生成汇总 CSV、24 张 PNG 和 PDF。

```bash
python -m pip install -r requirements.txt
python run.py --input data/google_play_apps_2026_sample.csv --as-of 2026-06-08
```

如需输出到独立目录，追加 `--output output/2026-06`。核验入口为 `results/audit.json`，输出包含原始文件哈希、异常统计和关键分母。四份 SQLite SQL 在单次运行中执行，品类规模、商业化配置计数、应用和开发商集中度等结果与 pandas 独立交叉检查。

五份 Notebook 依次复现全量质检、市场全景、竞争、商业化和开发商组合分析，复用同一数据清洗和口径实现。使用新快照时，传入其参考日和新的输出目录，核对来源与覆盖口径，并检查报告中的解释是否仍适用。
