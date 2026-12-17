//go:build darwin && appbundle

package main

import (
	"crypto/sha256"
	"fmt"
	"io"
	"io/fs"
	"os"
	"path/filepath"
)

// Both slices of the Universal app share one copy of Contents/Resources/Engine.
// The allowlist and all expected SHA-256 digests are part of each signed slice.
func openAssets() (fs.FS, error) {
	exe, err := os.Executable()
	if err != nil {
		return nil, err
	}
	return os.DirFS(filepath.Join(filepath.Dir(exe), "..", "Resources", "Engine")), nil
}
func checkAsset(file fs.File, e asset) error {
	h := sha256.New()
	if _, err := io.Copy(h, file); err != nil {
		return err
	}
	if fmt.Sprintf("%x", h.Sum(nil)) != e.Stored {
		return fmt.Errorf("контрольная сумма %s не совпадает", e.File)
	}
	return nil
}
