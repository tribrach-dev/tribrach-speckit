// Package catalogtrust decides whether a catalogue entry may be downloaded.
// The decision is linked to the Lean definition the rules were proved
// against, so a change on either side is caught by tribrach-vet.
package catalogtrust

// Entry is a catalogue entry, as far as trust goes.
type Entry struct {
	Pinned   bool // the download URL is pinned to a release tag
	Readable bool // the entry's provenance could be read
	Digest   bool // the catalogue lists a checksum
}

// Trusted reports whether the entry may be downloaded: pinned, with
// provenance that could be read.
//
//tribrach:link CatalogTrust.trusted
//tribrach:stamp 2ebf78c35a509cd7
func Trusted(e Entry) bool {
	return e.Pinned && e.Readable
}
