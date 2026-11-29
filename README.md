# 锻造模具坯料替代推荐

锻造车间工艺主管用它检索可从余料库复用的合金坯料。牌号替代有向图、炉批质保版本、加工余量和切割损耗。内置单据为确定性模拟数据，包含常规单据、边界单据和零结果单据。

```sh
docker compose up --build -d
docker compose exec -T app python -m forging_catalog.cli replay normal
docker compose exec -T app python -m forging_catalog.cli inspect grade_paths --case edge
docker compose exec -T app python -m forging_catalog.cli shift day
docker compose exec -T app python -m forging_catalog.cli shift day --format csv
docker compose exec -T app pytest -q
```

提供命令行及 HTTP 接口。 `http://127.0.0.1:18245/docs` 可查看离线接口索引，`/openapi.json` 提供完整接口描述。

- `GET /api/replay/normal` 回放默认单据。`edge` 和 `empty` 分别用于验证异常和零结果。
- `GET /api/module/<模块目录名>` 返回模块证据。通过 `case_key` 指定样例。
- `POST /api/run` 接受与 `sample_data/cases.json` 任一单据同形的 JSON。
- `GET /api/export/normal.csv` 导出候选，`.json` 下载全链路证据，`.jsonl` 导出逐项决策。
- `GET /api/shift?case_key=day` 排出同班热处理放行单（`day`/`night`/`failed`）；`POST /api/shift` 接受 `sample_data/shifts.json` 同形 JSON；`GET /api/shift/day.csv` 导出放行单。

[业务规格](docs/SPEC.md) · [模块与回归清单](docs/DEPTH.md)
