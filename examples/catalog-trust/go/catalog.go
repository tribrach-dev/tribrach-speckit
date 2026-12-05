package catalogtrust

// Catalog is the list of entries a client reads.
type Catalog struct{ entries []Entry }

// Entries returns every entry, before trust is decided. Rule
// CatalogTrust.trusted governs what a client may download from it, so
// tribrach-vet checks that every function reading it applies Trusted.
//
//tribrach:guard CatalogTrust.trusted
func (c *Catalog) Entries() []Entry { return c.entries }

// Downloadable lists the entries a client may download.
func (c *Catalog) Downloadable() []Entry {
	var out []Entry
	for _, e := range c.Entries() {
		if Trusted(e) {
			out = append(out, e)
		}
	}
	return out
}

// Count is how many entries the catalogue lists, trusted or not: a number
// shown to the operator, never a download.
//
//tribrach:exempt CatalogTrust.trusted
func (c *Catalog) Count() int { return len(c.Entries()) }
