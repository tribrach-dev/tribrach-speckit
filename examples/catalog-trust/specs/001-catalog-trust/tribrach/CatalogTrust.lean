import Tribrach.Cards
import Tribrach.Conflicts

/-!
# Installing an extension from a catalogue

Rules written from `../spec.md`: a download must be pinned to a release
tag, an archive is trusted only after its checksum matched, and an entry
whose provenance can't be read is refused (fail closed). Each rule records
the requirements it states with the stamp of their text, so editing one
of them shows up until the rule is read again.

The model is one install attempt: the user picks a catalogue entry, then
downloads, verifies and installs it.
-/

open Tribrach Tribrach.Cards Tribrach.Spec

namespace CatalogTrust

inductive Url where
  | pinned
  | floating
  deriving DecidableEq, Repr

/-- A catalogue entry, as far as trust goes. -/
structure Entry where
  url : Url
  /-- The entry's provenance (who published it, from where) could be read. -/
  readable : Bool
  /-- The catalogue lists a checksum for the archive. -/
  digest : Bool
  deriving DecidableEq, Repr

inductive Op where
  | pick (e : Entry)
  | fetch
  /-- Compare the archive's checksum with the catalogue's: `ok` is the result. -/
  | verify (ok : Bool)
  | install
  deriving DecidableEq, Repr

structure State where
  entry : Option Entry := none
  fetched : Bool := false
  verified : Option Bool := none
  installed : Bool := false
  refused : Bool := false
  deriving DecidableEq, Repr

def trusted (e : Entry) : Bool := e.url == .pinned && e.readable

/-- What the install command does. -/
def step : Op → State → State
  | .pick e, s => if s.entry.isNone then { s with entry := some e } else s
  | .fetch, s => match s.entry with
    | none => s
    | some e => if trusted e then { s with fetched := true } else { s with refused := true }
  | .verify ok, s => match s.entry with
    | some e => if s.fetched && e.digest && !s.installed then { s with verified := some ok } else s
    | none => s
  | .install, s =>
    if s.installed || s.entry.isNone then s
    else if s.fetched && s.verified == some true then { s with installed := true }
    else { s with refused := true }

/-- What must always hold: only a pinned, readable entry is downloaded, and
only a verified download is installed. -/
def safe (s : State) : Bool :=
  (!s.fetched || (s.entry.map trusted).getD false) && (!s.installed || (s.fetched && s.verified == some true))

abbrev model : Model where
  State := State
  Inv := fun s => safe s = true
  Op := Op
  step := step

/-- Every operation keeps the install attempt safe, so any sequence does. -/
theorem preserves : model.Preserves := by
  intro o s h
  obtain ⟨entry, f, v, i, r⟩ := s
  show safe (step o _) = true
  revert h
  -- Every field is finite: check each combination.
  cases o with
  | pick e =>
    obtain ⟨u, rd, dg⟩ := e
    cases u <;> cases rd <;> cases dg <;> cases r <;> cases f <;> cases i <;> rcases v with _ | _ | _ <;>
      rcases entry with _ | ⟨⟨_ | _, _ | _, _ | _⟩⟩ <;> decide
  | verify ok =>
    cases ok <;> cases r <;> cases f <;> cases i <;> rcases v with _ | _ | _ <;>
      rcases entry with _ | ⟨⟨_ | _, _ | _, _ | _⟩⟩ <;> decide
  | fetch | install =>
    cases r <;> cases f <;> cases i <;> rcases v with _ | _ | _ <;>
      rcases entry with _ | ⟨⟨_ | _, _ | _, _ | _⟩⟩ <;> decide

/-! ## Rules from the spec -/

def entryIs (p : Entry → Bool) (s : State) : Bool := (s.entry.map p).getD false

def pinnedOk : Entry := { url := .pinned, readable := true, digest := true }
def floating : Entry := { url := .floating, readable := true, digest := true }
def unreadable : Entry := { url := .pinned, readable := false, digest := true }
def noDigest : Entry := { url := .pinned, readable := true, digest := false }

def pinnedDownloads : Rule model :=
  { name := "Pinned downloads", plain := "An archive whose URL isn't pinned to a release tag is never downloaded."
    applies := fun b o => o == .fetch && entryIs (·.url == .floating) b
    holds := fun _ _ a => !a.fetched && a.refused
    requirements := [req "FR-001" "e69d3f99423eea16", req "US2-AS1" "5af834220140f5d6"] }

def pinnedDownload : Rule model :=
  { name := "A pinned entry downloads", plain := "A pinned entry whose provenance can be read is downloaded."
    applies := fun b o => o == .fetch && entryIs trusted b
    holds := fun _ _ a => a.fetched
    requirements := [req "US1-AS1" "a3023466eea4d03b"] }

def checksumFirst : Rule model :=
  { name := "Checksum before trust", plain := "An archive is installed only after its checksum matched."
    applies := fun _ o => o == .install
    holds := fun b _ a => !a.installed || b.installed || b.verified == some true
    requirements := [req "FR-002" "bd7d948a6d169ed8"] }

def verifiedInstalls : Rule model :=
  { name := "A verified archive installs", plain := "A downloaded archive whose checksum matched is installed."
    applies := fun b o => o == .install && b.fetched && b.verified == some true
    holds := fun _ _ a => a.installed
    requirements := [req "US1-AS2" "b83204661f9712e3"] }

