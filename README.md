# 基于 Django 的全民阅读资源推荐与阅读行为分析系统

> 赣南师范大学本科毕业论文（设计）· 计算机科学与技术（联合培养）· 指导教师：杨凯

一个面向全民阅读场景的 Web 系统：集**阅读资源管理、细粒度阅读行为采集、行为画像与统计分析、个性化推荐**于一体。推荐采用「物品协同过滤 + 内容画像 + 热门度」的轻量混合策略，支持新用户与新图书的冷启动；读者端提供阅读、收藏、评分、进度追踪，管理员端提供行为分析与推荐效果评测看板。

## 功能特性

| 模块 | 读者端 | 管理员端 |
|---|---|---|
| 资源 | 图书库（分类/标签/搜索/排序/分页）、图书详情、章节阅读 | Django Admin 维护分类、标签、图书、章节 |
| 阅读行为 | 点击、浏览、收藏、评分、开始阅读、阅读进度心跳、读完 | 行为事件明细查询、按类型/时间筛选 |
| 画像 | 个人中心展示偏好分类分布、偏好标签、阅读统计 | 读者分群（K-Means 聚类）与分群画像 |
| 推荐 | 首页个性化推荐、全部推荐页、详情页相似图书、推荐理由标签 | 推荐曝光日志（RecommendationLog） |
| 分析 | 继续阅读、书架、阅读记录 | 仪表盘：分类时长、30 天趋势、时段分布、完成度、标签、热门 TOP10、离线评测表 |
| 权限 | 游客 / 读者 / 管理员三种状态 | 仅 `is_staff` 可访问 `/analytics/` 与 `/admin/` |

页面截图见 [docs/screens](docs/screens)。示例：

![读者首页](docs/screens/06_reader_home.png)
![数据分析](docs/screens/10_dashboard.png)

## 技术栈

- 后端：Python 3.12、Django 5.2（MTV、ORM、Django Admin、认证与权限）
- 数据库：SQLite（默认，零配置）；可通过环境变量切换 MySQL 8
- 算法：纯 Python / NumPy 实现（行为权重矩阵、物品协同过滤、内容特征余弦、K-Means 聚类），不依赖 sklearn
- 前端：Django 模板 + 原生 CSS + 原生 JS；图表使用本地打包的 ECharts 5.6（`static/vendor/echarts.min.js`，离线可用）

## 快速开始

```powershell
# 1. 安装依赖（如未安装 django / numpy）
python -m pip install -r requirements.txt

# 2. 初始化数据库
python manage.py migrate

# 3. 生成演示数据（10 个分类、102 本书、161 名读者、约 5900 条行为事件）
python manage.py seed_demo --reset

# 4. 运行离线评测，生成 data/eval_result.json（管理端看板会读取）
python manage.py evaluate_recommend

# 5. 启动开发服务器
python manage.py runserver 127.0.0.1:8000
```

浏览器访问 <http://127.0.0.1:8000/>。

### 演示账号

| 角色 | 账号 | 密码 | 说明 |
|---|---|---|---|
| 管理员 | `admin` | `admin123456` | 可访问 `/analytics/` 数据分析看板与 `/admin/` |
| 读者（冷启动） | `wangyong` | `123456` | 偏好计算机/文学，无行为记录，用于演示冷启动推荐 |
| 读者（活跃） | `reader000` | `123456` | 有阅读、收藏、评分等完整行为数据，用于演示行为画像与个性化推荐 |
| 模拟读者 | `reader001` 等 | 无可用密码 | 批量生成的模拟行为用户 |

> 详细操作流程与答辩演示脚本见 [docs/系统使用展示过程.md](docs/系统使用展示过程.md)。

## 项目结构

```
reading_system/
├─ config/                 # Django 配置（settings / urls）
├─ accounts/               # 用户模型（读者/管理员）、注册登录、个人中心
├─ library/                # 分类、标签、图书、章节、读者端视图、演示数据命令
│  └─ management/commands/
│     ├─ seed_demo.py            # 模拟数据生成
│     └─ import_bookcrossing.py  # Book-Crossing 公开数据集导入（可选）
├─ behavior/               # 行为事件、评分、收藏、阅读会话、采集服务与上报 API
├─ recommend/              # 推荐算法、推荐服务、离线评测命令
│  └─ management/commands/evaluate_recommend.py
├─ analytics/              # 统计指标、K-Means 用户聚类、管理员看板与 JSON API
├─ templates/              # base / accounts / library / analytics
├─ static/                 # app.css、vendor/echarts.min.js
├─ data/eval_result.json   # 离线评测结果
├─ docs/                   # 系统设计与实现说明、页面截图
├─ requirements.txt
└─ manage.py
```

## 数据说明

