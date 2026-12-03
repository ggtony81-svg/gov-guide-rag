-- 政务服务智能导办与信息发布系统 数据库结构
-- 与任务书「设计知识块表、别名表、事项表、公告表、问答记录表」一一对应，另加账号、待答复问题两张表支撑三个角色。
-- 用法：python tools/init_db.py（建库 + 建表 + 导入 60 事项 / 241 知识块 / 45 别名）

CREATE TABLE IF NOT EXISTS item (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(200) NOT NULL UNIQUE COMMENT '事项名称（官方口径）',
    dept        VARCHAR(200) COMMENT '办理部门',
    type        VARCHAR(50)  COMMENT '事项类型',
    city        VARCHAR(50)  DEFAULT '苏州',
    url         VARCHAR(600) COMMENT '指南原文 URL',
    fetch_date  DATE         COMMENT '抓取日期',
    created_at  DATETIME     DEFAULT CURRENT_TIMESTAMP,
    KEY idx_dept (dept),
    KEY idx_type (type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='事项表';

CREATE TABLE IF NOT EXISTS chunk (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    item_name   VARCHAR(200) NOT NULL COMMENT '所属事项',
    kind        VARCHAR(20)  NOT NULL COMMENT '概览/受理条件/申请材料/办理流程/设定依据/常见问题',
    text        MEDIUMTEXT   COMMENT '块正文（原文，不改写）',
    url         VARCHAR(600),
    dept        VARCHAR(200),
    seq         INT          DEFAULT 0 COMMENT '同一事项内的顺序',
    created_at  DATETIME     DEFAULT CURRENT_TIMESTAMP,
    KEY idx_item (item_name),
    KEY idx_kind (kind)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='知识块表';

CREATE TABLE IF NOT EXISTS alias (
    term        VARCHAR(100) PRIMARY KEY COMMENT '群众口语',
    expansions  VARCHAR(500) NOT NULL COMMENT '官方用词，JSON 数组',
    updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='事项别名表（查询扩展用）';

CREATE TABLE IF NOT EXISTS notice (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    title        VARCHAR(300) NOT NULL,
    body         TEXT,
    category     VARCHAR(50)  DEFAULT '通知',
    item_name    VARCHAR(200) COMMENT '关联事项，空表示不关联',
    publisher    VARCHAR(100),
    publish_time DATETIME,
    status       VARCHAR(20)  DEFAULT '已发布' COMMENT '已发布/已下架',
    off_time     DATETIME,
    KEY idx_status (status),
    KEY idx_item (item_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='公告表（信息发布）';

CREATE TABLE IF NOT EXISTS qa_log (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    query          VARCHAR(500) NOT NULL,
    top_item       VARCHAR(200),
    answer         TEXT,
    citations      VARCHAR(300) COMMENT '引用编号 JSON，如 [1,3]',
    evidence_count INT          DEFAULT 0,
    refused        TINYINT      DEFAULT 0,
    refuse_reason  VARCHAR(300),
    judge_reason   VARCHAR(300),
    latency_ms     INT          DEFAULT 0,
    checked_result VARCHAR(20)  COMMENT '抽检结果：对/错/不全',
    checked_by     VARCHAR(50),
    created_at     DATETIME     DEFAULT CURRENT_TIMESTAMP,
    KEY idx_created (created_at),
    KEY idx_item (top_item)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='问答记录表';

CREATE TABLE IF NOT EXISTS question (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    query       VARCHAR(500) NOT NULL,
    guess_item  VARCHAR(200) COMMENT '系统猜的事项（可能为空）',
    reason      VARCHAR(300) COMMENT '系统没答上来的原因',
    status      VARCHAR(20)  DEFAULT '待答复' COMMENT '待答复/已答复',
    answer      TEXT,
    answered_by VARCHAR(50),
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
    answered_at DATETIME,
    KEY idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='转人工问题表（导办员待办）';

CREATE TABLE IF NOT EXISTS account (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(128) NOT NULL,
    role          VARCHAR(20)  DEFAULT '管理员' COMMENT '管理员/导办员',
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='后台账号表（群众不登录）';

CREATE TABLE IF NOT EXISTS session (
    token      CHAR(32) PRIMARY KEY,
    username   VARCHAR(50) NOT NULL,
    role       VARCHAR(20) NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    KEY idx_user (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='登录会话表：重启后端不掉线，12 小时过期';