# GitHub Repo Health Dashboard - GitHub 仓库健康度分析看板

## 项目简介

这是一个低成本的数据可视化作品集项目，用于分析公开 GitHub 仓库的基础健康度。用户输入 `owner/repo` 或完整 GitHub 仓库 URL 后，应用会调用 GitHub REST API 获取仓库基础信息、语言统计、最近提交、Issue 和 Pull Request 数据，并生成活跃度评分、提交趋势、Issue/PR 状态、语言占比、维护建议，以及 JSON / CSV 导出数据。

本项目定位是程序员客栈项目审核展示，重点体现 API 调用、数据清洗、指标设计、缓存策略、异常处理、图表展示和单元测试能力。系统只抓取 GitHub API 返回的最近最多 100 条 commits、issues 和 pull requests，不做全量分页，因此这是样本分析。活跃度评分只基于 GitHub 公开 API 返回的有限样本，不代表真实代码质量，也不做安全漏洞或复杂代码质量扫描。

## 项目截图占位

截图建议放在以下目录：

```text
assets/screenshots/
```

示例占位：

```text
assets/screenshots/dashboard-overview.png
assets/screenshots/report-export.png
```

## 技术栈

- Python 3.10+，推荐 Python 3.12
- Streamlit：页面交互和数据看板
- requests：GitHub REST API 请求
- pandas：数据清洗、聚合和表格导出
- plotly：交互式图表
- python-dotenv：读取本地环境变量
- pytest：核心函数单元测试

## 功能清单

- 支持输入 `owner/repo`
- 支持输入完整 GitHub 仓库 URL
- 校验仓库输入格式
- 获取公开仓库基础信息
- 获取语言统计
- 获取最近最多 100 条 commits
- 获取最近最多 100 条 issues
- 获取最近最多 100 条 pull requests
- 不做全量分页抓取，以上列表类数据均为最近 100 条样本
- 过滤 Issues API 中混入的 PR 数据
- 计算提交趋势
- 计算 Issue 关闭率
- 计算 Issue 平均关闭时长和中位关闭时长
- 计算 PR 状态统计
- 计算语言占比
- 计算活跃度评分
- 生成基于规则的中文维护建议
- 展示 Plotly 图表
- 展示 API rate limit 剩余额度
- 使用 `st.cache_data(ttl=600)` 缓存 API 请求结果
- 支持可选 `GITHUB_TOKEN`
- 支持导出 JSON 报告
- 支持导出 CSV 数据，Excel 打开中文不乱码
- 处理输入错误、404、限流、超时和网络连接异常

## 项目目录结构

```text
github-repo-health-dashboard/
  README.md
  requirements.txt
  .env.example
  .gitignore
  app.py

  services/
    github_api.py

  core/
    parser.py
    metrics.py
    charts.py
    exporter.py

  tests/
    test_parser.py
    test_metrics.py

  assets/
    screenshots/
```

## 本地运行步骤

### 1. Python 版本要求

要求 Python 3.10+，推荐 Python 3.12。

