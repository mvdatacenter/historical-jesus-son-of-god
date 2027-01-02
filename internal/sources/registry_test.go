package sources

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"testing"
	"unicode"
	"unicode/utf8"
)

var (
	reCiteKey       = regexp.MustCompile(`\\cite(?:\[[^\]]*\])?\{([^}]+)\}`)
	reBibKey        = regexp.MustCompile(`(?m)^@\w+\{([^,]+),`)
	reCitePassage   = regexp.MustCompile(`\\cite\[([^\]]+)\]\{([^}]+)\}`)
	reBookPrefix    = regexp.MustCompile(`^(\d+)\.`)
	reParagraph     = regexp.MustCompile(`^(\d+)(?:\s*-{1,2}\s*(\d+))?$`)
	reDottedRange   = regexp.MustCompile(`^(\d+)\.[^\s-]+\s*-{1,2}\s*(\d+)\.`)
	reUnitLabel     = regexp.MustCompile(`(?i)^(?:Chapter|Ch\.?|Epistle|Ep\.?|Oration|Or\.?|Letter|Homily)\s+(\d+)(?:\s*-{1,2}\s*(\d+))?(?:\.\S*|\b)`)
	reSingleUnitURL = regexp.MustCompile(`^(chapter|ep|oration|letter|homily)\d`)
	reBookURLKey    = regexp.MustCompile(`^book\d`)
	reAddBibRes     = regexp.MustCompile(`\\addbibresource\{([^}]+)\}`)
	reCiteCommand   = regexp.MustCompile(`\\(?:no)?cite[a-zA-Z]*(?:\[[^\]]*\])*\{[^}]*\}`)
	reBibEntrySplit = regexp.MustCompile(`(?m)^@`)
	reModernKW      = regexp.MustCompile(`(?i)keywords\s*=\s*\{[^}]*modern[^}]*\}`)
	reBibAuthor     = regexp.MustCompile(`(?m)^\s*(?:author|editor)\s*=\s*\{(.+?)\},?\s*$`)
	reBibBlockKey   = regexp.MustCompile(`^\w+\{([^,\s]+)`)
	reBibBlockKW    = regexp.MustCompile(`(?i)keywords\s*=\s*\{([^}]+)\}`)
	reMountainTabor = regexp.MustCompile(`(?:Mount|Mt\.|G[oó]r(?:a|y|ę|ą|ze|e))\s+$`)
	reRankRaglan    = regexp.MustCompile(`Rank-{1,2}$`)
	reCh5Table3     = regexp.MustCompile(`(?s)\\begin\{longtable\}\[\]\{@\{\}p\{0\.15\\linewidth\} p\{0\.15\\linewidth\} p\{0\.7\\linewidth\}@\{\}\}(.*?)\\end\{longtable\}`)
	reCh5Table4     = regexp.MustCompile(`(?s)\\begin\{longtable\}\[\]\{@\{\}p\{0\.22\\linewidth\} p\{0\.15\\linewidth\} p\{0\.15\\linewidth\} p\{0\.43\\linewidth\}@\{\}\}(.*?)\\end\{longtable\}`)
	reTrailTeXBreak = regexp.MustCompile(`\s*\\\\\s*$`)
	reNTBook        = regexp.MustCompile(`\b(?:[12]\s+(?:Corinthians|Thessalonians|Timothy|Peter)|Acts|Romans|Galatians|Ephesians|Philippians|Colossians|Titus|Revelation)\b`)

	optionalPolishCaseEnding = `(?:owie|ami|ach|iem|ego|emu|owi|owa|ów|ie|em|im|ym|y|i|e|u|a)?`
	gitNotGeneratedValues    = map[string]bool{"unspecified": true, "unset": true, "false": true}
)

func runPythonJSON(t *testing.T, root, script string, input any, output any) {
	t.Helper()
	cmd := exec.Command("python3", "-c", script)
	cmd.Dir = root
	if input != nil {
		payload, err := json.Marshal(input)
		if err != nil {
			t.Fatalf("marshal python input: %v", err)
		}
		cmd.Stdin = bytes.NewReader(payload)
	}
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	if err := cmd.Run(); err != nil {
		t.Fatalf("python3 failed: %v\nstderr: %s", err, stderr.String())
	}
	if output != nil {
		if err := json.Unmarshal(stdout.Bytes(), output); err != nil {
			t.Fatalf("unmarshal python output: %v\nstdout: %s", err, stdout.String())
		}
	}
}

func pySplitPassages(t *testing.T, root string, passages []string) [][]string {
	t.Helper()
	if len(passages) == 0 {
		return nil
	}
	var out [][]string
	script := `import json, sys; sys.path.insert(0, "scripts"); from verify_citations import split_passages; print(json.dumps([split_passages(p) for p in json.load(sys.stdin)]))`
	runPythonJSON(t, root, script, passages, &out)
	return out
}

type partPageReq struct {
	Passage string   `json:"passage"`
	Pages   []string `json:"pages"`
}

type partPageResp struct {
	Keyword string `json:"keyword"`
	Paged   bool   `json:"paged"`
}

func pyCheckPartPages(t *testing.T, root string, reqs []partPageReq) []partPageResp {
	t.Helper()
	if len(reqs) == 0 {
		return nil
	}
	var out []partPageResp
	script := `import json, sys; sys.path.insert(0, "scripts"); from verify_citations import normalize_ref, part_page
out = []
for item in json.load(sys.stdin):
    kw = normalize_ref(item["passage"]).get("keyword") or ""
    paged = bool(kw and any(part_page(kw).fullmatch(name.lower()) for name in item["pages"]))
    out.append({"keyword": kw, "paged": paged})
print(json.dumps(out))`
	runPythonJSON(t, root, script, reqs, &out)
	return out
}

type searchPassageReq struct {
	Text      string `json:"text"`
	Passage   string `json:"passage"`
	Key       string `json:"key"`
	Deep      bool   `json:"deep"`
	HintsOnly bool   `json:"hints_only"`
}

func pySearchPassages(t *testing.T, root string, reqs []searchPassageReq) []string {
	t.Helper()
	if len(reqs) == 0 {
		return nil
	}
	var out []string
	script := `import json, sys; sys.path.insert(0, "scripts"); from verify_citations import search_passage_in_text
out = [search_passage_in_text(r["text"], r["passage"], r["key"], deep=r["deep"], hints_only=r["hints_only"]) or "" for r in json.load(sys.stdin)]
print(json.dumps(out))`
	runPythonJSON(t, root, script, reqs, &out)
	return out
}

func repoRoot(t *testing.T) string {
	t.Helper()
	wd, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	dir := wd
	for {
		if _, err := os.Stat(DefaultRegistryPath(dir)); err == nil {
			return dir
		}
		parent := filepath.Dir(dir)
		if parent == dir {
			t.Fatalf("could not locate repo root from %s", wd)
		}
		dir = parent
	}
}

func loadRepoRegistry(t *testing.T) (string, Registry) {
	t.Helper()
	root := repoRoot(t)
	reg, err := LoadRegistry(DefaultRegistryPath(root))
	if err != nil {
		t.Fatalf("LoadRegistry failed: %v", err)
	}
	return root, reg
}

func globSorted(t *testing.T, pattern string) []string {
	t.Helper()
	matches, err := filepath.Glob(pattern)
	if err != nil {
		t.Fatalf("glob %s: %v", pattern, err)
	}
	sort.Strings(matches)
	return matches
}

func allTexFiles(t *testing.T, root string) []string {
	t.Helper()
	var files []string
	files = append(files, globSorted(t, filepath.Join(root, "preface.tex"))...)
	files = append(files, globSorted(t, filepath.Join(root, "chapter*.tex"))...)
	files = append(files, globSorted(t, filepath.Join(root, "epilogue.tex"))...)
	files = append(files, globSorted(t, filepath.Join(root, "translations", "*", "*.tex"))...)
	return files
}

func citedKeys(t *testing.T, texFiles []string) map[string]bool {
	t.Helper()
	keys := make(map[string]bool)
	for _, path := range texFiles {
		raw, err := os.ReadFile(path)
		if err != nil {
			t.Fatal(err)
		}
		for _, line := range strings.Split(string(raw), "\n") {
			if strings.HasPrefix(strings.TrimLeft(line, " \t"), "%") {
				continue
			}
			for _, m := range reCiteKey.FindAllStringSubmatch(line, -1) {
				for _, k := range strings.Split(m[1], ",") {
					if trimmed := strings.TrimSpace(k); trimmed != "" {
						keys[trimmed] = true
					}
				}
			}
		}
	}
	return keys
}

type citeRecord struct {
	key     string
	passage string
	where   string
}

func citePassages(t *testing.T, root string, texFiles []string) []citeRecord {
	t.Helper()
	type rawCite struct {
		keys  []string
		where string
	}
	var rawCites []rawCite
	var rawPassages []string
	for _, path := range texFiles {
		raw, err := os.ReadFile(path)
		if err != nil {
			t.Fatal(err)
		}
		base := filepath.Base(path)
		for idx, line := range strings.Split(string(raw), "\n") {
			if strings.HasPrefix(strings.TrimLeft(line, " \t"), "%") {
				continue
			}
			for _, m := range reCitePassage.FindAllStringSubmatch(line, -1) {
				var keys []string
				for _, k := range strings.Split(m[2], ",") {
					if trimmed := strings.TrimSpace(k); trimmed != "" {
						keys = append(keys, trimmed)
					}
				}
				rawCites = append(rawCites, rawCite{keys: keys, where: fmt.Sprintf("%s:%d", base, idx+1)})
				rawPassages = append(rawPassages, m[1])
			}
		}
	}
	split := pySplitPassages(t, root, rawPassages)
	var out []citeRecord
	for i, rc := range rawCites {
		for _, passage := range split[i] {
			for _, key := range rc.keys {
				out = append(out, citeRecord{key: key, passage: passage, where: rc.where})
			}
		}
	}
	return out
}

type keyNum struct {
	key string
	num int
}

func bookNumberedCites(t *testing.T, root string, texFiles []string) map[keyNum]bool {
	t.Helper()
	out := make(map[keyNum]bool)
	for _, c := range citePassages(t, root, texFiles) {
		if m := reBookPrefix.FindStringSubmatch(c.passage); m != nil {
			n, _ := strconv.Atoi(m[1])
			out[keyNum{key: c.key, num: n}] = true
		}
	}
	return out
}

func expandUnitRange(first, last int, hasLast bool) []int {
	if !hasLast || last == first {
		return []int{first}
	}
	if first < last {
		out := make([]int, 0, last-first+1)
		for n := first; n <= last; n++ {
			out = append(out, n)
		}
		return out
	}
	return []int{first, last}
}

func unitNumbersInPassage(passage string) []int {
	text := strings.TrimSpace(strings.ReplaceAll(passage, "~", " "))
	if m := reDottedRange.FindStringSubmatch(text); m != nil {
		a, _ := strconv.Atoi(m[1])
		b, _ := strconv.Atoi(m[2])
		return expandUnitRange(a, b, true)
	}
	if m := reBookPrefix.FindStringSubmatch(text); m != nil {
		a, _ := strconv.Atoi(m[1])
		return []int{a}
	}
	if m := reParagraph.FindStringSubmatch(text); m != nil {
		a, _ := strconv.Atoi(m[1])
		if m[2] != "" {
			b, _ := strconv.Atoi(m[2])
			return expandUnitRange(a, b, true)
		}
		return expandUnitRange(a, 0, false)
	}
	if m := reUnitLabel.FindStringSubmatch(text); m != nil {
		a, _ := strconv.Atoi(m[1])
		if m[2] != "" {
			b, _ := strconv.Atoi(m[2])
			return expandUnitRange(a, b, true)
		}
		return expandUnitRange(a, 0, false)
	}
	return nil
}

