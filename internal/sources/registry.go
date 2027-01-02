package sources

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
)

const (
	CategoryAncient   = "ancient"
	CategoryPatristic = "patristic"
	CategoryModern    = "modern"
)

type SourceEntry struct {
	Title                       string              `json:"title"`
	Author                      string              `json:"author,omitempty"`
	Category                    string              `json:"category"`
	Year                        int                 `json:"year,omitempty"`
	Publisher                   string              `json:"publisher,omitempty"`
	DOI                         string              `json:"doi,omitempty"`
	Translation                 string              `json:"translation,omitempty"`
	URLs                        map[string]string   `json:"urls,omitempty"`
	AltURLs                     map[string]string   `json:"alt_urls,omitempty"`
	Headings                    map[string]string   `json:"headings,omitempty"`
	FirstAndLastParagraphByPage map[string][2]int   `json:"first_and_last_paragraph_by_page,omitempty"`
	PassageHints                map[string][]string `json:"passage_hints,omitempty"`
	SectionHints                map[string][]string `json:"section_hints,omitempty"`
	SectionPattern              string              `json:"section_pattern,omitempty"`
	Note                        string              `json:"note,omitempty"`
	Obtain                      string              `json:"obtain,omitempty"`
}

func (e SourceEntry) HintPatterns(passage string, section int) []string {
	key := strings.TrimSpace(strings.ReplaceAll(passage, "~", " "))
	if pats := e.PassageHints[key]; len(pats) > 0 {
		return pats
	}
	if section > 0 {
		if pats := e.SectionHints[strconv.Itoa(section)]; len(pats) > 0 {
			return pats
		}
	}
	return nil
}

func (e SourceEntry) HasHints() bool {
	return len(e.PassageHints) > 0 || len(e.SectionHints) > 0
}

type Registry map[string]SourceEntry

func DefaultRegistryPath(repoRoot string) string {
	return filepath.Join(repoRoot, "scripts", "source_registry.json")
}

func LoadRegistry(path string) (Registry, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return nil, fmt.Errorf("read source registry %s: %w", path, err)
	}
	var reg Registry
	if err := json.Unmarshal(raw, &reg); err != nil {
		return nil, fmt.Errorf("parse source registry %s: %w", path, err)
	}
	return reg, nil
}

func (r Registry) ByCategory(category string) Registry {
	out := make(Registry)
	for k, v := range r {
		if v.Category == category {
			out[k] = v
		}
	}
	return out
}

func (r Registry) Downloadable() Registry {
	out := make(Registry)
	for k, v := range r {
		if len(v.URLs) > 0 {
			out[k] = v
		}
	}
	return out
}

func (r Registry) AllKeys() []string {
	keys := make([]string, 0, len(r))
	for k := range r {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	return keys
}
