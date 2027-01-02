package sources

import (
	"fmt"
	"regexp"
	"strconv"
	"strings"
)

const (
	snippetLength     = 500
	deepSnippetLength = 2500
)

var (
	reThousandsGroup  = regexp.MustCompile(`\d+,\d{3}`)
	reNumericPassage  = regexp.MustCompile(`^(?:§\s*)?\d+(?:[.:]\d+)*[a-z]?(?:\s*--?\s*\d+(?:[.:]\d+)*[a-z]?)?$`)
	reNamedPassage    = regexp.MustCompile(`^([A-Za-z]+)(?:\s+[A-Za-z]+)*\s+\d+`)
	reNumericPart     = regexp.MustCompile(`^(§\s*)?([^-]+)(--?.*)?$`)
	reDashSuffix      = regexp.MustCompile(`^(--?)(.*)$`)
	reLifeOf          = regexp.MustCompile(`^Life\s+of\s+(\w+)\s+(\d+)`)
	rePartInWords     = regexp.MustCompile(`^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\s+(\d+)(?:--?\d+)?$`)
	reKeywordNumber   = regexp.MustCompile(`^([A-Za-z]+)\s+(\d+)`)
	reSectionSymbol   = regexp.MustCompile(`^§\s*(\d+)`)
	reTrailingRange   = regexp.MustCompile(`(\d+)--?(\d+)\s*$`)
	reRangeSuffix     = regexp.MustCompile(`--?\d+`)
	reDigits          = regexp.MustCompile(`\d+`)
	reColonPair       = regexp.MustCompile(`\d+:\d+`)
	reStartsWithDigit = regexp.MustCompile(`^\d`)
	reSpaces          = regexp.MustCompile(`\s+`)

	containerKeywords  = map[string]bool{"book": true, "vol": true, "volume": true, "part": true}
	subLocatorKeywords = map[string]bool{"ch": true, "chapter": true, "homily": true, "introduction": true, "note": true, "on": true, "section": true}
	ordinalWords       = map[int]string{
		1: "First", 2: "Second", 3: "Third", 4: "Fourth", 5: "Fifth",
		6: "Sixth", 7: "Seventh", 8: "Eighth", 9: "Ninth", 10: "Tenth",
		11: "Eleventh", 12: "Twelfth",
	}
)

type Ref struct {
	Book          int
	Chapter       int
	Section       int
	SectionEnd    int
	Keyword       string
	Number        int
	ExtraKeywords []Ref
}

func PartPage(keyword string) *regexp.Regexp {
	name := reSpaces.ReplaceAllString(strings.ToLower(keyword), "")
	return regexp.MustCompile(`^` + regexp.QuoteMeta(name) + `(?:_\d+)?$`)
}

func stripThousandsCommas(s string) string {
	return reThousandsGroup.ReplaceAllStringFunc(s, func(m string) string {
		return strings.ReplaceAll(m, ",", "")
	})
}

func splitOnListCommas(chunk string) []string {
	protected := reThousandsGroup.FindAllStringIndex(chunk, -1)
	var parts []string
	start := 0
	for i := 0; i < len(chunk); i++ {
		if chunk[i] == ',' {
			inProtected := false
			for _, span := range protected {
				if span[0] < i && i < span[1] {
					inProtected = true
					break
				}
			}
			if !inProtected {
				parts = append(parts, strings.TrimSpace(chunk[start:i]))
				start = i + 1
			}
		}
	}
	parts = append(parts, strings.TrimSpace(chunk[start:]))
	return parts
}

func splitSepTokens(s string) []string {
	var tokens []string
	start := 0
	for i := 0; i < len(s); i++ {
		if s[i] == '.' || s[i] == ':' {
			tokens = append(tokens, s[start:i], s[i:i+1])
			start = i + 1
		}
	}
	tokens = append(tokens, s[start:])
	return tokens
}

