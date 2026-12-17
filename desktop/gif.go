//go:build desktop

package main

import (
	"bufio"
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

func (m mediaRequest) validGIF() bool {
	if m.Audio != "none" || m.FPS < 1 || m.FPS > 30 || m.Duration < 0 || m.Duration > 86400 || m.Width < 1 || m.Width > 4096 || m.Height < 1 || m.Height > 4096 {
		return false
	}
	switch m.Input {
	case "png", "mov", "matroska", "gif", "apng", "sequence":
		return true
	}
	return false
}

// A first pass collects a global palette. Reopen the private source for the
// second pass rather than retaining every full-size frame in a split graph.
func encodeGIF(ctx context.Context, exe, dir string, m mediaRequest, report func(float64)) error {
	if !m.validGIF() {
		return errors.New("invalid GIF parameters")
	}
	fps := strconv.Itoa(int(m.FPS))
	input := []string{"-progress", "pipe:1", "-nostats", "-filter_threads", "4", "-filter_complex_threads", "4", "-protocol_whitelist", "file,pipe"}
	filter := "format=rgba"
	switch m.Input {
	case "png", "sequence":
		input = append(input, "-f", "image2pipe", "-framerate", fps, "-c:v", "png")
	case "mov":
		input = append(input, "-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0")
	default:
		input = append(input, "-f", m.Input)
	}
	if m.Input != "png" && m.Input != "sequence" {
		filter = "fps=" + fps + ",scale=" + strconv.Itoa(m.Width) + ":" + strconv.Itoa(m.Height) + ":flags=lanczos,format=rgba"
	}
	input = append(input, "-i", "source.bin")
	loop := "-1"
	if m.Loop && m.Input != "png" {
		loop = "0"
	}
	for phase := 0; phase < 2; phase++ {
		args := append([]string(nil), input...)
		if phase == 0 {
			args = append(args, "-vf", filter+",palettegen=max_colors=256:reserve_transparent=1:stats_mode=full",
				"-an", "-sn", "-frames:v", "1", "-threads", "1", "-update", "1", "palette.png")
		} else {
			args = append(args, "-i", "palette.png", "-filter_complex",
				"[0:v:0]"+filter+"[img];[img][1:v:0]paletteuse=dither=sierra2_4a:alpha_threshold=128:diff_mode=rectangle[v]",
				"-map", "[v]", "-an", "-sn", "-map_metadata", "-1", "-loop", loop, "-f", "gif", "movie.gif")
		}
		cmd := command(ctx, exe, args...)
		cmd.Dir = dir
		pipe, err := cmd.StdoutPipe()
		if err != nil {
			return err
		}
		if err = cmd.Start(); err != nil {
			return err
		}
		scanner := bufio.NewScanner(pipe)
		for scanner.Scan() {
			if v, ok := strings.CutPrefix(scanner.Text(), "out_time_us="); ok && m.Duration > 0 && report != nil {
				us, e := strconv.ParseFloat(v, 64)
				if e == nil {
					report((float64(phase) + min(.995, max(0., us/(1e6*m.Duration)))) / 2)
				}
			}
		}
		if err := cmd.Wait(); err != nil {
			return fmt.Errorf("GIF pass %d: %w", phase+1, err)
		}
		if report != nil {
			report(float64(phase+1) / 2)
		}
	}
	f, err := os.Open(filepath.Join(dir, "movie.gif"))
	if err != nil {
		return err
	}
	defer f.Close()
	var header [6]byte
	if _, e := f.Read(header[:]); e != nil || string(header[:]) != "GIF89a" {
		return errors.New("invalid GIF stream")
	}
	return nil
}
