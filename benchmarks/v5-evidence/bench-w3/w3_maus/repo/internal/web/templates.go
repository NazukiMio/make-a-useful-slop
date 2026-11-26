package web

import (
	"html/template"

	"subdesk/internal/sub"
)

var indexTemplate = template.Must(template.New("index").Funcs(template.FuncMap{
	"yuan": sub.FormatYuan,
}).Parse(`<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SubDesk · 拼车订阅小账本</title>
<style>
  :root {
    --bg: #f6f7f9;
    --card: #ffffff;
    --ink: #17202a;
    --muted: #5d6b7a;
    --border: #e3e8ef;
    --accent: #2563eb;
    --accent-hover: #1d4ed8;
    --warn-bg: #fff7ed;
    --warn-border: #fdba74;
    --warn-ink: #9a3412;
    --err-bg: #fef2f2;
    --err-border: #fca5a5;
    --err-ink: #991b1b;
    --ok-bg: #ecfdf5;
    --ok-border: #6ee7b7;
    --ok-ink: #065f46;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Segoe UI", sans-serif;
    line-height: 1.5;
  }
  .wrap { max-width: 960px; margin: 0 auto; padding: 28px 18px 56px; }
  header { margin-bottom: 20px; }
  header h1 { margin: 0 0 4px; font-size: 24px; letter-spacing: -0.01em; }
  header p { margin: 0; color: var(--muted); font-size: 14px; }
  .stats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
    gap: 12px;
    margin-bottom: 20px;
  }
  .stat {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px 18px;
  }
  .stat .label { font-size: 13px; color: var(--muted); }
  .stat .val { font-size: 26px; font-weight: 700; margin-top: 4px; }
  .stat.warn { background: var(--warn-bg); border-color: var(--warn-border); }
  .stat.warn .val { color: var(--warn-ink); }
  .banner {
    border-radius: 10px;
    padding: 12px 16px;
    margin-bottom: 16px;
    font-size: 14px;
    border: 1px solid transparent;
  }
  .banner.err { background: var(--err-bg); border-color: var(--err-border); color: var(--err-ink); }
  .banner.ok { background: var(--ok-bg); border-color: var(--ok-border); color: var(--ok-ink); }
  .banner.warn { background: var(--warn-bg); border-color: var(--warn-border); color: var(--warn-ink); }
  .card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 18px 20px;
    margin-bottom: 20px;
  }
  .card h2 { margin: 0 0 12px; font-size: 17px; }
  .form-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 12px;
  }
  label { display: block; font-size: 13px; color: var(--muted); margin-bottom: 4px; }
  input, select {
    width: 100%;
    padding: 9px 10px;
    border: 1px solid var(--border);
    border-radius: 8px;
    font-size: 14px;
    background: #fff;
    color: var(--ink);
  }
  input:focus, select:focus { outline: 2px solid #bfdbfe; border-color: var(--accent); }
  .actions { margin-top: 14px; display: flex; align-items: center; gap: 12px; }
  button {
    border: none;
    border-radius: 8px;
    padding: 9px 16px;
    font-size: 14px;
    font-weight: 600;
    cursor: pointer;
  }
  .btn-primary { background: var(--accent); color: #fff; }
  .btn-primary:hover { background: var(--accent-hover); }
  .btn-ghost {
    background: #f1f5f9;
    color: #334155;
    padding: 6px 12px;
    font-size: 13px;
  }
  .btn-ghost:hover { background: #e2e8f0; }
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); vertical-align: middle; }
  th { font-size: 12px; color: var(--muted); font-weight: 600; }
  tr:last-child td { border-bottom: none; }
  .badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
  }
  .badge-due { background: #ffedd5; color: #9a3412; }
  .badge-over { background: #fee2e2; color: #991b1b; }
  .badge-ok { background: #f1f5f9; color: #475569; }
  .badge-canceled { background: #e2e8f0; color: #475569; }
  .muted { color: var(--muted); font-size: 13px; }
  .empty { color: var(--muted); font-size: 14px; padding: 10px 0; }
  .expiring-list { margin: 8px 0 0; padding-left: 18px; }
  .expiring-list li { margin: 4px 0; }
  .inline-date { display: flex; align-items: center; gap: 6px; margin-bottom: 4px; }
  .inline-date input[type="date"] { width: auto; padding: 4px 6px; font-size: 13px; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>SubDesk 拼车订阅账本</h1>
    <p>一眼看清本月总花销、下周快到期的软件，以及随时取消留档。</p>
  </header>

  {{if .Notice}}
  <div class="banner ok">{{.Notice}}</div>
  {{end}}
  {{if .Error}}
  <div class="banner err">提交未保存：{{.Error}}</div>
  {{end}}

  <section class="stats">
    <div class="stat">
      <div class="label">本月生效总支出</div>
      <div class="val">{{yuan .Summary.MonthlyTotalCents}}</div>
    </div>
    <div class="stat">
      <div class="label">拼车人均月摊参考</div>
      <div class="val">{{yuan .Summary.PerPersonMonthlyCents}}</div>
    </div>
    <div class="stat">
      <div class="label">生效中订阅</div>
      <div class="val">{{.Summary.ActiveCount}} 项</div>
    </div>
    <div class="stat{{if gt .Summary.ExpiringSoonCount 0}} warn{{end}}">
      <div class="label">7 天内即将到期</div>
      <div class="val">{{.Summary.ExpiringSoonCount}} 项</div>
    </div>
  </section>

  {{if .Expiring}}
  <div class="banner warn">
    <strong>下周到期提醒（{{len .Expiring}} 项）</strong>
    <ul class="expiring-list">
      {{range .Expiring}}
      <li><strong>{{.Name}}</strong> · {{.RenewDate}}（{{.DueLabel}}）· {{if .IsYearly}}{{yuan .AmountCents}}/年（折合 {{yuan .MonthlyCents}}/月）{{else}}{{yuan .AmountCents}}/月{{end}}</li>
      {{end}}
    </ul>
  </div>
  {{end}}

  <section class="card">
    <h2>记一笔新订阅</h2>
    <form method="POST" action="/subscriptions">
      <div class="form-grid">
        <div>
          <label for="name">订阅名称 *</label>
          <input id="name" name="name" placeholder="例：iCloud 2TB / ChatGPT" value="{{.Form.Name}}" required>
        </div>
        <div>
          <label for="amount">费用金额（元）*</label>
          <input id="amount" name="amount" placeholder="例：68 或 19.9" value="{{.Form.Amount}}" required>
        </div>
        <div>
          <label for="cycle">计费周期</label>
          <select id="cycle" name="cycle">
            <option value="monthly"{{if ne .Form.Cycle "yearly"}} selected{{end}}>月付</option>
            <option value="yearly"{{if eq .Form.Cycle "yearly"}} selected{{end}}>年付（自动 ÷12 折算月成本）</option>
          </select>
        </div>
        <div>
          <label for="seats">拼车人数</label>
          <input id="seats" name="seats" type="number" min="1" max="100" value="{{.Form.Seats}}">
        </div>
        <div>
          <label for="renew_date">下次续费日期 *</label>
          <input id="renew_date" name="renew_date" type="date" value="{{.Form.RenewDate}}" required>
        </div>
        <div>
          <label for="members">拼车成员（选填）</label>
          <input id="members" name="members" placeholder="例：我、小明、小红" value="{{.Form.Members}}">
        </div>
      </div>
      <div style="margin-top:12px;">
        <label for="note">备注（选填）</label>
        <input id="note" name="note" placeholder="例：美区账号 / 支付宝自动续费" value="{{.Form.Note}}">
      </div>
      <div class="actions">
        <button type="submit" class="btn-primary">保存订阅</button>
        <span class="muted">数据保存在本地，取消后也会保留历史记录。</span>
      </div>
    </form>
  </section>

  <section class="card">
    <h2>生效中的订阅（{{len .Active}}）</h2>
    {{if .Active}}
    <table>
      <thead>
        <tr>
          <th>软件名称</th>
          <th>费用</th>
          <th>拼车与人均</th>
          <th>下次续费</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        {{range .Active}}
        <tr>
          <td>
            <strong>{{.Name}}</strong>
            {{if .Note}}<div class="muted">{{.Note}}</div>{{end}}
          </td>
          <td>
            {{if .IsYearly}}
              <div>{{yuan .AmountCents}} / 年</div>
              <div class="muted">折合 {{yuan .MonthlyCents}} / 月</div>
            {{else}}
              {{yuan .AmountCents}} / 月
            {{end}}
          </td>
          <td>
            {{.Seats}} 人拼 · 人均 {{yuan .PerPersonCents}}/月
            {{if .Members}}<div class="muted">{{.Members}}</div>{{end}}
          </td>
          <td>
            <form method="POST" action="/subscriptions/{{.ID}}/renew-date" class="inline-date">
              <input type="date" name="renew_date" value="{{.RenewDate}}" aria-label="{{.Name}} 续费日期" required>
              <button type="submit" class="btn-ghost">改日期</button>
            </form>
            <div>
              {{if .Overdue}}<span class="badge badge-over">{{.DueLabel}}</span>
              {{else if .ExpiringSoon}}<span class="badge badge-due">{{.DueLabel}}</span>
              {{else}}<span class="badge badge-ok">{{.DueLabel}}</span>{{end}}
            </div>
          </td>
          <td>
            <form method="POST" action="/subscriptions/{{.ID}}/cancel" style="margin:0;">
              <button type="submit" class="btn-ghost">取消订阅</button>
            </form>
          </td>
        </tr>
        {{end}}
      </tbody>
    </table>
    {{else}}
    <div class="empty">还没有生效中的订阅，在上方填一笔试试吧。</div>
    {{end}}
  </section>

  <section class="card">
    <h2>已取消的历史记录（{{len .Canceled}}）</h2>
    {{if .Canceled}}
    <p class="muted" style="margin-top:0;">已取消的订阅不计入本月总支出，仅保留历史备查。</p>
    <table>
      <thead>
        <tr>
          <th>软件名称</th>
          <th>原费用</th>
          <th>原续费日</th>
          <th>状态</th>
        </tr>
      </thead>
      <tbody>
        {{range .Canceled}}
        <tr>
          <td>
            <strong>{{.Name}}</strong>
            {{if .Members}}<div class="muted">{{.Members}}</div>{{end}}
          </td>
          <td>
            {{if .IsYearly}}
              <div>{{yuan .AmountCents}} / 年</div>
              <div class="muted">折合 {{yuan .MonthlyCents}} / 月</div>
            {{else}}
              {{yuan .AmountCents}} / 月
            {{end}}
          </td>
          <td>{{.RenewDate}}</td>
          <td><span class="badge badge-canceled">已取消</span></td>
        </tr>
        {{end}}
      </tbody>
    </table>
    {{else}}
    <div class="empty">暂无已取消记录。</div>
    {{end}}
  </section>
</div>
</body>
</html>
`))
