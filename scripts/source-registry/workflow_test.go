package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

func selectionScript(t *testing.T) string {
	t.Helper()
	workflow, err := os.ReadFile("../../.github/workflows/tests.yml")
	if err != nil {
		t.Fatal(err)
	}
	_, step, found := strings.Cut(string(workflow), "        id: affected\n")
	_, body, hasRun := strings.Cut(step, "        run: |\n")
	if !found || !hasRun {
		t.Fatal("tests.yml has no step with the id affected and a run script")
	}
	var script strings.Builder
	for line := range strings.Lines(body) {
		command, inside := strings.CutPrefix(line, "          ")
		if !inside {
			break
		}
		script.WriteString(command)
	}
	return script.String()
}

func TestWorkflowRunsOnlyTheAffectedTests(t *testing.T) {
	script := selectionScript(t)
	const (
		onlyGo     = "go=true\npython=false\n"
		onlyPython = "go=false\npython=true\n"
		both       = "go=true\npython=true\n"
	)
	for name, tc := range map[string]struct{ before, changed, want string }{
		"chapter":                    {"base", "chapter2.tex", onlyPython},
		"bibliography":               {"base", "references.bib", onlyPython},
		"Python script":              {"base", "scripts/verify_citations.py", onlyPython},
		"Go modules":                 {"base", "go.mod\ngo.sum", onlyGo},
		"Go program and a document":  {"base", "scripts/source-registry/main.go\ndocs/a.md", onlyGo},
		"registry":                   {"base", "scripts/source_registry.toml", both},
		"workflow":                   {"base", ".github/workflows/tests.yml", both},
		"Go modules and a chapter":   {"base", "go.mod\nchapter1.tex", both},
		"no earlier commit":          {"", "chapter2.tex", both},
		"earlier commit not fetched": {"absent", "chapter2.tex", both},
	} {
		t.Run(name, func(t *testing.T) {
			dir := t.TempDir()
			output := filepath.Join(dir, "output")
			stub := `git() {
  [ "$*" = "diff --no-renames --name-only base HEAD" ] || return 128
  printf '%s\n' "$CHANGED"
}
`
			command := exec.Command("bash", "-e", "-c", stub+script)
			command.Env = append(os.Environ(), "BEFORE="+tc.before, "CHANGED="+tc.changed, "RUNNER_TEMP="+dir, "GITHUB_OUTPUT="+output)
			if text, err := command.CombinedOutput(); err != nil {
				t.Fatalf("%v: %s", err, text)
			}
			got, err := os.ReadFile(output)
			if err != nil {
				t.Fatal(err)
			}
			if string(got) != tc.want {
				t.Errorf("got %q, want %q", got, tc.want)
			}
		})
	}
}
