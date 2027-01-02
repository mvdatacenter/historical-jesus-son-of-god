package main

import (
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"sort"
	"strings"

	"github.com/BurntSushi/toml"
)

const (
	ancient   = "ancient"
	patristic = "patristic"
	modern    = "modern"
)

type Hint struct {
	Passage  any      `toml:"passage"`
	Patterns []string `toml:"patterns"`
}

type Source struct {
	Title          string            `toml:"title"`
	Author         string            `toml:"author"`
	Category       string            `toml:"category"`
	Translation    string            `toml:"translation"`
	Year           int               `toml:"year"`
	Publisher      string            `toml:"publisher"`
	Obtain         string            `toml:"obtain"`
	DOI            string            `toml:"doi"`
	Note           string            `toml:"note"`
	SectionPattern string            `toml:"section_pattern"`
	URLs           map[string]string `toml:"urls"`
	AltURLs        map[string]string `toml:"alt_urls"`
	Headings       map[string]string `toml:"headings"`
	PassageHints   []Hint            `toml:"passage_hints"`
	Paragraphs     map[string][]int  `toml:"first_and_last_paragraph_by_page"`
}

type Registry struct {
	Keys    []string
	Sources map[string]Source
}

func Load(path string) (Registry, []string, error) {
	sources := map[string]Source{}
	meta, err := toml.DecodeFile(path, &sources)
	if err != nil {
		return Registry{}, nil, fmt.Errorf("read %s: %w", path, err)
	}
	registry := Registry{Sources: sources}
	seen := map[string]bool{}
	for _, key := range meta.Keys() {
		if !seen[key[0]] {
			seen[key[0]] = true
			registry.Keys = append(registry.Keys, key[0])
		}
	}
	var faults []string
	for _, key := range meta.Undecoded() {
		faults = append(faults, fmt.Sprintf("%s: unknown field %s", key[0], strings.Join(key[1:], ".")))
	}
	for _, key := range registry.Keys {
		for _, fault := range sources[key].faults() {
			faults = append(faults, key+": "+fault)
		}
	}
	return registry, faults, nil
}

func (s Source) faults() []string {
	var faults []string
	add := func(format string, args ...any) { faults = append(faults, fmt.Sprintf(format, args...)) }

	if s.Title == "" {
		add("no title")
	}
	if s.Author == "" {
		add("no author")
	}
	switch s.Category {
	case ancient, patristic, modern:
	default:
		add("category %q is not %s, %s or %s", s.Category, ancient, patristic, modern)
	}
	for _, field := range []struct {
		name string
		urls map[string]string
	}{{"urls", s.URLs}, {"alt_urls", s.AltURLs}} {
		for _, file := range sortedKeys(field.urls) {
			if url := field.urls[file]; !strings.HasPrefix(url, "https://") && !strings.HasPrefix(url, "http://") {
				add("%s.%s is not a web address: %q", field.name, file, url)
			}
		}
	}
	for _, file := range sortedKeys(s.Headings) {
		if _, ok := s.URLs[file]; !ok {
			add("headings.%s names a file that urls does not have", file)
		}
	}
	for _, page := range sortedKeys(s.Paragraphs) {
		if n := len(s.Paragraphs[page]); n != 2 {
			add("first_and_last_paragraph_by_page.%s has %d numbers, not 2", page, n)
		}
	}
	passages := map[any]bool{}
	for _, hint := range s.PassageHints {
		switch passage := hint.Passage.(type) {
		case int64:
		case string:
			if passage == "" {
				add("a passage hint has an empty passage")
			}
		default:
			add("passage %v is neither a whole number nor text", hint.Passage)
			continue
		}
		if passages[hint.Passage] {
			add("passage %#v is given twice", hint.Passage)
		}
		passages[hint.Passage] = true
		if len(hint.Patterns) == 0 {
			add("passage %#v has no patterns", hint.Passage)
		}
		for _, pattern := range hint.Patterns {
			if pattern == "" {
				add("passage %#v has an empty pattern", hint.Passage)
			}
		}
	}
	return faults
}

func sortedKeys[V any](m map[string]V) []string {
	keys := make([]string, 0, len(m))
	for key := range m {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}

func (r Registry) Print(w io.Writer, list bool) {
	count := map[string]int{}
	downloadable := 0
	for _, source := range r.Sources {
		count[source.Category]++
		if len(source.URLs) > 0 {
			downloadable++
		}
	}
	fmt.Fprintf(w, "Total sources: %d\n", len(r.Sources))
	fmt.Fprintf(w, "  Ancient:    %d\n", count[ancient])
	fmt.Fprintf(w, "  Patristic:  %d\n", count[patristic])
	fmt.Fprintf(w, "  Modern:     %d\n", count[modern])
	fmt.Fprintf(w, "  Downloadable (have URLs): %d\n", downloadable)
	if !list {
		return
	}
	for _, key := range r.Keys {
		status := "(instructions only)"
		if n := len(r.Sources[key].URLs); n > 0 {
			status = fmt.Sprintf("(%d URLs)", n)
		}
		fmt.Fprintf(w, "  %s: %s %s\n", key, r.Sources[key].Title, status)
	}
}

func run(args []string, stdout, stderr io.Writer) int {
	flags := flag.NewFlagSet("source-registry", flag.ContinueOnError)
	flags.SetOutput(stderr)
	list := flags.Bool("list", false, "print every source after the totals")
	path := flags.String("file", "scripts/source_registry.toml", "the registry to read")
	if err := flags.Parse(args); err != nil {
		if errors.Is(err, flag.ErrHelp) {
			return 0
		}
		return 2
	}
	if flags.NArg() > 0 {
		fmt.Fprintf(stderr, "unexpected argument %q\n", flags.Arg(0))
		return 2
	}

	registry, faults, err := Load(*path)
	if err != nil {
		fmt.Fprintln(stderr, err)
		return 1
	}
	if len(faults) > 0 {
		fmt.Fprintf(stderr, "%s has %d fault(s):\n", *path, len(faults))
		for _, fault := range faults {
			fmt.Fprintln(stderr, "  "+fault)
		}
		return 1
	}
	registry.Print(stdout, *list)
	return 0
}

func main() {
	os.Exit(run(os.Args[1:], os.Stdout, os.Stderr))
}
