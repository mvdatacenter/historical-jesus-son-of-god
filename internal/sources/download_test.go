package sources

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
	"time"
)

func newTestDownloader(sourcesDir string, out *bytes.Buffer, fetch FetchFunc) *Downloader {
	return &Downloader{
		SourcesDir:   sourcesDir,
		Out:          out,
		RequestDelay: 0,
		MaxRetries:   DefaultMaxRetries,
		Fetch:        fetch,
		Sleep:        func(time.Duration) {},
		CleanHTML:    CleanHTMLToText,
	}
}

func TestPresentMarkersReadsBracketAndBareLineMarkers(t *testing.T) {
	text := "Book II\n1\n2\nSome narrative text follows the bare markers.\n[250]\nMore text after a bracketed marker, and an inline [261] marker too.\nIn the year 4004 nothing is marked.\n"
	sections := PresentMarkers(text, "section")
	for _, want := range []int{1, 2, 250, 261} {
		if _, ok := sections[want]; !ok {
			t.Fatalf("expected marker %d in %v", want, sections)
		}
	}
	if _, ok := sections[4004]; ok {
		t.Fatalf("did not expect year 4004 in markers: %v", sections)
	}
}

func TestRedirectToSiteRootIsAFailedDownload(t *testing.T) {
	var out bytes.Buffer
	d := newTestDownloader(t.TempDir(), &out, func(ctx context.Context, rawURL string) (*Response, error) {
		return &Response{
			FinalURL: "https://classics.mit.edu/",
			Body:     []byte("<html>homepage</html>"),
		}, nil
	})
	dest := filepath.Join(t.TempDir(), "full.txt")
	if d.DownloadURL(context.Background(), "http://classics.mit.edu/Plato/stateman.html", dest, false, "") {
		t.Fatalf("expected site-root redirect to fail download")
	}
	if _, err := os.Stat(dest); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("expected no file written on redirect failure, got err=%v", err)
	}
}

func TestPerseusChunkLinksReadsOnlyTheRequestedDoc(t *testing.T) {
	doc := "Perseus%3Atext%3A1999.01.0148%3Abook%3D2"
	htmlDoc := `<a href="?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D1">1</a>` +
		`<a href="?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D117">117</a>` +
		`<a href="?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D1%3Asection%3D99">99</a>`
	kind, nums := PerseusChunkLinks(htmlDoc, doc)
	if kind != "section" || !reflect.DeepEqual(nums, []int{1, 117}) {
		t.Fatalf("got (%q, %v), want (section, [1 117])", kind, nums)
	}
}

func TestPerseusChunkLinksReadsChapterLinks(t *testing.T) {
	doc := "Perseus%3Atext%3A1999.02.0137%3Abook%3D16"
	htmlDoc := `<a href="?doc=Perseus%3Atext%3A1999.02.0137%3Abook%3D16%3Achapter%3D1">1</a>` +
		`<a href="?doc=Perseus%3Atext%3A1999.02.0137%3Abook%3D16%3Achapter%3D76">76</a>` +
		`<a href="?doc=Perseus%3Atext%3A1999.02.0137%3Abook%3D17%3Achapter%3D3">3</a>`
	kind, nums := PerseusChunkLinks(htmlDoc, doc)
	if kind != "chapter" || !reflect.DeepEqual(nums, []int{1, 76}) {
		t.Fatalf("got (%q, %v), want (chapter, [1 76])", kind, nums)
	}
}

func TestPresentMarkersReadsChapterHeadingsNotFootnoteNumbers(t *testing.T) {
	text := "BOOK XVI. THE NATURAL HISTORY OF THE FOREST TREES.\n" +
		"CHAP. I.—COUNTRIES THAT HAVE NO TREES.\nfood and the various aliments\n8\n" +
		"CHAP. 3. (4.)—THE ACORN OAK. THE CIVIC CROWN.\nIt is with the leaves of this class of trees\n" +
		"CHAP. XIV.—A ROMAN NUMERAL HEADING.\n"
	got := PresentMarkers(text, "chapter")
	want := map[int]struct{}{1: {}, 3: {}, 14: {}}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("got %v, want %v", got, want)
	}
}

