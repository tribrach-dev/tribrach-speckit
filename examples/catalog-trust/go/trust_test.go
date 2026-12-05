package catalogtrust

import "testing"

func TestTrusted(t *testing.T) {
	cases := []struct {
		e    Entry
		want bool
	}{
		{Entry{Pinned: true, Readable: true, Digest: true}, true},
		{Entry{Pinned: false, Readable: true, Digest: true}, false},
		{Entry{Pinned: true, Readable: false, Digest: true}, false},
		{Entry{Pinned: true, Readable: true, Digest: false}, true},
	}
	for _, c := range cases {
		if got := Trusted(c.e); got != c.want {
			t.Errorf("Trusted(%+v) = %v, want %v", c.e, got, c.want)
		}
	}
}
