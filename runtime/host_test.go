package main

import (
	"bytes"
	"crypto/sha256"
	"fmt"
	"io"
	"io/fs"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"sync"
	"testing"
	"time"
)

func checkStore(t *testing.T) fs.FS {
	t.Helper()
	// For macOS tests run from the source tree, use staged resources.
	store, err := openAssets()
	if err != nil {
		t.Fatal(err)
	}
	if _, err = fs.Stat(store, bundle.Entries["/"].File); err != nil {
		store = os.DirFS("web")
	}
	if e := validateAssets(store); e != nil {
		t.Fatal(e)
	}
	return store
}

func TestHTTPAssets(t *testing.T) {
	store := checkStore(t)
	serve := editorHandler(appPort, store)
	for path, e := range bundle.Entries {
		if !strings.HasPrefix(path, "/") {
			continue
		}
		t.Run(e.File, func(t *testing.T) {
			for _, gzip := range []bool{true, false} {
				r := httptest.NewRequest("GET", appURL+path[1:], nil)
				size, sum := e.Size, e.Raw
				if gzip {
					r.Header.Set("Accept-Encoding", "br, Gzip;q=1.0, deflate")
					if e.Gzip {
						size, sum = e.Bytes, e.Stored
					}
				} else {
					r.Header.Set("Accept-Encoding", "gzip; q=0, identity")
				}
				w := httptest.NewRecorder()
				serve(w, r)
				h := w.Header()
				if w.Code != 200 || h.Get("Content-Type") != e.Mime || int64(w.Body.Len()) != size ||
					h.Get("Content-Length") != fmt.Sprint(size) || fmt.Sprintf("%x", sha256.Sum256(w.Body.Bytes())) != sum ||
					h.Get("ETag") != `"`+sum+`"` || (h.Get("Content-Encoding") == "gzip") != (gzip && e.Gzip) {
					t.Fatalf("representation error %s %v %d", path, h, w.Body.Len())
				}
				if (path != "/") != strings.Contains(h.Get("Cache-Control"), "immutable") {
					t.Error("cache policy")
				}
				r.Method = "HEAD"
				w = httptest.NewRecorder()
				serve(w, r)
				if w.Code != 200 || w.Body.Len() != 0 || w.Header().Get("Content-Length") != fmt.Sprint(size) {
					t.Fatal("HEAD")
				}
				r.Method = "GET"
				r.Header.Set("If-None-Match", h.Get("ETag"))
				w = httptest.NewRecorder()
				serve(w, r)
				if w.Code != 304 || w.Body.Len() != 0 {
					t.Fatal("conditional GET")
				}
			}
			if e.Mime == "video/mp4" {
				r := httptest.NewRequest("GET", appURL+path[1:], nil)
				r.Header.Set("Range", "bytes=24-49")
				w := httptest.NewRecorder()
				serve(w, r)
				all, _ := fs.ReadFile(store, e.File)
				if w.Code != 206 || !bytes.Equal(w.Body.Bytes(), all[24:50]) {
					t.Fatalf("media range %d", w.Code)
				}
			}
		})
	}
	for _, method := range []string{"GET", "HEAD"} {
		r := httptest.NewRequest(method, appURL+"AirNotes.html", nil)
		w := httptest.NewRecorder()
		serve(w, r)
		if w.Code != 200 || w.Header().Get("Content-Length") != fmt.Sprint(bundle.SourceBytes) || !strings.HasPrefix(w.Header().Get("Content-Disposition"), "attachment;") {
			t.Fatal("portable copy")
		}
		if method == "HEAD" && w.Body.Len() != 0 {
			t.Fatal("HEAD with body")
		}
		if method == "GET" && fmt.Sprintf("%x", sha256.Sum256(w.Body.Bytes())) != bundle.SourceSHA256 {
			t.Fatal("original copy differs")
		}
	}
}

func TestLocalOnly(t *testing.T) {
	h := editorHandler(appPort, checkStore(t))
	for _, row := range []struct {
		method, path, host string
		code               int
	}{
		{"GET", "", "evil.invalid:38421", 403}, {"HEAD", "", "localhost", 403},
		{"GET", "", "localhost:38422", 403}, {"GET", "", "127.0.0.1:38421", 200},
		{"GET", "", "[::1]:38421", 200}, {"GET", "", "localhost:38421.evil.invalid", 403},
		{"POST", "", "", 405}, {"OPTIONS", "", "", 405}, {"PUT", "assets/name", "", 405},
		{"GET", "api/quit", "", 404}, {"GET", "stop", "", 404},
		{"GET", "%23head", "", 404}, {"GET", "assets/../host.go", "", 404}, {"GET", "%41irNotes.html", "", 404},
		{"GET", "%2e%2e%2fmanifest.json", "", 404}, {"GET", "%2f", "", 404},
	} {
		req := httptest.NewRequest(row.method, appURL+row.path, nil)
		if row.host != "" {
			req.Host = row.host
		}
		w := httptest.NewRecorder()
		h(w, req)
		if w.Code != row.code {
			t.Errorf("%v returned %d", row, w.Code)
		}
		if w.Header().Get("Cross-Origin-Resource-Policy") != "same-origin" || w.Header().Get("X-Frame-Options") != "DENY" || w.Header().Get("Access-Control-Allow-Origin") != "" {
			t.Error("unexpected frame or cross-origin policy")
		}
	}
}

func TestHostLifecycle(t *testing.T) {
	h, err := startHost(0, func(e error) { t.Error(e) })
	if err != nil {
		t.Fatal(err)
	}
	defer h.stop()
	if extra, err := startHost(h.port, func(e error) { t.Error(e) }); err == nil {
		extra.stop()
		t.Fatal("conflicting listener")
	}
	client := http.Client{Timeout: 6 * time.Second, Transport: &http.Transport{DisableCompression: false}}
	defer client.CloseIdleConnections()
	var wg sync.WaitGroup
	for i := 0; i < 12; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			resp, e := client.Get(fmt.Sprintf("http://127.0.0.1:%d/", h.port))
			if e != nil {
				t.Error(e)
				return
			}
			defer resp.Body.Close()
			n, err := io.Copy(io.Discard, resp.Body)
			if n != bundle.Entries["/"].Size || err != nil {
				t.Errorf("bad download %d %v", n, err)
			}
		}()
	}
	wg.Wait()
	h.stop()
	if conn, err := net.DialTimeout("tcp4", fmt.Sprintf("127.0.0.1:%d", h.port), 200*time.Millisecond); err == nil {
		conn.Close()
		t.Fatal("still serving")
	}
	v6, e := net.Listen("tcp6", "[::1]:0")
	if e == nil {
		defer v6.Close()
		if extra, err := startHost(v6.Addr().(*net.TCPAddr).Port, func(e error) { t.Error(e) }); err == nil {
			extra.stop()
			t.Fatal("IPv6 conflicting listener")
		}
	}
}