func completeWithFakeChunks(t *testing.T, rawURL, htmlDoc, pageText string, chunks map[string]string) (string, []string) {
	t.Helper()
	var fetched []string
	var out bytes.Buffer
	d := newTestDownloader(t.TempDir(), &out, func(ctx context.Context, chunkURL string) (*Response, error) {
		fetched = append(fetched, chunkURL)
		return &Response{FinalURL: chunkURL, Body: []byte(chunkURL)}, nil
	})
	d.CleanHTML = func(content, u string) string {
		for suffix, text := range chunks {
			if strings.HasSuffix(content, suffix) {
				return text
			}
		}
		t.Fatalf("unexpected chunk fetch: %s", content)
		return ""
	}
	text, err := d.CompletePerseusBook(context.Background(), rawURL, htmlDoc, pageText)
	if err != nil {
		t.Fatalf("CompletePerseusBook failed: %v", err)
	}
	return text, fetched
}

func TestCompletePerseusBookBuildsTheBookFromItsChunks(t *testing.T) {
	rawURL := "https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2"
	htmlDoc := `<a href="?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D1">1</a>` +
		`<a href="?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D2">2</a>` +
		`<a href="?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D117">117</a>`
	chunks := map[string]string{
		"%3Asection%3D1":   "[1]\nArchelaus chunk.\n[2]\nStill the Archelaus chunk.\n",
		"%3Asection%3D117": "[117]\nJudas the Galilean chunk.\n",
	}
	text, fetched := completeWithFakeChunks(t, rawURL, htmlDoc, "Book II\nFull page text without section markers.\n", chunks)
	wantFetched := []string{
		"https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D1",
		"https://www.perseus.tufts.edu/hopper/text?doc=Perseus%3Atext%3A1999.01.0148%3Abook%3D2%3Asection%3D117",
	}
	if !reflect.DeepEqual(fetched, wantFetched) {
		t.Fatalf("fetched = %v, want %v", fetched, wantFetched)
	}
	if strings.Contains(text, "Full page text without section markers.") {
		t.Fatalf("expected unchunked page text to be discarded")
	}
	if !strings.Contains(text, "Archelaus chunk.") || !strings.Contains(text, "Judas the Galilean chunk.") {
		t.Fatalf("missing expected chunk text in %q", text)
	}
}

func TestCompletePerseusBookFollowsChapterLinks(t *testing.T) {
	doc := "Perseus%3Atext%3A1999.02.0137%3Abook%3D16"
	rawURL := "https://www.perseus.tufts.edu/hopper/text?doc=" + doc
	var htmlBuilder strings.Builder
	for _, n := range []int{1, 2, 76} {
		fmt.Fprintf(&htmlBuilder, `<a href="?doc=%s%%3Achapter%%3D%d">%d</a>`, doc, n, n)
	}
	chunks := map[string]string{
		"%3Achapter%3D1":  "CHAP. I.—COUNTRIES THAT HAVE NO TREES.\nfood\n2\n76\n",
		"%3Achapter%3D2":  "CHAP. 2.—WONDERS CONNECTED WITH TREES.\nforests\n",
		"%3Achapter%3D76": "CHAP. 76.—THE SIZE OF TREES.\nthe fir\n",
	}
	text, fetched := completeWithFakeChunks(t, rawURL, htmlBuilder.String(), "BOOK XVI.\nCHAP. I.—COUNTRIES THAT HAVE NO TREES.\n", chunks)
	wantFetched := []string{rawURL + "%3Achapter%3D1", rawURL + "%3Achapter%3D2", rawURL + "%3Achapter%3D76"}
	if !reflect.DeepEqual(fetched, wantFetched) {
		t.Fatalf("fetched = %v, want %v", fetched, wantFetched)
	}
	if !strings.Contains(text, "the fir") {
		t.Fatalf("missing chapter 76 content in %q", text)
	}
}

func TestUserAgentIdentifiesTheProjectWithoutSpoofingABrowser(t *testing.T) {
	if strings.Contains(UserAgent, "Chrome/") || strings.Contains(UserAgent, "Mozilla/") {
		t.Fatalf("UserAgent must not spoof browser strings: %q", UserAgent)
	}
	if !strings.Contains(UserAgent, "historical-jesus-son-of-god") {
		t.Fatalf("UserAgent must identify project: %q", UserAgent)
	}
}

