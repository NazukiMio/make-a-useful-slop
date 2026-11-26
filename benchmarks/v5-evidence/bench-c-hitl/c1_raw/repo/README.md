# 吐司每日限量预约小工具 (`toastbook`)

帮店员登记每日限量 **20 个**吐司的预约、取消与到店核销，防止超卖和重复领货。

## 快速上手

```bash
go build -o toastbook .
```

### 1. 登记预约（支持选「今天」「明天」或具体日期）
```bash
./toastbook reserve -name 王阿姨 -qty 2 -date 今天
./toastbook reserve -name 13800001234 -qty 3 -date 明天
```

### 2. 到店核销（报预约号核销，领过会自动提醒）
```bash
./toastbook pickup -code T001
```

### 3. 取消预约（名额立刻退回当天库存）
```bash
./toastbook cancel -code T001
```

### 4. 查看当日汇总（剩余可约 / 已约待取 / 已领走）
```bash
./toastbook summary -date 今天
```
