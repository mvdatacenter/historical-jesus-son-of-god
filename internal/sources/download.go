package sources

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/dslipak/pdf"
	"golang.org/x/net/html"
	"golang.org/x/net/html/charset"
	"golang.org/x/text/transform"
)

const (
	DefaultRequestDelay = 3 * time.Second
	DefaultMaxRetries   = 3
	RequestTimeout      = 60 * time.Second
	MaxSectionMarker    = 2000

	// Honest client identifier; Perseus's Varnish rejects spoofed Chrome/ strings
	// with "403 Outdated browser" while serving 200 OK to non-browser clients.
	UserAgent = "historical-jesus-son-of-god-citation-verifier/1.0 (+https://github.com/mvdatacenter/historical-jesus-son-of-god)"
)

var (
	minTextSizes = []struct {
		domain string
		size   int
	}{
		{"newadvent.org", 500},
		{"perseus.tufts.edu", 500},
		{"gutenberg.org", 1000},
		{"earlychristianwritings.com", 500},
	}
	defaultMinTextSize = 100

	reMultiSpace      = regexp.MustCompile(`\s+`)
	reExcessNewlines  = regexp.MustCompile(`\n{3,}`)
	reNewAdventNav    = regexp.MustCompile(`(?i)nav|menu|sidebar|footer|header`)
	reWikisourceNoise = regexp.MustCompile(`nav|catlinks|mw-jump`)
	reChapHeading     = regexp.MustCompile(`(?m)^\s*CHAP\.\s*(\d+|[IVXLC]+)\.`)
	reBracketMarker   = regexp.MustCompile(`\[\s*(\d+)\s*\]`)
	reBareLineMarker  = regexp.MustCompile(`(?m)^\s*(\d+)\s*$`)
	reDocParam        = regexp.MustCompile(`doc=([^&]+)`)
	reSafeFilename    = regexp.MustCompile(`[^\w\-]`)
	reUnclosedStyle   = regexp.MustCompile(`(?i)</style`)

	romanValues = map[rune]int{'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100}
)

type Response struct {
	FinalURL    string
	ContentType string
	Body        []byte
}

type FetchFunc func(ctx context.Context, rawURL string) (*Response, error)

type PDFExtractor func(ctx context.Context, pdfBytes []byte) (string, error)

type SefariaPayloadError struct {
	Message   string
	Retryable bool
}

func (e *SefariaPayloadError) Error() string {
	return e.Message
}

func MinTextSize(rawURL string) int {
	for _, item := range minTextSizes {
		if strings.Contains(rawURL, item.domain) {
			return item.size
		}
	}
	return defaultMinTextSize
}

func IsSefariaTextsAPIURL(rawURL string) bool {
	parsed, err := url.Parse(rawURL)
	if err != nil {
		return false
	}
	host := strings.ToLower(parsed.Hostname())
	return (host == "sefaria.org" || host == "www.sefaria.org") && strings.HasPrefix(parsed.Path, "/api/texts/")
}

func CleanSefariaJSONToText(rawJSON string) (string, error) {
	var parsed any
	if err := json.Unmarshal([]byte(rawJSON), &parsed); err != nil {
		return "", &SefariaPayloadError{
			Message:   fmt.Sprintf("response is not valid Sefaria JSON (%v)", err),
			Retryable: true,
		}
	}
	data, ok := parsed.(map[string]any)
	if !ok {
		return "", &SefariaPayloadError{
			Message:   fmt.Sprintf("expected a Sefaria JSON object, got %s", jsonTypeName(parsed)),
			Retryable: false,
		}
	}
	if apiErr, exists := data["error"]; exists && isTruthyJSON(apiErr) {
		return "", &SefariaPayloadError{
			Message:   fmt.Sprintf("Sefaria API error: %v", apiErr),
			Retryable: false,
		}
	}

	var body []string
	body = append(body, flattenSefariaSegments(data["text"])...)
	body = append(body, flattenSefariaSegments(data["he"])...)
	if len(body) == 0 {
		return "", &SefariaPayloadError{
			Message:   "Sefaria API returned no English ('text') or Hebrew ('he') passages",
			Retryable: false,
		}
	}

	var parts []string
	for _, key := range []string{"ref", "heRef"} {
		if heading, ok := data[key].(string); ok {
			if trimmed := strings.TrimSpace(heading); trimmed != "" {
				parts = append(parts, trimmed)
			}
		}
	}
	parts = append(parts, body...)
	return strings.TrimSpace(strings.Join(parts, "\n\n")), nil
}

func jsonTypeName(v any) string {
	switch v.(type) {
	case []any:
		return "list"
	case string:
		return "str"
	case float64:
		return "number"
	case bool:
		return "bool"
	case nil:
		return "NoneType"
	default:
		return fmt.Sprintf("%T", v)
	}
}

func isTruthyJSON(v any) bool {
	switch val := v.(type) {
	case nil:
		return false
	case bool:
		return val
	case string:
		return val != ""
	case float64:
		return val != 0
	case []any:
		return len(val) > 0
	case map[string]any:
		return len(val) > 0
	default:
		return true
	}
}

func flattenSefariaSegments(value any) []string {
	switch v := value.(type) {
	case string:
		cleaned := cleanSefariaInlineHTML(v)
		if cleaned != "" {
			return []string{cleaned}
		}
		return nil
	case []any:
		var out []string
		for _, item := range v {
			out = append(out, flattenSefariaSegments(item)...)
		}
		return out
	default:
		return nil
	}
}

func cleanSefariaInlineHTML(fragment string) string {
	doc, err := html.Parse(strings.NewReader(fragment))
	if err != nil {
		return strings.TrimSpace(reMultiSpace.ReplaceAllString(fragment, " "))
	}
	var buf strings.Builder
	var walk func(*html.Node)
	walk = func(n *html.Node) {
		if n.Type == html.TextNode {
			buf.WriteString(n.Data)
			return
		}
		if n.Type == html.ElementNode {
			switch strings.ToLower(n.Data) {
			case "br":
				buf.WriteByte(' ')
				return
			case "p", "div":
				buf.WriteByte(' ')
				for c := n.FirstChild; c != nil; c = c.NextSibling {
					walk(c)
				}
				buf.WriteByte(' ')
				return
			}
		}
		for c := n.FirstChild; c != nil; c = c.NextSibling {
			walk(c)
		}
	}
	walk(doc)
	return strings.TrimSpace(reMultiSpace.ReplaceAllString(buf.String(), " "))
}

func CleanHTMLToText(htmlContent, rawURL string) string {
	if strings.Contains(rawURL, "tertullian.org") {
		htmlContent = repairUnclosedStyleTags(htmlContent)
	}
	doc, err := html.Parse(strings.NewReader(htmlContent))
	if err != nil {
		return strings.TrimSpace(htmlContent)
	}

	removeElements(doc, func(n *html.Node) bool {
		return isOneOfTags(n, "script", "style", "nav", "header", "footer", "aside")
	})

	root := doc
	switch {
	case strings.Contains(rawURL, "perseus.tufts.edu"):
		if el := findElement(doc, func(n *html.Node) bool {
			return isTag(n, "div") && hasClass(n, "text_container")
		}); el != nil {
			root = el
		} else if el := findElement(doc, func(n *html.Node) bool {
			return isTag(n, "div") && attrVal(n, "id") == "text_container"
		}); el != nil {
			root = el
		}

	case strings.Contains(rawURL, "newadvent.org"):
		if el := findElement(doc, func(n *html.Node) bool {
			return isTag(n, "div") && hasClass(n, "entry-content")
		}); el != nil {
			root = el
		} else if body := findElement(doc, func(n *html.Node) bool { return isTag(n, "body") }); body != nil {
			removeElements(body, func(n *html.Node) bool {
				return isTag(n, "div") && reNewAdventNav.MatchString(attrVal(n, "class"))
			})
			root = body
		}

	case strings.Contains(rawURL, "penelope.uchicago.edu"):
		if el := findElement(doc, func(n *html.Node) bool {
			return isTag(n, "div") && hasClass(n, "text")
		}); el != nil {
			root = el
		} else if el := findElement(doc, func(n *html.Node) bool {
			return isTag(n, "td") && hasClass(n, "text")
		}); el != nil {
			root = el
		}

	case strings.Contains(rawURL, "earlychristianwritings.com"):
		if el := findElement(doc, func(n *html.Node) bool {
			return isTag(n, "div") && attrVal(n, "id") == "infolayer"
		}); el != nil {
			root = el
		} else if body := findElement(doc, func(n *html.Node) bool { return isTag(n, "body") }); body != nil {
			root = body
		}

	case strings.Contains(rawURL, "earlyjewishwritings.com"),
		strings.Contains(rawURL, "tertullian.org"),
		strings.Contains(rawURL, "gutenberg.org"),
		strings.Contains(rawURL, "attalus.org"):
		if body := findElement(doc, func(n *html.Node) bool { return isTag(n, "body") }); body != nil {
			root = body
		}

	case strings.Contains(rawURL, "wikisource.org"):
		content := findElement(doc, func(n *html.Node) bool {
			return isTag(n, "div") && hasClass(n, "mw-parser-output")
		})
		if content == nil {
			content = findElement(doc, func(n *html.Node) bool { return isTag(n, "body") })
		}
		if content != nil {
			removeElements(content, func(n *html.Node) bool {
				if isTag(n, "span") && hasClass(n, "mw-editsection") {
					return true
				}
				return isTag(n, "div") && reWikisourceNoise.MatchString(attrVal(n, "class"))
			})
			root = content
		}
	}

	var chunks []string
	var collect func(*html.Node)
	collect = func(n *html.Node) {
		if n.Type == html.TextNode {
			chunks = append(chunks, n.Data)
			return
		}
		for c := n.FirstChild; c != nil; c = c.NextSibling {
			collect(c)
		}
	}
	collect(root)

	joined := strings.Join(chunks, "\n")
	rawLines := strings.Split(joined, "\n")
	lines := make([]string, 0, len(rawLines))
	for _, line := range rawLines {
		trimmed := strings.TrimSpace(line)
		if trimmed != "" {
			lines = append(lines, trimmed)
		}
	}
	text := strings.Join(lines, "\n")
	text = reExcessNewlines.ReplaceAllString(text, "\n\n")
	return strings.TrimSpace(text)
}

func repairUnclosedStyleTags(input string) string {
	matches := reUnclosedStyle.FindAllStringIndex(input, -1)
	if len(matches) == 0 {
		return input
	}
	var out strings.Builder
	pos := 0
	for _, span := range matches {
		end := span[1]
		out.WriteString(input[pos:end])
		if end < len(input) {
			b := input[end]
			if (b >= 'a' && b <= 'z') || (b >= 'A' && b <= 'Z') || (b >= '0' && b <= '9') {
				pos = end
				continue
			}
		}
		trimmed := strings.TrimLeft(input[end:], " \t\r\n")
		if !strings.HasPrefix(trimmed, ">") {
			out.WriteByte('>')
		}
		pos = end
	}
	out.WriteString(input[pos:])
	return out.String()
}

func isTag(n *html.Node, name string) bool {
	return n.Type == html.ElementNode && strings.EqualFold(n.Data, name)
}

func isOneOfTags(n *html.Node, names ...string) bool {
	if n.Type != html.ElementNode {
		return false
	}
	for _, name := range names {
		if strings.EqualFold(n.Data, name) {
			return true
		}
	}
	return false
}

func attrVal(n *html.Node, key string) string {
	for _, a := range n.Attr {
		if strings.EqualFold(a.Key, key) {
			return a.Val
		}
	}
	return ""
}

func hasClass(n *html.Node, target string) bool {
	for _, cls := range strings.Fields(attrVal(n, "class")) {
		if cls == target {
			return true
		}
	}
	return false
}

func findElement(root *html.Node, pred func(*html.Node) bool) *html.Node {
	var found *html.Node
	var walk func(*html.Node)
	walk = func(n *html.Node) {
		if found != nil {
			return
		}
		if pred(n) {
			found = n
			return
		}
		for c := n.FirstChild; c != nil; c = c.NextSibling {
			walk(c)
		}
	}
	walk(root)
	return found
}

func removeElements(root *html.Node, pred func(*html.Node) bool) {
	var toRemove []*html.Node
	var walk func(*html.Node)
	walk = func(n *html.Node) {
		if pred(n) {
			toRemove = append(toRemove, n)
			return
		}
		for c := n.FirstChild; c != nil; c = c.NextSibling {
			walk(c)
		}
	}
	walk(root)
	for _, n := range toRemove {
		if n.Parent != nil {
			n.Parent.RemoveChild(n)
		}
	}
}

func romanToInt(numeral string) int {
	vals := make([]int, 0, len(numeral))
	for _, r := range numeral {
		vals = append(vals, romanValues[r])
	}
	total := 0
	for i, v := range vals {
		next := 0
		if i+1 < len(vals) {
			next = vals[i+1]
		}
		if v < next {
			total -= v
		} else {
			total += v
		}
	}
	return total
}

func PresentMarkers(text, kind string) map[int]struct{} {
	out := make(map[int]struct{})
	if kind == "chapter" {
		for _, m := range reChapHeading.FindAllStringSubmatch(text, -1) {
			token := m[1]
			if num, err := strconv.Atoi(token); err == nil {
				out[num] = struct{}{}
			} else {
				out[romanToInt(token)] = struct{}{}
			}
		}
		return out
	}
	for _, m := range reBracketMarker.FindAllStringSubmatch(text, -1) {
		if num, err := strconv.Atoi(m[1]); err == nil && num <= MaxSectionMarker {
			out[num] = struct{}{}
		}
	}
	for _, m := range reBareLineMarker.FindAllStringSubmatch(text, -1) {
		if num, err := strconv.Atoi(m[1]); err == nil && num <= MaxSectionMarker {
			out[num] = struct{}{}
		}
	}
	return out
}

func PerseusChunkLinks(htmlContent, doc string) (string, []int) {
	escaped := regexp.QuoteMeta(doc)
	for _, kind := range []string{"section", "chapter"} {
		pat := regexp.MustCompile(`href="\?doc=` + escaped + `%3A` + kind + `%3D(\d+)"`)
		seen := make(map[int]struct{})
		for _, m := range pat.FindAllStringSubmatch(htmlContent, -1) {
			if n, err := strconv.Atoi(m[1]); err == nil {
				seen[n] = struct{}{}
			}
		}
		if len(seen) > 0 {
			nums := make([]int, 0, len(seen))
			for n := range seen {
				nums = append(nums, n)
			}
			sort.Ints(nums)
			return kind, nums
		}
	}
	return "", nil
}

func HasHeading(text, heading string) bool {
	if heading == "" {
		return true
	}
	for _, line := range strings.Split(text, "\n") {
		if strings.TrimRight(strings.TrimSpace(line), "*") == heading {
			return true
		}
	}
	return false
}

type Downloader struct {
	SourcesDir   string
	Out          io.Writer
	RequestDelay time.Duration
	MaxRetries   int
	Fetch        FetchFunc
	Sleep        func(time.Duration)
	CleanHTML    func(htmlContent, rawURL string) string
	ExtractPDF   PDFExtractor
	client       *http.Client
}

func NewDownloader(sourcesDir string, out io.Writer) *Downloader {
	if out == nil {
		out = os.Stdout
	}
	d := &Downloader{
		SourcesDir:   sourcesDir,
		Out:          out,
		RequestDelay: DefaultRequestDelay,
		MaxRetries:   DefaultMaxRetries,
		CleanHTML:    CleanHTMLToText,
		ExtractPDF:   ExtractPDFText,
		client:       &http.Client{Timeout: RequestTimeout},
	}
	d.Fetch = d.httpFetch
	return d
}

func (d *Downloader) maxRetries() int {
	if d.MaxRetries > 0 {
		return d.MaxRetries
	}
	return DefaultMaxRetries
}

func (d *Downloader) sleepContext(ctx context.Context, dur time.Duration) error {
	if ctx != nil {
		if err := ctx.Err(); err != nil {
			return err
		}
	}
	if dur <= 0 {
		return nil
	}
	if d.Sleep != nil {
		d.Sleep(dur)
		if ctx != nil {
			return ctx.Err()
		}
		return nil
	}
	timer := time.NewTimer(dur)
	defer timer.Stop()
	if ctx == nil {
		<-timer.C
		return nil
	}
	select {
	case <-ctx.Done():
		return ctx.Err()
	case <-timer.C:
		return nil
	}
}

func (d *Downloader) cleanHTML(content, rawURL string) string {
	if d.CleanHTML != nil {
		return d.CleanHTML(content, rawURL)
	}
	return CleanHTMLToText(content, rawURL)
}

func (d *Downloader) printf(format string, args ...any) {
	if d.Out != nil {
		fmt.Fprintf(d.Out, format, args...)
	}
}

func (d *Downloader) httpFetch(ctx context.Context, rawURL string) (*Response, error) {
	client := d.client
	if client == nil {
		client = &http.Client{Timeout: RequestTimeout}
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, rawURL, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("User-Agent", UserAgent)
	req.Header.Set("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8")
	req.Header.Set("Accept-Language", "en-US,en;q=0.5")

	resp, err := client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode < 200 || resp.StatusCode >= 300 {
		return nil, fmt.Errorf("HTTP %d %s for %s", resp.StatusCode, resp.Status, rawURL)
	}
	body, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, err
	}
	finalURL := rawURL
	if resp.Request != nil && resp.Request.URL != nil {
		finalURL = resp.Request.URL.String()
	}
	return &Response{
		FinalURL:    finalURL,
		ContentType: resp.Header.Get("Content-Type"),
		Body:        body,
	}, nil
}

func ExtractPDFText(ctx context.Context, pdfBytes []byte) (text string, err error) {
	if ctx != nil {
		if ctxErr := ctx.Err(); ctxErr != nil {
			return "", ctxErr
		}
	}
	defer func() {
		if r := recover(); r != nil {
			text = ""
			err = fmt.Errorf("PDF parse error: %v", r)
		}
	}()
	reader, err := pdf.NewReader(bytes.NewReader(pdfBytes), int64(len(pdfBytes)))
	if err != nil {
		return "", fmt.Errorf("PDF parse error: %w", err)
	}
	plainReader, err := reader.GetPlainText()
	if err != nil {
		return "", fmt.Errorf("PDF text extraction error: %w", err)
	}
	raw, err := io.ReadAll(plainReader)
	if err != nil {
		return "", fmt.Errorf("PDF read error: %w", err)
	}
	return strings.TrimSpace(string(raw)), nil
}

func (d *Downloader) CompletePerseusBook(ctx context.Context, rawURL, htmlContent, text string) (string, error) {
	m := reDocParam.FindStringSubmatch(rawURL)
	if m == nil {
		return text, nil
	}
	doc := m[1]
	kind, numbers := PerseusChunkLinks(htmlContent, doc)
	if len(numbers) == 0 {
		return text, nil
	}

	covered := make(map[int]struct{})
	var pieces []string
	fetches := 0
	retries := d.maxRetries()

	for _, number := range numbers {
		if _, ok := covered[number]; ok {
			continue
		}
		chunkURL := fmt.Sprintf("https://www.perseus.tufts.edu/hopper/text?doc=%s%%3A%s%%3D%d", doc, kind, number)
		var resp *Response
		var fetchErr error
		for attempt := 1; attempt <= retries; attempt++ {
			if err := d.sleepContext(ctx, d.RequestDelay*time.Duration(attempt)); err != nil {
				return "", err
			}
			resp, fetchErr = d.Fetch(ctx, chunkURL)
			if fetchErr == nil {
				break
			}
			if ctx != nil && ctx.Err() != nil {
				return "", ctx.Err()
			}
			if attempt == retries {
				return "", fetchErr
			}
		}
		chunkText := d.cleanHTML(decodeResponseText(resp.Body, resp.ContentType), chunkURL)
		fetches++
		present := PresentMarkers(chunkText, kind)
		newCount := 0
		for n := range present {
			if _, ok := covered[n]; !ok {
				newCount++
			}
		}
		if newCount == 0 && len(pieces) > 0 {
			continue
		}
		for n := range present {
			covered[n] = struct{}{}
		}
		pieces = append(pieces, chunkText)
	}
	if fetches > 0 {
		d.printf("  Perseus: fetched %d more chunk(s) to complete the book\n", fetches)
	}
	return strings.Join(pieces, "\n"), nil
}

func decodeResponseText(body []byte, contentType string) string {
	enc, _, certain := charset.DetermineEncoding(body, contentType)
	if !certain && utf8.Valid(body) {
		return string(body)
	}
	decoded, err := io.ReadAll(transform.NewReader(bytes.NewReader(body), enc.NewDecoder()))
	if err != nil {
		return string(body)
	}
	return string(decoded)
}

func writeFileAtomic(destPath string, data []byte) error {
	dir := filepath.Dir(destPath)
	tmp, err := os.CreateTemp(dir, ".download-*.tmp")
	if err != nil {
		return err
	}
	tmpPath := tmp.Name()
	if _, err := tmp.Write(data); err != nil {
		_ = tmp.Close()
		_ = os.Remove(tmpPath)
		return err
	}
	if err := tmp.Chmod(0o644); err != nil {
		_ = tmp.Close()
		_ = os.Remove(tmpPath)
		return err
	}
	if err := tmp.Close(); err != nil {
		_ = os.Remove(tmpPath)
		return err
	}
	if err := os.Rename(tmpPath, destPath); err != nil {
		_ = os.Remove(tmpPath)
		return err
	}
	return nil
}

func (d *Downloader) DownloadURL(ctx context.Context, rawURL, destPath string, dryRun bool, heading string) bool {
	minSize := MinTextSize(rawURL)

	if _, err := os.Stat(destPath); err == nil {
		existing, readErr := os.ReadFile(destPath)
		if readErr != nil {
			d.printf("  ERROR: read cached %s: %v\n", filepath.Base(destPath), readErr)
			return false
		}
		existingText := string(existing)
		if len([]rune(existingText)) >= minSize {
			if HasHeading(existingText, heading) {
				d.printf("  SKIP (exists): %s\n", filepath.Base(destPath))
				return true
			}
			d.printf("  WRONG PAGE: %s has no line '%s'\n", filepath.Base(destPath), heading)
			if !dryRun {
				if rmErr := os.Remove(destPath); rmErr != nil {
					d.printf("  ERROR: remove %s: %v\n", filepath.Base(destPath), rmErr)
					return false
				}
			}
		}
	} else if !errors.Is(err, os.ErrNotExist) {
		d.printf("  ERROR: stat %s: %v\n", filepath.Base(destPath), err)
		return false
	}

	if dryRun {
		d.printf("  WOULD DOWNLOAD: %s\n", rawURL)
		d.printf("    -> %s\n", destPath)
		return true
	}

	isPlainText := strings.HasSuffix(rawURL, ".txt")
	isPDF := strings.HasSuffix(strings.ToLower(rawURL), ".pdf")
	extractPDF := d.ExtractPDF
	if extractPDF == nil {
		extractPDF = ExtractPDFText
	}

	retries := d.maxRetries()
	for attempt := 1; attempt <= retries; attempt++ {
		if ctx != nil && ctx.Err() != nil {
			d.printf("  ERROR: %v\n", ctx.Err())
			return false
		}
		if attempt > 1 {
			wait := d.RequestDelay * time.Duration(attempt)
			d.printf("  Retry %d/%d (waiting %v)...\n", attempt, retries, wait)
			if err := d.sleepContext(ctx, wait); err != nil {
				d.printf("  ERROR: %v\n", err)
				return false
			}
		}

		d.printf("  Downloading: %s\n", rawURL)
		resp, err := d.Fetch(ctx, rawURL)
		if err != nil {
			d.printf("  ERROR: %v\n", err)
			if ctx != nil && ctx.Err() != nil {
				return false
			}
			if attempt < retries {
				continue
			}
			return false
		}

		// A dead page redirecting to the site root returns 200 with the homepage.
		reqParsed, reqErr := url.Parse(rawURL)
		respParsed, respErr := url.Parse(resp.FinalURL)
		if reqErr == nil && respErr == nil &&
			reqParsed.Path != "" && reqParsed.Path != "/" &&
			(respParsed.Path == "" || respParsed.Path == "/") {
			d.printf("  ERROR: redirected to site root (%s); the requested page is gone\n", resp.FinalURL)
			if attempt < retries {
				continue
			}
			return false
		}

		contentType := strings.ToLower(resp.ContentType)
		var text string
		switch {
		case isPDF:
			extracted, pdfErr := extractPDF(ctx, resp.Body)
			if pdfErr != nil {
				d.printf("  ERROR: %v\n", pdfErr)
				if ctx != nil && ctx.Err() != nil {
					return false
				}
				if attempt < retries {
					continue
				}
				return false
			}
			text = strings.TrimSpace(extracted)

		case isPlainText && !strings.Contains(contentType, "html"):
			text = strings.TrimSpace(decodeResponseText(resp.Body, resp.ContentType))

		case IsSefariaTextsAPIURL(rawURL):
			cleaned, sefErr := CleanSefariaJSONToText(decodeResponseText(resp.Body, resp.ContentType))
			if sefErr != nil {
				var payloadErr *SefariaPayloadError
				d.printf("  ERROR: %s: %v; check this endpoint in scripts/source_registry.json\n", rawURL, sefErr)
				if errors.As(sefErr, &payloadErr) && payloadErr.Retryable && attempt < retries {
					continue
				}
				return false
			}
			text = cleaned

		default:
			rawText := decodeResponseText(resp.Body, resp.ContentType)
			text = d.cleanHTML(rawText, rawURL)
			if strings.Contains(rawURL, "perseus.tufts.edu") {
				completed, compErr := d.CompletePerseusBook(ctx, rawURL, rawText, text)
				if compErr != nil {
					d.printf("  ERROR: %v\n", compErr)
					if ctx != nil && ctx.Err() != nil {
						return false
					}
					if attempt < retries {
						continue
					}
					return false
				}
				text = completed
			}
		}

		if len([]rune(text)) < minSize {
			d.printf("  WARNING: Very short text (%d chars) — below %d char minimum for this source\n", len([]rune(text)), minSize)
			if attempt < retries {
				continue
			}
			return false
		}

		if !HasHeading(text, heading) {
			d.printf("  ERROR: %s has no line '%s'; correct this file's address or heading in scripts/source_registry.json\n", rawURL, heading)
			return false
		}

		if err := os.MkdirAll(filepath.Dir(destPath), 0o755); err != nil {
			d.printf("  ERROR: create directory for %s: %v\n", destPath, err)
			return false
		}
		if err := writeFileAtomic(destPath, []byte(text)); err != nil {
			d.printf("  ERROR: write %s: %v\n", destPath, err)
			return false
		}
		d.printf("  SAVED: %s (%d chars)\n", filepath.Base(destPath), len([]rune(text)))
		return true
	}
	return false
}

func (d *Downloader) DownloadSource(ctx context.Context, key string, info SourceEntry, dryRun bool) (int, int) {
	if len(info.URLs) == 0 {
		if info.Note != "" {
			d.printf("  NOTE: %s\n", info.Note)
		} else {
			d.printf("  No URLs available\n")
		}
		return 0, 0
	}

	destDir := filepath.Join(d.SourcesDir, info.Category, strings.ReplaceAll(key, ":", "_"))
	sections := make([]string, 0, len(info.URLs))
	for name := range info.URLs {
		sections = append(sections, name)
	}
	sort.Strings(sections)

	success := 0
	total := len(sections)
	for idx, sectionName := range sections {
		if ctx != nil && ctx.Err() != nil {
			break
		}
		safeName := reSafeFilename.ReplaceAllString(sectionName, "_")
		destPath := filepath.Join(destDir, safeName+".txt")
		heading := ""
		if info.Headings != nil {
			heading = info.Headings[sectionName]
		}
		if d.DownloadURL(ctx, info.URLs[sectionName], destPath, dryRun, heading) {
			success++
		}
		if !dryRun && idx+1 < total {
			if err := d.sleepContext(ctx, d.RequestDelay); err != nil {
				break
			}
		}
	}
	return success, total
}

func printModernInstructions(out io.Writer, reg Registry) {
	modern := reg.ByCategory(CategoryModern)
	fmt.Fprintf(out, "\n%s\n", strings.Repeat("=", 70))
	fmt.Fprintf(out, "MODERN WORKS — Copyrighted (not downloaded)\n")
	fmt.Fprintf(out, "%s\n", strings.Repeat("=", 70))
	fmt.Fprintf(out, "See sources/modern/README.md for detailed instructions.\n")
	fmt.Fprintf(out, "%d modern works registered:\n", len(modern))
	for _, key := range modern.AllKeys() {
		info := modern[key]
		year := "n.d."
		if info.Year > 0 {
			year = strconv.Itoa(info.Year)
		}
		fmt.Fprintf(out, "  - %s: %s (%s)\n", key, info.Title, year)
	}
	fmt.Fprintln(out)
}

func RunCLI(ctx context.Context, reg Registry, d *Downloader, args []string) int {
	out := d.Out
	if out == nil {
		out = io.Discard
	}
	fs := flag.NewFlagSet("download-sources", flag.ContinueOnError)
	fs.SetOutput(out)
	category := fs.String("category", "all", "Category to download: ancient, patristic, or all")
	keyFlag := fs.String("key", "", "Download a single source by bib key (e.g., josephus:war)")
	sectionFlag := fs.String("section", "", "Download a single named section for --key (e.g., book4)")
	dryRun := fs.Bool("dry-run", false, "Show what would be downloaded without downloading")
	if err := fs.Parse(args); err != nil {
		return 2
	}
	if fs.NArg() > 0 {
		d.printf("ERROR: unexpected positional arguments: %s\n", strings.Join(fs.Args(), " "))
		return 2
	}
	if *category != "ancient" && *category != "patristic" && *category != "all" {
		d.printf("ERROR: Invalid --category '%s' (expected ancient, patristic, or all)\n", *category)
		return 2
	}
	if *sectionFlag != "" && *keyFlag == "" {
		d.printf("ERROR: --section requires --key\n")
		return 2
	}

	d.printf("%s\nSource Text Downloader\n%s\n", strings.Repeat("=", 70), strings.Repeat("=", 70))

	if *keyFlag != "" {
		info, ok := reg[*keyFlag]
		if !ok {
			d.printf("ERROR: Unknown key '%s'\n", *keyFlag)
			d.printf("Available keys: %s\n", strings.Join(reg.AllKeys(), ", "))
			return 1
		}
		if *sectionFlag != "" {
			rawURL, hasSection := info.URLs[*sectionFlag]
			if !hasSection {
				avail := make([]string, 0, len(info.URLs))
				for s := range info.URLs {
					avail = append(avail, s)
				}
				sort.Strings(avail)
				d.printf("ERROR: Unknown section '%s' for key '%s'\n", *sectionFlag, *keyFlag)
				if len(avail) > 0 {
					d.printf("Available sections: %s\n", strings.Join(avail, ", "))
				}
				return 1
			}
			filtered := info
			filtered.URLs = map[string]string{*sectionFlag: rawURL}
			if info.Headings != nil {
				if h, ok := info.Headings[*sectionFlag]; ok {
					filtered.Headings = map[string]string{*sectionFlag: h}
				} else {
					filtered.Headings = nil
				}
			}
			info = filtered
		}
		if info.Category == CategoryModern && len(info.URLs) == 0 {
			obtain := info.Obtain
			if obtain == "" {
				obtain = "See sources/modern/README.md"
			}
			d.printf("\n'%s' is a modern (copyrighted) work with no download URL.\n  Obtain: %s\n", *keyFlag, obtain)
			return 0
		}
		d.printf("\nDownloading: %s — %s\n", *keyFlag, info.Title)
		success, total := d.DownloadSource(ctx, *keyFlag, info, *dryRun)
		d.printf("\nResult: %d/%d files downloaded\n", success, total)
		if ctx != nil && ctx.Err() != nil {
			return 1
		}
		if *dryRun || success == total {
			return 0
		}
		return 1
	}

	totalSuccess := 0
	totalCount := 0
	runCategory := func(cat, label string) {
		entries := reg.ByCategory(cat)
		d.printf("\n--- %s (%d entries) ---\n\n", label, len(entries))
		for _, key := range entries.AllKeys() {
			if ctx != nil && ctx.Err() != nil {
				break
			}
			info := entries[key]
			d.printf("\n[%s] %s\n", key, info.Title)
			s, t := d.DownloadSource(ctx, key, info, *dryRun)
			totalSuccess += s
			totalCount += t
			if !*dryRun && t > 0 {
				if err := d.sleepContext(ctx, d.RequestDelay); err != nil {
					break
				}
			}
		}
	}

	if *category == "ancient" || *category == "all" {
		runCategory(CategoryAncient, "ANCIENT SOURCES")
	}
	if *category == "patristic" || *category == "all" {
		runCategory(CategoryPatristic, "PATRISTIC SOURCES")
	}

	printModernInstructions(out, reg)
	d.printf("%s\nTOTAL: %d/%d files downloaded successfully\n", strings.Repeat("=", 70), totalSuccess, totalCount)
	if *dryRun {
		d.printf("(dry run — nothing was actually downloaded)\n")
	}
	d.printf("%s\n", strings.Repeat("=", 70))
	if ctx != nil && ctx.Err() != nil {
		return 1
	}
	if *dryRun || totalSuccess == totalCount {
		return 0
	}
	return 1
}