func TestRunCLIReturnCodes(t *testing.T) {
	reg := Registry{
		"pliny:letters": {
			Category: CategoryAncient,
			Title:    "Letters",
			URLs:     map[string]string{"book10": "https://example.invalid/book10.html"},
		},
	}

	var out bytes.Buffer
	failing := newTestDownloader(t.TempDir(), &out, func(ctx context.Context, rawURL string) (*Response, error) {
		return nil, errors.New("network failure")
	})
	if code := RunCLI(context.Background(), reg, failing, []string{"--key", "pliny:letters"}); code != 1 {
		t.Fatalf("single-key failure exit code = %d, want 1", code)
	}
	if code := RunCLI(context.Background(), reg, failing, []string{"--category", "ancient"}); code != 1 {
		t.Fatalf("category failure exit code = %d, want 1", code)
	}
	if code := RunCLI(context.Background(), reg, failing, []string{"--key", "pliny:letters", "--dry-run"}); code != 0 {
		t.Fatalf("dry-run exit code = %d, want 0", code)
	}

	okDownloader := newTestDownloader(t.TempDir(), &out, func(ctx context.Context, rawURL string) (*Response, error) {
		body := "<html><body><p>" + strings.Repeat("Pliny wrote to Trajan about Bithynia. ", 5) + "</p></body></html>"
		return &Response{FinalURL: rawURL, ContentType: "text/html", Body: []byte(body)}, nil
	})
	if code := RunCLI(context.Background(), reg, okDownloader, []string{"--key", "pliny:letters"}); code != 0 {
		t.Fatalf("single-key success exit code = %d, want 0", code)
	}
}

func TestTxtURLReturningHTMLIsCleanedNotSavedRaw(t *testing.T) {
	var out bytes.Buffer
	d := newTestDownloader(t.TempDir(), &out, func(ctx context.Context, rawURL string) (*Response, error) {
		return &Response{
			FinalURL:    "https://archive.org/stream/example/example_djvu.txt",
			ContentType: "text/html; charset=UTF-8",
			Body: []byte(
				"<!DOCTYPE html><html><head><style>.media-subnav-1 { color: red; }</style></head>" +
					"<body><pre>" + strings.Repeat("Apollonius of Tyana healed the boy. ", 10) + "</pre></body></html>",
			),
		}, nil
	})
	dest := filepath.Join(t.TempDir(), "full.txt")
	if !d.DownloadURL(context.Background(), "https://archive.org/stream/example/example_djvu.txt", dest, false, "") {
		t.Fatalf("expected HTML-wrapped .txt URL download to succeed")
	}
	savedBytes, err := os.ReadFile(dest)
	if err != nil {
		t.Fatalf("read saved file: %v", err)
	}
	saved := string(savedBytes)
	if strings.Contains(saved, ".media-subnav-1") {
		t.Fatalf("CSS leaked into saved text: %q", saved)
	}
	if !strings.Contains(saved, "Apollonius of Tyana healed the boy.") {
		t.Fatalf("expected extracted text missing: %q", saved)
	}
}

func philoPage(heading string) string {
	return fmt.Sprintf("<html><body><p>%s</p><p>%s</p></body></html>", heading, strings.Repeat("(215) the text of the work. ", 20))
}

