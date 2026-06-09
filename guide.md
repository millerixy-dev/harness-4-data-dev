# 数据开发工程师使用指南

这套 harness 是一个 **Hive ETL 开发副驾工作台**，不是单纯的 NL2SQL 工具。

核心流程：

```text
需求 → 语义上下文 → ETL 计划 → SQL 草稿 → 校验 → Zeppelin 验证 → DolphinScheduler 草稿 → 人工 review 上线
```

## 1. 一次典型使用方式

假设工程师拿到需求：

```text
基于 dwd_app_event_di 生成 ads_app_dau_di，每天统计 DAU。
```

可以让 coding agent 执行：

```text
基于 semantic-registry 中的 app 行为日志语义，
为“基于 dwd_app_event_di 生成 ads_app_dau_di，每天统计 DAU”创建一个 Hive ETL run package。
要求生成 intent、context_pack、etl_plan、SQL、静态校验、Zeppelin stub 验证、DolphinScheduler draft 和 semantic patch。
```

harness 会生成类似：

```text
runs/<run_id>/
  request.md
  intent.yaml
  context_pack.yaml
  etl_plan.md
  sql/
    01_probe_source.sql
    02_create_target_table.sql
    03_insert_target_partition.sql
    04_validate_result.sql
    05_reconcile.sql
  validation/
    static_validation.json
    zeppelin_probe_output.json
  scheduler/
    dolphinscheduler_task.yaml
  semantic_patch/
    table_ads_app_dau_di.yaml
  final/
    README.md
```

工程师 review 后，再手动把 SQL 和调度配置迁移到真实生产环境。

## 2. 工程师应该先维护什么

这套 harness 的效果主要依赖 `semantic-registry/`。

工程师应该优先维护：

```text
semantic-registry/tables/
semantic-registry/metrics/
semantic-registry/joins/
semantic-registry/examples/
```

表卡片示例：

```yaml
table: dwd_app_event_di
layer: dwd
storage: hive
grain: one row per cleaned app event
partition:
  field: dt
  format: yyyyMMdd
fields:
  user_id:
    meaning: app user id after cleaning
    nullable: true
  event_name:
    meaning: normalized app behavior event name
warnings:
  - use COUNT(DISTINCT user_id) for logged-in user metrics
```

指标定义示例：

```yaml
metric: dau
name: Daily Active Users
expression: COUNT(DISTINCT user_id)
source_table: dwd_app_event_di
filters:
  - user_id IS NOT NULL
warnings:
  - dau counts logged-in users only unless device_id fallback is explicitly requested
```

这相当于把工程师脑子里的口径沉淀下来，后续 agent 才不会瞎猜。

## 3. 日常开发推荐流程

### Step 1：补充或确认语义层

先看相关表和指标是否已经在 registry 里：

```bash
ls semantic-registry/tables
ls semantic-registry/metrics
```

如果没有，先让 agent 生成 table card 或 metric patch，人工确认后放入 registry。

可以通过 Hive Metastore 生成表卡片草稿：

```bash
export HIVE_HOST=hive-server-host
export HIVE_PORT=10000
export HIVE_USER=data_dev
export HIVE_PASSWORD=your-password
export HIVE_AUTH=LDAP

uv run python -m tools.hive_metastore_table_card \
  --database app \
  --table dwd_app_event_di \
  --output semantic-registry/tables/dwd_app_event_di.yaml
```

### Step 2：让 agent 创建 ETL run package

推荐 prompt：

```text
使用 Hive ETL Development workflow。

需求：
基于 dwd_app_event_di 生成 ads_app_dau_di，
每天统计 DAU，bizdate 参数为 ${bizdate}。

请严格按照 AGENTS.md：
1. 创建 runs/<run_id>
2. 生成 intent.yaml
3. 从 semantic-registry 构建 context_pack.yaml
4. 生成 etl_plan.md
5. 生成 probe / DDL / insert / validate / reconcile SQL
6. 运行静态 SQL 校验
7. 使用 Zeppelin stub 或 Zeppelin skill 验证
8. 生成 DolphinScheduler draft
9. 生成 final review package
```

