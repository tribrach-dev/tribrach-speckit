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

func TestDownloadableAppliesTrust(t *testing.T) {
	c := &Catalog{entries: []Entry{{Pinned: true, Readable: true}, {Pinned: false, Readable: true}, {Pinned: true, Readable: false}}}
	if got := len(c.Downloadable()); got != 1 {
		t.Errorf("downloadable = %d, want 1", got)
	}
	if c.Count() != 3 {
		t.Errorf("count = %d, want 3", c.Count())
	}
}