func TestFileSavedFromAnotherWorksPageIsFetchedAgainAndWrongHeadingFails(t *testing.T) {
	lawsI := SourceEntry{
		Category: CategoryAncient,
		URLs:     map[string]string{"book1": "https://www.earlyjewishwritings.com/text/philo/book27.html"},
		Headings: map[string]string{"book1": "THE SPECIAL LAWS, I"},
	}

	tmpDir := t.TempDir()
	savedPath := filepath.Join(tmpDir, "ancient", "philo_specleg", "book1.txt")
	if err := os.MkdirAll(filepath.Dir(savedPath), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(savedPath, []byte("THE SPECIAL LAWS, II*\n"+strings.Repeat("(81) text of the second book. ", 20)), 0o644); err != nil {
		t.Fatal(err)
	}

	var asked []string
	var out bytes.Buffer
	d := newTestDownloader(tmpDir, &out, func(ctx context.Context, rawURL string) (*Response, error) {
		asked = append(asked, rawURL)
		return &Response{FinalURL: rawURL, ContentType: "text/html", Body: []byte(philoPage("THE SPECIAL LAWS, I*"))}, nil
	})

	if s, tot := d.DownloadSource(context.Background(), "philo:specleg", lawsI, true); s != 1 || tot != 1 {
		t.Fatalf("dry-run got (%d, %d), want (1, 1)", s, tot)
	}
	raw, _ := os.ReadFile(savedPath)
	if !strings.Contains(string(raw), "THE SPECIAL LAWS, II*") || len(asked) != 0 {
		t.Fatalf("dry-run mutated file or fetched URL")
	}

	if s, tot := d.DownloadSource(context.Background(), "philo:specleg", lawsI, false); s != 1 || tot != 1 {
		t.Fatalf("refetch got (%d, %d), want (1, 1)", s, tot)
	}
	raw, _ = os.ReadFile(savedPath)
	if !HasHeading(string(raw), "THE SPECIAL LAWS, I") {
		t.Fatalf("refetched file missing expected heading: %q", string(raw))
	}
	if s, tot := d.DownloadSource(context.Background(), "philo:specleg", lawsI, false); s != 1 || tot != 1 {
		t.Fatalf("cached skip got (%d, %d), want (1, 1)", s, tot)
	}
	if len(asked) != 1 {
		t.Fatalf("expected 1 fetch total, got %d", len(asked))
	}

	tmpDir2 := t.TempDir()
	wrongAsked := 0
	d2 := newTestDownloader(tmpDir2, &out, func(ctx context.Context, rawURL string) (*Response, error) {
		wrongAsked++
		return &Response{FinalURL: rawURL, ContentType: "text/html", Body: []byte(philoPage("ON THE VIRTUES*"))}, nil
	})
	if s, tot := d2.DownloadSource(context.Background(), "philo:specleg", lawsI, false); s != 0 || tot != 1 {
		t.Fatalf("wrong heading got (%d, %d), want (0, 1)", s, tot)
	}
	if _, err := os.Stat(filepath.Join(tmpDir2, "ancient", "philo_specleg", "book1.txt")); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("expected wrong-heading file not to be saved")
	}
	if wrongAsked != 1 {
		t.Fatalf("wrong heading must not retry, got %d fetches", wrongAsked)
	}
}

func TestCleanSefariaJSONToTextExtractsHeadingsEnglishAndHebrew(t *testing.T) {
	payload := `{"ref": "Mishnah Bekhorot 8:7", "heRef": "משנה בכורות ח׳:ז׳", ` +
		`"text": "The <b>five <i>sela</i></b> coins, calculated<br><b>using a Tyrian maneh.</b>` +
		`<p>Second clause.</p><div>Third clause.</div>", ` +
		`"he": ["חָמֵשׁ סְלָעִים שֶׁל בֵּן — בְּמָנֶה צוֹרִי."], ` +
		`"versions": [{"status": "locked"}]}`
	cleaned, err := CleanSefariaJSONToText(payload)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if first := strings.Split(cleaned, "\n")[0]; first != "Mishnah Bekhorot 8:7" {
		t.Fatalf("first line = %q, want Mishnah Bekhorot 8:7", first)
	}
	if !strings.Contains(cleaned, "משנה בכורות ח׳:ז׳") {
		t.Fatalf("missing Hebrew ref in %q", cleaned)
	}
	if !strings.Contains(cleaned, "The five sela coins, calculated using a Tyrian maneh. Second clause. Third clause.") {
		t.Fatalf("unexpected cleaned English text: %q", cleaned)
	}
	if !strings.Contains(cleaned, "בְּמָנֶה צוֹרִי") {
		t.Fatalf("missing Hebrew passage in %q", cleaned)
	}
	if strings.Contains(cleaned, `"versions"`) || strings.Contains(cleaned, "<b>") {
		t.Fatalf("JSON or HTML markup leaked: %q", cleaned)
	}

	hebrewOnly := `{"ref": "Tosefta Sanhedrin 9:3", "heRef": "תוספתא סנהדרין ט׳:ג׳", ` +
		`"text": "", "he": "לא היו קוברין אותו בקברי אבותיו אלא בקברי ב\"ד"}`
	cleanedHe, err := CleanSefariaJSONToText(hebrewOnly)
	if err != nil {
		t.Fatalf("unexpected error on Hebrew-only payload: %v", err)
	}
	if !strings.Contains(cleanedHe, "Tosefta Sanhedrin 9:3") || !strings.Contains(cleanedHe, "בקברי אבותיו") {
		t.Fatalf("unexpected Hebrew-only cleaned text: %q", cleanedHe)
	}

	errorCases := []struct {
		raw       string
		wantMsg   string
		retryable bool
	}{
		{`{"ref": "Mishnah Bekhorot 8:7", "heRef": "משנה בכורות ח׳:ז׳", "text": "", "he": []}`, "no English", false},
		{`{"error": "Could not find text"}`, "Could not find text", false},
		{`["unexpected list"]`, "expected a Sefaria JSON object", false},
		{`not json`, "not valid Sefaria JSON", true},
	}
	for _, tc := range errorCases {
		_, err := CleanSefariaJSONToText(tc.raw)
		var payloadErr *SefariaPayloadError
		if !errors.As(err, &payloadErr) {
			t.Fatalf("input %q: expected *SefariaPayloadError, got %v", tc.raw, err)
		}
		if !strings.Contains(payloadErr.Error(), tc.wantMsg) {
			t.Fatalf("input %q: error %q missing %q", tc.raw, payloadErr.Error(), tc.wantMsg)
		}
		if payloadErr.Retryable != tc.retryable {
			t.Fatalf("input %q: Retryable=%v, want %v", tc.raw, payloadErr.Retryable, tc.retryable)
		}
	}
}

