package bodyspool

import (
	"bytes"
	"encoding/json"
	"io"
	"testing"

	"github.com/tidwall/gjson"
	"github.com/tidwall/sjson"
)

func gatewayIngest(t *testing.T, r io.Reader, limit int64) (*Spool, []byte) {
	o := Options{Threshold: DefaultThreshold, KeepPrefix: DefaultKeepPrefix, InlineLimit: limit}
	return ingestBytes(t, testDir(t), nil, o, r)
}

func gatewayCompare(t *testing.T, sp *Spool, raw, sk []byte) {
	if gjson.ValidBytes(raw) != gjson.ValidBytes(sk) || json.Valid(raw) != json.Valid(sk) {
		t.Fatal("Sub2API validity changed")
	}
	if json.Valid(raw) && !bytes.Equal(goRoundTrip(t, raw), splice(t, sp, goRoundTrip(t, sk))) {
		t.Fatal("Go marshal splice mismatch")
	}
	if raw[0] == '{' && gjson.ValidBytes(raw) {
		full, err := sjson.SetBytes(raw, "model", "fixture")
		if err != nil {
			t.Fatal(err)
		}
		edited, err := sjson.SetBytes(sk, "model", "fixture")
		if err != nil || !bytes.Equal(full, splice(t, sp, edited)) {
			t.Fatal("sjson splice mismatch")
		}
	}
}
