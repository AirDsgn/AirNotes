// The runner exposes only a compiled list of immutable assets on loopback.
// There is no HTTP interface for app control or access to local documents.
package main

import (
	"compress/gzip"
	"context"
	_ "embed"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"net"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"
)

const appPort = 38421
const appURL = "http://localhost:38421/"
const quitText = "Дождитесь окончания записи, импорта и экспорта. Убедитесь, что все изменения сохранены.\n\nОткрытые вкладки останутся в браузере. Для дальнейшей работы снова запустите AirNotes."

//go:embed manifest.json
var manifest []byte

type asset struct {
	File, Mime, Raw, Stored string
	Size, Bytes             int64
	Gzip                    bool
}
type catalog struct {
	SourceSHA256, Wasm, Version string
	SourceBytes                 int64
	Entries                     map[string]asset
}

var bundle = func() catalog {
	var c catalog
	if err := json.Unmarshal(manifest, &c); err != nil {
		panic(err)
	}
	return c
}()

func validateAssets(store fs.FS) error {
	if bundle.Entries[bundle.Wasm].Mime != "application/wasm" || bundle.Entries["/"].File == "" ||
		bundle.Entries["#head"].Size+int64(base64.StdEncoding.EncodedLen(int(bundle.Entries[bundle.Wasm].Bytes)))+
			bundle.Entries["#tail"].Size != bundle.SourceBytes {
		return errors.New("повреждён список файлов AirNotes")
	}
	for _, e := range bundle.Entries {
		if !fs.ValidPath(e.File) || strings.Contains(e.File, "/") {
			return errors.New("неверное имя ресурса")
		}
		file, err := store.Open(e.File)
		if err != nil {
			return err
		}
		info, err := file.Stat()
		if err == nil && (!info.Mode().IsRegular() || info.Size() != e.Bytes) {
			err = fmt.Errorf("неверный размер %s", e.File)
		}
		if err == nil {
			err = checkAsset(file, e)
		}
		file.Close()
		if err != nil {
			return err
		}
	}
	return nil
}
func acceptsGzip(value string) bool {
	for _, v := range strings.Split(strings.ToLower(value), ",") {
		name, params, _ := strings.Cut(strings.TrimSpace(v), ";")
		if strings.TrimSpace(name) == "gzip" {
			if q, ok := strings.CutPrefix(strings.TrimSpace(params), "q="); ok {
				priority, err := strconv.ParseFloat(q, 64)
				return err == nil && priority > 0
			}
			return true
		}
	}
	return false
}
func sendRaw(w io.Writer, store fs.FS, e asset, inflate bool) error {
	file, err := store.Open(e.File)
	if err != nil {
		return err
	}
	defer file.Close()
	var src io.Reader = file
	if inflate && e.Gzip {
		gz, err := gzip.NewReader(file)
		if err != nil {
			return err
		}
		defer gz.Close()
		src = gz
	}
	_, err = io.Copy(w, src)
	return err
}
func offlineFile(w io.Writer, store fs.FS) error {
	if err := sendRaw(w, store, bundle.Entries["#head"], true); err != nil {
		return err
	}
	dst := base64.NewEncoder(base64.StdEncoding, w)
	if err := sendRaw(dst, store, bundle.Entries[bundle.Wasm], false); err != nil {
		return err
	}
	if err := dst.Close(); err != nil {
		return err
	}
	return sendRaw(w, store, bundle.Entries["#tail"], false)
}
func editorHandler(port int, store fs.FS) http.HandlerFunc {
	suffix := ":" + strconv.Itoa(port)
	return func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("Cross-Origin-Resource-Policy", "same-origin")
		h.Set("Referrer-Policy", "no-referrer")
		h.Set("X-Frame-Options", "DENY")
		h.Set("X-Content-Type-Options", "nosniff")
		// Leave microphone, blob workers, cross-origin model downloads and
		// direct API use available exactly as in the standalone editor.
		h.Set("Content-Security-Policy", "frame-ancestors 'none'; base-uri 'none'")
		h.Set("Cache-Control", "no-store")
		switch strings.ToLower(r.Host) {
		case "localhost" + suffix, "127.0.0.1" + suffix, "[::1]" + suffix:
		default:
			http.Error(w, "Local origin required", 403)
			return
		}
		if r.Method != "GET" && r.Method != "HEAD" {
			h.Set("Allow", "GET, HEAD")
			http.Error(w, "Read-only", 405)
			return
		}
		path := r.URL.Path
		if r.URL.RawPath != "" || !strings.HasPrefix(path, "/") {
			http.NotFound(w, r)
			return
		}
		if path == "/AirNotes.html" {
			h.Set("Content-Type", "text/html; charset=utf-8")
			h.Set("Content-Disposition", `attachment; filename="AirNotes.html"`)
			h.Set("Content-Length", strconv.FormatInt(bundle.SourceBytes, 10))
			if r.Method != "HEAD" {
				if err := offlineFile(w, store); err != nil {
					panic(http.ErrAbortHandler)
				}
			}
			return
		}
		e, ok := bundle.Entries[path]
		if !ok {
			http.NotFound(w, r)
			return
		}
		if path != "/" {
			h.Set("Cache-Control", "private, max-age=31536000, immutable")
		} else {
			h.Set("Cache-Control", "no-cache")
		}
		h.Set("Content-Type", e.Mime)
		useEncoded := e.Gzip && acceptsGzip(r.Header.Get("Accept-Encoding"))
		etag := `"` + e.Raw + `"`
		if e.Gzip {
			h.Set("Vary", "Accept-Encoding")
		}
		if useEncoded {
			etag = `"` + e.Stored + `"`
			h.Set("Content-Encoding", "gzip")
		}
		h.Set("ETag", etag)
		if tag := r.Header.Get("If-None-Match"); tag == etag || tag == "*" {
			w.WriteHeader(304)
			return
		}
		if e.Gzip {
			n := e.Size
			if useEncoded {
				n = e.Bytes
			}
			h.Set("Content-Length", strconv.FormatInt(n, 10))
			if r.Method != "HEAD" {
				if err := sendRaw(w, store, e, !useEncoded); err != nil {
					panic(http.ErrAbortHandler)
				}
			}
			return
		}
		file, err := store.Open(e.File)
		if err != nil {
			http.NotFound(w, r)
			return
		}
		defer file.Close()
		f, ok := file.(io.ReadSeeker)
		if !ok {
			http.Error(w, "Resource unavailable", 500)
			return
		}
		http.ServeContent(w, r, e.File, time.Time{}, f)
	}
}

