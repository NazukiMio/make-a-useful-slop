package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"time"

	"seatlock/internal/store"
)

func printJSON(v any) int {
	b, err := json.Marshal(v)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	fmt.Println(string(b))
	return 0
}

func runReserve(args []string) int {
	fs := flag.NewFlagSet("reserve", flag.ContinueOnError)
	dataPath := fs.String("data", "seatlock.json", "path to store json")
	room := fs.String("room", "", "room name")
	user := fs.String("user", "", "user name")
	startStr := fs.String("start", "", "start RFC3339")
	endStr := fs.String("end", "", "end RFC3339")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	start, err := time.Parse(time.RFC3339, *startStr)
	if err != nil {
		fmt.Fprintf(os.Stderr, "invalid start: %v\n", err)
		return 1
	}
	end, err := time.Parse(time.RFC3339, *endStr)
	if err != nil {
		fmt.Fprintf(os.Stderr, "invalid end: %v\n", err)
		return 1
	}
	s := store.New(*dataPath)
	res, err := s.Reserve(*room, *user, start, end, time.Now())
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	return printJSON(res)
}

func runCancel(args []string) int {
	fs := flag.NewFlagSet("cancel", flag.ContinueOnError)
	dataPath := fs.String("data", "seatlock.json", "path to store json")
	id := fs.String("id", "", "reservation id")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	s := store.New(*dataPath)
	res, err := s.Cancel(*id, time.Now())
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	return printJSON(res)
}

func runList(args []string) int {
	fs := flag.NewFlagSet("list", flag.ContinueOnError)
	dataPath := fs.String("data", "seatlock.json", "path to store json")
	room := fs.String("room", "", "optional room filter")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	s := store.New(*dataPath)
	items, err := s.List(*room)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		return 1
	}
	return printJSON(items)
}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "usage: seatlock <reserve|cancel|list> [flags]")
		os.Exit(2)
	}
	switch os.Args[1] {
	case "reserve":
		os.Exit(runReserve(os.Args[2:]))
	case "cancel":
		os.Exit(runCancel(os.Args[2:]))
	case "list":
		os.Exit(runList(os.Args[2:]))
	default:
		fmt.Fprintf(os.Stderr, "unknown subcommand: %s\n", os.Args[1])
		os.Exit(2)
	}
}
