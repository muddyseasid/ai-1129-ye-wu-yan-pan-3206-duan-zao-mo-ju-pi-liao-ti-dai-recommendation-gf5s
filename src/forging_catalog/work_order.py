CODE = '3206'
PROJECT = '锻造模具坯料替代推荐'
ROLE = '锻造车间工艺主管'
UI = False
MODULES = {'billet_request': {'label': '锻件用料单',
                    'purpose': '解析坯料牌号、成形用量与最低材料资质',
                    'core': 'work_order.py'},
 'heat_certificates': {'label': '质保炉批回放',
                       'purpose': '按炉批冻结质保最新版，隔离撤证和重复测量冲突',
                       'core': 'certificate_book.py'},
 'grade_paths': {'label': '牌号替代图检索',
                 'purpose': '沿工艺批准的有向替代边搜索带热处理代价的可复用牌号',
                 'core': 'qualification.py'},
 'stock_geometry': {'label': '余料实体适配',
                    'purpose': '交叉核对仓位、实物截面尺寸、夹持区和最大锻造余量',
                    'core': 'stock_shapes.py'},
 'cut_yield': {'label': '锯切排样',
               'purpose': '根据锯缝、尾部可复用尺寸和数量，枚举整同炉批切割计划',
               'core': 'cut_patterns.py'},
 'forge_pick': {'label': '工艺放行建议',
                'purpose': '跨模块核对单炉批锯切、审批链和执行时刻，给出放行优先队列',
                'core': 'release_rank.py'}}

# 排程是跨工单入口，不进入单工单逐阶段回放。
SHIFT_MODULE = {'label': '同班热处理放行单',
                'purpose': '按炉次剩余炉位合排同班工单，冲突时裁定换线或等下一炉',
                'core': 'planner.py'}