func TestDownloadURLCleansSefariaJSONAndRejectsErrorOrHTMLPayload(t *testing.T) {
	ctx := context.Background()
	tmpDir := t.TempDir()

	var out bytes.Buffer
	sefOK := newTestDownloader(tmpDir, &out, func(ctx context.Context, rawURL string) (*Response, error) {
		return &Response{
			FinalURL:    rawURL,
			ContentType: "text/plain; charset=utf-8",
			Body: []byte(
				`{"ref": "Tosefta Ketubot 12:14", "heRef": "תוספתא כתובות י״ב:י״ד", ` +
					`"text": "Money that the Torah speaks about in any place is <b>Tyrian money</b>; Tyrian money is Yerushalmi money.", ` +
					`"he": "כסף שדברה בו תורה בכ\"מ זה כסף צורי איזה כסף צורי זה כסף ירושלמי.", ` +
					`"isComplex": false}`,
			),
		}, nil
	})
	dest := filepath.Join(tmpDir, "ketubot.txt")
	if !sefOK.DownloadURL(ctx, "https://www.sefaria.org/api/texts/Tosefta_Ketubot.12.14?context=0", dest, false, "") {
		t.Fatalf("expected valid Sefaria JSON download to succeed")
	}
	saved, _ := os.ReadFile(dest)
	if !strings.Contains(string(saved), "Tyrian money; Tyrian money is Yerushalmi money.") ||
		!strings.Contains(string(saved), "זה כסף צורי") ||
		strings.Contains(string(saved), `"isComplex"`) {
		t.Fatalf("unexpected saved Sefaria file: %q", string(saved))
	}

	out.Reset()
	errCalls := 0
	sefErr := newTestDownloader(tmpDir, &out, func(ctx context.Context, rawURL string) (*Response, error) {
		errCalls++
		return &Response{
			FinalURL:    rawURL,
			ContentType: "application/json; charset=utf-8",
			Body:        []byte(`{"error": "Could not find text"}`),
		}, nil
	})
	errDest := filepath.Join(tmpDir, "invalid.txt")
	if sefErr.DownloadURL(ctx, "https://www.sefaria.org/api/texts/Invalid.1.1?context=0", errDest, false, "") {
		t.Fatalf("expected deterministic Sefaria error to fail")
	}
	if _, err := os.Stat(errDest); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("expected no file written on Sefaria error")
	}
	if errCalls != 1 {
		t.Fatalf("deterministic Sefaria API errors must not retry, got %d calls", errCalls)
	}
	if !strings.Contains(out.String(), "Could not find text") || !strings.Contains(out.String(), "source_registry.json") {
		t.Fatalf("expected actionable error output, got %q", out.String())
	}

	out.Reset()
	htmlCalls := 0
	sefHTML := newTestDownloader(tmpDir, &out, func(ctx context.Context, rawURL string) (*Response, error) {
		htmlCalls++
		return &Response{
			FinalURL:    rawURL,
			ContentType: "text/html; charset=utf-8",
			Body: []byte(
				"<!DOCTYPE html><html><head><title>Sefaria</title></head>" +
					"<body><div id='app'>" + strings.Repeat("Loading Sefaria client application. ", 10) + "</div></body></html>",
			),
		}, nil
	})
	htmlDest := filepath.Join(tmpDir, "shell.txt")
	if sefHTML.DownloadURL(ctx, "https://www.sefaria.org/api/texts/Mishnah_Bekhorot.8.7?context=0", htmlDest, false, "") {
		t.Fatalf("expected Sefaria HTML shell to fail")
	}
	if _, err := os.Stat(htmlDest); !errors.Is(err, os.ErrNotExist) {
		t.Fatalf("expected no file written for Sefaria HTML shell")
	}
	if htmlCalls != DefaultMaxRetries {
		t.Fatalf("expected %d retry attempts on non-JSON shell, got %d", DefaultMaxRetries, htmlCalls)
	}
	if !strings.Contains(out.String(), "not valid Sefaria JSON") || !strings.Contains(out.String(), "source_registry.json") {
		t.Fatalf("expected actionable non-JSON error output, got %q", out.String())
	}

	nonSefaria := newTestDownloader(tmpDir, &out, func(ctx context.Context, rawURL string) (*Response, error) {
		return &Response{
			FinalURL:    rawURL,
			ContentType: "text/html; charset=utf-8",
			Body:        []byte("<html><body><p>" + strings.Repeat("Ordinary Greek inscription commentary text. ", 4) + "</p></body></html>"),
		}, nil
	})
	nonSefariaDest := filepath.Join(tmpDir, "mirror.txt")
	if !nonSefaria.DownloadURL(ctx, "https://example.org/mirror/sefaria.org/api/texts/page.html", nonSefariaDest, false, "") {
		t.Fatalf("expected non-Sefaria host URL to follow HTML path")
	}
	mirrorSaved, _ := os.ReadFile(nonSefariaDest)
	if !strings.Contains(string(mirrorSaved), "Ordinary Greek inscription commentary text.") {
		t.Fatalf("unexpected non-Sefaria mirror text: %q", string(mirrorSaved))
	}
}

