import RetryPolicy
import Tribrach.Evidence

/-!
# Evidence for the retry policy

A proof that every operation keeps the request's retries safe, a claim per
rule, and a claim per spec requirement (`../spec.md`, or the file named by
`TRIBRACH_SPEC`).
-/

open Tribrach Tribrach.Evidence

def report (md : String) : Report where
  title := "Evidence: retry policy"
  sections := [
    { name := "Model"
      claims := [Claim.ofProof "RetryPolicy.model" "A retry is only scheduled after a transient error, and never past the second retry." "RetryPolicy.preserves" RetryPolicy.preserves] },
    { name := "Rules", claims := ofCards RetryPolicy.setup },
    { name := "Spec", claims := ofSpec RetryPolicy.setup md }]

def main (args : List String) : IO UInt32 := do
  let path := (← IO.getEnv "TRIBRACH_SPEC").getD "../spec.md"
  (report (← IO.FS.readFile path)).main args
