//go:build !darwin || !appbundle

package main

import (
	"embed"
	"io/fs"
)

//go:embed web
var applicationFiles embed.FS

func openAssets() (fs.FS, error) { return fs.Sub(applicationFiles, "web") }

// These files are part of the binary, validated at build time. Leave the
// codec pages untouched until the browser actually requests them.
func checkAsset(file fs.File, e asset) error { return nil }
