<p align="center">
  <img src="assets/banner.zh-CN.svg" alt="SchemaCounterCase · 工具契约  /  JSON Schema" width="960">
</p>

<h1 align="center">SchemaCounterCase</h1>

<p align="center"><strong>找出更新 Schema 后无法通过的请求。</strong></p>

<p align="center"><img src="assets/badges.zh-CN.svg" alt="Python 3.10+ · 运行依赖 1 · 版本 0.2.1 · Ruff 0.17.8 · 许可 0BSD" width="538"></p>

<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong> · <a href="examples/">示例</a> · <a href="tests/">测试</a></p>

[快速开始](#快速开始) · [集成方式](#集成方式) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [适用范围与限制](#适用范围与限制) · [开发与验证](#开发与验证)

**一分钟复现，需安装 `jsonschema`** · 旧客户端发送的 `"retired"` 曾满足 `anyOf` 的一个分支。[新版接口](examples/removed-branch.json) 删除了这一分支。运行命令，找出可回放的失败请求。

```bash
python schemacountercase.py examples/removed-branch.json --summary
```

```text
REVIEW  tested=13  old_valid=2  witnesses=1
```

退出码 `1` 表示找到了具体反例。有限搜索没有找到反例也不能证明兼容。

## 为什么使用 SchemaCounterCase

新约束要求必填 `limit`，同时把最小值从 1 提到 2。原来允许省略上限的查询会失败。示例在测试的 61 个值中找到 5 个不同反例。

- 原有默认值的字段在新版中变成必填。
- 数值边界收紧，旧客户端的一部分请求不再合法。
- 失败请求中还有大量无关字段，妨碍定位真正的不兼容点。

![省略 limit 的查询](assets/concept.zh-CN.svg)

## 快速开始

在仓库根目录运行，使用 Python 3.10+ · `jsonschema>=4.18`。

```bash
python -m pip install .
schemacountercase examples/safe.json --summary
python -m schemacountercase examples/safe.json --json
```

下面直接运行源码中的反例，预期退出码为 `1`。去掉 `--summary` 即可获得完整 JSON 报告。

```bash
python schemacountercase.py examples/broken.json --summary
```

![实测命令行输出与退出码 · SchemaCounterCase](assets/demo.zh-CN.svg)

[通过报告](examples/safe-report.json) · [失败报告](examples/broken-report.json) · [原始图表](assets/demo.png)。对照案例使用合成数据。

## 集成方式

先测试用户提供的值，再生成枚举、常量、边界值和浅层对象、数组。按序列化 JSON 去重。对每个保留的反例最多尝试删除 100 次顶层成员，每次都要求旧版仍通过、新版仍拒绝。

```python
from schemacountercase import audit

report = audit(
    {
        "old": {"type": "integer", "minimum": 1},
        "new": {"type": "integer", "minimum": 2},
        "candidates": [1],
    }
)
assert report["witnesses"][0]["instance"] == 1
```

在 CI 安装项目后加入下列步骤。接入实际任务时，请改用自己的输入。

```yaml
- name: Check SchemaCounterCase control
  run: python -m schemacountercase examples/safe.json --summary
```

### 定位嵌套规则

```bash
python schemacountercase.py examples/nested.json --deep-minimize
```

[记录的请求](examples/nested.json) 可以缩减到 `{"request":{"limit":1}}`，仍违反同一条 `minimum` 规则。使用 `audit(bundle, deep_minimize=True)` 保留首个错误的关键字和模式路径，尝试删除最多 16 层嵌套中的内容。每个反例的所有层合计最多尝试 100 次。默认只删减顶层成员。

生成候选时，`anyOf`、`oneOf`、`allOf` 分别最多取前 16 个分支，每个分支最多取 64 个候选，每份模式合计最多生成 2,000 个候选。每个去重后的候选先用完整旧版模式验证。仅将旧版接受的候选交给完整新版模式验证，此时被拒绝的就是反例。

## 输入与输出

| 字段 | 约束与含义 |
|---|---|
| `old, new` | Draft 2020-12 规范的两个 Schema，任何位置都不允许 `$ref` 和 `$dynamicRef`。 |
| `candidates` | 可选，最多 2,000 个 JSON 值，可放入脱敏后的真实请求。 |
| `tested, old_valid, witness_count` | 依次为唯一候选数、旧版通过数、旧版通过但新版拒绝的数量。 |
| `witnesses` | 最多保留 30 个反例。可查看 `keyword`、`schema_path`、`instance_path` 和 `minimal_by_greedy_deletion`。 |

失败报告中 `witnesses` 的第一项

```json
{
  "instance": {
    "query": ""
  },
  "minimal_by_greedy_deletion": {
    "query": ""
  },
  "minimal_keyword": "required",
  "keyword": "required",
  "schema_path": [
    "required"
  ],
  "instance_path": []
}
```

## 命令行参考

| 参数 | 作用 |
|---|---|
| `bundle` | UTF-8 JSON 文件，最多 16,000,000 字节，拒绝重复键和非有限数。 |
| `--deep-minimize` | 递归尝试删减嵌套内容，保持首个失败规则不变。 |
| `--summary` | 输出一行结论和统计量。 |
| `--json` | 输出完整报告，默认采用此格式。 |
| `--version` | 显示版本号。 |
| `-h, --help` | 查看参数和用法。 |

| 退出码 | 含义 |
|---|---|
| `0` | 被测候选中未发现反例，或请求显示帮助、版本。 |
| `1` | 运行完成并发现问题。 |
| `2` | 参数、数据或输入文件无效。 |

## 适用范围与限制

通过只意味着已测值中没有发现反例。深层组合可能需要显式候选。贪心删除可能改变失败的关键字，也不保证得到全局最小反例。

[Sentry JSON Schema Diff](https://github.com/getsentry/json-schema-diff)

## 开发与验证

请在独立环境中运行，并确保 `dist/` 为空。[CI](.github/workflows/ci.yml) 覆盖 Linux、Windows 和 macOS 上的 Python 3.11、3.12。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python tools/check_release.py --install
python -m unittest discover -s tests -v
```

[发布检查](tools/check_release.py) 会在临时目录中调用安装后的命令。若要单独重新生成原始图表，安装 `matplotlib` 后运行 `python assets/render_demo.py`，结果为 `assets/` 下的 `demo.png` 与 `fixture-chart.svg`。

[变更记录](CHANGELOG.md) · [GitHub Actions](https://github.com/llwwx/SchemaCounterCase/actions/workflows/ci.yml)

## 许可证

[0BSD](LICENSE)
