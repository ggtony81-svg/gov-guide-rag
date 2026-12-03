"""CrossEncoder 重排：把「问题 + 候选原文」成对送进模型打分。

前面两路召回各排各的，名次不可比；重排一次只看一对，判断更准。
模型 bge-reranker-base，CPU 上单对约 0.23 秒（11/02 实测）。
"""
import os

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

_TOKENIZER = None
_MODEL = None


def load():
    global _TOKENIZER, _MODEL
    if _MODEL is None:
        _TOKENIZER = AutoTokenizer.from_pretrained("BAAI/bge-reranker-base", local_files_only=True)
        _MODEL = AutoModelForSequenceClassification.from_pretrained(
            "BAAI/bge-reranker-base", local_files_only=True)
        _MODEL.eval()
        torch.set_num_threads(os.cpu_count() or 4)
    return _TOKENIZER, _MODEL


@torch.no_grad()
def rerank_scores(query, docs, batch_size=8):
    tok, mdl = load()
    out = []
    for i in range(0, len(docs), batch_size):
        pairs = [[query, d] for d in docs[i:i + batch_size]]
        enc = tok(pairs, padding=True, truncation=True, max_length=512, return_tensors="pt")
        logits = mdl(**enc).logits.view(-1)
        out.extend(torch.sigmoid(logits).tolist())
    return out