### Step 3：查看 ETL plan

重点看：

```text
runs/<run_id>/etl_plan.md
```

检查：

```text
- 选表是否正确
- 指标口径是否正确
- 分区字段是否正确
- 时间语义是否正确
- target table 是否合理
- warnings 是否能接受
```

### Step 4：查看 SQL

重点看：

```text
runs/<run_id>/sql/
  01_probe_source.sql
  02_create_target_table.sql
  03_insert_target_partition.sql
  04_validate_result.sql
  05_reconcile.sql
```

工程师应重点检查：

```text
- 是否有 dt = '${bizdate}'
- 是否误用了 SELECT *
- join 是否会爆行
- COUNT DISTINCT 是否符合指标口径
- INSERT OVERWRITE 是否符合分区写入策略
- DDL 字段类型是否合理
```

### Step 5：查看静态校验

```text
runs/<run_id>/validation/static_validation.json
```

如果有 `errors`，不要上线。

示例：

```json
{
  "passed": false,
  "errors": [
    {
      "type": "missing_partition_filter",
      "table": "dwd_app_event_di",
      "partition_field": "dt"
    }
  ]
}
```

如果只有 `warnings`，工程师判断是否接受。

### Step 6：用 Zeppelin 验证

当前 MVP 里 Zeppelin 是 stub：

```text
integrations/zeppelin_client.py
```

真实接入 Zeppelin 后，应执行：

```text
01_probe_source.sql
04_validate_result.sql
05_reconcile.sql
```

不建议让 agent 直接执行生产写入 SQL。

### Step 7：查看 DolphinScheduler 草稿

```text
runs/<run_id>/scheduler/dolphinscheduler_task.yaml
```

重点看：

```yaml
task_name: ads_app_dau_di
bizdate_param: ${bizdate}
upstream_dependencies:
  - dwd_app_event_di_daily
retry_policy:
  retries: 1
  interval_minutes: 5
publish: false
```

`publish: false` 表示这是 review draft，不是自动发布。

### Step 8：沉淀语义 patch

如果本次任务产生了新表或新指标，会在这里：

```text
runs/<run_id>/semantic_patch/
```

例如：

```text
table_ads_app_dau_di.yaml
metric_retention_1d.yaml
```

工程师确认后，再手动移入：

```text
semantic-registry/tables/
semantic-registry/metrics/
```

## 4. 工程师实际会用到的命令

运行测试：

```bash
uv run pytest
```

运行单个模块测试：

```bash
uv run pytest tests/test_sql_validator.py
```

运行 E2E MVP 测试：

```bash
uv run pytest tests/test_e2e_mvp.py
```

查看 OpenSpec 状态：

```bash
openspec status --change hive-etl-coding-agent-mvp
```

## 5. 现阶段最适合的使用场景

适合：

```text
- 新增 Hive 日指标任务
- app 行为日志 ODS → DWD 清洗
- DWD → DWS / ADS 聚合加工
- 生成 SQL 草稿
- 生成校验 SQL
- 生成 DolphinScheduler 配置草稿
- 沉淀表 / 指标语义
```

不适合：

```text
- 自动上线生产任务
- 自动修改 DolphinScheduler
- 自动执行生产 INSERT
- 跨引擎同步到 Doris / ClickHouse
- Iceberg / Paimon 表管理
- 复杂实时链路
```

## 6. 推荐团队协作方式

对 5 人数据工程团队，建议这样用：

```text
1. 每个新需求都先通过 harness 生成 run package
2. SQL 和 scheduler draft 必须人工 review
3. 每周把确认过的 semantic_patch 合并进 semantic-registry
4. 常见需求沉淀成 examples
5. 每次改 validator / workflow 都跑完整 pytest
```

长期会形成：

```text
semantic-registry 越来越准
agent 生成 SQL 越来越稳
新需求开发越来越快
新人理解表和指标越来越容易
```

## 7. 一句话总结

把它当成一个 **带语义记忆和安全校验的 Hive ETL 开发副驾**：让 agent 生成 ETL run package，但由工程师 review SQL、确认语义、再上线调度。
