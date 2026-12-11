# WearReel 刀口显微带工作台

登记刀口样件及模型两轮分组，查阅分组规模和样件覆盖，按已批准清单装片。交验员在一个实际读窗内领样，接收台账保存取回的灰度序列及核签。

## 本机运行

```sh
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
python3 -m unittest discover -s tests -v
python3 -m wearreel demo
python3 -m wearreel bench --rows 14000
python3 -m wearreel fuzz --trials 120
```

## 刀口重跑漂移与试用带

漂移诊断按样件身份对齐两轮，输出机会校正后的精确整数比（`examples/prior.json` 对 `stable` 为 `1`，对 `mixed` 为 `-1/4`）。试用带只有在共同覆盖全部样件且一致性至少 `3/4` 时才实际出带；制带时冻结策略承诺（哪些接缝、家族可领，哪些领不到及原因）。

```sh
python3 -m wearreel --vault state/night load examples/shelf.json
python3 -m wearreel --vault state/night pass rack examples/prior.json
python3 -m wearreel --vault state/night pass rack examples/stable.json
printf '{"other":"stable"}\n' | python3 -m wearreel --vault state/night drift rack prior -
printf '{"id":"night-tape","operator":"night-printer","first":"prior","second":"stable"}\n' \
  | python3 -m wearreel --vault state/night trial rack -
python3 -m wearreel --vault state/night reel rack night-tape
```

两个可复跑的端到端脚本（临时状态目录，互不污染）：

```sh
scripts/night_run.sh    # 判定->出带->挂载->工艺台/建模台领取->重开查询
scripts/verify_bench.sh # HTTP 反装验机：不对称裁白、edge-b 读头交验、重启与防伪矩阵
```


## 查阅样片

Python 3.11，使用标准库。下面将 `examples/` 的样件登记到本地状态目录，再查询历史通览与装带情况。

```sh
python3 -m wearreel --vault state/shelves load examples/shelf.json
python3 -m wearreel --vault state/shelves pass rack examples/prior.json
python3 -m wearreel --vault state/shelves pass rack examples/stable.json
python3 -m wearreel --vault state/shelves summary rack prior
printf '{"other":"stable"}\n' | python3 -m wearreel --vault state/shelves compare rack prior -
python3 -m wearreel --vault state/shelves print rack examples/manual.json
python3 -m wearreel --vault state/shelves stock rack manual
```

本地服务用同一个仓库存储。`routes` 枚举接口和方法。

```sh
python3 -m wearreel --vault state/shelves serve --port 22503
curl http://127.0.0.1:22503/healthz
curl http://127.0.0.1:22503/shelves/rack/summary/prior
curl http://127.0.0.1:22503/shelves/rack/deliveries-csv
```

- [现场操作与数据约定](docs/SPEC.md)
- [模块结构与状态边界](docs/DESIGN.md)

## Docker Compose（可选）

```sh
docker compose up --build
```

端口映射为 `127.0.0.1:22503`。
