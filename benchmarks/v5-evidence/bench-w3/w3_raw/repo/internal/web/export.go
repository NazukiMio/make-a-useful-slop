package web

import (
	"bytes"
	"encoding/csv"
	"encoding/xml"
	"fmt"
	"net/http"
	"strings"

	"subdesk/internal/model"
)

func (s *Server) handleExportCSV(w http.ResponseWriter, r *http.Request) {
	items := s.store.List()
	filename := fmt.Sprintf("subdesk-subscriptions-%s.csv", s.now().Format("20060102"))
	w.Header().Set("Content-Type", "text/csv; charset=utf-8")
	w.Header().Set("Content-Disposition", fmt.Sprintf(`attachment; filename="%s"`, filename))

	// UTF-8 BOM for seamless Excel Chinese rendering
	_, _ = w.Write([]byte{0xEF, 0xBB, 0xBF})

	cw := csv.NewWriter(w)
	_ = cw.Write([]string{"名称", "一级分类", "二级分类", "标签", "原价(¥)", "计费周期", "折合月成本(¥)", "人均月成本(¥)", "下次续费日期", "拼车成员", "状态", "备注"})
	for _, it := range items {
		statusLabel := "生效中"
		if it.Status == model.StatusCanceled {
			statusLabel = "已取消"
		}
		_ = cw.Write([]string{
			it.Name,
			it.Category,
			it.SubCategory,
			it.TagsText(),
			fmt.Sprintf("%.2f", it.Price),
			cycleLabel(it.Cycle),
			fmt.Sprintf("%.2f", it.MonthlyCost()),
			fmt.Sprintf("%.2f", it.PerPersonMonthlyCost()),
			it.RenewalDate,
			it.MembersText(),
			statusLabel,
			it.Notes,
		})
	}
	cw.Flush()
}

func (s *Server) handleExportExcel(w http.ResponseWriter, r *http.Request) {
	items := s.store.List()
	filename := fmt.Sprintf("subdesk-subscriptions-%s.xls", s.now().Format("20060102"))
	w.Header().Set("Content-Type", "application/vnd.ms-excel; charset=utf-8")
	w.Header().Set("Content-Disposition", fmt.Sprintf(`attachment; filename="%s"`, filename))

	var buf bytes.Buffer
	buf.WriteString(`<?xml version="1.0" encoding="UTF-8"?>` + "\n")
	buf.WriteString(`<?mso-application progid="Excel.Sheet"?>` + "\n")
	buf.WriteString(`<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">`)
	buf.WriteString(`<Styles><Style ss:ID="Header"><Font ss:Bold="1"/></Style></Styles>`)
	buf.WriteString(`<Worksheet ss:Name="SubDesk订阅汇总"><Table>`)

	headers := []string{"名称", "一级分类", "二级分类", "标签", "原价(¥)", "计费周期", "折合月成本(¥)", "人均月成本(¥)", "下次续费日期", "拼车成员", "状态", "备注"}
	buf.WriteString("<Row>")
	for _, h := range headers {
		buf.WriteString(`<Cell ss:StyleID="Header"><Data ss:Type="String">`)
		_ = xml.EscapeText(&buf, []byte(h))
		buf.WriteString(`</Data></Cell>`)
	}
	buf.WriteString("</Row>")

	var activeMonthly float64
	for _, it := range items {
		statusLabel := "生效中"
		if it.Status == model.StatusCanceled {
			statusLabel = "已取消"
		} else {
			activeMonthly += it.MonthlyCost()
		}
		row := []string{
			it.Name,
			it.Category,
			it.SubCategory,
			it.TagsText(),
			fmt.Sprintf("%.2f", it.Price),
			cycleLabel(it.Cycle),
			fmt.Sprintf("%.2f", it.MonthlyCost()),
			fmt.Sprintf("%.2f", it.PerPersonMonthlyCost()),
			it.RenewalDate,
			it.MembersText(),
			statusLabel,
			it.Notes,
		}
		buf.WriteString("<Row>")
		for idx, cell := range row {
			dataType := "String"
			if idx == 4 || idx == 6 || idx == 7 {
				dataType = "Number"
			}
			buf.WriteString(fmt.Sprintf(`<Cell><Data ss:Type="%s">`, dataType))
			_ = xml.EscapeText(&buf, []byte(cell))
			buf.WriteString(`</Data></Cell>`)
		}
		buf.WriteString("</Row>")
	}

	// Summary row
	buf.WriteString(fmt.Sprintf(`<Row><Cell ss:StyleID="Header"><Data ss:Type="String">生效中月度总花费</Data></Cell><Cell><Data ss:Type="Number">%.2f</Data></Cell></Row>`, round2(activeMonthly)))
	buf.WriteString(`</Table></Worksheet></Workbook>`)

	_, _ = w.Write(buf.Bytes())
}

