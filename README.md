# 基于 RAG 的 Python 课程习题答疑与错题诊断系统

> **题目状态（2026-10-30 晚）**：导师否决了原"企业代码仓库智能问答"方向，新方案暂定为《基于 RAG 的 Python 课程习题答疑与错题诊断系统设计与实现》，待导师确认。新选题说明见 [选题说明-导师版-v2.md](选题说明-导师版-v2.md)。
>
> 仓库里现有的 AST 解析、函数级切块和评测代码是旧方向的产物，保留作参考；新系统会复用其中的 BM25 / TF-IDF / 混合检索与评测脚本，改为处理课程文档和题库。

旧方向简介：技术核心是抽象语法树（AST）函数级切块与静态函数调用图。面向 Flask、requests、click 三个 Python 开源仓库，结合 BM25 / 向量检索 / 有限调用图扩展，生成带文件和行号引用的回答。

## 目录结构

```
src/           解析、检索、评测、状态快照脚本
data/repos/    克隆的第三方仓库（不提交，见 .gitignore）
data/index/    解析生成的函数级切块（不提交，可重新生成）
data/eval/     评测题与基线结果
docs/          仓库范围、实验设计、工作日志、决策记录
```

## 快速开始

```bash
# 1. 解析仓库（示例：Flask）
python src/parse_repo.py data/repos/flask --name flask -o data/index/flask_chunks.jsonl

# 2. 单题检索
python src/retrieve.py data/index/flask_chunks.jsonl "how does request context work" -k 5 --mode hybrid

# 3. 跑种子集评测
python src/evaluate.py --qa data/eval/qa_seed.jsonl -k 10

# 4. 查看项目状态
python src/status.py
```

## 文档

- [仓库选择与范围](docs/仓库选择.md)
- [对照实验设计](docs/实验设计.md)
- [工作日志](docs/工作日志.md)
- [决策记录](docs/决策记录.md)
- [交付清单](交付清单.md)

## 说明

- 仓库版本固定在 `docs/仓库选择.md` 记录的提交上；
- `data/repos/` 与 `data/index/` 不纳入版本控制，按上面的命令可重新生成；
- 不提交任何 API Key，配置示例中也不放密钥。
