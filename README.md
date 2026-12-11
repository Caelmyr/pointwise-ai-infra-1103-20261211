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
