package main

import (
	"context"
	"fmt"
	"os"
	"path/filepath"

	"github.com/mvdatacenter/historical-jesus-son-of-god/internal/sources"
)

func main() {
	root, err := findRepoRoot()
	if err != nil {
		fmt.Fprintf(os.Stderr, "ERROR: %v\n", err)
		os.Exit(1)
	}
	reg, err := sources.LoadRegistry(sources.DefaultRegistryPath(root))
	if err != nil {
		fmt.Fprintf(os.Stderr, "ERROR: %v\n", err)
		os.Exit(1)
	}
	downloader := sources.NewDownloader(filepath.Join(root, "sources"), os.Stdout)
	os.Exit(sources.RunCLI(context.Background(), reg, downloader, os.Args[1:]))
}

func findRepoRoot() (string, error) {
	dir, err := os.Getwd()
	if err != nil {
		return "", err
	}
	for {
		if _, err := os.Stat(sources.DefaultRegistryPath(dir)); err == nil {
			return dir, nil
		}
		parent := filepath.Dir(dir)
		if parent == dir {
			return "", fmt.Errorf("could not find scripts/source_registry.json above working directory")
		}
		dir = parent
	}
}
