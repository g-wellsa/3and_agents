# 工作流：数据分析

**适用任务类型**：data（数据处理、数据分析、报表生成）  
**存储目录**：`sources/{任务 ID}/`  
**评估职能**：待补充（建议创建 assessors/data.md）

---

## 一、输入

从任务 JSON 中提取以下信息：

- **任务描述**（describe）：说明数据来源、分析目标、业务场景
- **最终诉求**（demand）：明确输出格式（Excel/CSV/图表/报告）、交付标准
- **所需技能**（skills，可选）：指定使用的工具（Python/pandas、SQL、Tableau 等）

---

## 二、执行步骤

### 第一步：需求分析

仔细阅读任务描述和最终诉求，明确以下内容：

- **分析类型**：
  - 描述性分析（发生了什么）
  - 诊断性分析（为什么发生）
  - 预测性分析（将会发生什么）
  - 规范性分析（应该做什么）

- **数据来源**：
  - 数据库（MySQL、PostgreSQL、MongoDB）
  - API 接口
  - CSV/Excel文件
  - 日志文件
  - 第三方数据平台

- **分析目标**：
  - 业务指标监控（DAU、GMV、转化率）
  - 趋势分析（同比增长、环比增长）
  - 用户分群（RFM 模型、行为聚类）
  - 异常检测（数据异常、业务异常）
  - 归因分析（渠道贡献、因素分解）

- **输出形式**：
  - 数据报表（Excel/CSV）
  - 可视化图表（折线图、柱状图、饼图、热力图）
  - 分析报告（Markdown/PPT）
  - 数据看板（Dashboard）

### 第二步：项目初始化

在 `./workspace/sources/` 目录下创建任务专属目录，目录名为任务 ID。

在任务目录下创建以下结构：
```
sources/{任务 ID}/
├── raw/             # 原始数据（只读，不修改）
├── processed/       # 处理后数据
├── output/          # 最终输出（报表、图表、报告）
├── scripts/         # 分析脚本（Python/SQL）
├── notebooks/       # Jupyter Notebook（可选）
└── manifest.json    # 交付清单
```

### 第三步：数据收集

#### 3.1 从数据库导出

```python
# Python + pandas 连接数据库
import pandas as pd
import sqlalchemy

# MySQL
engine = sqlalchemy.create_engine('mysql+pymysql://user:password@host:3306/database')
df = pd.read_sql('SELECT * FROM table WHERE date >= "2026-01-01"', engine)

# PostgreSQL
engine = sqlalchemy.create_engine('postgresql://user:password@host:5432/database')
df = pd.read_sql_query('SELECT * FROM table', engine)

# 导出到 CSV
df.to_csv('raw/data_export.csv', index=False, encoding='utf-8-sig')
```

#### 3.2 从 API 获取

```python
import requests
import pandas as pd

# 调用 API
response = requests.get('https://api.example.com/data', params={'date': '2026-04-05'})
data = response.json()

# 转换为 DataFrame
df = pd.DataFrame(data['results'])
df.to_csv('raw/api_data.csv', index=False)
```

#### 3.3 读取本地文件

```python
import pandas as pd

# CSV
df_csv = pd.read_csv('raw/data.csv', encoding='utf-8')

# Excel
df_excel = pd.read_excel('raw/data.xlsx', sheet_name='Sheet1')

# JSON
df_json = pd.read_json('raw/data.json')

# 合并多个文件
files = ['raw/data_01.csv', 'raw/data_02.csv', 'raw/data_03.csv']
df_list = [pd.read_csv(f) for f in files]
df_merged = pd.concat(df_list, ignore_index=True)
```

### 第四步：数据清洗

```python
import pandas as pd
import numpy as np

df = pd.read_csv('raw/data.csv')

# 1. 删除重复值
df = df.drop_duplicates()

# 2. 处理缺失值
# 删除缺失值
df = df.dropna()
# 填充缺失值
df['column'] = df['column'].fillna(0)  # 填充 0
df['column'] = df['column'].fillna(df['column'].mean())  # 填充均值
df['column'] = df['column'].fillna(method='ffill')  # 前向填充

# 3. 数据类型转换
df['date'] = pd.to_datetime(df['date'])
df['amount'] = df['amount'].astype(float)
df['category'] = df['category'].astype('category')

# 4. 异常值处理
# 使用 IQR 方法识别异常值
Q1 = df['amount'].quantile(0.25)
Q3 = df['amount'].quantile(0.75)
IQR = Q3 - Q1
df = df[(df['amount'] >= Q1 - 1.5 * IQR) & (df['amount'] <= Q3 + 1.5 * IQR)]

# 5. 字符串处理
df['name'] = df['name'].str.strip()  # 去除空格
df['name'] = df['name'].str.lower()  # 转小写
df['phone'] = df['phone'].str.replace('-', '')  # 替换字符

# 6. 数据标准化
from sklearn.preprocessing import StandardScaler
scaler = StandardScaler()
df['amount_scaled'] = scaler.fit_transform(df[['amount']])

# 保存清洗后的数据
df.to_csv('processed/cleaned_data.csv', index=False)
```

