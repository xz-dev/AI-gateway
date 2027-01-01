package bodyspool

import (
	"bytes"
	"encoding/json"
	"io"
	"strings"
	"testing"

	"github.com/tidwall/gjson"
)

// TestGatewayMixedViews checks the range chosen at each path, not just the
// number of ranges. One outgoing document can contain several encodings of
// the same input. Order, duplication and length all matter on a retry.
func TestGatewayMixedViews(t *testing.T) {
	half := strings.Repeat("A", 32<<10)
	first := half + `\u0041<&>` + half
	second := strings.Repeat(`\u0042`, 65537) + `\"\\` + "雪"
	body := []byte(`{"image_url":"` + first + `","source":{"data":"` + second + `"},"text":"` + first + `"}`)
	for _, size := range []int{1, 7, 65536} {
		sp, sk := gatewayIngest(t, gatewayChunk{bytes.NewReader(body), size}, 0)
		if sp.Blobs() != 2 || !sp.Contains(gjson.GetBytes(sk, "image_url").Raw) || !sp.Contains(gjson.GetBytes(sk, "source.data").Raw) {
			t.Fatalf("chunk=%d: wrong media placement (ranges=%d)", size, sp.Blobs())
		}
		if gjson.GetBytes(body, "text").Raw != gjson.GetBytes(sk, "text").Raw {
			t.Fatal("matching text must stay inline")
		}
		gatewayReplay(t, sp, body, sk)
		mix := func(src []byte) []byte {
			a := gjson.GetBytes(src, "image_url").Raw
			b := gjson.GetBytes(src, "source.data").Raw
			var out bytes.Buffer
			out.WriteString("[" + b + ",")
			for _, html := range []bool{false, true} {
				enc := json.NewEncoder(&out)
				enc.SetEscapeHTML(html)
				for _, raw := range []string{a, b} {
					var v string
					if err := json.Unmarshal([]byte(raw), &v); err != nil {
						t.Fatal(err)
					}
					if err := enc.Encode(v); err != nil {
						t.Fatal(err)
					}
					out.WriteByte(',')
				}
			}
			out.WriteString(a + "]")
			return out.Bytes()
		}
		want, wire := mix(body), mix(sk)
		if !json.Valid(want) || !json.Valid(wire) {
			t.Fatal("invalid mixed-view fixture")
		}
		// Pause inside a range, finish another reader, then resume the first.
		r, n, err := sp.Reader(wire)
		if err != nil || n != int64(len(want)) {
			t.Fatal("mixed length mismatch")
		}
		var got bytes.Buffer
		if _, err := io.CopyN(&got, r, 32769); err != nil {
			t.Fatal(err)
		}
		if !bytes.Equal(want, splice(t, sp, wire)) || !bytes.Equal(body, splice(t, sp, sk)) {
			t.Fatal("independent replay mismatch")
		}
		if _, err := io.Copy(&got, r); err != nil || !bytes.Equal(want, got.Bytes()) {
			t.Fatal("interleaved replay mismatch")
		}
	}
}
