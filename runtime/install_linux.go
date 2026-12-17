//go:build linux

package main

import (
	"bytes"
	_ "embed"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
	"unicode/utf8"
)

//go:embed airnotes.desktop
var systemLauncher string

//go:embed AirNotes.svg
var appMark []byte

// A .desktop file is parsed in two stages (key-file strings, then argv).
// No shell executes the expanded value. Escape reserved argv characters
// before doubling backslashes in the key-file.
func desktopExec(path string) (string, error) {
	if !filepath.IsAbs(path) || strings.ContainsAny(path, "\x00\n\r\t") || !utf8.ValidString(path) {
		return "", errors.New("недопустимый путь к AirNotes")
	}
	q := strings.NewReplacer("\\", "\\\\", "\"", "\\\"", "`", "\\`", "$", "\\$", "%", "%%").Replace(path)
	return "\"" + strings.ReplaceAll(q, "\\", "\\\\") + "\"", nil
}

func putFile(file string, mode os.FileMode, src io.Reader) error {
	dir := filepath.Dir(file)
	if err := os.MkdirAll(dir, 0755); err != nil {
		return err
	}
	out, err := os.CreateTemp(dir, ".airnotes-*")
	if err != nil {
		return err
	}
	defer os.Remove(out.Name())
	_, err = io.Copy(out, src)
	if err == nil {
		err = out.Chmod(mode)
	}
	closeErr := out.Close()
	if err != nil {
		return err
	}
	if closeErr != nil {
		return closeErr
	}
	return os.Rename(out.Name(), file)
}

func userInstall(remove bool) error {
	base := os.Getenv("XDG_DATA_HOME")
	if !filepath.IsAbs(base) {
		home, err := os.UserHomeDir()
		if err != nil {
			return err
		}
		base = filepath.Join(home, ".local", "share")
	}
	bundleDir := filepath.Join(base, "com.airnotes.desktop")
	program := filepath.Join(bundleDir, "AirNotes")
	mark := filepath.Join(base, "icons", "hicolor", "scalable", "apps", "com.airnotes.AirNotes.svg")
	launcher := filepath.Join(base, "applications", "com.airnotes.AirNotes.desktop")
	quoted, err := desktopExec(program)
	if err != nil {
		return err
	}
	// GLib tests the argv[0] filename before it expands %% field codes.
	// env has a stable path, executes the supplied absolute path directly
	// and replaces itself. No resident intermediary process or shell.
	if strings.Contains(program, "%") {
		quoted = "/usr/bin/env " + quoted
	}
	desktop := strings.NewReplacer("/usr/bin/airnotes", quoted, "Icon=airnotes", "Icon=com.airnotes.AirNotes").Replace(systemLauncher)
	prior, err := os.ReadFile(launcher)
	if err != nil && !errors.Is(err, os.ErrNotExist) {
		return err
	}
	if err == nil && string(prior) != desktop {
		return fmt.Errorf("уже есть другой ярлык %s", launcher)
	}
	if _, err := os.Lstat(bundleDir); err == nil && prior == nil {
		if _, err = os.Lstat(program); err == nil {
			return fmt.Errorf("уже есть другой файл %s", program)
		}
	}
	if remove {
		if prior == nil {
			return nil
		}
		for _, p := range []string{program, mark, launcher} {
			if err = os.Remove(p); err != nil && !errors.Is(err, os.ErrNotExist) {
				return err
			}
		}
		// Never delete a non-empty directory or touch browser storage.
		_ = os.Remove(bundleDir)
		fmt.Println("Ярлык и приложение AirNotes удалены. Данные браузера сохранены.")
		return nil
	}
	exe, err := os.Executable()
	if err != nil {
		return err
	}
	source, err := os.Open(exe)
	if err != nil {
		return err
	}
	defer source.Close()
	if err = putFile(program, 0755, source); err != nil {
		return err
	}
	if err = putFile(mark, 0644, bytes.NewReader(appMark)); err != nil {
		return err
	}
	if err = putFile(launcher, 0644, strings.NewReader(desktop)); err != nil {
		return err
	}
	fmt.Printf("AirNotes добавлен в меню приложений.\n%s\n", program)
	return nil
}
