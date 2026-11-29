# 锻造模具坯料替代推荐深度登记

- 领域：AI/ML - 搜索与推荐
- 规模：小型
- 使用者与场景：锻造车间工艺主管检索可从余料库复用的合金坯料。

## 功能模块

| 模块 | 使用者动作 | 入口 | 核心文件 | 测试 |
|---|---|---|---|---|
| M1 锻件用料单 | 解析坯料牌号、成形用量与最低材料资质 | `GET /api/module/billet_request` | `src/forging_catalog/billet_request/work_order.py` `src/forging_catalog/billet_request/service.py` `src/forging_catalog/billet_request/contracts.py` | `tests/test_billet_request.py` |
| M2 质保炉批回放 | 按炉批冻结质保最新版，隔离撤证和重复测量冲突 | `GET /api/module/heat_certificates` | `src/forging_catalog/heat_certificates/certificate_book.py` `src/forging_catalog/heat_certificates/service.py` `src/forging_catalog/heat_certificates/contracts.py` | `tests/test_heat_certificates.py` |
| M3 牌号替代图检索 | 沿工艺批准的有向替代边搜索带热处理代价的可复用牌号 | `GET /api/module/grade_paths` | `src/forging_catalog/grade_paths/qualification.py` `src/forging_catalog/grade_paths/service.py` `src/forging_catalog/grade_paths/contracts.py` | `tests/test_grade_paths.py` |
| M4 余料实体适配 | 交叉核对仓位、实物截面尺寸、夹持区和最大锻造余量 | `GET /api/module/stock_geometry` | `src/forging_catalog/stock_geometry/stock_shapes.py` `src/forging_catalog/stock_geometry/service.py` `src/forging_catalog/stock_geometry/contracts.py` | `tests/test_stock_geometry.py` |
| M5 锯切排样 | 根据锯缝、尾部可复用尺寸和数量，枚举整同炉批切割计划 | `GET /api/module/cut_yield` | `src/forging_catalog/cut_yield/cut_patterns.py` `src/forging_catalog/cut_yield/service.py` `src/forging_catalog/cut_yield/contracts.py` | `tests/test_cut_yield.py` |
| M6 工艺放行建议 | 跨模块核对单炉批锯切、审批链和执行时刻，给出放行优先队列 | `GET /api/module/forge_pick` | `src/forging_catalog/forge_pick/release_rank.py` `src/forging_catalog/forge_pick/service.py` `src/forging_catalog/forge_pick/contracts.py` | `tests/test_forge_pick.py` |
| M7 同班热处理放行单 | 把同班多张工单排进各炉次剩余炉位，冲突时裁定换快线或等下一炉，并发布可回查的放行单 | `GET /api/shift?case_key=day` `POST /api/shift` `GET /api/shift/day.csv` `cli shift` | `src/forging_catalog/heat_schedule/planner.py` `src/forging_catalog/heat_schedule/service.py` `src/forging_catalog/heat_schedule/furnaces.py` `src/forging_catalog/heat_schedule/publish.py` `src/forging_catalog/heat_schedule/contracts.py` | `tests/test_heat_schedule.py` `tests/test_heat_schedule_service.py` |

## 排程口径

`heat_schedule` 把 `forge_pick` 的逐单候选升级为同班合排：

1. 先令本班准时放行的工单数最多，避免为低优先单占掉别单唯一能用的炉位。
2. 再令替代链累计风险最小：能等下一炉走低风险路线就不挤快线，因此“哪些单换路线、哪些单等下一炉”由同一目标函数裁决。
3. 再令替代热处理附加时长与放行时刻最早；最后按单号与排位固定次序，保证同一输入重放结果一致。
4. 入炉硬约束：坯料到齐且锯够件数、替代热处理在开炉前完成、炉批质保覆盖放行时刻、炉次放行不晚于交期。
5. 已开炉/已结束的炉次连同原占位原样带入放行单；只有待开炉炉次的空位参与新排程，同一炉位不得被两张工单同时占用。
6. 发布前复核炉位唯一、工单唯一、质保覆盖放行；复核或外部签审失败时保留上一版放行单。
7. 逐单落位可查：`assignments` 给出每单的炉次、炉位、余料与路线，未排工单在 `reason` 写明是交期、质保、坯料还是炉位原因。


## 陷阱登记

| TRAP | 现象 | 朴素实现会怎样 | 本项目处理 | 处理位置 | 测试 |
|---|---|---|---|---|---|
| TRAP-42 | 未来撤销未获知 | 历史报价穿越读取未来撤证 | 按发布时间冻结，再取可见炉批版次 | `src/forging_catalog/heat_certificates/certificate_book.py` | `tests/test_heat_certificates.py::test_future_retraction_never_changes_historical_heat_snapshot` |
| TRAP-20 | 替代图出现轮回 | 从候选反推批准会循环并重复代价 | 按路径记录已访问牌号，限制累计风险和边数 | `src/forging_catalog/grade_paths/qualification.py` | `tests/test_grade_paths.py::test_cycle_does_not_repeat_grade_or_hide_valid_alternate` |
| TRAP-53 | 未通过排样的库存被加入 | 依赖整个库存总量造成原候选评分改变 | 仅关联真实排样，使用每单固定缩放 | `src/forging_catalog/forge_pick/release_rank.py` | `tests/test_forge_pick.py::test_cannot_change_existing_row_by_joining_irrelevant_stock` |
| TRAP-43 | 无通过四项校验的排样 | 无法初始化最佳推荐或计算空均值 | 返回待外采状态且保留拒绝原因 | `src/forging_catalog/forge_pick/release_rank.py` | `tests/test_forge_pick.py::test_no_qualified_layout_never_attempts_calculating_average_score` |
| TRAP-61 | 两张工单抢同一炉次最后一个炉位 | 逐单排序各自选中同一炉位，放行单重复占用或漏单 | 同班联合排程，炉位容量作为硬约束，按准时单数→累计风险→放行时刻择优 | `src/forging_catalog/heat_schedule/planner.py` | `tests/test_heat_schedule.py::test_no_slot_never_double_booked_when_two_orders_share_one_run` |
| TRAP-62 | 为赶交期自动改快线 | 只看单张工单就换高风险路线，挤掉别单唯一可用的炉位 | 排程目标先保准时单数、再压累计风险，只有低风险路线真赶不上才记换线 | `src/forging_catalog/heat_schedule/planner.py` | `tests/test_heat_schedule.py::test_patient_order_prefers_its_low_risk_route_when_waiting_costs_nothing` |
| TRAP-63 | 已开炉安排被重排 | 重新排程覆盖已执行炉次或重复占用其炉位 | 已开炉/已结束炉次与其占位冻结带入放行单，只排待开炉空位 | `src/forging_catalog/heat_schedule/furnaces.py` | `tests/test_heat_schedule_service.py::test_started_furnace_run_is_carried_and_keeps_its_bookings` |
| TRAP-64 | 新排程发布失败 | 旧放行单被半成品覆盖，车间拿到不完整安排 | 发布前复核炉位/工单唯一与质保覆盖，失败保留上一版并写明原因 | `src/forging_catalog/heat_schedule/publish.py` | `tests/test_heat_schedule_service.py::test_failed_publish_keeps_previous_release_document` |
| TRAP-65 | 坯料未到或未锯够件数就排炉 | 按订单量排进炉次，实际备料不足 | 排程只接受整炉批排样且锯够件数的余料，到齐时点作为进炉前置 | `src/forging_catalog/heat_schedule/service.py` | `tests/test_heat_schedule.py::test_late_billet_or_slow_heat_treatment_misses_the_run` |
