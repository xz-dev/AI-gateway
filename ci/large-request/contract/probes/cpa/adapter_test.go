package bodyspool

import (
	"io"
	"testing"

	"github.com/MoeForge/moego/json"
)

func gatewayIngest(t *testing.T, r io.Reader, limit int64) (*Spool, []byte) {
	o := opts(t)
	o.InlineLimit = limit
	sk, sp, err := Ingest(r, o)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = sp.Close() })
	return sp, sk
}

func gatewayCompare(t *testing.T, _ *Spool, raw, sk []byte) {
	if json.Valid(raw) != json.Valid(sk) {
		t.Fatal("CPA validity changed")
	}
}