func singleUnitURLPrefix(urls map[string]string) string {
	if len(urls) == 0 {
		return ""
	}
	if _, hasFull := urls["full"]; hasFull {
		return ""
	}
	prefix := ""
	for k := range urls {
		m := reSingleUnitURL.FindStringSubmatch(k)
		if m == nil {
			return ""
		}
		if prefix == "" {
			prefix = m[1]
		} else if prefix != m[1] {
			return ""
		}
	}
	return prefix
}

func uncoveredNumberedURLCites(t *testing.T, root string, texFiles []string, reg Registry) []keyNum {
	t.Helper()
	seen := make(map[keyNum]bool)
	cites := citePassages(t, root, texFiles)
	for _, c := range cites {
		if m := reBookPrefix.FindStringSubmatch(c.passage); m != nil {
			n, _ := strconv.Atoi(m[1])
			kn := keyNum{key: c.key, num: n}
			src, ok := reg[kn.key]
			if !ok {
				continue
			}
			var bookKeys []string
			for k := range src.URLs {
				if reBookURLKey.MatchString(k) {
					bookKeys = append(bookKeys, k)
				}
			}
			if len(bookKeys) > 0 {
				pat := regexp.MustCompile(fmt.Sprintf(`^book%d(\D|$)`, kn.num))
				covered := false
				for _, bk := range bookKeys {
					if pat.MatchString(bk) {
						covered = true
						break
					}
				}
				if !covered {
					seen[kn] = true
				}
			}
		}
	}
	for _, c := range cites {
		src, ok := reg[c.key]
		if !ok {
			continue
		}
		prefix := singleUnitURLPrefix(src.URLs)
		if prefix == "" {
			continue
		}
		for _, num := range unitNumbersInPassage(c.passage) {
			pat := regexp.MustCompile(fmt.Sprintf(`^%s%d(\D|$)`, prefix, num))
			covered := false
			for k := range src.URLs {
				if pat.MatchString(k) {
					covered = true
					break
				}
			}
			if !covered {
				seen[keyNum{key: c.key, num: num}] = true
			}
		}
	}
	out := make([]keyNum, 0, len(seen))
	for kn := range seen {
		out = append(out, kn)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].key != out[j].key {
			return out[i].key < out[j].key
		}
		return out[i].num < out[j].num
	})
	return out
}

func unpagedPartCites(t *testing.T, root string, texFiles []string, reg Registry) []citeRecord {
	t.Helper()
	type item struct {
		paged bool
		rec   citeRecord
	}
	cites := citePassages(t, root, texFiles)
	var reqs []partPageReq
	var matched []citeRecord
	for _, c := range cites {
		src, ok := reg[c.key]
		if !ok {
			continue
		}
		pages := make([]string, 0, len(src.URLs))
		for name := range src.URLs {
			pages = append(pages, name)
		}
		reqs = append(reqs, partPageReq{Passage: c.passage, Pages: pages})
		matched = append(matched, c)
	}
	results := pyCheckPartPages(t, root, reqs)
	byKey := make(map[string][]item)
	for i, res := range results {
		if res.Keyword == "" {
			continue
		}
		c := matched[i]
		byKey[c.key] = append(byKey[c.key], item{paged: res.Paged, rec: c})
	}
	var out []citeRecord
	for _, items := range byKey {
		anyPaged := false
		for _, it := range items {
			if it.paged {
				anyPaged = true
				break
			}
		}
		if !anyPaged {
			continue
		}
		for _, it := range items {
			if !it.paged {
				out = append(out, it.rec)
			}
		}
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].key != out[j].key {
			return out[i].key < out[j].key
		}
		if out[i].passage != out[j].passage {
			return out[i].passage < out[j].passage
		}
		return out[i].where < out[j].where
	})
	return out
}

func paragraphCites(t *testing.T, root string, texFiles []string, reg Registry) []citeRecord {
	t.Helper()
	var out []citeRecord
	for _, c := range citePassages(t, root, texFiles) {
		if src, ok := reg[c.key]; ok && len(src.FirstAndLastParagraphByPage) > 0 {
			out = append(out, c)
		}
	}
	return out
}

func uncoveredParagraphCites(cites []citeRecord, reg Registry) []citeRecord {
	var out []citeRecord
	for _, c := range cites {
		pages := reg[c.key].FirstAndLastParagraphByPage
		m := reParagraph.FindStringSubmatch(strings.TrimSpace(c.passage))
		if m != nil {
			first, _ := strconv.Atoi(m[1])
			last := first
			if m[2] != "" {
				last, _ = strconv.Atoi(m[2])
			}
			if first <= last {
				allCovered := true
				for n := first; n <= last; n++ {
					covered := false
					for _, bounds := range pages {
						if bounds[0] <= n && n <= bounds[1] {
							covered = true
							break
						}
					}
					if !covered {
						allCovered = false
						break
					}
				}
				if allCovered {
					continue
				}
			}
		}
		out = append(out, c)
	}
	return out
}

type paragraphMismatch struct {
	key      string
	kind     string
	unlisted []string
	page     string
}

func mismatchedParagraphPages(reg Registry) []paragraphMismatch {
	var out []paragraphMismatch
	for _, key := range reg.AllKeys() {
		src := reg[key]
		if src.FirstAndLastParagraphByPage == nil {
			continue
		}
		var unlisted []string
		for page := range src.FirstAndLastParagraphByPage {
			if _, ok := src.URLs[page]; !ok {
				unlisted = append(unlisted, page)
			}
		}
		for page := range src.URLs {
			if _, ok := src.FirstAndLastParagraphByPage[page]; !ok {
				unlisted = append(unlisted, page)
			}
		}
		if len(unlisted) > 0 {
			sort.Strings(unlisted)
			out = append(out, paragraphMismatch{key: key, kind: "unlisted", unlisted: unlisted})
		}
		var pages []string
		for page := range src.FirstAndLastParagraphByPage {
			pages = append(pages, page)
		}
		sort.Strings(pages)
		for _, page := range pages {
			bounds := src.FirstAndLastParagraphByPage[page]
			if bounds[0] > bounds[1] {
				out = append(out, paragraphMismatch{key: key, kind: "reversed", page: page})
			}
		}
	}
	return out
}

func TestEveryCitedKeyHasABibliographyEntry(t *testing.T) {
	root, _ := loadRepoRegistry(t)
	bibRaw, err := os.ReadFile(filepath.Join(root, "references.bib"))
	if err != nil {
		t.Fatal(err)
	}
	bibKeys := make(map[string]bool)
	for _, m := range reBibKey.FindAllStringSubmatch(string(bibRaw), -1) {
		bibKeys[m[1]] = true
	}
	var missing []string
	for k := range citedKeys(t, allTexFiles(t, root)) {
		if !bibKeys[k] {
			missing = append(missing, k)
		}
	}
	sort.Strings(missing)
	if len(missing) > 0 {
		t.Fatalf("Cited keys missing from references.bib: %v", missing)
	}
}

func TestEveryCitedKeyHasARegistryEntry(t *testing.T) {
	root, reg := loadRepoRegistry(t)
	var missing []string
	for k := range citedKeys(t, allTexFiles(t, root)) {
		if _, ok := reg[k]; !ok {
			missing = append(missing, k)
		}
	}
	sort.Strings(missing)
	if len(missing) > 0 {
		t.Fatalf("Cited keys missing from source_registry.json: %v", missing)
	}
}

func TestEveryBookNumberedCiteHasACoveringBookURL(t *testing.T) {
	root, reg := loadRepoRegistry(t)
	if uncovered := uncoveredNumberedURLCites(t, root, allTexFiles(t, root), reg); len(uncovered) > 0 {
		t.Fatalf("Numbered cites without a covering registry URL: %v", uncovered)
	}
}

func TestBookNumberedCitesExtractsEveryBookFromMultipassageCitations(t *testing.T) {
	root := repoRoot(t)
	sample := filepath.Join(t.TempDir(), "sample.tex")
	content := strings.Join([]string{
		`% \cite[99.1; 100.2]{pliny:nh}`,
		`Water springs \cite[2.231; 31.16]{pliny:nh}.`,
		`Flavian signs \cite[4.616--618; 5.45--46; 6.237]{josephus:war}.`,
		`Clement \cite[4.12, 6.6]{clement:stromata}.`,
		`Apollonius \cite[4.10, 6.43, 8.30--31]{philostratus:apollonius}.`,
		`Mixed \cite[1.81; 4.123--125, 5.10]{philo:specleg}.`,
		`Shorthand \cite[7.20, 22]{hippolytus:refutatio} and \cite[5.30.1, 31.2]{irenaeus:advhaer}.`,
		`Qualified \cite[Book 1, on Timaeus 21e]{proclus:intimaeum} and \cite[Matt.~6:13, note]{nrsv:ue}.`,
	}, "\n") + "\n"
	if err := os.WriteFile(sample, []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
	want := map[keyNum]bool{
		{"pliny:nh", 2}: true, {"pliny:nh", 31}: true,
		{"josephus:war", 4}: true, {"josephus:war", 5}: true, {"josephus:war", 6}: true,
		{"clement:stromata", 4}: true, {"clement:stromata", 6}: true,
		{"philostratus:apollonius", 4}: true, {"philostratus:apollonius", 6}: true, {"philostratus:apollonius", 8}: true,
		{"philo:specleg", 1}: true, {"philo:specleg", 4}: true, {"philo:specleg", 5}: true,
		{"hippolytus:refutatio", 7}: true, {"irenaeus:advhaer", 5}: true,
	}
	got := bookNumberedCites(t, root, []string{sample})
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("got %v, want %v", got, want)
	}
}

func TestEveryCitedPartOfAWorkKeptByPartHasItsPage(t *testing.T) {
	root, reg := loadRepoRegistry(t)
	if unpaged := unpagedPartCites(t, root, allTexFiles(t, root), reg); len(unpaged) > 0 {
		t.Fatalf("Cited parts without registry pages: %v", unpaged)
	}
}

func TestACitedPartWithoutItsPageIsReported(t *testing.T) {
	root := repoRoot(t)
	sources := Registry{
		"suetonius:caesars":   {URLs: map[string]string{"augustus": "", "nero": ""}},
		"plutarch:lives":      {URLs: map[string]string{"lysander": "", "sulla": ""}},
		"appian:romanhistory": {URLs: map[string]string{"civilwars1": "", "syrianwars_12": ""}},
		"eusebius:he":         {URLs: map[string]string{"book2": "", "full": ""}},
	}
	sample := filepath.Join(t.TempDir(), "sample.tex")
	text := `Nero \cite[Nero 16]{suetonius:caesars}, Galba \cite[Galba 5]{suetonius:caesars}, ` +
		`Sulla \cite[Sulla 22]{plutarch:lives}, Seleucus \cite[Syrian~Wars 56]{appian:romanhistory} ` +
		`and \cite[Chapter 14]{eusebius:he}.` + "\n"
	if err := os.WriteFile(sample, []byte(text), 0o644); err != nil {
		t.Fatal(err)
	}
	got := unpagedPartCites(t, root, []string{sample}, sources)
	want := []citeRecord{{key: "suetonius:caesars", passage: "Galba 5", where: "sample.tex:1"}}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("got %v, want %v", got, want)
	}
}

