# 全球城市营业与作息时间数据库

每一行是一家带营业时间的门店或公共服务点。时间来自公开数据里已经写好的 `opening_hours`，再拆成周一到周日的开门、关门、周营业小时和是否跨夜。

门店全表共 3,233,326 行，覆盖 244 个国家或地区。其中 3,205,232 行成功解析出周营业时间。城市汇总共 52,567 个城市点。仓库里有 `data/cities.parquet`、`data/cities.csv` 和 2,000 行门店样例 `data/stores_sample.csv`。门店全表 `stores.parquet` 超过 GitHub 单文件 100 MB 限制，放在 [Release 2026-12-24](https://github.com/xiaoyangyyy/business-hours/releases/tag/2026-12-24)。原先缺国家的 70,448 行里，有 63,514 行按坐标落到 Natural Earth 国界，国家名再统一成 GeoNames 写法。仍缺国家的有 6,934 行。

观察日记为 2026-12-24。品牌官网时间取 All The Places 2026-12-05 那一周的公开包，这一周在圣诞档期之前，用来代表常规周营业时间。OpenStreetMap 取 Layercake 当日 POI 表。

## 来源

| 来源 | 行数 | 说明 |
| --- | ---: | --- |
| OpenStreetMap Layercake POI | 2,048,872 | 志愿者标注的营业时间 |
| All The Places | 1,184,454 | 品牌官网门店页采集，CC0 |

同一业态、坐标落到约 11 米格子里的重复点，优先保留 All The Places。

收录业态：超市、便利店、咖啡馆、餐厅、药店、银行、医院门诊、购物中心、健身房、加油站、图书馆、邮局、政府服务机构、理发店。

你点名的六个超市入口里，NTUC FairPrice、Tesco、Target、Coles 在公开包里有成批门店时间。Assaí 主要靠 OpenStreetMap，大约 120 家。Food Lover's Market 在 All The Places 这一周没有写出营业时间，OpenStreetMap 里只留下几家。

城市按坐标配到 GeoNames 人口不少于 15,000 的最近地点，距离超过 40 公里则退回原始地址里的城市名。纽约这类大都会会被拆成多个地名，所以 `New York City` 本身的样本量会小于整个都会区。

## 门店表

| 字段 | 含义 |
| --- | --- |
| `country` / `city` | 国家和城市 |
| `business_type` | 业态 |
| `longitude` / `latitude` | 坐标 |
| `monday_open` / `monday_close` … `sunday_open` / `sunday_close` | 当天开门和关门。跨夜关门写成 `02:00+1`。全天营业写成 `00:00` 到 `24:00` |
| `holiday_open` | 原文写了公共假日规则时，记下假日是否营业。没写则留空 |
| `weekly_hours` | 一周营业小时 |
| `overnight` | 是否跨夜 |
| `open_3am` | 一周中是否有凌晨 3 点仍营业 |
| `observed_date` | 2026-12-24 |
| `opening_hours` | 来源原文 |
| `source` | `alltheplaces` 或 `openstreetmap` |

公共假日规则只在 85,425 行里出现。多数门店页和地图标注只写常规周时间。

## 城市表里能直接比较的量

排名只看至少 200 家已解析门店的城市。

- 起床早晚：周一在 04:00 到 12:00 之间开门的门店，取开门时间中位数 `median_wake`
- 打烊早晚：周一关门时间中位数 `median_monday_close`
- 周日是否停业：`sunday_closed_share`
- 凌晨三点能否买到基本生活物资：便利店、超市、药店、加油站在凌晨 3 点仍营业的比例 `basic_open_3am_share`

按这套口径，样本足够的城市里：

- 周一开门中位数最早的一批在波兰，例如 Radom、Słupsk，中位数 06:00
- 周一关门中位数最晚的一批在日本、美国部分城市、沙特和台湾，中位数到 24:00
- 周日停业比例高的有利比里亚蒙罗维亚、法国不少城镇，以及阿克拉
- 凌晨三点基本生活点仍大量开门的，有拉斯维加斯、芭堤雅、台湾若干城市，以及东京

东京样本里，周一开门中位数 08:00，关门中位数 23:00，基本生活点凌晨 3 点仍营业的比例约 40%。柏林周日停业比例约 45%。巴黎基本生活点凌晨 3 点仍营业的比例约 2%。

这些比较受公开标注覆盖影响。连锁店和欧洲、北美、日本更密，许多城市的独立小店没有营业时间。地图标注也可能过期。

## 复现

```
python download.py
python extract.py
python build.py
```

原始包和本地全表写在 `E:\business-hours-data`。下载支持断点续传。公开下载用上面的 Release。

## 许可

OpenStreetMap 数据 © OpenStreetMap contributors，ODbL。All The Places 公开包为 CC0。GeoNames 城市表按其公开条款使用。Natural Earth 国界为公有领域。