func TestCleanHTMLToTextHandlesTertullianMalformedStyleAndWikisourceNoise(t *testing.T) {
	tertullian := "<html><head><style>body { color: black; }</style</head><body><nav>menu</nav><p>On Baptism chapter 17.</p></body></html>"
	got := CleanHTMLToText(tertullian, "https://www.tertullian.org/anf/anf03/anf03-49.htm")
	if strings.Contains(got, "menu") || !strings.Contains(got, "On Baptism chapter 17.") {
		t.Fatalf("unexpected Tertullian cleaned text: %q", got)
	}

	wiki := `<html><body><div class="mw-parser-output"><span class="mw-editsection">[edit]</span><div class="catlinks">Cats</div><p>Main ancient text.</p></div></body></html>`
	gotWiki := CleanHTMLToText(wiki, "https://en.wikisource.org/wiki/Sample")
	if strings.Contains(gotWiki, "[edit]") || strings.Contains(gotWiki, "Cats") || !strings.Contains(gotWiki, "Main ancient text.") {
		t.Fatalf("unexpected Wikisource cleaned text: %q", gotWiki)
	}
}

func buildMinimalPDF(text string) []byte {
	stream := "BT /F1 12 Tf 72 720 Td (" + text + ") Tj ET\n"
	objs := []string{
		"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
		"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
		"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
		fmt.Sprintf("4 0 obj\n<< /Length %d >>\nstream\n%sendstream\nendobj\n", len(stream), stream),
		"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
	}
	var buf bytes.Buffer
	buf.WriteString("%PDF-1.4\n")
	offsets := make([]int, len(objs))
	for i, obj := range objs {
		offsets[i] = buf.Len()
		buf.WriteString(obj)
	}
	xrefOffset := buf.Len()
	fmt.Fprintf(&buf, "xref\n0 %d\n0000000000 65535 f \n", len(objs)+1)
	for _, off := range offsets {
		fmt.Fprintf(&buf, "%010d 00000 n \n", off)
	}
	fmt.Fprintf(&buf, "trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n", len(objs)+1, xrefOffset)
	return buf.Bytes()
}