func TestEveryParagraphCiteLiesOnADownloadedPage(t *testing.T) {
	root, reg := loadRepoRegistry(t)
	if uncovered := uncoveredParagraphCites(paragraphCites(t, root, allTexFiles(t, root), reg), reg); len(uncovered) > 0 {
		t.Fatalf("Paragraph cites on no downloaded page: %v", uncovered)
	}
}

func TestEveryParagraphListedPageIsDownloadedAndEveryPageListed(t *testing.T) {
	_, reg := loadRepoRegistry(t)
	if mm := mismatchedParagraphPages(reg); len(mm) > 0 {
		t.Fatalf("Paragraph ranges not matching downloaded pages: %v", mm)
	}
}

func TestMismatchedParagraphPagesReportsUnlistedAndReversedPages(t *testing.T) {
	sources := Registry{
		"ccc": {
			URLs:                        map[string]string{"sonofgod": "", "judgment": ""},
			FirstAndLastParagraphByPage: map[string][2]int{"judgment": {679, 678}, "creed": {185, 197}},
		},
		"unpaged": {URLs: map[string]string{"text": ""}},
	}
	want := []paragraphMismatch{
		{key: "ccc", kind: "unlisted", unlisted: []string{"creed", "sonofgod"}},
		{key: "ccc", kind: "reversed", page: "judgment"},
	}
	if got := mismatchedParagraphPages(sources); !reflect.DeepEqual(got, want) {
		t.Fatalf("got %+v, want %+v", got, want)
	}
}

