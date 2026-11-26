package main

import (
	"flag"
	"log"
	"net/http"

	"subdesk/internal/store"
	"subdesk/internal/web"
)

func main() {
	addr := flag.String("addr", "127.0.0.1:8080", "HTTP listen address")
	dataDir := flag.String("data-dir", "./data", "directory for JSON data files")
	flag.Parse()

	st, err := store.New(*dataDir)
	if err != nil {
		log.Fatalf("init store: %v", err)
	}

	srv, err := web.NewServer(st)
	if err != nil {
		log.Fatalf("init web server: %v", err)
	}

	log.Printf("SubDesk listening on http://%s (data-dir: %s)", *addr, *dataDir)
	if err := http.ListenAndServe(*addr, srv.Routes()); err != nil {
		log.Fatalf("server error: %v", err)
	}
}