func expandNumericShorthand(parts []string) []string {
	expanded := make([]string, 0, len(parts))
	var activeTokens []string
	for _, part := range parts {
		m := reNumericPart.FindStringSubmatch(part)
		if m == nil {
			return nil
		}
		secSign, lhs, suffix := m[1], m[2], m[3]
		tokens := splitSepTokens(lhs)
		depth := (len(tokens) + 1) / 2
		activeDepth := 0
		if len(activeTokens) > 0 {
			activeDepth = (len(activeTokens) + 1) / 2
		}
		prefixed := false
		if activeTokens != nil && depth < activeDepth {
			if secSign != "" {
				return nil
			}
			lhs = stripThousandsCommas(lhs)
			suffix = stripThousandsCommas(suffix)
			tokens = splitSepTokens(lhs)
			prefixTokens := append([]string(nil), activeTokens[:2*(activeDepth-depth)]...)
			lhs = strings.Join(prefixTokens, "") + lhs
			tokens = append(prefixTokens, tokens...)
			prefixed = true
		}
		fullDepth := (len(tokens) + 1) / 2
		nextTokens := tokens
		if suffix != "" && strings.ContainsAny(suffix, ".:") {
			dm := reDashSuffix.FindStringSubmatch(suffix)
			if dm != nil {
				dash, rhs := dm[1], dm[2]
				rhsTokens := splitSepTokens(rhs)
				rhsDepth := (len(rhsTokens) + 1) / 2
				if rhsDepth < fullDepth {
					rhsPrefix := append([]string(nil), tokens[:2*(fullDepth-rhsDepth)]...)
					if prefixed {
						suffix = dash + strings.Join(rhsPrefix, "") + rhs
					}
					rhsTokens = append(rhsPrefix, rhsTokens...)
				}
				nextTokens = rhsTokens
			}
		}
		if prefixed {
			expanded = append(expanded, secSign+lhs+suffix)
		} else {
			expanded = append(expanded, part)
		}
		activeTokens = nextTokens
	}
	return expanded
}

func splitCommaPassages(chunk string) []string {
	if !strings.Contains(chunk, ",") {
		return []string{chunk}
	}
	parts := splitOnListCommas(chunk)
	if len(parts) < 2 {
		return []string{chunk}
	}
	for _, p := range parts {
		if p == "" {
			return []string{chunk}
		}
	}
	allNumeric := true
	for _, p := range parts {
		if !reNumericPassage.MatchString(stripThousandsCommas(p)) {
			allNumeric = false
			break
		}
	}
	if allNumeric {
		if expanded := expandNumericShorthand(parts); expanded != nil {
			return expanded
		}
		return []string{chunk}
	}
	namedMatches := make([][]string, len(parts))
	for i, p := range parts {
		m := reNamedPassage.FindStringSubmatch(stripThousandsCommas(p))
		if m == nil {
			return []string{chunk}
		}
		namedMatches[i] = m
	}
	firstKw := strings.ToLower(namedMatches[0][1])
	for _, m := range namedMatches[1:] {
		kw := strings.ToLower(m[1])
		if containerKeywords[firstKw] && kw != firstKw {
			return []string{chunk}
		}
		if subLocatorKeywords[kw] && kw != firstKw {
			return []string{chunk}
		}
	}
	return parts
}

func SplitPassages(passage string) []string {
	if passage == "" {
		return nil
	}
	var out []string
	for _, chunk := range strings.Split(passage, ";") {
		chunk = strings.TrimSpace(chunk)
		if chunk == "" {
			continue
		}
		out = append(out, splitCommaPassages(chunk)...)
	}
	return out
}