func TestExtractPDFTextValidAndMalformed(t *testing.T) {
	ctx := context.Background()
	pdfBytes := buildMinimalPDF("Ancient inscription on marble.")
	got, err := ExtractPDFText(ctx, pdfBytes)
	if err != nil {
		t.Fatalf("ExtractPDFText failed on valid PDF: %v", err)
	}
	if !strings.Contains(got, "Ancient inscription on marble.") {
		t.Fatalf("unexpected extracted PDF text: %q", got)
	}

	if _, err := ExtractPDFText(ctx, []byte("not a valid pdf")); err == nil {
		t.Fatalf("expected error for malformed PDF bytes")
	}
}

func TestDownloadURLDecodesWindows1252AndPreservesHeaderlessUTF8(t *testing.T) {
	ctx := context.Background()
	tmpDir := t.TempDir()
	var out bytes.Buffer

	win1252Body := append([]byte("<html><body><p>"), []byte{0x93}...)
	win1252Body = append(win1252Body, []byte("Oracle of the Potter, ")...)
	win1252Body = append(win1252Body, 0xe9)
	win1252Body = append(win1252Body, []byte("dition ")...)
	win1252Body = append(win1252Body, 0x94)
	win1252Body = append(win1252Body, []byte(strings.Repeat(" preserved text from attalus. ", 5)+"</p></body></html>")...)

	dWin := newTestDownloader(tmpDir, &out, func(ctx context.Context, rawURL string) (*Response, error) {
		return &Response{
			FinalURL:    rawURL,
			ContentType: "text/html",
			Body:        win1252Body,
		}, nil
	})
	winDest := filepath.Join(tmpDir, "potter.txt")
	if !dWin.DownloadURL(ctx, "https://www.attalus.org/egypt/potter.html", winDest, false, "") {
		t.Fatalf("expected Windows-1252 HTML download to succeed: %s", out.String())
	}
	winSaved, err := os.ReadFile(winDest)
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(winSaved), "édition") || !strings.Contains(string(winSaved), "\u201cOracle") {
		t.Fatalf("expected UTF-8 decoded Windows-1252 text, got %q", string(winSaved))
	}

	dUTF8 := newTestDownloader(tmpDir, &out, func(ctx context.Context, rawURL string) (*Response, error) {
		return &Response{
			FinalURL:    rawURL,
			ContentType: "text/html",
			Body:        []byte("<html><body><p>Θεὸν Ὕψιστον and בקברי אבותיו " + strings.Repeat("Greek and Hebrew witness. ", 5) + "</p></body></html>"),
		}, nil
	})
	utf8Dest := filepath.Join(tmpDir, "greek_hebrew.txt")
	if !dUTF8.DownloadURL(ctx, "https://example.org/inscriptions/1281.html", utf8Dest, false, "") {
		t.Fatalf("expected headerless UTF-8 HTML download to succeed: %s", out.String())
	}
	utf8Saved, err := os.ReadFile(utf8Dest)
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(utf8Saved), "Θεὸν Ὕψιστον") || !strings.Contains(string(utf8Saved), "בקברי אבותיו") {
		t.Fatalf("expected headerless UTF-8 Greek/Hebrew preserved, got %q", string(utf8Saved))
	}
}

func TestSearchPassageInTextTruncatesByRunes(t *testing.T) {
	reg := Registry{
		"sample:greek": {
			Category:     CategoryAncient,
			PassageHints: map[string][]string{"1": {"Θεὸν"}},
		},
	}
	longGreek := "Θεὸν " + strings.Repeat("Ὕψιστον ", 80)
	snippet := reg.SearchPassageInText(longGreek, "1", "sample:greek", false, true)
	if !strings.HasSuffix(snippet, "...") {
		t.Fatalf("expected truncated snippet, got len=%d", len([]rune(snippet)))
	}
	if strings.ContainsRune(snippet, '\uFFFD') {
		t.Fatalf("snippet contains invalid UTF-8 replacement rune: %q", snippet)
	}
}
