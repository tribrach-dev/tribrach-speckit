import CatalogTrust
import Tribrach.Export

/-!
# Links to the Go code

`CatalogTrust.trusted` (pinned and readable) is implemented in Go as
`Trusted` in `examples/catalog-trust/go`. Compiling this module writes the
manifest next to the Go code, with the definition's stamp, so
`tribrach-vet` (tribrach-go) and the extension's drift hook can tell when
the Lean side and the Go side part ways.
-/

open Lean Tribrach Tribrach.Export

namespace CatalogTrustExport

def manifest : Manifest :=
  { package := "catalog-trust",
    links := [link (lean% CatalogTrust.trusted) InstrumentId.go "example.com/catalogtrust.Trusted"] }

def bundle : Bundle :=
  { manifest, manifestPath := "../../../go/tribrach.manifest.json", files := [] }

end CatalogTrustExport

#tribrach_export CatalogTrustExport.bundle
