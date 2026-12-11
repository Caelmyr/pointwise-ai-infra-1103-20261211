# 现场操作与数据约定

一只架子对应一件被查验的刀具及一份有序样件目录。样件具有唯一 ID、唯一采集序号和原样灰度。`0` 留给带材两端。分组 ID 的作用域是一轮模型，模型允许缺测，报告保留单边记录和阶段覆盖。

## 装片及设备读头

- `POST /shelves` 登记 JSON 架台。先上传 `examples/shelf.json`，再通过 `POST /shelves/rack/pass` 导入 `examples/prior.json` 等轮次。
- `POST /shelves/rack/compare/prior` 接受 `{"other":"stable"}`；`support` 用相同入参，返回每阶段缺测、共同覆盖和共同灰度格数。
- `dossier` 接受外部审查附件 `id,first,second,inspector,agreement,families`。`agreement` 是两整数比，`families` 成员为 `{"id":"...","members":["..."]}`。成员须恰好覆盖共同观测且互不重复。挂附件的印带员独立于审查员。
- `print` 接受显式样件清单与 `stock` 的三项 `leader,trailer,capacity`。卷前、卷后和已印的每个样件均写进带材。余量单列在 `stock`，索引按成品带从 0 开始，半开区间。
- `mount` 接受 `id,reel,reel_digest,station,orientation,trim_front,trim_back`。`orientation` 为正装 `1` 或反装 `-1`。裁切按装机后的物理头尾记数，只能裁空白。`mount-read` 接受 `start,end`，直接切装机后的物理格。

## 交验、接收与历史

`POST /shelves/rack/claim/<mount>` 接受 `id,purpose,recipient,select`。单件 `piece` 选择一个样件，接缝 `seam` 选择两个原始先后相邻且装片后顺序相同的样件，簇 `family` 选择一个已审查家族。每张交验票只读取一个不夹带别件的连续区间。`preview-claim` 展示意向窗口。`receipt` 看已领样实测，`receipt-view` 看值域，`source-check` 对照原始材料。`ack/<receipt>` 接受 `recipient,digest,desk`。

保留台账后可由 `deliveries-csv` 导出。`recipient-page` 可带 `recipient,limit,after` 做稳定分页。`pending-dispatches` 可按 `station,purpose,limit` 列出未核签票。`revision-index` 报告已落盘代次和内容指纹。`revision-delta` 接收 `{"snapshot":"..."}`，其中字符串是一份见证者已保存的同架 `.rack` 文本。

HTTP 的创建成功状态为 201，查询成功为 200。缺失 404，非法请求或不符合读窗约束 400，已冻结的 ID 冲突 409。HTTP 数据在 JSON 请求体内提交。CLI 和 HTTP 共享 `Console`，路径中架台 ID 和记录 ID 是分开的命令参数；正文接收文件路径或标准输入 `-`。
