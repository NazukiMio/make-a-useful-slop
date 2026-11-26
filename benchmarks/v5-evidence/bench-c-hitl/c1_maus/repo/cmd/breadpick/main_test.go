package main

import (
	"bytes"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestCLIEndToEndFlow(t *testing.T) {
	data := filepath.Join(t.TempDir(), "data.json")
	nowFn := func() time.Time {
		return time.Date(2026, 11, 25, 9, 30, 0, 0, time.UTC)
	}

	exec := func(args ...string) (int, string, string) {
		var out, errBuf bytes.Buffer
		full := append([]string{"--data", data}, args...)
		code := run(full, &out, &errBuf, nowFn)
		return code, out.String(), errBuf.String()
	}

	code, out, errOut := exec("reserve", "--name", "王阿姨", "--qty", "2", "--date", "2026-11-25")
	if code != 0 || !strings.Contains(out, "BP-001") || !strings.Contains(out, "剩余：18") {
		t.Fatalf("reserve failed: code=%d out=%q err=%q", code, out, errOut)
	}

	code, _, errOut = exec("reserve", "--name", "超卖测试", "--qty", "19", "--date", "2026-11-25")
	if code == 0 || !strings.Contains(errOut, "剩余 18") {
		t.Fatalf("expected oversell failure: code=%d err=%q", code, errOut)
	}

	code, out, errOut = exec("pickup", "--code", "BP-001")
	if code != 0 || !strings.Contains(out, "已取走") {
		t.Fatalf("pickup failed: code=%d out=%q err=%q", code, out, errOut)
	}

	code, _, errOut = exec("pickup", "--code", "BP-001")
	if code == 0 || !strings.Contains(errOut, "已经取走") {
		t.Fatalf("expected duplicate pickup failure: code=%d err=%q", code, errOut)
	}

	code, out, errOut = exec("reserve", "--name", "李叔", "--qty", "3", "--date", "2026-11-25")
	if code != 0 || !strings.Contains(out, "BP-002") {
		t.Fatalf("second reserve failed: code=%d out=%q err=%q", code, out, errOut)
	}

	code, out, errOut = exec("cancel", "--code", "BP-002")
	if code != 0 || !strings.Contains(out, "剩余：18") {
		t.Fatalf("cancel failed: code=%d out=%q err=%q", code, out, errOut)
	}

	code, out, errOut = exec("status", "--date", "2026-11-25")
	if code != 0 || !strings.Contains(out, "已取走：2") || !strings.Contains(out, "剩余可约：18") {
		t.Fatalf("status failed: code=%d out=%q err=%q", code, out, errOut)
	}
}