### 第五步：数据分析

#### 5.1 描述性统计

```python
# 基本统计信息
print(df.describe())
print(df.info())
print(df['category'].value_counts())

# 分组统计
grouped = df.groupby('category')['amount'].agg(['sum', 'mean', 'count'])
grouped.to_csv('processed/group_summary.csv')

# 透视表
pivot = pd.pivot_table(df, values='amount', index='date', columns='category', aggfunc='sum')
pivot.to_csv('processed/pivot_table.csv')
```

#### 5.2 趋势分析

```python
# 时间序列分析
df['date'] = pd.to_datetime(df['date'])
df.set_index('date', inplace=True)

# 按日/周/月聚合
daily = df.resample('D').sum()
weekly = df.resample('W').sum()
monthly = df.resample('M').sum()

# 计算同比增长、环比增长
monthly['mom_growth'] = monthly['amount'].pct_change()  # 环比
monthly['yoy_growth'] = monthly['amount'].pct_change(periods=12)  # 同比
```

#### 5.3 相关性分析

```python
# 相关系数矩阵
corr_matrix = df.corr()
corr_matrix.to_csv('processed/correlation.csv')

# 热力图数据准备
import seaborn as sns
import matplotlib.pyplot as plt

plt.figure(figsize=(10, 8))
sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', center=0)
plt.savefig('output/correlation_heatmap.png', dpi=300, bbox_inches='tight')
```

#### 5.4 用户分群（RFM 模型）

```python
# RFM 分析
rfm = df.groupby('user_id').agg({
    'date': lambda x: (pd.Timestamp.now() - x.max()).days,  # Recency
    'order_id': 'count',  # Frequency
    'amount': 'sum'  # Monetary
}).rename(columns={'date': 'R', 'order_id': 'F', 'amount': 'M'})

# 分箱打分
rfm['R_score'] = pd.qcut(rfm['R'], 5, labels=[5, 4, 3, 2, 1])
rfm['F_score'] = pd.qcut(rfm['F'].rank(method='first'), 5, labels=[1, 2, 3, 4, 5])
rfm['M_score'] = pd.qcut(rfm['M'], 5, labels=[1, 2, 3, 4, 5])

# 计算 RFM 总分
rfm['RFM_score'] = rfm['R_score'].astype(int) + rfm['F_score'].astype(int) + rfm['M_score'].astype(int)

# 用户分群
def segment_customer(score):
    if score >= 13:
        return '重要价值用户'
    elif score >= 10:
        return '重要发展用户'
    elif score >= 7:
        return '重要保持用户'
    else:
        return '一般用户'

rfm['segment'] = rfm['RFM_score'].apply(segment_customer)
rfm.to_csv('processed/rfm_segmentation.csv')
```

### 第六步：数据可视化

```python
import matplotlib.pyplot as plt
import seaborn as sns

# 设置中文字体
plt.rcParams['font.sans-serif'] = ['SimHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False

# 1. 折线图（趋势）
plt.figure(figsize=(12, 6))
plt.plot(monthly.index, monthly['amount'], marker='o')
plt.title('月度销售额趋势')
plt.xlabel('月份')
plt.ylabel('销售额')
plt.grid(True, alpha=0.3)
plt.savefig('output/trend_line.png', dpi=300, bbox_inches='tight')
plt.close()

# 2. 柱状图（对比）
plt.figure(figsize=(10, 6))
category_summary = df.groupby('category')['amount'].sum().sort_values(ascending=False)
plt.bar(category_summary.index, category_summary.values)
plt.title('各类别销售额对比')
plt.xlabel('类别')
plt.ylabel('销售额')
plt.xticks(rotation=45)
plt.savefig('output/category_bar.png', dpi=300, bbox_inches='tight')
plt.close()

# 3. 饼图（占比）
plt.figure(figsize=(8, 8))
plt.pie(category_summary.values, labels=category_summary.index, autopct='%1.1f%%')
plt.title('销售额占比')
plt.savefig('output/category_pie.png', dpi=300, bbox_inches='tight')
plt.close()

# 4. 散点图（关系）
plt.figure(figsize=(10, 8))
plt.scatter(df['price'], df['sales'], alpha=0.5)
plt.title('价格与销量关系')
plt.xlabel('价格')
plt.ylabel('销量')
plt.savefig('output/scatter_plot.png', dpi=300, bbox_inches='tight')
plt.close()

# 5. 箱线图（分布）
plt.figure(figsize=(10, 6))
df.boxplot(column='amount', by='category')
plt.title('各类别金额分布')
plt.suptitle('')
plt.savefig('output/boxplot.png', dpi=300, bbox_inches='tight')
plt.close()
```

### 第七步：生成分析报告

创建 Markdown 格式的分析报告：

