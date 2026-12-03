# 数据来源

| 项目 | 2026 年 6 月版本 |
| --- | --- |
| 发布方 | Fliar Research（Fliar BI） |
| 数据集 | Google Play Apps 2026 (1.1M apps, 1K+ installs) |
| 店面和采集 | Google Play 美国店面，2026-06-07 至 2026-06-08 |
| 固定参考日 | 2026-06-08（来源采集窗口末日） |
| 公开文件 | google_play_apps_2026_sample.csv，100,013 条记录，19 个字段，20,168,620 字节 |
| 覆盖范围 | 发布方从可发现应用中保留安装档位 1,000+ 的 1,101,050 款应用，再按开发商键哈希抽取公开样本 |
| 许可 | CC BY-NC 4.0，使用时注明归属 |
| SHA-256 | `6d6f39825a333ad827d2db07a44fcfd0d87409639ceb381c7e9a0b839b42712a` |

下载 [CSV（发布方）](https://huggingface.co/datasets/fliarbi/google-play-apps-2026/resolve/main/google_play_apps_2026_sample.csv)。哈希也可在 [Hugging Face 文件页面](https://huggingface.co/datasets/fliarbi/google-play-apps-2026/blob/main/google_play_apps_2026_sample.csv) 核对。

版本出处见 [发布方数据卡及方法说明](https://huggingface.co/datasets/fliarbi/google-play-apps-2026#method)、[Fliar BI 数据页面](https://fliarbi.com/datasets/google-play-apps-2026/) 和 [CC BY-NC 4.0 许可](https://creativecommons.org/licenses/by-nc/4.0/)。

同一开发商的应用会成簇入样，按应用占比算出的结果只描述所观测结构。店面是采集视角，文件没有安装地域、iOS 数据、精确安装数、营收、获客成本或版本时间序列。已下架应用和低于门槛的应用也没有进入本期观察。

发布方数据卡将月度刷新列为 Radar API 的能力，公开样本的持续更新频率尚未确认。拿到新版后先核对其许可、店面、门槛、抽样规则、字段及哈希，再设置新参考日重跑。跨期比较需要核对共同应用和共同覆盖范围。

本仓库提供分析代码、汇总数据、图表与原创报告。原始 CSV 由发布方维护。
