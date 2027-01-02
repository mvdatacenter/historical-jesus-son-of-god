package main

import (
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
)

func load(t *testing.T, text string) (Registry, []string) {
	t.Helper()
	path := filepath.Join(t.TempDir(), "registry.toml")
	if err := os.WriteFile(path, []byte(text), 0o600); err != nil {
		t.Fatal(err)
	}
	registry, faults, err := Load(path)
	if err != nil {
		t.Fatal(err)
	}
	return registry, faults
}

func TestCommittedRegistryHasNoFaults(t *testing.T) {
	registry, faults, err := Load("../source_registry.toml")
	if err != nil {
		t.Fatal(err)
	}
	if len(faults) > 0 {
		t.Errorf("faults:\n%s", strings.Join(faults, "\n"))
	}
	if len(registry.Keys) == 0 || len(registry.Keys) != len(registry.Sources) {
		t.Errorf("%d keys for %d sources", len(registry.Keys), len(registry.Sources))
	}
}

const entry = `["a:b"]
title = "T"
author = "A"
category = "ancient"
`

func TestFaultsAreNamed(t *testing.T) {
	for name, tc := range map[string]struct{ text, want string }{
		"unknown field":      {entry + `titel = "x"`, "a:b: unknown field titel"},
		"no title":           {strings.Replace(entry, `title = "T"`, "", 1), "a:b: no title"},
		"no author":          {strings.Replace(entry, `author = "A"`, "", 1), "a:b: no author"},
		"category":           {strings.Replace(entry, "ancient", "medieval", 1), `a:b: category "medieval" is not ancient, patristic or modern`},
		"address":            {entry + `urls = { full = "example.org" }`, `a:b: urls.full is not a web address: "example.org"`},
		"second address":     {entry + `alt_urls = { full = "" }`, `a:b: alt_urls.full is not a web address: ""`},
		"heading":            {entry + `headings = { book1 = "I" }`, "a:b: headings.book1 names a file that urls does not have"},
		"paragraphs":         {entry + `first_and_last_paragraph_by_page = { p = [1] }`, "a:b: first_and_last_paragraph_by_page.p has 1 numbers, not 2"},
		"no passage":         {entry + `passage_hints = [{ patterns = ["x"] }]`, "a:b: passage <nil> is neither a whole number nor text"},
		"fractional passage": {entry + `passage_hints = [{ passage = 2.231, patterns = ["x"] }]`, "a:b: passage 2.231 is neither a whole number nor text"},
		"empty passage":      {entry + `passage_hints = [{ passage = "", patterns = ["x"] }]`, "a:b: a passage hint has an empty passage"},
		"repeated passage":   {entry + `passage_hints = [{ passage = 7, patterns = ["x"] }, { passage = 7, patterns = ["y"] }]`, "a:b: passage 7 is given twice"},
		"no patterns":        {entry + `passage_hints = [{ passage = 7 }]`, "a:b: passage 7 has no patterns"},
		"empty pattern":      {entry + `passage_hints = [{ passage = "7", patterns = [""] }]`, `a:b: passage "7" has an empty pattern`},
	} {
		t.Run(name, func(t *testing.T) {
			if _, faults := load(t, tc.text); !slices.Equal(faults, []string{tc.want}) {
				t.Errorf("got %q, want only %q", faults, tc.want)
			}
		})
	}
}

func TestNumberAndTextAreDifferentPassages(t *testing.T) {
	_, faults := load(t, entry+`passage_hints = [{ passage = 7, patterns = ["x"] }, { passage = "7", patterns = ["y"] }]`)
	if len(faults) > 0 {
		t.Errorf("unexpected faults: %q", faults)
	}
}

func TestLoadRefusesAMissingFileAndARepeatedKey(t *testing.T) {
	path := filepath.Join(t.TempDir(), "registry.toml")
	if _, _, err := Load(path); err == nil {
		t.Error("a missing file gave no error")
	}
	if err := os.WriteFile(path, []byte(entry+entry), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, _, err := Load(path); err == nil {
		t.Error("a key registered twice gave no error")
	}
}

func TestPrintKeepsTheFileOrder(t *testing.T) {
	registry, _ := load(t, `["z:late"]
title = "Z"
author = "A"
category = "modern"
["b:early"]
title = "B"
author = "A"
category = "ancient"
urls = { one = "https://example.org/1", two = "https://example.org/2" }
`)
	var out strings.Builder
	registry.Print(&out, true)
	want := `Total sources: 2
  Ancient:    1
  Patristic:  0
  Modern:     1
  Downloadable (have URLs): 1
  z:late: Z (instructions only)
  b:early: B (2 URLs)
`
	if out.String() != want {
		t.Errorf("got:\n%s\nwant:\n%s", out.String(), want)
	}
}

func TestRunReportsOnTheRightStreamWithTheRightExitCode(t *testing.T) {
	dir := t.TempDir()
	good, faulty, missing := filepath.Join(dir, "good.toml"), filepath.Join(dir, "faulty.toml"), filepath.Join(dir, "missing.toml")
	for path, text := range map[string]string{good: entry, faulty: entry + "titel = \"x\"\nyeer = 1\n"} {
		if err := os.WriteFile(path, []byte(text), 0o600); err != nil {
			t.Fatal(err)
		}
	}
	totals := "Total sources: 1\n  Ancient:    1\n  Patristic:  0\n  Modern:     0\n  Downloadable (have URLs): 0\n"
	for name, tc := range map[string]struct {
		args   []string
		code   int
		stdout string
		stderr []string
	}{
		"totals":         {[]string{"-file", good}, 0, totals, nil},
		"list":           {[]string{"--list", "-file", good}, 0, totals + "  a:b: T (instructions only)\n", nil},
		"faults":         {[]string{"-file", faulty}, 1, "", []string{faulty + " has 2 fault(s):", "  a:b: unknown field titel", "  a:b: unknown field yeer"}},
		"missing file":   {[]string{"-file", missing}, 1, "", []string{"read " + missing}},
		"unknown flag":   {[]string{"-lst"}, 2, "", []string{"-lst"}},
		"stray argument": {[]string{good}, 2, "", []string{"unexpected argument"}},
		"help":           {[]string{"-h"}, 0, "", []string{"-list", "-file"}},
	} {
		t.Run(name, func(t *testing.T) {
			var stdout, stderr strings.Builder
			if code := run(tc.args, &stdout, &stderr); code != tc.code {
				t.Errorf("exit code %d, want %d", code, tc.code)
			}
			if stdout.String() != tc.stdout {
				t.Errorf("stdout:\n%s\nwant:\n%s", stdout.String(), tc.stdout)
			}
			if tc.stderr == nil && stderr.Len() > 0 {
				t.Errorf("unexpected stderr: %s", stderr.String())
			}
			for _, want := range tc.stderr {
				if !strings.Contains(stderr.String(), want) {
					t.Errorf("stderr %q lacks %q", stderr.String(), want)
				}
			}
		})
	}
}
