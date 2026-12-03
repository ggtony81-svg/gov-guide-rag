"""CrossEncoder 重排：BM25 召回 top-K，bge-reranker-base 打分。"""
import os

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

MODEL_DIR = os.path.join(
    os.path.expanduser("~"), ".cache", "huggingface", "hub",
    "models--BAAI--bge-reranker-base", "snapshots",
    "2cfc18c9415c912f9d8155881c133215df768a70",
)

_tokenizer = None
_model = None


def load():
    global _tokenizer, _model
    if _model is None:
        _tokenizer = AutoTokenizer.from_pretrained(MODEL_DIR, local_files_only=True)
        _model = AutoModelForSequenceClassification.from_pretrained(MODEL_DIR, local_files_only=True)
        _model.eval()
        torch.set_num_threads(os.cpu_count() or 4)
    return _tokenizer, _model


@torch.no_grad()
def rerank_scores(query, docs, batch_size=8):
    tok, model = load()
    out = []
    for i in range(0, len(docs), batch_size):
        batch = docs[i:i + batch_size]
        pairs = [[query, d] for d in batch]
        enc = tok(pairs, padding=True, truncation=True, max_length=512, return_tensors="pt")
        logits = model(**enc).logits.view(-1)
        out.extend(torch.sigmoid(logits).tolist())
    return out


if __name__ == "__main__":
    import time

    q = "医保卡里的钱能取出来吗"
    docs = [
        "【基本养老保险个人账户（个人账户余额）一次性支付核定】受理条件：参保人员死亡或出国定居。",
        "【基本医疗保险参保人员个人账户一次性支取】受理条件：参保人员出国定居、死亡或跨省转移。",
        "【提前还清住房公积金贷款】申请材料：身份证。",
    ]
    t0 = time.time()
    s = rerank_scores(q, docs)
    print("耗时 %.2fs" % (time.time() - t0))
    for d, x in zip(docs, s):
        print(f"  {x:.3f}  {d[:34]}")