# echo-void

> 追踪「发出去但没有得到回应」的内容。

石沉大海。你发了备忘录、写了文档、提了 PR、发了邮件——然后，什么都没有。  
echo-void 帮你记录这些消失在虚空中的声音。

---

## 安装

只需要 Python 3.9+ 和 `rich`：

```bash
pip install rich
```

数据自动存储在 `~/.echo-void/data.db`，无需配置。

---

## 使用

### 添加记录

```bash
python echo.py add
```

交互式提示填写：标题、类型、发给谁、内容摘要、发出时间（留空=现在）。

### 查看所有记录

```bash
python echo.py list
```

彩色表格展示所有记录：
- 🟡 `waiting` — 等待回应
- 🔴 `ignored` — 已被忽略
- 🟢 `responded` — 已回应
- 🔵 `partial` — 部分回应

### 更新记录

```bash
python echo.py update 3
```

更新 ID=3 的记录状态、回应质量（0-5）和备注。

### 统计报告

```bash
python echo.py stats
```

显示：
- 超大字体「石沉大海率」百分比
- 按类型分组的石沉率条形图
- 平均回应质量评分
- 等待最久的记录
- 本月 vs 上月石沉率对比

### 查看虚空

```bash
python echo.py void
```

专门列出所有「石沉大海」的条目（waiting > 7 天，或 ignored），  
底部附赠一句随机自嘲文案。

---

## 记录类型

| 类型 | 说明 |
|------|------|
| `memo` | 备忘录 / 内部通知 |
| `doc` | 文档 / 设计方案 |
| `feedback` | 反馈 / 评审意见 |
| `email` | 邮件 |
| `pr` | Pull Request |
| `other` | 其他 |

---

## 数据存储

- 路径：`~/.echo-void/data.db`（SQLite）
- 无网络请求，完全本地

---

*回声：无。*
