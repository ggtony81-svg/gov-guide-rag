"""问法分类：区分「问一个具体事项」和「问一类政策/事项」。

泛问（如「残疾人有啥补贴」）没有单个对应事项，按事项粒度判定会被误拒；
导办和问答都先把这类问题识别出来，改为列 top3 候选，不生成单一答案。
"""
CATEGORY_HINTS = (
    "有啥", "有哪些", "哪些补贴", "什么补贴", "有哪些政策", "什么政策",
    "清单", "一览", "汇总",
)
# 出现这些词说明问的是某个具体事项的细节，不能当泛问
CATEGORY_EXCLUDE = (
    "材料", "条件", "流程", "地点", "时限", "电话", "办理", "申请",
    "怎么", "如何", "在哪", "多久", "多少钱", "需要带",
)


def is_category_query(query):
    q = (query or "").strip()
    if not q:
        return False
    return any(h in q for h in CATEGORY_HINTS) and not any(x in q for x in CATEGORY_EXCLUDE)