import CatalogTrust
import Tribrach.Evidence

/-!
# Evidence for the catalogue trust rules

A proof that every operation keeps an install attempt safe, a claim per
rule from the cards, and a claim per spec requirement (`../spec.md`, or
the file named by `TRIBRACH_SPEC`), so a requirement edited without its
rule shows as weaker evidence on a pull request.
-/

open Tribrach Tribrach.Evidence

def report (md : String) : Report where
  title := "Evidence: install extensions from a catalogue"
  sections := [
    { name := "Model"
      claims := [Claim.ofProof "CatalogTrust.model" "Only a pinned, readable entry is downloaded, and only a verified download is installed, after any sequence of operations." "CatalogTrust.preserves" CatalogTrust.preserves] },
    { name := "Rules", claims := ofCards CatalogTrust.setup },
    { name := "Spec", claims := ofSpec CatalogTrust.setup md }]

def main (args : List String) : IO UInt32 := do
  let path := (← IO.getEnv "TRIBRACH_SPEC").getD "../spec.md"
  (report (← IO.FS.readFile path)).main args