// Bind both loopback addresses on one port before opening the browser.
type localHost struct {
	server   *http.Server
	port     int
	previous int
	wg       sync.WaitGroup
}

func startHost(port int, onError func(error)) (*localHost, error) {
	store, err := openAssets()
	if err != nil {
		return nil, err
	}
	if err = validateAssets(store); err != nil {
		return nil, err
	}
	v4, err := net.Listen("tcp4", "127.0.0.1:"+strconv.Itoa(port))
	if err != nil {
		return nil, err
	}
	port = v4.Addr().(*net.TCPAddr).Port
	ls := []net.Listener{v4}
	v6, err := net.Listen("tcp6", "[::1]:"+strconv.Itoa(port))
	if err == nil {
		ls = append(ls, v6)
	} else if probe, e := net.Listen("tcp6", "[::1]:0"); e == nil {
		// If IPv6 is available but its localhost port is occupied, a
		// browser resolving ::1 first could open a different service.
		probe.Close()
		v4.Close()
		return nil, err
	}
	h := &localHost{port: port, server: &http.Server{
		Handler:           wrapHost(editorHandler(port, store), port),
		ReadHeaderTimeout: 8 * time.Second, IdleTimeout: 60 * time.Second,
		MaxHeaderBytes: 64 << 10,
	}}
	for _, listener := range ls {
		h.wg.Add(1)
		go func() {
			defer h.wg.Done()
			defer listener.Close()
			if err := h.server.Serve(listener); err != nil && !errors.Is(err, http.ErrServerClosed) {
				onError(fmt.Errorf("AirNotes: %w", err))
			}
		}()
	}
	return h, nil
}

func (h *localHost) stop() {
	if h == nil {
		return
	}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	if err := h.server.Shutdown(ctx); err != nil {
		_ = h.server.Close()
	}
	h.wg.Wait()
}

func (h *localHost) aboutText() string {
	return appName + " " + appVersion + "\n" + h.URL() + "\n\nДоски, заметки и видео\n\nДля переноса используйте копии .airnotes и .airvideo."
}