def failClosed : Rule model :=
  { name := "Fail closed", plain := "An entry whose provenance can't be read is never downloaded or installed."
    applies := fun b o => (o == .fetch || o == .install) && entryIs (!·.readable) b
    holds := fun _ _ a => !a.fetched && !a.installed && a.refused
    requirements := [req "FR-003" "5b45ae0a27443110", req "US2-AS3" "b41e07b0fafa0fe3"] }

def mismatchRefused : Rule model :=
  { name := "A mismatch is refused", plain := "An archive whose checksum didn't match is never installed."
    applies := fun b o => o == .install && b.verified == some false
    holds := fun _ _ a => !a.installed && a.refused
    requirements := [req "FR-004" "9c34e93baf4485ec", req "US2-AS2" "a244ab8c3966e060"] }

/-- Not from the spec: the attempt starts by picking one entry. -/
def picking : Rule model :=
  { name := "One entry per attempt", plain := "An attempt picks one entry; picking again changes nothing."
    applies := fun _ o => match o with | .pick _ => true | _ => false
    holds := fun b o a => match o, b.entry with
      | .pick e, none => a == { b with entry := some e }
      | _, _ => a == b }

/-- Not from the spec: with nothing picked, nothing happens. -/
def nothingPicked : Rule model :=
  { name := "Nothing picked", plain := "Before an entry is picked, downloading, verifying and installing change nothing."
    applies := fun b o => b.entry.isNone && (match o with | .pick _ => false | _ => true)
    holds := fun b _ a => a == b }

def rules : List (Rule model) :=
  [pinnedDownloads, pinnedDownload, checksumFirst, verifiedInstalls, failClosed, mismatchRefused, picking, nothingPicked]

/-- Plausible wrong versions of the install command. -/
def bugs : List (Bug model) := [
  { name := "downloads from \"latest\"", step := fun o s => match o, s.entry with
      | .fetch, some e => if e.readable then { s with fetched := true } else step o s
      | _, _ => step o s },
  { name := "installs before verifying", step := fun o s => match o with
      | .install => if s.fetched && !s.installed then { s with installed := true } else step o s
      | _ => step o s },
  { name := "treats unreadable provenance as fine", step := fun o s => match o, s.entry with
      | .fetch, some e => if e.url == .pinned then { s with fetched := true } else step o s
      | _, _ => step o s },
  { name := "installs after a mismatch", step := fun o s => match o with
      | .install => if s.fetched && s.verified.isSome && !s.installed then { s with installed := true } else step o s
      | _ => step o s }]

def showEntry (e : Entry) : String :=
  (if e.url == .pinned then "pinned" else "floating") ++ (if e.readable then "" else ", provenance unreadable") ++
    (if e.digest then "" else ", no checksum listed")

def showState (s : State) : String :=
  match s.entry with
  | none => "nothing picked"
  | some e =>
    let parts := [showEntry e] ++ (if s.fetched then ["downloaded"] else []) ++
      (match s.verified with | some true => ["checksum matched"] | some false => ["checksum mismatch"] | none => []) ++
      (if s.installed then ["installed"] else []) ++ (if s.refused then ["refused"] else [])
    ", ".intercalate parts

def showOp : Op → String
  | .pick e => s!"`pick` ({showEntry e})"
  | .fetch => "`download`"
  | .verify true => "`verify` (matches)"
  | .verify false => "`verify` (mismatch)"
  | .install => "`install`"

def outcomes : List State :=
  [true, false].flatMap fun f => [true, false].flatMap fun i => [true, false].map fun r =>
    { entry := some pinnedOk, fetched := f, installed := i, refused := r }

def base (rs : List (Rule model)) (entries : List Entry) : Setup model where
  ops := entries.map Op.pick ++ [.fetch, .verify true, .verify false, .install]
  start := {}
  depth := 4
  same := (· == ·)
  showState := showState
  showOp := showOp
  outcomes := outcomes
  rules := rs
  bugs := bugs
  questions := [{ ask := "Can an archive be installed after its checksum didn't match?", Memo := Bool, init := false
                  same := (· == ·), track := fun seen _ _ a => seen || a.verified == some false
                  goal := fun seen s => seen && s.installed }]
  text := { start := "nothing picked", reach := "from nothing picked" }
  notRules := [("SC-001", "a speed target, measured on a real install")]

/-- The rules for `../spec.md`. -/
def setup : Setup model := base rules [pinnedOk, floating, unreadable]

/-! ## A requirement that contradicts another

`../spec.optional-checksum.md` adds FR-005: a pinned archive whose entry
lists no checksum installs with a warning. FR-002 says nothing is
installed before its checksum matched. With no checksum listed, no outcome
satisfies both: the conflict check finds it from the rules alone, and the
spec's author has to say which wins. -/

/-- FR-005 of `../spec.optional-checksum.md`. It records no stamp: this
project's spec is `../spec.md`, which doesn't have FR-005. -/
def missingChecksumInstalls : Rule model :=
  { name := "No checksum listed installs", plain := "A downloaded archive whose entry lists no checksum is installed, with a warning."
    applies := fun b o => o == .install && b.fetched && entryIs (!·.digest) b
    holds := fun _ _ a => a.installed }

def optionalChecksum : Setup model :=
  base (rules ++ [missingChecksumInstalls]) [pinnedOk, noDigest]

#guard setup.conflicts.isEmpty
#guard optionalChecksum.conflicts.map (fun c => (c.first.name, c.second.name)) ==
  [("Checksum before trust", "No checksum listed installs")]

end CatalogTrust