- **当前演示数据为模拟生成**（`seed_demo`）：102 本中文图书（10 个分类、每本 3 章原创示例正文）、161 名读者，按「深度阅读 / 轻度浏览 / 活跃探索 / 低频新读者」四类阅读风格生成浏览、点击、收藏、评分、开始阅读、阅读进度、读完、跨类目跳转等事件，共约 5946 条。
- 其中保留 **4 名完全无行为的新读者**与 **5 本无交互的新图书**，用于验证冷启动策略。
- **Book-Crossing 公开数据集**：受当前网络限制，本机未能下载 `BX-CSV-Dump.zip`，因此现有 `eval_result.json` 是在模拟数据上评测得到的。已提供导入命令，联网后可按如下步骤导入真实数据并重新评测：

```powershell
python manage.py import_bookcrossing --dir <BX-CSV-Dump 解压目录> --max-books 200 --min-ratings 5
python manage.py evaluate_recommend
```

> 论文中描述评测数据时请如实写明「模拟数据集」，若后续导入 Book-Crossing，再替换为公开数据集结果。

## 推荐算法概要

```
score(u, i) = 0.20 * CF(u, i) + 0.60 * Content(u, i) + 0.20 * Popular(i)
```

- **CF（基于物品的协同过滤）**：以行为事件按权重聚合为用户-图书隐式评分矩阵（点击 0.6、浏览 1、收藏 3、评分 2.5+、阅读进度 1~3、读完 4 等），物品相似度用共同交互用户的余弦相似度，用户对候选物品的 CF 分为已读物品相似度加权和。
- **Content（内容画像）**：图书特征向量 = 分类（权重 1.5）+ 标签（权重 1.0）并 L2 归一化；用户画像 = 交互图书特征按行为强度加权求和并归一化；二者余弦相似度即内容分。
- **Popular**：浏览/点击/收藏/读完/评分人数综合热度归一化。
- **冷启动**：新用户无行为时使用注册时选择的偏好分类 + 热门度；新图书无交互时 CF=0，由内容与热门补足。
- **推荐理由**：取三项中贡献最大者生成「读过《X》的人还读了它 / 匹配你的偏好标签 / 全站热门 / 你关注的分馆」等解释。

## 离线评测（留一法，K=10）

评测方法：对每个有交互的读者，取**最后一次交互的图书**作为测试集，剔除该图书后用其余行为训练，生成 Top-10 推荐并判断是否命中；Precision@10 = 命中数/(用户数×10)，Recall@10 = 命中数/用户数，覆盖率 = 推荐过的不同图书数/图书总数。结果由 `python manage.py evaluate_recommend` 生成：

| 算法 | Precision@10 | Recall@10 | 覆盖率 |
|---|---|---|---|
| 热门 Popularity | 0.0167 | 0.1667 | 0.1373 |
| 内容 Content | 0.0609 | 0.6090 | 1.0000 |
| 物品协同过滤 ItemCF | 0.0397 | 0.3974 | 0.9412 |
| 混合 0.5/0.3/0.2 | 0.0532 | 0.5321 | 0.9706 |
| 混合 0.7/0.2/0.1 | 0.0538 | 0.5385 | 0.9706 |
| 混合 0.4/0.4/0.2 | 0.0545 | 0.5449 | 1.0000 |
| 混合 0.3/0.5/0.2 | 0.0564 | 0.5641 | 1.0000 |
| **混合 0.2/0.6/0.2（默认）** | **0.0590** | **0.5897** | **1.0000** |

结论（如实表述）：在本次**模拟的稀疏数据**上，内容画像表现最好（0.0609），物品协同过滤因用户-图书交互较少而偏弱；混合权重向内容倾斜后准确率接近内容单模型，同时保持了覆盖率与可解释性。当前默认权重 20/60/20 由该组离线对比实验确定。

## 测试

```powershell
python manage.py test
python smoke_test.py     # 需先启动 runserver 并确保为演示数据
```

- `manage.py test`：14 个单元测试，覆盖行为权重、物品相似度、冷启动、推荐排除已交互、服务层、权限（302/403/200）、收藏/评分/阅读进度会话、行为 API、统计分析、K-Means。
- `smoke_test.py`：23 项页面冒烟检查（匿名/读者/管理员三种身份访问首页、图书库、详情、阅读、搜索、分类、书架、推荐、个人中心、分析看板与 API、Django Admin）。

## 切换 MySQL（可选）

```powershell
$env:DB_ENGINE="mysql"
$env:DB_NAME="reading_system"
$env:DB_USER="root"
$env:DB_PASSWORD="你的密码"
$env:DB_HOST="127.0.0.1"
$env:DB_PORT="3306"
python -m pip install mysqlclient   # 或 PyMySQL 并在 config/__init__.py 中 install_as_MySQLdb()
python manage.py migrate
```

## 说明

- 静态资源全部本地化（含 ECharts），断网可运行。
- 管理端 API（`/analytics/api/...`）与看板均要求 `is_staff`，普通读者访问返回 403。
- 开发服务器仅用于演示与答辩；部署时设置 `DJANGO_DEBUG=0`、配置 `DJANGO_SECRET_KEY` 与 `ALLOWED_HOSTS`。