func (s *Server) handleExportPDF(w http.ResponseWriter, r *http.Request) {
	items := s.store.List()
	now := s.now()
	filename := fmt.Sprintf("subdesk-report-%s.pdf", now.Format("20060102"))

	var lines []string
	lines = append(lines, fmt.Sprintf("SubDesk Subscription Report (%s)", now.Format("2006-01-02")))
	lines = append(lines, strings.Repeat("-", 68))

	var activeTotal float64
	var activeCount, canceledCount int
	for _, it := range items {
		if it.Status == model.StatusActive {
			activeTotal += it.MonthlyCost()
			activeCount++
		} else {
			canceledCount++
		}
	}
	lines = append(lines, fmt.Sprintf("Active: %d | Canceled History: %d | Monthly Total: CNY %.2f", activeCount, canceledCount, round2(activeTotal)))
	lines = append(lines, strings.Repeat("-", 68))
	lines = append(lines, "Name | Cycle | Price | Monthly | Renewal | Status")
	for _, it := range items {
		status := "ACTIVE"
		if it.Status == model.StatusCanceled {
			status = "CANCELED"
		}
		line := fmt.Sprintf("%s | %s | %.2f | %.2f/mo | %s | %s",
			asciiSafe(it.Name), string(it.Cycle), it.Price, it.MonthlyCost(), it.RenewalDate, status)
		lines = append(lines, line)
	}
	if len(items) == 0 {
		lines = append(lines, "(No subscriptions recorded yet)")
	}

	pdfBytes := buildSimplePDF(lines)
	w.Header().Set("Content-Type", "application/pdf")
	w.Header().Set("Content-Disposition", fmt.Sprintf(`attachment; filename="%s"`, filename))
	_, _ = w.Write(pdfBytes)
}

func asciiSafe(s string) string {
	var b strings.Builder
	for _, r := range s {
		if r >= 32 && r <= 126 {
			b.WriteRune(r)
		} else {
			b.WriteString(fmt.Sprintf("\\u%04X", r))
		}
	}
	return b.String()
}

func escapePDFString(s string) string {
	r := strings.NewReplacer(`\`, `\\`, `(`, `\(`, `)`, `\)`)
	return r.Replace(s)
}

// buildSimplePDF constructs a valid single-page PDF 1.4 document using only Go stdlib.
func buildSimplePDF(lines []string) []byte {
	var stream bytes.Buffer
	stream.WriteString("BT\n/F1 10 Tf\n40 780 Td\n15 TL\n")
	for i, line := range lines {
		if i >= 48 {
			break
		}
		if i == 0 {
			stream.WriteString(fmt.Sprintf("(%s) Tj\n", escapePDFString(line)))
		} else {
			stream.WriteString(fmt.Sprintf("T* (%s) Tj\n", escapePDFString(line)))
		}
	}
	stream.WriteString("ET\n")

	var out bytes.Buffer
	out.WriteString("%PDF-1.4\n")

	offsets := make([]int, 6)
	writeObj := func(id int, body string) {
		offsets[id] = out.Len()
		out.WriteString(fmt.Sprintf("%d 0 obj\n%s\nendobj\n", id, body))
	}

	writeObj(1, "<< /Type /Catalog /Pages 2 0 R >>")
	writeObj(2, "<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
	writeObj(3, "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>")
	writeObj(4, "<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>")
	writeObj(5, fmt.Sprintf("<< /Length %d >>\nstream\n%sendstream", stream.Len(), stream.String()))

	xrefOffset := out.Len()
	out.WriteString("xref\n0 6\n0000000000 65535 f \n")
	for i := 1; i <= 5; i++ {
		out.WriteString(fmt.Sprintf("%010d 00000 n \n", offsets[i]))
	}
	out.WriteString(fmt.Sprintf("trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n", xrefOffset))
	return out.Bytes()
}
