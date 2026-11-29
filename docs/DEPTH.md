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

## 陷阱登记

| TRAP | 现象 | 朴素实现会怎样 | 本项目处理 | 处理位置 | 测试 |
|---|---|---|---|---|---|
| TRAP-42 | 未来撤销未获知 | 历史报价穿越读取未来撤证 | 按发布时间冻结，再取可见炉批版次 | `src/forging_catalog/heat_certificates/certificate_book.py` | `tests/test_heat_certificates.py::test_future_retraction_never_changes_historical_heat_snapshot` |
| TRAP-20 | 替代图出现轮回 | 从候选反推批准会循环并重复代价 | 按路径记录已访问牌号，限制累计风险和边数 | `src/forging_catalog/grade_paths/qualification.py` | `tests/test_grade_paths.py::test_cycle_does_not_repeat_grade_or_hide_valid_alternate` |
| TRAP-53 | 未通过排样的库存被加入 | 依赖整个库存总量造成原候选评分改变 | 仅关联真实排样，使用每单固定缩放 | `src/forging_catalog/forge_pick/release_rank.py` | `tests/test_forge_pick.py::test_cannot_change_existing_row_by_joining_irrelevant_stock` |
| TRAP-43 | 无通过四项校验的排样 | 无法初始化最佳推荐或计算空均值 | 返回待外采状态且保留拒绝原因 | `src/forging_catalog/forge_pick/release_rank.py` | `tests/test_forge_pick.py::test_no_qualified_layout_never_attempts_calculating_average_score` |