### 2. Windows 创建虚拟环境

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\activate
```

### 3. 安装依赖

```powershell
pip install -r requirements.txt
```

### 4. 配置环境变量

`GITHUB_TOKEN` 是可选项。无 token 也能查询公开仓库，但可能受到 GitHub API 限流影响。

本地可复制 `.env.example` 为 `.env` 后填写配置。`.env.example` 只保留空值模板：

```env
GITHUB_TOKEN=
```

如果有 GitHub Token，可以填写：

```env
GITHUB_TOKEN=your_github_token_here
```

注意：应用只读取 token 用于 API 请求，不会在页面展示 token，也不会打印 token。
`.env` 包含本地私密配置，已加入 `.gitignore`，不要提交到仓库。

### 5. 启动应用

```powershell
streamlit run app.py
```

启动后，在浏览器中打开 Streamlit 提供的本地地址，输入仓库地址即可分析。

## GitHub API 限流说明

- 无 `GITHUB_TOKEN` 也能查询公开仓库。
- GitHub REST API 对匿名请求有限流，频繁查询可能触发 403 或 429。
- 配置 `GITHUB_TOKEN` 可以提高公开仓库查询的稳定性。
- 页面会展示 API rate limit 剩余额度。
- 如果触发限流，应用会提示用户配置 `GITHUB_TOKEN` 后重试。

## 测试命令

```powershell
pytest
```

当前测试重点覆盖：

- 仓库输入解析
- 非法输入报错
- 提交趋势聚合
- Issue 中 PR 数据过滤
- Issue 关闭率和关闭时长
- PR 状态统计
- 语言占比计算
- 活跃度评分范围
- 中文维护建议生成

## 部署说明

### Streamlit Community Cloud

1. 将项目推送到 GitHub。
2. 在 Streamlit Community Cloud 新建应用。
3. 选择仓库和 `app.py` 作为入口文件。
4. 在 Secrets 中配置可选变量：

```toml
GITHUB_TOKEN = "your_github_token_here"
```

5. 部署后访问应用 URL。

### Render

1. 将项目推送到 GitHub。
2. 在 Render 创建 Web Service。
3. 构建命令：

```bash
pip install -r requirements.txt
```

4. 启动命令：

```bash
streamlit run app.py --server.port $PORT --server.address 0.0.0.0
```

5. 在 Render 环境变量中配置可选 `GITHUB_TOKEN`。

## 指标计算说明

活跃度评分由三个子分数组成：

```text
activity_score = commit_score * 0.45 + update_score * 0.30 + issue_score * 0.25
```

### commit_score

统计最近 30 天内有提交的天数：

```text
commit_score = min(active_commit_days / 15 * 100, 100)
```

### update_score

根据仓库 `updated_at` 距离当前时间计算：

- 7 天内：100
- 30 天内：80
- 90 天内：60
- 180 天内：40
- 更久：20

### issue_score

根据未关闭 Issue 数量计算：

- 0-10：100
- 11-50：80
- 51-200：60
- 201-500：40
- 500+：20

### Issue 指标

- `total_issues`：过滤 PR 后的 Issue 总数
- `open_issues`：未关闭 Issue 数
- `closed_issues`：已关闭 Issue 数
- `close_rate`：已关闭 Issue / Issue 总数
- `avg_close_days`：Issue 平均关闭天数
- `median_close_days`：Issue 关闭天数中位数

### 语言占比

语言占比基于 GitHub Languages API 返回的字节数计算：

```text
percent = language_bytes / total_language_bytes * 100
```

说明：以上指标只基于公开 API 的最近样本和仓库元数据，用于辅助观察维护活跃度，不代表真实代码质量。

## 项目限制说明

- 只分析公开仓库。
- 不读取私有仓库。
- 不做 GitHub OAuth 登录。
- 不做多用户系统。
- 不使用数据库。
- 不做后台管理系统。
- 不做复杂代码质量扫描。
- 不做漏洞扫描。
- 不做全量历史统计。
- 不做深度分页抓取，只使用最近最多 100 条 API 样本。
- 不生成 PDF 报告。
- 活跃度评分只基于公开 API 样本，不代表真实代码质量。

## 未来扩展方向

以下是未来可以扩展的方向，当前版本未实现：

- GitHub OAuth 登录
- 私有仓库分析
- 更深分页抓取
- PDF 报告导出
- 数据库存储历史查询
- 更多维护指标，例如 release 频率、贡献者活跃度、标签分布

## License

This project is licensed under the MIT License. See the `LICENSE` file for details.

## 30 秒审核展示话术

这是一个 GitHub 仓库健康度分析看板。用户输入公开仓库地址后，系统通过 GitHub REST API 获取仓库信息、语言、最近最多 100 条提交、Issue 和 PR 样本，再用 pandas 做清洗和聚合，过滤 Issues API 中混入的 PR 数据，计算提交趋势、Issue 关闭率、PR 状态、语言占比和一个基于规则的活跃度评分。页面使用 Streamlit 和 Plotly 展示图表，并通过 `st.cache_data` 做 10 分钟缓存，减少重复请求。项目支持可选 GitHub Token，无 token 也能跑，但会受到 GitHub API 限流影响。最后可以导出 JSON 和 CSV 报告。这个评分只代表公开 API 样本下的维护活跃度参考，不代表真实代码质量。
