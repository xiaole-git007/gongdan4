# 统一 API

本机 8400，资源路径以 /api 开始。完整请求约束见 openapi.json。除登录及模式外均要求有效的 HttpOnly 会话 Cookie。默认八小时过期。错误返回 detail。401 为未登录，404 为记录不存在，409 为修订冲突或状态不允许，413 为文件过大，422 为格式或参数错误。

|方法与路径|输入与用途|
|---|---|
|GET /mode、POST /login、POST /logout|模式查询、表单 account 与 secret、注销|
|GET /products、POST /products|列表与 JSON 建档。code、name、batch、kind，类型为 cast 或 pcb|
|GET /tasks、POST /tasks|列表及 multipart 创建。product、image、audio、value、lo、hi，可选 gauge。返回 202 与 inspection_id|
|GET /tasks/{id}|state、trace、hashes、visual、audio、measure、fusion、agent、reviews。失败时含 error|
|POST /tasks/{id}/retry|只重试失败任务，保留编号|
|POST /tasks/{id}/review|JSON 传 reviewer、action、opinion、revision。revision 等于已有记录数。选项为复测、维持拦截、教学判定一致、进一步核验|
|GET /tasks/{id}/files/{key}|image、heat、audio、gauge、view 或 report。报告需已完成|
|GET /status、GET /sample/{name}|模型健康、资源占用或教学文件|

内网模型节点统一提供 GET /health、GET /metrics 和 POST /infer。视觉与音频接收 Base64 原件，结构化输出带 inspection_id 和 ms。融合与诊断拒绝跨任务混用。投递后按约 1.6 秒轮询，失败显示异常和重试入口。文件限单个 16 MiB、图像 1600 万像素、PCM WAV 最长 120 秒。无检测框时 PCB 置信为空，转复核。

示例建档请求体
```json
{"code":"P-01","name":"泵体叶轮","batch":"LAB-01","kind":"cast"}
```
实际创建响应示例
```json
{"inspection_id":"IQ-77F2957A1C034D"}
```


## 2026-12-28　角色与水泵外域核验

本机无口令模式为教学演示，保留单机质检与复核入口，只监听本机。内网 Compose 首次运行创建独立口令。已有部署使用旧版 .env 时，由管理员在原配置中补上互不相同的 REVIEWER_PASSWORD、ADMIN_PASSWORD，保留原数据库和存储配置。前端下拉选择角色。质检员 inspector 以 QC_PASSWORD 登录，可以建档、提交和重试。审核员 reviewer 负责复核，不能提单。管理员 admin 可执行两类工作，点击账号按钮查看统计。新接口 GET /api/me 返回当前权限，GET /api/admin/summary 仅管理员可用，权限不足返回 403。所有真实复核需由本人填写。

本地 D05 水泵开发包与评估训练包共 7,218 条 PCM 指纹。服务入口只在命中已登记的外域原始录音时强制复核。外测 1,200 条和额外训练抽样 4 条全部触发复核。该判断无法保证覆盖变速、重编码或全新录音。运行 python -X utf8 tests/external_pump.py 可从 D:/工单练习/音频数据 独立复算，支持 --data 和 --out。重建版本清单时可附 --prepare，重建后须重新核对权重清单。详见 docs/external 和 docs/逐项验收.md。
