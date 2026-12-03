"""建库、建表、导入指南数据。可重复跑。

    python tools/init_db.py            # 补缺的数据（已有的块不重复插）
    python tools/init_db.py --reset    # 删库重建（只动 gov_guide，不碰别的库）

真正的逻辑在 app/services/ingest.py，管理员的「重新导入」接口用的是同一套。
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from app.core import config
from app.services import ingest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="删库重建")
    args = ap.parse_args()

    print("数据库：%s@%s:%s/%s" % (config.DB["user"], config.DB["host"],
                                   config.DB["port"], config.DB_NAME))
    result = ingest.run(reset=args.reset)
    stat = result["total"]

    # 向量条数必须与知识块一致，否则检索时对不上
    need = (not config.VECTORS.exists()) or np.load(config.VECTORS).shape[0] != stat["chunks"]
    if need:
        from app.services import indexing
        info = indexing.rebuild()
        print("向量索引已重建：%d 条 / %d 维 / %d ms"
              % (info["vectors"], info["dim"], info["elapsed_ms"]))
    else:
        print("向量索引条数一致，跳过重建")

    print("表 %d 张｜新增事项 %d、知识块 %d、别名 %d、公告 %d"
          % (result["tables"], result["new_items"], result["new_chunks"],
             result["new_aliases"], result["new_notices"]))
    print("合计：%s" % stat)


if __name__ == "__main__":
    main()