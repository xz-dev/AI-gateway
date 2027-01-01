// Package-local test for an isolated CPA or Sub2API source archive.
package bodyspool

import (
	"bytes"
	"encoding/json"
	"io"
	"os"
	"strings"
	"testing"
)

type gatewayChunk struct {
	*bytes.Reader
	size int
}

func (r gatewayChunk) Read(p []byte) (int, error) {
	return r.Reader.Read(p[:min(len(p), r.size)])
}

func TestGatewayCorpus(t *testing.T) {
	f, err := os.Open(os.Getenv("GATEWAY_CORPUS"))
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	dec := json.NewDecoder(f)
	seen := make(map[string]bool)
	for {
		var row struct {
			Name     string
			Body     []byte `json:"body_b64"`
			External []string
		}
		if err := dec.Decode(&row); err == io.EOF {
			break
		} else if err != nil || seen[row.Name] || len(row.Body) == 0 {
			t.Fatal("invalid or duplicate corpus row")
		}
		seen[row.Name] = true
		t.Run(row.Name, func(t *testing.T) {
			count := -1
			for _, size := range []int{1, 7, 65536} {
				r := gatewayChunk{bytes.NewReader(row.Body), size}
				sp, sk := gatewayIngest(t, r, 0)
				if count >= 0 && count != sp.Blobs() {
					t.Fatal("placement changed across read boundaries")
				}
				count = sp.Blobs()
				gatewayReplay(t, sp, row.Body, sk)
			}
			// A byte-exact round trip with every value inline is not a placement pass.
			if row.External != nil && count != len(row.External) {
				t.Errorf("externalized %d, expected %d", count, len(row.External))
			}
		})
	}
	if len(seen) != 19 {
		t.Fatalf("read %d corpus rows", len(seen))
	}
}

func gatewayReplay(t *testing.T, sp *Spool, raw, sk []byte) {
	t.Helper()
	for range 2 {
		reader, n, err := sp.Reader(sk)
		if err != nil || n != int64(len(raw)) {
			t.Fatal("splice length mismatch")
		}
		out, err := io.ReadAll(reader)
		if err != nil || !bytes.Equal(out, raw) {
			t.Fatal("raw splice mismatch")
		}
	}
	gatewayCompare(t, sp, raw, sk)
}

func TestGatewayInlineBudget(t *testing.T) {
	// Same wire length and decoded value. Only the final A uses a different encoding.
	const limit = 64 << 10 // Small test-only budget, not a deployment setting.
	prefix := `{"image_url":"` + strings.Repeat("A", limit)
	for name, tail := range map[string]string{"ascii": `A"}     `, "escaped": `\u0041"}`} {
		t.Run(name, func(t *testing.T) {
			raw := []byte(prefix + tail)
			sp, sk := gatewayIngest(t, bytes.NewReader(raw), limit)
			if sp.Blobs() != 1 || len(sk) > limit {
				t.Fatal("eligible media consumed inline budget")
			}
			gatewayReplay(t, sp, raw, sk)
		})
	}
}

// The decoded value and wire length stay fixed. Only the escape position changes.
func TestGatewayEscapePosition(t *testing.T) {
	const threshold = 64 << 10
	for name, before := range map[string]int{"first": 0, "middle": threshold / 2, "last": threshold} {
		t.Run(name, func(t *testing.T) {
			raw := []byte(`{"image_url":"` + strings.Repeat("A", before) + `\u0041` + strings.Repeat("A", threshold-before) + `"}`)
			for _, budget := range []int64{0, threshold} {
				sp, sk := gatewayIngest(t, bytes.NewReader(raw), budget)
				if sp.Blobs() != 1 || len(sk) > threshold {
					t.Errorf("budget=%d blobs=%d raw=%d skeleton=%d", budget, sp.Blobs(), len(raw), len(sk))
				}
				gatewayReplay(t, sp, raw, sk)
			}
		})
	}
}
