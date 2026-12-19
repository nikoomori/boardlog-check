# Boardlog Check · 电路板电压记录检查

把万用表读数存成 CSV，用同一份测点表复核多批板卡。工具统一 V 和 mV，分别列出欠压、过压和漏测项，支持离线 HTML 报告与 JSON 输出。

![合成样例的离线报告预览，包含合格、偏低、偏高与漏测四种结果](assets/readme/report.png)

[测点表](examples/plan.json) · [合成读数](examples/bench.csv) · [检查逻辑](boardlog/core.py)

## 试跑一批记录

在仓库根目录使用 Python 3.10 或更高版本。运行只需标准库。

```sh
python -m boardlog examples/plan.json examples/pass.csv
python -m boardlog examples/plan.json examples/bench.csv --html report.html
```

第一条命令检查一批正常读数。第二条使用特意保留了异常和漏测项的样例，退出码应为 `1`。用浏览器打开生成的 `report.html` 即可查看每一条读数。

```text
Demo carrier / Rev A  |  PASS=6  LOW=1  HIGH=1  MISSING=1
A02 / TP2  LOW  3.01 V  [3.15, 3.45] V
A02 / TP3  MISSING  —  [1.71, 1.89] V
A03 / TP3  HIGH  1.94 V  [1.71, 1.89] V
```

## 换成自己的测点

在 [plan.json](examples/plan.json) 中为每个测点指定唯一的 `id`、网络名 `net` 和以伏为单位的上下限。上下限用十进制字符串表示，落在边界上视为通过。请根据实际电路选择限值。

```csv
run,point,value,unit
A01,TP1,5.04,V
A01,TP2,3292,mV
A01,TP3,1.81,V
```

- 每个 `run` 表示一次独立测量。同一批次同一测点只允许一条记录，复测时换一个批次名。
- 标签区分大小写，文件采用 UTF-8，可带 BOM。读数和限值最多各有 9 位整数和 9 位小数。
- 缺少计划内测点会标为 `MISSING`。完全没有记录的批次无法从文件推断。重复测点、未知测点和无效单位会终止整次检查。
- `--html` 只创建新文件。再次生成报告前请换一个文件名。

## 脚本调用

```sh
python -m boardlog examples/plan.json examples/bench.csv --json
python -m unittest discover -s tests
```

| 退出码 | 含义 |
| ---: | --- |
| 0 | 所有已出现的批次均测量完整且在范围内 |
| 1 | 存在越界或漏测 |
| 2 | 数据格式、命令参数或文件读写有误 |

JSON 中的 `outside_v` 为读数减去最近越界边界的有符号差值。合格时为字符串 `"0"`，漏测时为 `null`。

这是 AI 辅助开发的离线记录检查工具，样例均为合成数据。工具只比较已记录的直流电压，无法据此判断纹波、瞬态或整机功能。