func NormalizeRef(passage string) Ref {
	passage = strings.TrimSpace(strings.ReplaceAll(passage, "~", " "))
	if passage == "" {
		return Ref{}
	}
	sub := SplitPassages(passage)
	if len(sub) == 0 {
		return Ref{}
	}
	passage = stripThousandsCommas(sub[0])

	if m := reLifeOf.FindStringSubmatch(passage); m != nil {
		num, _ := strconv.Atoi(m[2])
		return Ref{Keyword: m[1], Number: num}
	}
	if strings.Contains(passage, ",") {
		parts := strings.Split(passage, ",")
		res := NormalizeRef(strings.TrimSpace(parts[0]))
		for _, part := range parts[1:] {
			extra := NormalizeRef(strings.TrimSpace(part))
			if extra.Keyword != "" && extra.Number > 0 {
				res.ExtraKeywords = append(res.ExtraKeywords, extra)
			}
		}
		return res
	}
	if m := rePartInWords.FindStringSubmatch(passage); m != nil {
		num, _ := strconv.Atoi(m[2])
		return Ref{Keyword: m[1], Number: num}
	}
	if !reStartsWithDigit.MatchString(passage) {
		if m := reKeywordNumber.FindStringSubmatch(passage); m != nil {
			num, _ := strconv.Atoi(m[2])
			return Ref{Keyword: m[1], Number: num}
		}
	}
	if m := reSectionSymbol.FindStringSubmatch(passage); m != nil {
		num, _ := strconv.Atoi(m[1])
		return Ref{Section: num}
	}

	var res Ref
	if rm := reTrailingRange.FindStringSubmatch(passage); rm != nil {
		start, _ := strconv.Atoi(rm[1])
		end, _ := strconv.Atoi(rm[2])
		if end > start {
			res.SectionEnd = end
		}
	}
	clean := reRangeSuffix.ReplaceAllString(passage, "")
	parts := reDigits.FindAllString(clean, -1)
	switch {
	case len(parts) >= 3:
		res.Book, _ = strconv.Atoi(parts[0])
		res.Chapter, _ = strconv.Atoi(parts[1])
		res.Section, _ = strconv.Atoi(parts[2])
	case len(parts) == 2:
		if reColonPair.MatchString(clean) {
			res.Chapter, _ = strconv.Atoi(parts[0])
			res.Section, _ = strconv.Atoi(parts[1])
		} else {
			res.Book, _ = strconv.Atoi(parts[0])
			res.Section, _ = strconv.Atoi(parts[1])
		}
	case len(parts) == 1:
		res.Section, _ = strconv.Atoi(parts[0])
	}
	return res
}

func toRoman(n int) string {
	table := []struct {
		v int
		s string
	}{
		{1000, "M"}, {900, "CM"}, {500, "D"}, {400, "CD"},
		{100, "C"}, {90, "XC"}, {50, "L"}, {40, "XL"},
		{10, "X"}, {9, "IX"}, {5, "V"}, {4, "IV"}, {1, "I"},
	}
	var out strings.Builder
	for _, item := range table {
		for n >= item.v {
			out.WriteString(item.s)
			n -= item.v
		}
	}
	return out.String()
}

func findPatternLine(lines []string, patterns []string, caseInsensitive bool) int {
	for _, rawPat := range patterns {
		pat := rawPat
		if caseInsensitive {
			pat = "(?i)" + pat
		}
		re, err := regexp.Compile(pat)
		if err != nil {
			continue
		}
		for i, line := range lines {
			if re.MatchString(line) {
				return i
			}
		}
	}
	return -1
}

func extractSnippet(lines []string, lineIdx, maxLen int, deep bool, before, after int) string {
	start := lineIdx - before
	if start < 0 {
		start = 0
	}
	end := lineIdx + after
	if end > len(lines) {
		end = len(lines)
	}
	joined := strings.Join(lines[start:end], "\n")
	if runes := []rune(joined); len(runes) > maxLen {
		joined = string(runes[:maxLen]) + "..."
	}
	return joined
}