func TestUncoveredParagraphCitesReportsWhatNoPagePrints(t *testing.T) {
	root := repoRoot(t)
	sample := filepath.Join(t.TempDir(), "chapter9.tex")
	content := strings.Join([]string{
		`Kings were called God's son \cite[441]{ccc}.`,
		`% \cite[9999]{ccc} in a comment is no citation.`,
		`The doxology \cite[2760]{ccc} and judgment \cite[679]{ccc}.`,
		`Across pages \cite[445--446; 2759-2760]{ccc} and \cite[443, 680]{ccc}.`,
		`Not a paragraph \cite[679, note]{ccc} or another key \cite[441]{nrsv:ue}.`,
		`Downward \cite[700--679]{ccc} and \cite[679--679]{ccc}.`,
	}, "\n") + "\n"
	if err := os.WriteFile(sample, []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
	makeCCC := func(pages map[string][2]int) Registry {
		urls := make(map[string]string, len(pages))
		for p := range pages {
			urls[p] = ""
		}
		return Registry{"ccc": {URLs: urls, FirstAndLastParagraphByPage: pages}}
	}

	before := makeCCC(map[string][2]int{"lordsprayer": {2759, 2760}})
	wantBefore := []citeRecord{
		{"ccc", "441", "chapter9.tex:1"},
		{"ccc", "679", "chapter9.tex:3"},
		{"ccc", "445--446", "chapter9.tex:4"},
		{"ccc", "443", "chapter9.tex:4"},
		{"ccc", "680", "chapter9.tex:4"},
		{"ccc", "679, note", "chapter9.tex:5"},
		{"ccc", "700--679", "chapter9.tex:6"},
		{"ccc", "679--679", "chapter9.tex:6"},
	}
	if got := uncoveredParagraphCites(paragraphCites(t, root, []string{sample}, before), before); !reflect.DeepEqual(got, wantBefore) {
		t.Fatalf("before got %v, want %v", got, wantBefore)
	}

	after := makeCCC(map[string][2]int{"sonofgod": {441, 445}, "judgment": {678, 679}, "lordsprayer": {2759, 2760}})
	wantAfter := []citeRecord{
		{"ccc", "445--446", "chapter9.tex:4"},
		{"ccc", "680", "chapter9.tex:4"},
		{"ccc", "679, note", "chapter9.tex:5"},
		{"ccc", "700--679", "chapter9.tex:6"},
	}
	if got := uncoveredParagraphCites(paragraphCites(t, root, []string{sample}, after), after); !reflect.DeepEqual(got, wantAfter) {
		t.Fatalf("after got %v, want %v", got, wantAfter)
	}

	across := makeCCC(map[string][2]int{"sonofgod": {441, 445}, "next": {446, 450}})
	for _, rec := range uncoveredParagraphCites(paragraphCites(t, root, []string{sample}, across), across) {
		if rec == (citeRecord{"ccc", "445--446", "chapter9.tex:4"}) {
			t.Fatalf("expected 445--446 to be covered across adjacent pages")
		}
	}
}

func TestJustinMartyrTryphoCoversOpeningSchoolingAndMaryEvePages(t *testing.T) {
	root, reg := loadRepoRegistry(t)
	sample := filepath.Join(t.TempDir(), "chapter6.tex")
	content := strings.Join([]string{
		`Justin studied under Greek teachers \cite[2--8]{justinmartyr:trypho}.`,
		`Mary and Eve are contrasted \cite[100]{justinmartyr:trypho}.`,
		`Uncovered chapter \cite[40]{justinmartyr:trypho}.`,
	}, "\n") + "\n"
	if err := os.WriteFile(sample, []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
	want := []citeRecord{{"justinmartyr:trypho", "40", "chapter6.tex:3"}}
	if got := uncoveredParagraphCites(paragraphCites(t, root, []string{sample}, reg), reg); !reflect.DeepEqual(got, want) {
		t.Fatalf("got %v, want %v", got, want)
	}
}

func TestVanKootenEkklesiaUsesCorrectCambridgeDOI(t *testing.T) {
	_, reg := loadRepoRegistry(t)
	src := reg["vankooten:ekklesia"]
	if src.DOI != "10.1017/S002868851200015X" {
		t.Fatalf("doi = %q, want 10.1017/S002868851200015X", src.DOI)
	}
	if src.Obtain != "Cambridge Core." {
		t.Fatalf("obtain = %q, want Cambridge Core.", src.Obtain)
	}
	if strings.Contains(fmt.Sprintf("%+v", src), "S0028688512000148") {
		t.Fatalf("wrong DOI leaked into vankooten:ekklesia: %+v", src)
	}
}

func TestEveryTranslatedEditionLoadsTheBibliography(t *testing.T) {
	root, _ := loadRepoRegistry(t)
	masters := globSorted(t, filepath.Join(root, "translations", "*", "manuscript_*.tex"))
	if len(masters) == 0 {
		t.Fatalf("No translated edition found under translations/")
	}
	var problems []string
	for _, master := range masters {
		rel, _ := filepath.Rel(root, master)
		raw, err := os.ReadFile(master)
		if err != nil {
			t.Fatal(err)
		}
		text := string(raw)
		matches := reAddBibRes.FindAllStringSubmatch(text, -1)
		if len(matches) == 0 {
			problems = append(problems, fmt.Sprintf("%s: no \\addbibresource", filepath.ToSlash(rel)))
		}
		for _, m := range matches {
			if _, err := os.Stat(filepath.Join(filepath.Dir(master), m[1])); err != nil {
				problems = append(problems, fmt.Sprintf("%s: \\addbibresource{%s} does not resolve", filepath.ToSlash(rel), m[1]))
			}
		}
		if !strings.Contains(text, `\printbibliography`) {
			problems = append(problems, fmt.Sprintf("%s: no \\printbibliography", filepath.ToSlash(rel)))
		}
	}
	if len(problems) > 0 {
		t.Fatalf("Translated editions without a bibliography:\n%s", strings.Join(problems, "\n"))
	}
}

func namesAPlaceOrStandard(before string) bool {
	return reMountainTabor.MatchString(before) || reRankRaglan.MatchString(before)
}

func TestOnlyTheNamedPlaceOrStandardExemptsASurname(t *testing.T) {
	for _, before := range []string{"Mount ", "Mt. ", "Góra ", "Rank-", "Rank--", "the Rank--"} {
		if !namesAPlaceOrStandard(before) {
			t.Fatalf("expected exempt: %q", before)
		}
	}
	for _, before := range []string{"", "the folklorist ", "Rank ", "Rank--Raglan and ", "Mount Tabor and ", "Lord "} {
		if namesAPlaceOrStandard(before) {
			t.Fatalf("expected caught: %q", before)
		}
	}
}

func isWordRune(r rune) bool {
	return unicode.IsLetter(r) || unicode.IsDigit(r) || r == '_'
}

func modernScholarSurnames(t *testing.T, root string) []string {
	t.Helper()
	bibRaw, err := os.ReadFile(filepath.Join(root, "references.bib"))
	if err != nil {
		t.Fatal(err)
	}
	surnames := make(map[string]bool)
	blocks := reBibEntrySplit.Split(string(bibRaw), -1)
	for _, entry := range blocks[1:] {
		if !reModernKW.MatchString(entry) {
			continue
		}
		field := reBibAuthor.FindStringSubmatch(entry)
		if field == nil || strings.HasPrefix(field[1], "{") {
			continue
		}
		for _, person := range strings.Split(field[1], " and ") {
			person = strings.TrimSpace(person)
			var family string
			if idx := strings.Index(person, ","); idx >= 0 {
				family = person[:idx]
			} else if idx := strings.LastIndex(person, " "); idx >= 0 {
				family = person[idx+1:]
			} else {
				family = person
			}
			fields := strings.Fields(family)
			if len(fields) == 0 {
				continue
			}
			lastWord := fields[len(fields)-1]
			hyphenParts := strings.Split(lastWord, "-")
			token := hyphenParts[len(hyphenParts)-1]
			firstRune, _ := utf8.DecodeRuneInString(token)
			if len([]rune(token)) >= 4 && unicode.IsUpper(firstRune) {
				surnames[token] = true
			}
		}
	}
	out := make([]string, 0, len(surnames))
	for s := range surnames {
		out = append(out, s)
	}
	sort.Strings(out)
	return out
}

func TestNoModernScholarIsNamedInProse(t *testing.T) {
	root, _ := loadRepoRegistry(t)
	surnames := modernScholarSurnames(t, root)
	patterns := make(map[string]*regexp.Regexp, len(surnames))
	for _, s := range surnames {
		patterns[s] = regexp.MustCompile(regexp.QuoteMeta(s) + optionalPolishCaseEnding)
	}
	var named []string
	for _, texPath := range allTexFiles(t, root) {
		rel, _ := filepath.Rel(root, texPath)
		raw, err := os.ReadFile(texPath)
		if err != nil {
			t.Fatal(err)
		}
		for idx, line := range strings.Split(string(raw), "\n") {
			if strings.HasPrefix(strings.TrimLeft(line, " \t"), "%") {
				continue
			}
			prose := reCiteCommand.ReplaceAllString(line, " ")
			for _, surname := range surnames {
				for _, span := range patterns[surname].FindAllStringIndex(prose, -1) {
					start, end := span[0], span[1]
					if start > 0 {
						prev, _ := utf8.DecodeLastRuneInString(prose[:start])
						if isWordRune(prev) || prev == '\\' {
							continue
						}
					}
					if end < len(prose) {
						next, _ := utf8.DecodeRuneInString(prose[end:])
						if isWordRune(next) {
							continue
						}
					}
					if namesAPlaceOrStandard(prose[:start]) {
						continue
					}
					named = append(named, fmt.Sprintf("%s:%d: %s", filepath.ToSlash(rel), idx+1, surname))
				}
			}
		}
	}
	sort.Strings(named)
	if len(named) > 0 {
		t.Fatalf("Modern scholars named outside a citation:\n%s", strings.Join(named, "\n"))
	}
}

func TestGeneratedMarksExactlyWhatTheTranslationPipelineWrites(t *testing.T) {
	root, _ := loadRepoRegistry(t)
	var chapterPaths []string
	runPythonJSON(
		t,
		root,
		`import json, sys; sys.path.insert(0, "scripts"); from translate_book import get_all_chapters; print(json.dumps(get_all_chapters(json.load(sys.stdin))))`,
		root,
		&chapterPaths,
	)
	var stems []string
	for _, p := range chapterPaths {
		stems = append(stems, strings.TrimSuffix(filepath.Base(p), ".tex"))
	}
	if len(stems) == 0 {
		t.Fatalf("no source chapters found")
	}

	entries, err := os.ReadDir(filepath.Join(root, "translations"))
	if err != nil {
		t.Fatal(err)
	}
	var wrong []string
	for _, entry := range entries {
		if !entry.IsDir() {
			continue
		}
		texFiles := globSorted(t, filepath.Join(root, "translations", entry.Name(), "*.tex"))
		if len(texFiles) == 0 {
			continue
		}
		relPaths := make([]string, 0, len(texFiles))
		for _, p := range texFiles {
			rel, _ := filepath.Rel(root, p)
			relPaths = append(relPaths, filepath.ToSlash(rel))
		}
		args := append([]string{"check-attr", "linguist-generated", "--"}, relPaths...)
		cmd := exec.Command("git", args...)
		cmd.Dir = root
		outBytes, err := cmd.Output()
		if err != nil {
			t.Fatalf("git check-attr failed: %v", err)
		}
		declared := make(map[string]string)
		for _, line := range strings.Split(strings.TrimSpace(string(outBytes)), "\n") {
			if line == "" {
				continue
			}
			parts := strings.Split(line, ": ")
			if len(parts) >= 3 {
				pathKey := strings.Join(parts[:len(parts)-2], ": ")
				declared[pathKey] = parts[len(parts)-1]
			}
		}
		for _, relPath := range relPaths {
			stem := strings.TrimSuffix(filepath.Base(relPath), ".tex")
			written := false
			for _, srcStem := range stems {
				if strings.HasPrefix(stem, srcStem+"_") {
					written = true
					break
				}
			}
			if written && gitNotGeneratedValues[declared[relPath]] {
				wrong = append(wrong, fmt.Sprintf("%s: translate_book.py writes it, not marked generated", relPath))
			}
			if !written && !gitNotGeneratedValues[declared[relPath]] {
				wrong = append(wrong, fmt.Sprintf("%s: marked generated, but no pipeline run writes it", relPath))
			}
		}
	}
	if len(wrong) > 0 {
		t.Fatalf("Generated marking does not match the pipeline:\n%s", strings.Join(wrong, "\n"))
	}
}

func TestEusebiusPEIsRegisteredAndLocatesChapter18OverEndnotes(t *testing.T) {
	root, reg := loadRepoRegistry(t)
	entry, ok := reg["eusebius:pe"]
	if !ok {
		t.Fatalf("eusebius:pe missing from registry")
	}
	if _, hasBook11 := entry.URLs["book11"]; !hasBook11 {
		t.Fatalf("eusebius:pe missing book11 URL")
	}
	sample := strings.Join([]string{
		"17. a 4 394 E",
		"18. a 6 395 B",
		"19. a 8 395 C",
		"CHAPTER XVIII",
		"[NUMENIUS] 88 'Before capturing our argument, that the First God is free from all kinds of work and reigns as king, but the Creative God governs.'",
	}, "\n")
	snippets := pySearchPassages(t, root, []searchPassageReq{{
		Text:    sample,
		Passage: "11.18",
		Key:     "eusebius:pe",
	}})
	snippet := snippets[0]
	if !strings.Contains(snippet, "free from all kinds of work and reigns as king") || strings.Contains(snippet, "395 B") {
		t.Fatalf("unexpected eusebius:pe 11.18 snippet: %q", snippet)
	}
}

func TestRepairedSuetoniusHebrewAndChapter5LocationTableCitations(t *testing.T) {
	root, _ := loadRepoRegistry(t)
	ch3Bytes, err := os.ReadFile(filepath.Join(root, "chapter3.tex"))
	if err != nil {
		t.Fatal(err)
	}
	ch3 := string(ch3Bytes)
	if strings.Contains(ch3, "(Divus Augustus 94)") || !strings.Contains(ch3, `\cite[Augustus 94; Augustus 100.4]{suetonius:caesars}`) {
		t.Fatalf("chapter3.tex Suetonius citation regression")
	}

	ch4Bytes, err := os.ReadFile(filepath.Join(root, "chapter4.tex"))
	if err != nil {
		t.Fatal(err)
	}
	ch4 := string(ch4Bytes)
	if strings.Contains(ch4, `\texthebrew{יִם חַיִּים}`) || !strings.Contains(ch4, `\emph{mayim ḥayyim} (\texthebrew{מַיִם חַיִּים})`) {
		t.Fatalf("chapter4.tex mayim hayyim Hebrew regression")
	}

	ch5Bytes, err := os.ReadFile(filepath.Join(root, "chapter5.tex"))
	if err != nil {
		t.Fatal(err)
	}
	ch5 := string(ch5Bytes)
	if !strings.Contains(ch5, "Regions and Cities in Acts and the Epistles:") {
		t.Fatalf("missing chapter5 location table heading")
	}
	m := reCh5Table3.FindStringSubmatch(ch5)
	if m == nil {
		t.Fatalf("3-column Acts/Epistles location table not found in chapter5.tex")
	}
	rows := make(map[string][2]string)
	inBody := false
	for _, raw := range strings.Split(m[1], "\n") {
		line := strings.TrimSpace(raw)
		if line == `\endlastfoot` {
			inBody = true
			continue
		}
		if !inBody || !strings.Contains(line, "&") {
			continue
		}
		cleaned := reTrailTeXBreak.ReplaceAllString(line, "")
		parts := strings.Split(cleaned, "&")
		if len(parts) != 3 {
			t.Fatalf("expected 3 columns in chapter5 location row: %q", line)
		}
		loc, mentioned, refs := strings.TrimSpace(parts[0]), strings.TrimSpace(parts[1]), strings.TrimSpace(parts[2])
		if _, dup := rows[loc]; dup {
			t.Fatalf("duplicate location row %q", loc)
		}
		rows[loc] = [2]string{mentioned, refs}
	}
	if len(rows) != 21 {
		t.Fatalf("expected 21 rows in chapter5 location table, got %d", len(rows))
	}
	expected := map[string][2]string{
		"Rome":    {"Acts, Romans, 2 Timothy", "Acts 28:14, 16, Romans 1:7, 1:15, 2 Timothy 1:17"},
		"Cyprus":  {"Acts", "Acts 4:36, 11:19, 13:4, 15:39, 21:3"},
		"Antioch": {"Acts, Galatians", "Acts 11:19, Galatians 2:11"},
		"Tarsus":  {"Acts", "Acts 9:11, 9:30, 11:25, 21:39, 22:3"},
		"Syria":   {"Acts, Galatians", "Acts 15:23, 15:41, 18:18, 21:3, Galatians 1:21"},
		"Asia":    {"1 Corinthians, 2 Corinthians, Revelation", "1 Corinthians 16:19, 2 Corinthians 1:8, Revelation 1:4"},
		"Berea":   {"Acts", "Acts 17:10, 17:13, 20:4"},
		"Paphos":  {"Acts", "Acts 13:6, 13:13"},
		"Puteoli": {"Acts", "Acts 28:13"},
	}
	for loc, want := range expected {
		if rows[loc] != want {
			t.Fatalf("row %q mismatch: got %q, want %q", loc, rows[loc], want)
		}
	}
	for loc, pair := range rows {
		col2 := make(map[string]bool)
		for _, b := range strings.Split(pair[0], ",") {
			col2[strings.TrimSpace(b)] = true
		}
		for _, b := range reNTBook.FindAllString(pair[1], -1) {
			if !col2[b] {
				t.Fatalf("row %q cites %q not listed in Mentioned In (%q)", loc, b, pair[0])
			}
		}
	}
}

func TestRepairedPlatoJosephusLXXPsalmAndActsTableCitations(t *testing.T) {
	root, _ := loadRepoRegistry(t)
	ch3Bytes, err := os.ReadFile(filepath.Join(root, "chapter3.tex"))
	if err != nil {
		t.Fatal(err)
	}
	ch3 := string(ch3Bytes)
	if strings.Contains(ch3, `\cite[275b--c]{plato:statesman}`) ||
		!strings.Contains(ch3, `\cite[342e--345d; 473c--d]{plato:republic}`) ||
		strings.Contains(ch3, `\cite[19.343]{josephus:ant}`) ||
		!strings.Contains(ch3, `\cite[19.274]{josephus:ant}`) ||
		strings.Contains(ch3, "(Ps 145:13 LXX)") ||
		!strings.Contains(ch3, "(Ps 145:13; LXX Ps 144:13)") {
		t.Fatalf("chapter3.tex Plato/Josephus/LXX regression")
	}

	ch5Bytes, err := os.ReadFile(filepath.Join(root, "chapter5.tex"))
	if err != nil {
		t.Fatal(err)
	}
	m := reCh5Table4.FindStringSubmatch(string(ch5Bytes))
	if m == nil {
		t.Fatalf("4-column Acts table not found in chapter5.tex")
	}
	rows := make(map[string][3]string)
	inBody := false
	currentRegion := ""
	for _, raw := range strings.Split(m[1], "\n") {
		line := strings.TrimSpace(raw)
		if line == `\endhead` {
			inBody = true
			continue
		}
		if !inBody || !strings.Contains(line, "&") {
			continue
		}
		cleaned := reTrailTeXBreak.ReplaceAllString(line, "")
		parts := strings.Split(cleaned, "&")
		if len(parts) != 4 {
			t.Fatalf("expected 4 columns in chapter5 Acts row: %q", line)
		}
		region, city, refs, notes := strings.TrimSpace(parts[0]), strings.TrimSpace(parts[1]), strings.TrimSpace(parts[2]), strings.TrimSpace(parts[3])
		if region != "" {
			currentRegion = region
		}
		if _, dup := rows[city]; dup {
			t.Fatalf("duplicate city row %q", city)
		}
		rows[city] = [3]string{currentRegion, refs, notes}
	}
	if len(rows) != 28 {
		t.Fatalf("expected 28 rows in chapter5 Acts table, got %d", len(rows))
	}
	expected := map[string][3]string{
		"Bethany": {"Judea and Surrounding Regions", "Luke 24:50 (Mount of Olives: Acts 1:12)", "Near Jerusalem, where Jesus ascended to heaven."},
		"Antioch": {"Judea and Surrounding Regions", "Acts 11:19, 26", "A key city for early Christian missions and where followers of Jesus were first called Christians."},
		"Lystra":  {"Asia Minor (Modern-day Turkey)", "Acts 14:6, 8--19", "Where Paul healed a crippled man and was stoned and left for dead (cf. 2 Cor 11:25)."},
		"Corinth": {"Greece", "Acts 18:1", "Where Paul stayed and established a Christian community, and to which he later wrote 1 and 2 Corinthians."},
	}
	for city, want := range expected {
		if rows[city] != want {
			t.Fatalf("row %q mismatch: got %q, want %q", city, rows[city], want)
		}
	}
}

func TestPhiloAddressesNameThePageThatHoldsEachWork(t *testing.T) {
	_, reg := loadRepoRegistry(t)
	pages := map[string]map[string]int{
		"philo:heres":    {"full": 17},
		"philo:somniis":  {"book1": 21, "book2": 21},
		"philo:vimoysis": {"book1": 24, "book2": 25},
		"philo:specleg":  {"book1": 27, "book2": 28, "book3": 29, "book4": 30},
	}
	for key, held := range pages {
		wantURLs := make(map[string]string, len(held))
		for name, page := range held {
			wantURLs[name] = fmt.Sprintf("https://www.earlyjewishwritings.com/text/philo/book%d.html", page)
		}
		if !reflect.DeepEqual(reg[key].URLs, wantURLs) {
			t.Fatalf("%s urls = %v, want %v", key, reg[key].URLs, wantURLs)
		}
		if len(reg[key].Headings) != len(held) {
			t.Fatalf("%s headings keys mismatch", key)
		}
		for name := range held {
			if _, ok := reg[key].Headings[name]; !ok {
				t.Fatalf("%s missing heading for %s", key, name)
			}
		}
	}
}

func bibKeywordsByKey(t *testing.T, root string) map[string]string {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join(root, "references.bib"))
	if err != nil {
		t.Fatal(err)
	}
	out := make(map[string]string)
	for _, block := range reBibEntrySplit.Split(string(raw), -1)[1:] {
		km := reBibBlockKey.FindStringSubmatch(block)
		kw := reBibBlockKW.FindStringSubmatch(block)
		if km != nil && kw != nil {
			out[km[1]] = strings.ToLower(strings.TrimSpace(kw[1]))
		}
	}
	return out
}

func TestElevenNewPrimaryWorksExistInBibliographyAndRegistry(t *testing.T) {
	root, reg := loadRepoRegistry(t)
	bibKW := bibKeywordsByKey(t, root)
	expected := map[string]string{
		"arrian:anabasis":           "ancient",
		"justin:epitome":            "ancient",
		"ovid:metamorphoses":        "ancient",
		"philo:agricultura":         "ancient",
		"plutarch:adprincipem":      "ancient",
		"seneca:apocolocyntosis":    "ancient",
		"cyprian:epistles":          "patristic",
		"gospelthomas":              "patristic",
		"gregorynazianzus:orations": "patristic",
		"nicaea325:canons":          "patristic",
		"tertullian:baptismo":       "patristic",
	}
	for key, cat := range expected {
		if bibKW[key] != cat {
			t.Fatalf("%s expected references.bib keywords={%s}, got %q", key, cat, bibKW[key])
		}
		entry, ok := reg[key]
		if !ok {
			t.Fatalf("%s missing from registry", key)
		}
		if entry.Category != cat || len(entry.URLs) == 0 || !entry.HasHints() {
			t.Fatalf("%s incomplete registry entry: cat=%q urls=%d hints=%v", key, entry.Category, len(entry.URLs), entry.HasHints())
		}
	}
}

func TestExpandedRegistryCoversAddedBooksLivesAndTryphoChapters(t *testing.T) {
	root, reg := loadRepoRegistry(t)
	tmpDir := t.TempDir()
	sample := filepath.Join(tmpDir, "sample.tex")
	content := strings.Join([]string{
		`Pyrrhus healed with his toe \cite[7.20]{pliny:nh}.`,
		`Plutarch on Pyrrhus \cite[Pyrrhus 3.4--5]{plutarch:lives}, Cleomenes \cite[Cleomenes 39]{plutarch:lives}, and Artaxerxes \cite[Artaxerxes 3]{plutarch:lives}.`,
		`Antony executed Antigonus \cite[36.2]{plutarch:antony}, \cite[36]{plutarch:antony}, and \cite[49.22.6]{cassiusdio:romanhistory}.`,
		`Augustus \cite[53.16]{cassiusdio:romanhistory}, Attalus \cite[16.25]{polybius:histories}, and Demetrius \cite[6.253d--f]{athenaeus:deipnosophistae}.`,
		`Hecataeus \cite[40.3]{diodorus:library} and Parthian Magi \cite[11.9.3]{strabo:geography}.`,
		`Justin on Elijah \cite[49]{justinmartyr:trypho}, theophanies \cite[60]{justinmartyr:trypho}, and the Septuagint \cite[71--73]{justinmartyr:trypho}.`,
		`Mithridates comet \cite[37.2]{justin:epitome} and Philemon \cite[8.616--724]{ovid:metamorphoses}.`,
		`Cyprian \cite[67]{cyprian:epistles}, \cite[67.4--5]{cyprian:epistles}, \cite[Epistle 67]{cyprian:epistles}, and Gregory \cite[18.5]{gregorynazianzus:orations}, \cite[Oration 18]{gregorynazianzus:orations}.`,
	}, "\n") + "\n"
	if err := os.WriteFile(sample, []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
	if got := uncoveredNumberedURLCites(t, root, []string{sample}, reg); len(got) != 0 {
		t.Fatalf("unexpected uncovered numbered cites: %v", got)
	}
	if got := unpagedPartCites(t, root, []string{sample}, reg); len(got) != 0 {
		t.Fatalf("unexpected unpaged part cites: %v", got)
	}
	if got := uncoveredParagraphCites(paragraphCites(t, root, []string{sample}, reg), reg); len(got) != 0 {
		t.Fatalf("unexpected uncovered paragraph cites: %v", got)
	}

	missing := filepath.Join(tmpDir, "missing.tex")
	missingText := strings.Join([]string{
		`Covered life \cite[Pyrrhus 3.4--5]{plutarch:lives} beside unpaged \cite[Galba 5]{plutarch:lives}.`,
		`Boundary before Trypho 48--54 \cite[47]{justinmartyr:trypho}.`,
		`Uncovered Antony chapters \cite[10.1--11.2]{plutarch:antony}, \cite[12--13]{plutarch:antony}, \cite[14]{plutarch:antony}, and \cite[Chapter 15]{plutarch:antony}.`,
		`Uncovered epistle \cite[68]{cyprian:epistles} and oration \cite[19.2]{gregorynazianzus:orations}.`,
	}, "\n") + "\n"
	if err := os.WriteFile(missing, []byte(missingText), 0o644); err != nil {
		t.Fatal(err)
	}
	wantUncovered := []keyNum{
		{"cyprian:epistles", 68}, {"gregorynazianzus:orations", 19},
		{"plutarch:antony", 10}, {"plutarch:antony", 11}, {"plutarch:antony", 12},
		{"plutarch:antony", 13}, {"plutarch:antony", 14}, {"plutarch:antony", 15},
	}
	if got := uncoveredNumberedURLCites(t, root, []string{missing}, reg); !reflect.DeepEqual(got, wantUncovered) {
		t.Fatalf("got %v, want %v", got, wantUncovered)
	}
	wantUnpaged := []citeRecord{{"plutarch:lives", "Galba 5", "missing.tex:1"}}
	if got := unpagedPartCites(t, root, []string{missing}, reg); !reflect.DeepEqual(got, wantUnpaged) {
		t.Fatalf("got %v, want %v", got, wantUnpaged)
	}
	wantPara := []citeRecord{{"justinmartyr:trypho", "47", "missing.tex:2"}}
	if got := uncoveredParagraphCites(paragraphCites(t, root, []string{missing}, reg), reg); !reflect.DeepEqual(got, wantPara) {
		t.Fatalf("got %v, want %v", got, wantPara)
	}
}

func TestAddedAndExpandedPassageHintsLocateTargetExcerpts(t *testing.T) {
	root, _ := loadRepoRegistry(t)
	type hintCase struct {
		key, passage, sample, expected string
	}
	cases := []hintCase{
		{"arrian:anabasis", "4.10.5--4.12.5", "X. Dispute between Callisthenes 223\nCALLISTHENES OPPOSES THE PROPOSAL TO HONOUR ALEXANDER BY PROSTRATION.", "CALLISTHENES"},
		{"arrian:anabasis", "4.10--12", "X. Dispute between Callisthenes 223\nCALLISTHENES OPPOSES THE PROPOSAL TO HONOUR ALEXANDER BY PROSTRATION.", "CALLISTHENES"},
		{"justin:epitome", "37.2", "a comet blazed forth with such splendour, for seventy successive days", "comet"},
		{"justin:epitome", "37.2.1--4", "a comet blazed forth with such splendour, for seventy successive days", "comet"},
		{"ovid:metamorphoses", "8.616--724", "Philemon et Baucis.\nBAUCIS AND PHILEMON", "BAUCIS"},
		{"philo:agricultura", "50--52", "intro summary\nhis own right reason, his first-born son, who is to receive the charge of the flock", "first-born son"},
		{"philo:agricultura", "51", "intro summary\nhis own right reason, his first-born son, who is to receive the charge of the flock", "first-born son"},
		{"plutarch:adprincipem", "780c--f", "ἄρχων δʼ εἰκὼν θεοῦ τοῦ πάντα κοσμοῦντος", "εἰκὼν θεοῦ"},
		{"plutarch:adprincipem", "780e", "ἄρχων δʼ εἰκὼν θεοῦ τοῦ πάντα κοσμοῦντος", "εἰκὼν θεοῦ"},
		{"plutarch:adprincipem", "780", "ἄρχων δʼ εἰκὼν θεοῦ τοῦ πάντα κοσμοῦντος", "εἰκὼν θεοῦ"},
		{"seneca:apocolocyntosis", "1.1--3", "He is the custodian of the Appian Way; by that route Augustus went.", "Appian Way"},
		{"seneca:apocolocyntosis", "1", "He is the custodian of the Appian Way; by that route Augustus went.", "Appian Way"},
		{"cyprian:epistles", "67.4--5", "4. chosen in the presence of the people", "presence of the people"},
		{"cyprian:epistles", "67", "To the Clergy and People Abiding in Spain, Concerning Basilides and Martial.\nArgument.—\nBasilides\nand Martial, Bishops", "Basilides"},
		{"gospelthomas", "12", `Jesus said to them, "Wherever you are, you are to go to James the righteous, for`, "James the righteous"},
		{"gregorynazianzus:orations", "18.5", "These lowly men call themselves Hypsistarii, and the Almighty is", "Hypsistarii"},
		{"nicaea325:canons", "4", "Canon 4\nIt is by all means proper that a\nbishop", "proper that a"},
		{"nicaea325:canons", "6", "Canon 6\nLet the ancient customs in\nEgypt", "ancient customs"},
		{"tertullian:baptismo", "17", "claim Thecla's example as a licence for women's teaching", "Thecla"},
		{"pliny:nh", "7.20", "Pyrrhus\nin the great toe of his right foot, to touch which was a cure for inflammation of the spleen", "spleen"},
		{"plutarch:lives", "Pyrrhus 3.4--5", "People of a splenetic habit believed that he cured their ailment; he would sacrifice a white cock", "splenetic"},
		{"plutarch:lives", "Pyrrhus 3", "People of a splenetic habit believed that he cured their ailment; he would sacrifice a white cock", "splenetic"},
		{"plutarch:lives", "Cleomenes 39", "saw a serpent of great size coiling itself about the head", "serpent"},
		{"plutarch:lives", "Artaxerxes 3", "made an expedition to Pasargadae, that he might receive the royal initiation", "Pasargadae"},
		{"plutarch:antony", "36.2", "Antigonus the Jew, whom he brought forth and beheaded", "Antigonus"},
		{"plutarch:antony", "36", "Antigonus the Jew, whom he brought forth and beheaded", "Antigonus"},
		{"diodorus:library", "40.3", "This is what Moses has heard from God and proclaims to the Jews.", "Moses"},
		{"cassiusdio:romanhistory", "49.22.6", "Ἀντίγονον\nἐμαστίγωσε\nσταυρῷ", "σταυρῷ"},
		{"cassiusdio:romanhistory", "53.16", "ἀλλὰ\nΑὔγουστος\nὡς\nκαὶ\nπλεῖόν\nτι", "Αὔγουστος"},
		{"polybius:histories", "16.25", "The Athenian people sent envoys to king Attalus", "Attalus"},
		{"strabo:geography", "11.9.3", "Poseidonius affirms that the council of the Parthians is composed of two classes", "Parthians"},
		{"plato:republic", "1.345c--e", "shepherd is concerned only with the good of his subjects", "shepherd"},
		{"plato:republic", "345", "shepherd is concerned only with the good of his subjects", "shepherd"},
		{"plato:republic", "2.361e--362a", "the just man will be scourged, racked, bound, and at last be crucified", "scourged"},
		{"plato:republic", "361", "the just man will be scourged, racked, bound, and at last be crucified", "scourged"},
		{"dittenberger:ogis", "55", "55] Ptolemaeus III Euergetes\nἐκκλησίας κυρίας γενομένης ἔδοξε Τελμησσέων τῆι πόλει", "Τελμησσέων"},
		{"dittenberger:ogis", "90", "90] Ptolemaei V monumentum Rosettanum. 141\nΒασιλεύοντος τοῦ νέου: καὶ παραλαβόντος τὴν βασιλείαν παρὰ", "βασιλείαν"},
		{"dittenberger:ogis", "233", "233] Antiochia Persidis. 381\nΝιχάτορος καὶ Ἀντιόχου | Σωτῆρος xal ᾿Αντιόχου Θεοῦ", "Νιχάτορος"},
		{"dittenberger:ogis", "332", "[εἰς] τὸν ἅπαντα αἰῶνα\nἀπαντῆσαι ὃς [αἸὐτ[ῶι τ]ού[ς] τε προγεγραμμένους ἱερεῖς xoi", "ἀπαντῆσαι"},
		{"dittenberger:ogis", "339", "339 Tabula marmorea, inventa Sesti", "Sesti"},
		{"dittenberger:ogis", "472", "472 Magna basis marmoris candidi", "Magna basis"},
		{"dittenberger:ogis", "556", "556] Legatio Lyciorum Romam de libertate. 235\n------oy! διὰ προγόνων ὑπάρχοντα, | λυχιαρχήσαντα 32 τοῦ ἔϑ-", "λυχιαρχήσαντα"},
		{"dittenberger:ogis", "771", "711] Pharnaces I rex Ponti et Nysa regina. 529\nἐπειδὴ τῶν προγόνων τίοῦ | βασιλέως Φαρνάχουδ φίλων] ὑπαρ-", "Φαρνάχου"},
		{"athenaeus:deipnosophistae", "6.253d--f", "[253]\nThey consecrated temples to Leaena Aphrodite\n" + strings.Repeat("filler line\n", 10) + ", in the twenty-second book of his Histories, has given the very ithyphallic hymn which they addressed to him -\nBehold the greatest of the gods and dearest", "ithyphallic hymn"},
		{"athenaeus:deipnosophistae", "253", "Demetrius\nPoliorcetes,\n[253]", "[253]"},
		{"duchesne:early-history2", "68--69", "had placed there twelve representative tombs, deemed", "representative tombs"},
		{"duchesne:early-history2", "119--120", "1 Ep. 119\nto be confirmed by the bishop of the principal city, the", "principal city"},
		{"duchesne:early-history2", "159", "GREGORY THE CAPPADOCIAN 159\nshould have been elected by the clergy and the faithful of", "the faithful"},
	}
	if len(cases) != 48 {
		t.Fatalf("expected 48 cases, got %d", len(cases))
	}
	reqs := make([]searchPassageReq, 0, len(cases)+7)
	for _, tc := range cases {
		reqs = append(reqs, searchPassageReq{Text: tc.sample, Passage: tc.passage, Key: tc.key, HintsOnly: true})
	}
	reqs = append(reqs,
		searchPassageReq{Text: "X. Dispute between Callisthenes 223", Passage: "4.10.5--4.12.5", Key: "arrian:anabasis", HintsOnly: true},
		searchPassageReq{Text: "771 unrelated line", Passage: "771", Key: "dittenberger:ogis", HintsOnly: true},
		searchPassageReq{Text: "He is the custodian of the Appian Way; by that route Augustus went.", Passage: "8.1", Key: "seneca:apocolocyntosis", HintsOnly: true},
		searchPassageReq{
			Text:    "CHAPTER X. Dispute between Callisthenes 223\n5. TOC decoy entry\n" + strings.Repeat("table of contents filler\n", 15) + "CALLISTHENES OPPOSES THE PROPOSAL TO HONOUR ALEXANDER BY PROSTRATION.",
			Passage: "4.10.5--4.12.5", Key: "arrian:anabasis",
		},
		searchPassageReq{
			Text:    "771 unrelated decoy line\n" + strings.Repeat("commentary filler line\n", 15) + "711] Pharnaces I rex Ponti et Nysa regina. 529\n" + strings.Repeat("page header filler line\n", 15) + "ἐπειδὴ τῶν προγόνων τίοῦ | βασιλέως Φαρνάχουδ φίλων] ὑπαρ-",
			Passage: "771", Key: "dittenberger:ogis",
		},
		searchPassageReq{
			Text:    "[253]\nThey consecrated temples to Leaena Aphrodite\n" + strings.Repeat("flattery filler line\n", 15) + ", in the twenty-second book of his Histories, has given the very ithyphallic hymn which they addressed to him -\nBehold the greatest of the gods and dearest",
			Passage: "6.253d--f", Key: "athenaeus:deipnosophistae",
		},
		searchPassageReq{
			Text:    "He is the custodian of the Appian Way; by that route Augustus went." + strings.Repeat("\nchapter body", 15) + "\n8.1 Another chapter opening in the satire.",
			Passage: "8.1", Key: "seneca:apocolocyntosis",
		},
	)
	got := pySearchPassages(t, root, reqs)
	for i, tc := range cases {
		if !strings.Contains(got[i], tc.expected) {
			t.Fatalf("%s [%s] failed hint lookup: %q", tc.key, tc.passage, got[i])
		}
	}
	base := len(cases)
	if got[base] != "" {
		t.Fatalf("expected empty Arrian TOC hint match, got %q", got[base])
	}
	if got[base+1] != "" {
		t.Fatalf("expected empty OGIS 771 decoy hint match, got %q", got[base+1])
	}
	if got[base+2] != "" {
		t.Fatalf("Seneca ch.1 hint hijacked 8.1: %q", got[base+2])
	}
	if !strings.Contains(got[base+3], "CALLISTHENES") || strings.Contains(got[base+3], "TOC decoy entry") {
		t.Fatalf("Arrian decoy preemption failed: %q", got[base+3])
	}
	if !strings.Contains(got[base+4], "Φαρνάχου") || strings.Contains(got[base+4], "unrelated decoy line") || strings.Contains(got[base+4], "Pharnaces I rex Ponti") {
		t.Fatalf("OGIS 771 decoy preemption failed: %q", got[base+4])
	}
	if !strings.Contains(got[base+5], "ithyphallic hymn") || strings.Contains(got[base+5], "Leaena Aphrodite") {
		t.Fatalf("Athenaeus 6.253d--f decoy preemption failed: %q", got[base+5])
	}
	if !strings.Contains(got[base+6], "Another chapter opening") || strings.Contains(got[base+6], "Appian Way") {
		t.Fatalf("Seneca 8.1 fallback failed: %q", got[base+6])
	}
}

func TestRoyalReleaseCitesHaveTheirPagesAndLandOnTheRelease(t *testing.T) {
	root, reg := loadRepoRegistry(t)
	sample := filepath.Join(t.TempDir(), "sample.tex")
	if err := os.WriteFile(sample, []byte(`Perseus \cite[25.3.1--3]{polybius:histories} and Sesoosis \cite[1.53.7--1.54.2]{diodorus:library}.`+"\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	if got := uncoveredNumberedURLCites(t, root, []string{sample}, reg); len(got) != 0 {
		t.Fatalf("unexpected uncovered royal release cites: %v", got)
	}
	if _, ok := reg["diodorus:library"].URLs["book1C"]; !ok {
		t.Fatalf("diodorus:library missing book1C")
	}

	cases := []struct {
		key, passage, decoy, release, expected string
	}{
		{"polybius:histories", "25.3.1--3", "3. An unrelated opening", "Such also as still remained in Macedonia he released from their debts to the Royal exchequer,", "Royal exchequer"},
		{"diodorus:library", "1.53.7--1.54.2", "7 An unrelated opening", "he set free unharmed everyone who was held for some crime against the king", "crime against the king"},
		{"rosetta:decree", "lines 12--14", "{12 An unrelated opening", "of the revenues and taxes levied in Egypt some he has wholly remitted and others he has lightened,", "wholly remitted"},
		{"rosetta:decree", "lines 4--8", "{4 An unrelated opening", "for the feast of the assumption by Ptolemy of the kingship in which he succeeded his father,", "succeeded his father"},
		{"ptebt:1.5", "lines 1--5", "1 An unrelated opening", "proclaim an amnesty to all their subjects for errors, crimes, accusations,", "proclaim an amnesty"},
		{"bevan:ptolemaic", "253", "253 An unrelated opening", "the diadem bound round the head of the six-year-old child, the little heir to the great Ptolemaic", "six-year-old child"},
		{"bevan:ptolemaic", "261", "261 An unrelated opening", "of the king's enthronement as a Pharaoh on Phaophi 17", "enthronement as a Pharaoh"},
		{"bevan:ptolemaic", "262", "262 An unrelated opening", "young king's accession to perform a number of acts of grace.", "acts of grace"},
		{"bevan:ptolemaic", "315", "315 An unrelated opening", "1. An amnesty for all offences committed in the kingdom", "amnesty for all offences"},
	}
	passages := make([]string, len(cases))
	searchReqs := make([]searchPassageReq, len(cases))
	for i, tc := range cases {
		passages[i] = tc.passage
		text := tc.decoy + strings.Repeat("\nfiller line", 15) + "\n" + tc.release
		searchReqs[i] = searchPassageReq{Text: text, Passage: tc.passage, Key: tc.key}
	}
	split := pySplitPassages(t, root, passages)
	snippets := pySearchPassages(t, root, searchReqs)
	for i, tc := range cases {
		if !reflect.DeepEqual(split[i], []string{tc.passage}) {
			t.Fatalf("split_passages(%q) = %v", tc.passage, split[i])
		}
		if !strings.Contains(snippets[i], tc.expected) || strings.Contains(snippets[i], "unrelated opening") {
			t.Fatalf("%s [%s] landed on %q", tc.key, tc.passage, snippets[i])
		}
	}
}

func TestSchurerAndDeissmannPagesAreFoundByTheirWordsNotByAStrayNumber(t *testing.T) {
	root, _ := loadRepoRegistry(t)
	cases := []struct {
		key, page, stray, target string
	}{
		{
			"schurer:jewishpeople2", "185",
			"The  same,  Handchgcschichte  der  Juden  (1879),  pp.  171-185.  Wiuer,  JIWB.",
			"for  example,  to  issue  warrants  to  the  congregations  (syna-\ngogues) in  Damascus  for  the  apprehension  of  the  Christians  in",
		},
		{
			"deissmann:light", "379",
			"379.\nIII. No. 1086",
			"stantive πρεσβευτής, “ambassador,” were the proper\nterms in the Greek East for the Emperor’s Legate.’",
		},
	}
	var reqs []searchPassageReq
	for _, tc := range cases {
		scan := tc.stray + strings.Repeat("\nfiller line", 40) + "\n" + tc.target
		reqs = append(reqs,
			searchPassageReq{Text: scan, Passage: tc.page, Key: tc.key},
			searchPassageReq{Text: tc.stray, Passage: tc.page, Key: tc.key, HintsOnly: true},
		)
	}
	got := pySearchPassages(t, root, reqs)
	for i, tc := range cases {
		found := got[2*i]
		strayOnly := got[2*i+1]
		targetLines := strings.Split(tc.target, "\n")
		strayLines := strings.Split(tc.stray, "\n")
		if !strings.Contains(found, targetLines[len(targetLines)-1]) || strings.Contains(found, strayLines[0]) {
			t.Fatalf("%s [%s] found %q", tc.key, tc.page, found)
		}
		if strayOnly != "" {
			t.Fatalf("%s [%s] matched stray text on hintsOnly: %q", tc.key, tc.page, strayOnly)
		}
	}
}

func TestTwelveAdditionalWorksExistInBibliographyAndRegistry(t *testing.T) {
	root, reg := loadRepoRegistry(t)
	bibKW := bibKeywordsByKey(t, root)
	expected := map[string]string{
		"aelian:varia":          "ancient",
		"cirb:bosporus":         "ancient",
		"dss:1qs":               "ancient",
		"ieph":                  "ancient",
		"ikpriene":              "ancient",
		"meiggslewis:ghi":       "ancient",
		"mishnah":               "ancient",
		"potter:oracle":         "ancient",
		"tosefta":               "ancient",
		"ameling:ijo2":          "modern",
		"matheson:akeldama2009": "modern",
		"rpc:1":                 "modern",
	}
	for key, cat := range expected {
		if bibKW[key] != cat {
			t.Fatalf("%s expected references.bib keywords={%s}, got %q", key, cat, bibKW[key])
		}
		entry, ok := reg[key]
		if !ok {
			t.Fatalf("%s missing from registry", key)
		}
		if entry.Category != cat || len(entry.URLs) == 0 || !entry.HasHints() {
			t.Fatalf("%s incomplete registry entry: cat=%q urls=%d hints=%v", key, entry.Category, len(entry.URLs), entry.HasHints())
		}
	}
}

func TestExpandedBooksAndTractatePagesCoverAddedCitations(t *testing.T) {
	root, reg := loadRepoRegistry(t)
	tmpDir := t.TempDir()
	sample := filepath.Join(tmpDir, "sample.tex")
	content := strings.Join([]string{
		`Tyrian Heracles \cite[9.392d]{athenaeus:deipnosophistae} and Cacergetes \cite[12.549d]{athenaeus:deipnosophistae}.`,
		`Philo of Byblos \cite[1.10.44]{eusebius:pe} and Agrippina's memoirs \cite[4.53]{tacitus:annals}.`,
		`Mishnah \cite[Bekhorot 8:7]{mishnah} and \cite[Sanhedrin 6:5]{mishnah}.`,
		`Tosefta \cite[Ketubot 12]{tosefta} and \cite[Sanhedrin 9:8]{tosefta}.`,
		`Tyrian silver shekel \cite[Tyre 4619]{rpc:1}.`,
	}, "\n") + "\n"
	if err := os.WriteFile(sample, []byte(content), 0o644); err != nil {
		t.Fatal(err)
	}
	if got := uncoveredNumberedURLCites(t, root, []string{sample}, reg); len(got) != 0 {
		t.Fatalf("unexpected uncovered books: %v", got)
	}
	if got := unpagedPartCites(t, root, []string{sample}, reg); len(got) != 0 {
		t.Fatalf("unexpected unpaged parts: %v", got)
	}

	missing := filepath.Join(tmpDir, "missing.tex")
	missingText := strings.Join([]string{
		`Uncovered books \cite[10.415a]{athenaeus:deipnosophistae}, \cite[2.1]{eusebius:pe}, and \cite[2.10]{tacitus:annals}.`,
		`Covered tractate \cite[Bekhorot 8:7]{mishnah} beside uncovered \cite[Yoma 3:9]{mishnah}.`,
		`Covered tractate \cite[Ketubot 12]{tosefta} beside uncovered \cite[Shabbat 1:1]{tosefta}.`,
		`Covered mint \cite[Tyre 4619]{rpc:1} beside uncovered \cite[Antioch 4200]{rpc:1}.`,
	}, "\n") + "\n"
	if err := os.WriteFile(missing, []byte(missingText), 0o644); err != nil {
		t.Fatal(err)
	}
	wantUncovered := []keyNum{
		{"athenaeus:deipnosophistae", 10},
		{"eusebius:pe", 2},
		{"tacitus:annals", 2},
	}
	if got := uncoveredNumberedURLCites(t, root, []string{missing}, reg); !reflect.DeepEqual(got, wantUncovered) {
		t.Fatalf("got %v, want %v", got, wantUncovered)
	}
	wantUnpaged := []citeRecord{
		{"mishnah", "Yoma 3:9", "missing.tex:2"},
		{"rpc:1", "Antioch 4200", "missing.tex:4"},
		{"tosefta", "Shabbat 1:1", "missing.tex:3"},
	}
	if got := unpagedPartCites(t, root, []string{missing}, reg); !reflect.DeepEqual(got, wantUnpaged) {
		t.Fatalf("got %v, want %v", got, wantUnpaged)
	}
}

func TestAdditionalPassageHintsLocateTargetExcerptsAndPreemptDecoys(t *testing.T) {
	root, _ := loadRepoRegistry(t)
	cases := []struct {
		key, passage, sample, expected string
	}{
		{"aelian:varia", "2.20", `"Do you not know, Son, said he, that our Reign is but a glorious Servitude ?"`, "glorious Servitude"},
		{"cirb:bosporus", "1281", "ἰσποιητοὶ {ἀ}δελφο̣[ὶ σεβόμενοι] | [Θε]ὸ̣ν Ὕψιστον ἀν̣[έστησαν τὸν]", "Ὕψιστον"},
		{"cirb:bosporus", "CIRB 1281", "adopted brothers who revere Theos Hypsistos", "adopted brothers"},
		{"dss:1qs", "3:4--9", "And by the spirit of holiness, which joins him to his truth, he is purified", "spirit of holiness"},
		{"dss:1qs", "4:20--21", "And he will sprinkle on him a spirit of truth like waters of cleansing", "waters of cleansing"},
		{"dss:1qs", "5:13--14", "He shall not enter the water to touch the purity of the men of holiness", "touch the purity"},
		{"ieph", "251", "760. C. Iulius Caesar, a. 48. Ephesi.\nϑεὸν ἐπιφανῇ xal χοινὸν τοῦ ἀνϑρωπίνου βίου σωτῆρα.", "Iulius Caesar"},
		{"ieph", "IEph 251", "760. C. Iulius Caesar, a. 48. Ephesi.\nϑεὸν ἐπιφανῇ xal χοινὸν τοῦ ἀνϑρωπίνου βίου σωτῆρα.", "Iulius Caesar"},
		{"ieph", "760", "760. C. Iulius Caesar, a. 48. Ephesi.\nϑεὸν ἐπιφανῇ xal χοινὸν τοῦ ἀνϑρωπίνου βίου σωτῆρα.", "Iulius Caesar"},
		{"ikpriene", "153", "157.  Inv.  17.  Zwei  Blöcke  eines  Außenarchitravs", "Außenarchitravs"},
		{"ikpriene", "157", "157.  Inv.  17.  Zwei  Blöcke  eines  Außenarchitravs", "Außenarchitravs"},
		{"ikpriene", "IK 69 153", "157.  Inv.  17.  Zwei  Blöcke  eines  Außenarchitravs", "Außenarchitravs"},
		{"ikpriene", "IvPriene 157", "157.  Inv.  17.  Zwei  Blöcke  eines  Außenarchitravs", "Außenarchitravs"},
		{"ikpriene", "155", "158.  luv.  65.  Zwei  Bruchstücke  von  dem  unteren  Kande  des  Zweifascien-Architravs  vom  Athenaaltar", "Athenaaltar"},
		{"ikpriene", "158b", "158.  luv.  65.  Zwei  Bruchstücke  von  dem  unteren  Kande  des  Zweifascien-Architravs  vom  Athenaaltar", "Athenaaltar"},
		{"ikpriene", "158", "158.  luv.  65.  Zwei  Bruchstücke  von  dem  unteren  Kande  des  Zweifascien-Architravs  vom  Athenaaltar", "Athenaaltar"},
		{"ikpriene", "IK 69 155", "158.  luv.  65.  Zwei  Bruchstücke  von  dem  unteren  Kande  des  Zweifascien-Architravs  vom  Athenaaltar", "Athenaaltar"},
		{"ikpriene", "IvPriene 158b", "158.  luv.  65.  Zwei  Bruchstücke  von  dem  unteren  Kande  des  Zweifascien-Architravs  vom  Athenaaltar", "Athenaaltar"},
		{"meiggslewis:ghi", "12", "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος ὁ Ὑσ-\nτάσπεω Γαδάται", "Δαρεῖος"},
		{"meiggslewis:ghi", "ML 12", "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος ὁ Ὑσ-\nτάσπεω Γαδάται", "Δαρεῖος"},
		{"meiggslewis:ghi", "ML 12, lines 1--29", "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος ὁ Ὑσ-\nτάσπεω Γαδάται", "Δαρεῖος"},
		{"meiggslewis:ghi", "12, lines 18--29", "ὑπὲρ θεῶν μου διάθε-\nσιν ἀφανίζεις, δώσω\nφυτουργοὺς γὰρ\nἱεροὺς ᾿Απόλλωνος", "φυτουργοὺς"},
		{"meiggslewis:ghi", "ML 12, lines 18--29", "ὑπὲρ θεῶν μου διάθε-\nσιν ἀφανίζεις, δώσω\nφυτουργοὺς γὰρ\nἱεροὺς ᾿Απόλλωνος", "φυτουργοὺς"},
		{"meiggslewis:ghi", "115a", "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος ὁ Ὑσ-", "Δαρεῖος"},
		{"meiggslewis:ghi", "115", "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος ὁ Ὑσ-", "Δαρεῖος"},
		{"mishnah", "Bekhorot 8:7", "are calculated using a Tyrian maneh.", "Tyrian maneh"},
		{"mishnah", "Sanhedrin 6:5", "Rather, two graveyards were established for the burial of those executed by the court", "two graveyards"},
		{"potter:oracle", "P. Rainer G 19 813", "the king the dispenser of good,\nborn of the Sun\n, established by the great goddess", "dispenser of good"},
		{"potter:oracle", "P. Rainer 19 813", "the king the dispenser of good,\nborn of the Sun\n, established by the great goddess", "dispenser of good"},
		{"potter:oracle", "2.8", "the king the dispenser of good,\nborn of the Sun\n, established by the great goddess", "dispenser of good"},
		{"tosefta", "Ketubot 12", "Money that the Torah speaks about in any place is Tyrian money; Tyrian money is Yerushalmi money.", "Yerushalmi money"},
		{"tosefta", "Ketubot 12:14", "Money that the Torah speaks about in any place is Tyrian money; Tyrian money is Yerushalmi money.", "Yerushalmi money"},
		{"tosefta", "Sanhedrin 9:8", `לא היו קוברין אותו בקברי אבותיו אלא בקברי ב"ד שני קברות היו מתוקנין לב"ד`, "בקברי אבותיו"},
		{"tosefta", "Sanhedrin 9:3", `לא היו קוברין אותו בקברי אבותיו אלא בקברי ב"ד שני קברות היו מתוקנין לב"ד`, "בקברי אבותיו"},
		{"ameling:ijo2", "37", "(f) τόπος εἰουδέων τῶν καὶ θεοσεβίον", "θεοσεβίον"},
		{"ameling:ijo2", "IJO II 37", "(f) Place of the Judeans who are also god–fearers", "Judeans who are also god"},
		{"matheson:akeldama2009", "e8319", "the discovery of degraded shroud textile, with a simple weave and a clump of human hair", "degraded shroud textile"},
		{"rpc:1", "4619", "laureate head of Heracles (Melqart) with lion skin knotted about neck, right", "Heracles (Melqart)"},
		{"rpc:1", "Tyre 4619", "Τύρου ἱερᾶς καὶ ἀσύλου πʹ", "Τύρου ἱερᾶς"},
		{"athenaeus:deipnosophistae", "9.392d", "restored  to  life  by  lolaus,  who  brought  a  quail  to  him", "quail"},
		{"athenaeus:deipnosophistae", "392", "restored  to  life  by  lolaus,  who  brought  a  quail  to  him", "quail"},
		{"athenaeus:deipnosophistae", "12.549d", `the same who caused himself to be styled Euergetes ["Benefactor"], but who was called Cacergetes ["Malefactor"]`, "Cacergetes"},
		{"athenaeus:deipnosophistae", "549", `the same who caused himself to be styled Euergetes ["Benefactor"], but who was called Cacergetes ["Malefactor"]`, "Cacergetes"},
		{"eusebius:pe", "1.10.44", "Anobret an only begotten son, whom they on this account called ledud", "only begotten son"},
		{"tacitus:annals", "4.53", "found in the memoirs of the younger Agrippina, the mother of the emperor\nNero", "younger Agrippina"},
	}
	if len(cases) != 45 {
		t.Fatalf("expected 45 cases, got %d", len(cases))
	}
	reqs := make([]searchPassageReq, 0, len(cases)+10)
	for _, tc := range cases {
		reqs = append(reqs, searchPassageReq{Text: tc.sample, Passage: tc.passage, Key: tc.key, HintsOnly: true})
	}
	reqs = append(reqs,
		searchPassageReq{Text: `"our Reign is but a glorious Servitude"`, Passage: "1.20", Key: "aelian:varia", HintsOnly: true},
		searchPassageReq{Text: "157. (Fr. G 2a) unrelated topos inscription", Passage: "157", Key: "ikpriene", HintsOnly: true},
		searchPassageReq{Text: "760; unrelated journal page reference", Passage: "760", Key: "ieph", HintsOnly: true},
		searchPassageReq{
			Text:    "20. Of the meekness of King Antigonus.\n" + strings.Repeat("table of contents filler\n", 15) + `"Do you not know, Son, said he, that our Reign is but a glorious Servitude ?"`,
			Passage: "2.20", Key: "aelian:varia",
		},
		searchPassageReq{
			Text:    "251\nPomtow Jahrbb.Phil.1896, 760; commentary citation\n" + strings.Repeat("apparatus filler\n", 15) + "760. C. Iulius Caesar, a. 48. Ephesi.\nϑεὸν ἐπιφανῇ xal χοινὸν τοῦ ἀνϑρωπίνου βίου σωτῆρα.",
			Passage: "760", Key: "ieph",
		},
		searchPassageReq{
			Text:    "251\nPomtow Jahrbb.Phil.1896, 760; commentary citation\n" + strings.Repeat("apparatus filler\n", 15) + "760. C. Iulius Caesar, a. 48. Ephesi.\nϑεὸν ἐπιφανῇ xal χοινὸν τοῦ ἀνϑρωπίνου βίου σωτῆρα.",
			Passage: "IEph 251", Key: "ieph",
		},
		searchPassageReq{
			Text:    "69\n157. (Fr. G 2a) unrelated topos inscription\n" + strings.Repeat("filler line\n", 15) + "157.  Inv.  17.  Zwei  Blöcke  eines  Außenarchitravs",
			Passage: "153", Key: "ikpriene",
		},
		searchPassageReq{
			Text:    "69\n157. (Fr. G 2a) unrelated topos inscription\n" + strings.Repeat("filler line\n", 15) + "157.  Inv.  17.  Zwei  Blöcke  eines  Außenarchitravs",
			Passage: "IK 69 153", Key: "ikpriene",
		},
		searchPassageReq{
			Text:    "12. Unrelated introductory inscription\n" + strings.Repeat("filler line\n", 15) + "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος\n" + strings.Repeat("line filler\n", 15) + "ὑπὲρ θεῶν μου διάθε-\nσιν ἀφανίζεις, δώσω\nφυτουργοὺς γὰρ ἱεροὺς ᾿Απόλλωνος",
			Passage: "12, lines 18--29", Key: "meiggslewis:ghi",
		},
		searchPassageReq{
			Text:    "12. Unrelated introductory inscription\n" + strings.Repeat("filler line\n", 15) + "a) Βασιλεὺς [βα]σιλέ-\nων Δαρεῖος\n" + strings.Repeat("line filler\n", 15) + "ὑπὲρ θεῶν μου διάθε-\nσιν ἀφανίζεις, δώσω\nφυτουργοὺς γὰρ ἱεροὺς ᾿Απόλλωνος",
			Passage: "ML 12, lines 18--29", Key: "meiggslewis:ghi",
		},
	)
	got := pySearchPassages(t, root, reqs)
	for i, tc := range cases {
		if !strings.Contains(got[i], tc.expected) {
			t.Fatalf("%s [%s] failed hint lookup: %q", tc.key, tc.passage, got[i])
		}
	}
	base := len(cases)
	if got[base] != "" {
		t.Fatalf("Aelian 2.20 hint hijacked 1.20: %q", got[base])
	}
	if got[base+1] != "" {
		t.Fatalf("IK Priene 157 matched unrelated inscription: %q", got[base+1])
	}
	if got[base+2] != "" {
		t.Fatalf("IEph 760 matched unrelated reference: %q", got[base+2])
	}
	if !strings.Contains(got[base+3], "glorious Servitude") || strings.Contains(got[base+3], "20. Of the meekness") {
		t.Fatalf("Aelian decoy preemption failed: %q", got[base+3])
	}
	for idx, passage := range []string{"760", "IEph 251"} {
		iephBody := got[base+4+idx]
		if !strings.Contains(iephBody, "Iulius Caesar") || strings.Contains(iephBody, "Pomtow") {
			t.Fatalf("IEph [%s] decoy preemption failed: %q", passage, iephBody)
		}
	}
	for idx, passage := range []string{"153", "IK 69 153"} {
		ikBody := got[base+6+idx]
		if !strings.Contains(ikBody, "Außenarchitravs") || strings.Contains(ikBody, "Fr. G 2a") {
			t.Fatalf("IK Priene [%s] decoy preemption failed: %q", passage, ikBody)
		}
	}
	for idx, passage := range []string{"12, lines 18--29", "ML 12, lines 18--29"} {
		gadatas := got[base+8+idx]
		if !strings.Contains(gadatas, "φυτουργοὺς") || strings.Contains(gadatas, "Unrelated introductory") {
			t.Fatalf("Meiggs-Lewis [%s] decoy preemption failed: %q", passage, gadatas)
		}
	}
}

func TestPythonSourceRegistryShimMatchesJSON(t *testing.T) {
	root, reg := loadRepoRegistry(t)
	type shimEntry struct {
		Category     string              `json:"category"`
		URLs         map[string]string   `json:"urls"`
		StrHints     map[string][]string `json:"str_hints"`
		IntHints     map[string][]string `json:"int_hints"`
		ParaTuples   map[string][2]int   `json:"para_tuples"`
		AllTuplesAre bool                `json:"all_tuples_are"`
	}
	var report struct {
		EqualsReload bool                 `json:"equals_reload"`
		Entries      map[string]shimEntry `json:"entries"`
	}
	script := `import json, sys
sys.path.insert(0, "scripts")
import source_registry
reloaded = source_registry._load_sources()
entries = {}
for key, rec in source_registry.SOURCES.items():
    str_hints = {}
    int_hints = {}
    for hk, hv in rec.get("passage_hints", {}).items():
        if isinstance(hk, int):
            int_hints[str(hk)] = hv
        elif isinstance(hk, str):
            str_hints[hk] = hv
        else:
            raise AssertionError(f"unexpected hint key type for {key}: {type(hk)}")
    para_raw = rec.get("first_and_last_paragraph_by_page", {})
    all_tuples = all(isinstance(v, tuple) and len(v) == 2 for v in para_raw.values())
    entries[key] = {
        "category": rec.get("category", ""),
        "urls": rec.get("urls", {}),
        "str_hints": str_hints,
        "int_hints": int_hints,
        "para_tuples": {p: [v[0], v[1]] for p, v in para_raw.items()},
        "all_tuples_are": all_tuples,
    }
print(json.dumps({"equals_reload": reloaded == source_registry.SOURCES, "entries": entries}))`
	runPythonJSON(t, root, script, nil, &report)
	if !report.EqualsReload {
		t.Fatalf("_load_sources() did not match module SOURCES")
	}
	if len(report.Entries) != len(reg) {
		t.Fatalf("Python shim entry count = %d, Go registry count = %d", len(report.Entries), len(reg))
	}
	for _, key := range reg.AllKeys() {
		goEntry := reg[key]
		pyEntry, ok := report.Entries[key]
		if !ok {
			t.Fatalf("key %s missing from Python shim", key)
		}
		if pyEntry.Category != goEntry.Category {
			t.Fatalf("%s category mismatch: py=%q go=%q", key, pyEntry.Category, goEntry.Category)
		}
		if len(goEntry.URLs) > 0 || len(pyEntry.URLs) > 0 {
			if !reflect.DeepEqual(pyEntry.URLs, goEntry.URLs) {
				t.Fatalf("%s urls mismatch", key)
			}
		}
		if len(goEntry.PassageHints) > 0 || len(pyEntry.StrHints) > 0 {
			if !reflect.DeepEqual(pyEntry.StrHints, goEntry.PassageHints) {
				t.Fatalf("%s string passage_hints mismatch: py=%v go=%v", key, pyEntry.StrHints, goEntry.PassageHints)
			}
		}
		if len(goEntry.SectionHints) > 0 || len(pyEntry.IntHints) > 0 {
			if !reflect.DeepEqual(pyEntry.IntHints, goEntry.SectionHints) {
				t.Fatalf("%s integer section_hints mismatch: py=%v go=%v", key, pyEntry.IntHints, goEntry.SectionHints)
			}
		}
		if !pyEntry.AllTuplesAre {
			t.Fatalf("%s first_and_last_paragraph_by_page values are not 2-tuples", key)
		}
		if len(goEntry.FirstAndLastParagraphByPage) > 0 || len(pyEntry.ParaTuples) > 0 {
			if !reflect.DeepEqual(pyEntry.ParaTuples, goEntry.FirstAndLastParagraphByPage) {
				t.Fatalf("%s paragraph map mismatch: py=%v go=%v", key, pyEntry.ParaTuples, goEntry.FirstAndLastParagraphByPage)
			}
		}
	}
	if _, ok := report.Entries["seneca:apocolocyntosis"].StrHints["1"]; !ok {
		t.Fatalf("expected seneca:apocolocyntosis hint '1' to stay a string key")
	}
	if _, ok := report.Entries["josephus:war"].IntHints["312"]; !ok {
		t.Fatalf("expected josephus:war section hint 312 to load as an int key")
	}
}