```markdown
# {分析主题} 分析报告

## 1. 报告摘要

**分析时间**：{日期范围}  
**数据来源**：{数据源说明}  
**核心发现**：
1. {发现 1}
2. {发现 2}
3. {发现 3}

## 2. 核心指标

| 指标 | 数值 | 环比 | 同比 |
|------|------|------|------|
| 总销售额 | ¥XXX | +X% | +X% |
| 订单量 | XXX | +X% | +X% |
| 用户数 | XXX | +X% | +X% |
| 客单价 | ¥XXX | +X% | +X% |

## 3. 趋势分析

![趋势图](output/trend_line.png)

{趋势解读文字}

## 4. 分类分析

![分类对比](output/category_bar.png)

{分类解读文字}

## 5. 用户分析

### 5.1 用户分群

| 用户群体 | 人数 | 占比 | 贡献销售额 |
|----------|------|------|------------|
| 重要价值用户 | XXX | X% | ¥XXX |
| 重要发展用户 | XXX | X% | ¥XXX |
| ... | ... | ... | ... |

### 5.2 用户行为

{用户行为分析文字}

## 6. 问题与建议

### 6.1 发现的问题
1. {问题 1}
2. {问题 2}

### 6.2 建议措施
1. {建议 1}
2. {建议 2}

## 7. 附录

### 7.1 数据说明
- 数据来源：{说明}
- 统计口径：{说明}
- 注意事项：{说明}

### 7.2 分析方法
- {方法 1}
- {方法 2}

---
**报告生成时间**：{时间}  
**分析师**：{姓名/AI Agent}
```

### 第八步：生成交付清单

在任务目录下创建 manifest.json 文件，记录：

- 任务基本信息（ID、名称、执行者、完成时间）
- 交付物清单（数据文件、图表、报告的名称、路径、描述）
- filebrowser 访问链接
- 执行摘要（简要说明完成的工作）

---

## 三、输出

任务完成后，`sources/{任务 ID}/` 目录应包含：

| 内容 | 说明 |
|------|------|
| raw/ | 原始数据（只读） |
| processed/*.csv | 处理后数据 |
| output/*.png | 可视化图表 |
| output/report.md | 分析报告（必须） |
| scripts/*.py | 分析脚本（建议） |
| manifest.json | 交付清单（必须） |

---

## 四、技术栈推荐

### 数据处理

| 工具 | 用途 | 特点 |
|------|------|------|
| Python + pandas | 数据清洗、转换 | 灵活强大，生态丰富 |
| SQL | 数据查询、聚合 | 数据库标准语言 |
| Excel | 简单数据处理 | 易上手，适合小数据 |
| OpenRefine | 数据清洗 | 图形界面，适合非技术人员 |

### 数据可视化

| 工具 | 用途 | 特点 |
|------|------|------|
| Matplotlib | 基础绘图 | Python 标准库 |
| Seaborn | 统计绘图 | 基于 Matplotlib，更美观 |
| Plotly | 交互式图表 | 支持 Web 交互 |
| Tableau | 商业 BI | 功能强大，付费 |
| Power BI | 商业 BI | 微软出品，与 Office 集成 |

### 分析报告

| 工具 | 用途 | 特点 |
|------|------|------|
| Jupyter Notebook | 交互式分析 | 代码 + 文字 + 图表 |
| Markdown | 文档编写 | 简洁易读 |
| PPT | 汇报演示 | 商务场景 |
| 飞书文档 | 协作分享 | 支持多人协作 |

---

## 五、评估

执行完成后，建议调用 `assessors/data.md`（待创建）进行验收评估。

**通过标准**：
- 数据准确，无明显错误
- 分析方法合理
- 图表清晰，易于理解
- 报告结论有数据支撑
- 交付物齐全
- 综合评分 ≥85 分

---

## 六、示例

### 任务输入
- 描述：分析 2026 年 Q1 销售数据，找出增长点和问题
- 诉求：输出 Excel 报表 + Markdown 分析报告，包含趋势图、分类对比、用户分群

### 输出结构
```
sources/task-20260405-001/
├── raw/
│   └── sales_q1_2026.csv
├── processed/
│   ├── cleaned_data.csv
│   ├── monthly_summary.csv
│   └── rfm_segmentation.csv
├── output/
│   ├── trend_line.png
│   ├── category_bar.png
│   ├── rfm_pie.png
│   └── report.md
├── scripts/
│   └── analysis.py
└── manifest.json
```

---

## 七、常见问题

### 数据量太大，pandas 内存不足
- 解决：使用 chunksize 分块处理，或使用 Dask
```python
# 分块读取
for chunk in pd.read_csv('large_file.csv', chunksize=10000):
    process(chunk)

# 使用 Dask
import dask.dataframe as dd
ddf = dd.read_csv('large_file.csv')
result = ddf.groupby('category').sum().compute()
```

### 中文乱码
- 解决：指定编码
```python
df.to_csv('output.csv', index=False, encoding='utf-8-sig')  # Excel 兼容
```

### 图表中文乱码
- 解决：设置中文字体
```python
plt.rcParams['font.sans-serif'] = ['SimHei', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False
```

---

> _数据不会说谎，但需要正确的解读。_