func sectionSearchPatterns(section, sectionEnd int) []string {
	if sectionEnd < section {
		sectionEnd = section
	}
	if sectionEnd > section+50 {
		sectionEnd = section + 50
	}
	var pats []string
	for c := section; c <= sectionEnd; c++ {
		pats = append(pats,
			fmt.Sprintf(`\[\s*%d\s*\]`, c),
			fmt.Sprintf(`^\s*%d\.\s`, c),
			fmt.Sprintf(`^\s*\(%d\)`, c),
			fmt.Sprintf(`^\s*%d\s*$`, c),
			fmt.Sprintf(`(?:\b|\[|\{|§)%d(?:\b|\]|\}|\.)`, c),
		)
	}
	return pats
}

func (r Registry) SearchPassageInText(text, passage, key string, deep, hintsOnly bool) string {
	ref := NormalizeRef(passage)
	maxLen := snippetLength
	before, after := 2, 10
	if deep {
		maxLen = deepSnippetLength
		before, after = 5, 35
	}
	lines := strings.Split(text, "\n")

	entry := r[key]
	hintPatterns := entry.HintPatterns(passage, ref.Section)
	if idx := findPatternLine(lines, hintPatterns, true); idx >= 0 {
		return extractSnippet(lines, idx, maxLen, deep, before, after)
	}
	if hintsOnly {
		return ""
	}

	var patterns []string
	if ref.Keyword != "" && ref.Number > 0 {
		kw := regexp.QuoteMeta(ref.Keyword)
		patterns = append(patterns,
			fmt.Sprintf(`%s\s+%d\b`, kw, ref.Number),
			fmt.Sprintf(`%s\s+%s\b`, kw, toRoman(ref.Number)),
		)
		if ord, ok := ordinalWords[ref.Number]; ok {
			patterns = append(patterns, fmt.Sprintf(`%s\s+%s`, ord, kw), fmt.Sprintf(`%s\s+Chapter`, ord))
		}
		patterns = append(patterns,
			fmt.Sprintf(`^\s*%d\s*$`, ref.Number),
			fmt.Sprintf(`Chapter\s+%d\b`, ref.Number),
		)
	}
	for _, extra := range ref.ExtraKeywords {
		ek := regexp.QuoteMeta(extra.Keyword)
		patterns = append(patterns,
			fmt.Sprintf(`%s\s+%d\b`, ek, extra.Number),
			fmt.Sprintf(`%s\s+%s\b`, ek, toRoman(extra.Number)),
		)
		if ord, ok := ordinalWords[extra.Number]; ok {
			patterns = append(patterns, fmt.Sprintf(`%s\s+%s`, ord, ek))
		}
	}

	major := 0
	if ref.Book > 0 && ref.Chapter == 0 {
		major = ref.Book
	} else if ref.Chapter > 0 && ref.Book == 0 {
		major = ref.Chapter
	}
	if major > 0 && ref.Section > 0 {
		secEnd := ref.SectionEnd
		if secEnd < ref.Section {
			secEnd = ref.Section
		}
		if secEnd > ref.Section+50 {
			secEnd = ref.Section + 50
		}
		for c := ref.Section; c <= secEnd; c++ {
			patterns = append(patterns,
				fmt.Sprintf(`^\s*%d:%d\b`, major, c),
				fmt.Sprintf(`^\s*%d\.%d\b`, major, c),
			)
		}
	}
	if ref.Section > 0 {
		patterns = append(patterns, sectionSearchPatterns(ref.Section, ref.SectionEnd)...)
	}
	if ref.Chapter > 0 && ref.Section > 0 {
		patterns = append(patterns, fmt.Sprintf(`Chapter\s+(?:%d|%s)\b`, ref.Chapter, toRoman(ref.Chapter)))
	}

	if idx := findPatternLine(lines, patterns, true); idx >= 0 {
		return extractSnippet(lines, idx, maxLen, deep, before, after)
	}
	if ref.Section > 100 {
		if idx := findPatternLine(lines, []string{fmt.Sprintf(`\b%d\b`, ref.Section)}, false); idx >= 0 {
			b, a := 1, 3
			if deep {
				b, a = 3, 20
			}
			return extractSnippet(lines, idx, maxLen, deep, b, a)
		}
	}
	return ""
}
