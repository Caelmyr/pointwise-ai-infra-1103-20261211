# 现场操作与数据约定

一只架子对应一件被查验的刀具及一份有序样件目录。样件具有唯一 ID、唯一采集序号和原样灰度。`0` 留给带材两端。分组 ID 的作用域是一轮模型，模型允许缺测，报告保留单边记录和阶段覆盖。

## 同簇漂移诊断

`POST /shelves/rack/drift/prior` 接受 `{"other":"stable"}`，按样件身份对齐两轮记录，只使用双方均有观测的共同样本。返回有效件数、两侧独有件、无序对总数、两轮各簇在共同样本中的大小、四种同簇／异簇组合数（`same_same,same_different,different_same,different_different`）、固定两侧簇大小的机会基准期望（精确分数）以及机会校正一致性（约分整数比，即调整 Rand 指数）。共同样本少于两件记 `unsupported`；分母为零且两轮成对关系完全相同记 `identical`。诊断不读取簇标签，改簇号或重排行序结果不变。

## 试用带与制带策略

`trial` 接受 `id,operator,first,second` 及可选 `strategy`（`family-hold` 默认，或 `source-order`）。工作台从已登记的两轮直接判定：共同覆盖必须恰好等于架台全部样件，且漂移一致性至少 `3/4`；不合格请求返回 400 并带原因，不占带、不写记录。每个架台的试用轮只封存一条试用带，重复请求 409；手工 `print`、外部 `dossier`、已签票和原样件查询继续可用。

家族按两轮都同组的样件组成，身份由排序后成员的摘要派生（`fam-<hex>`）；标签仅随记录展示，改标签不改变成员。试用带复用印带与指纹机制，并冻结 `trial.commitments`：制带顺序、每条原始接缝可否交付（含原因）、每个家族是否为连续窗（含带位）。`family-hold` 保证每个家族连续可领，并在该约束下尽量保留原方向接缝；`source-order` 保留全部五条接缝但家族不再连续。重启后 `reel/<id>` 仍可读回承诺，已领票在 `receipt/<id>` 与 `deliveries-csv` 中不变。

## 装片及设备读头

- `POST /shelves` 登记 JSON 架台。先上传 `examples/shelf.json`，再通过 `POST /shelves/rack/pass` 导入 `examples/prior.json` 等轮次。
- `POST /shelves/rack/compare/prior` 接受 `{"other":"stable"}`；`support` 用相同入参，返回每阶段缺测、共同覆盖和共同灰度格数。
- `dossier` 接受外部审查附件 `id,first,second,inspector,agreement,families`。`agreement` 是两整数比，`families` 成员为 `{"id":"...","members":["..."]}`。成员须恰好覆盖共同观测且互不重复。挂附件的印带员独立于审查员。
- `print` 接受显式样件清单与 `stock` 的三项 `leader,trailer,capacity`。卷前、卷后和已印的每个样件均写进带材。余量单列在 `stock`，索引按成品带从 0 开始，半开区间。
- `mount` 接受 `id,reel,reel_digest,station,orientation,trim_front,trim_back`。`orientation` 为正装 `1` 或反装 `-1`。裁切按装机后的物理头尾记数，只能裁空白。`mount-read` 接受 `start,end`，直接切装机后的物理格。交验票的读窗同时记录 `native`（原带半开坐标）与 `physical`（装机后读头坐标）：反装时读头直接读到逆序灰度，交付前恢复为原样方向与顺序；正装两坐标相同。

## 交验、接收与历史

`POST /shelves/rack/claim/<mount>` 接受 `id,purpose,recipient,select`。单件 `piece` 选择一个样件，接缝 `seam` 选择两个原始先后相邻且装片后顺序相同的样件，簇 `family` 选择一个已审查家族。每张交验票只读取一个不夹带别件的连续区间。`preview-claim` 展示意向窗口。`receipt` 看已领样实测，`receipt-view` 看值域，`source-check` 对照原始材料。`ack/<receipt>` 接受 `recipient,digest,desk`。

保留台账后可由 `deliveries-csv` 导出。`recipient-page` 可带 `recipient,limit,after` 做稳定分页。`pending-dispatches` 可按 `station,purpose,limit` 列出未核签票。`revision-index` 报告已落盘代次和内容指纹。`revision-delta` 接收 `{"snapshot":"..."}`，其中字符串是一份见证者已保存的同架 `.rack` 文本。

HTTP 的创建成功状态为 201，查询成功为 200。缺失 404，非法请求或不符合读窗约束 400，已冻结的 ID 冲突 409。HTTP 数据在 JSON 请求体内提交。CLI 和 HTTP 共享 `Console`，路径中架台 ID 和记录 ID 是分开的命令参数；正文接收文件路径或标准输入 `-`。
