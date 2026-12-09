import Tribrach.Cards
import Tribrach.Conflicts

/-!
# A retry policy for an HTTP client

Rules written from `../spec.md`: a transient gateway error is retried at
most twice, an invalid origin certificate (526) is never retried, and a
failure the client won't retry is reported. Each rule records the
requirements it states with the stamp of their text.

`../spec.edited.md` widens FR-002 to "520 to 527". Read again, its rule
retries 526 too, and FR-003 says never to: no outcome satisfies both, so
the conflict check finds it from the rules alone (`widened`), and the
pull request check asks a person which wins.

The model is one request: answers arrive, and a retry sends it again.
-/

open Tribrach Tribrach.Cards Tribrach.Spec

namespace RetryPolicy

/-- The answers the model tells apart. -/
inductive Code where
  | ok
  | e502
  | e503
  | e520
  | e524
  | e526
  | e527
  deriving DecidableEq, Repr

inductive Phase where
  /-- Waiting for an answer. -/
  | waiting
  /-- A retry is scheduled. -/
  | retrying
  | succeeded
  | reported
  deriving DecidableEq, Repr

inductive Op where
  | answer (c : Code)
  | retry
  deriving DecidableEq, Repr

structure State where
  retries : Fin 3 := 0
  phase : Phase := .waiting
  last : Option Code := none
  deriving DecidableEq, Repr

/-- FR-002 as written: 502, 503 or 520 to 524. -/
def transient : Code → Bool
  | .e502 | .e503 | .e520 | .e524 => true
  | _ => false

/-- What the client does. -/
def step : Op → State → State
  | .answer c, s =>
    if s.phase != .waiting then s
    else if c == .ok then { s with phase := .succeeded, last := some c }
    else if transient c && s.retries.val < 2 then { s with phase := .retrying, last := some c }
    else { s with phase := .reported, last := some c }
  | .retry, s =>
    if s.phase == .retrying && s.retries.val < 2 then { s with phase := .waiting, retries := s.retries + 1 } else s

/-- What must always hold: a retry is only scheduled after a transient
error, and never past the second retry. -/
def safe (s : State) : Bool :=
  s.phase != .retrying || (s.retries.val < 2 && (s.last.map transient).getD false)

abbrev model : Model where
  State := State
  Inv := fun s => safe s = true
  Op := Op
  step := step

theorem preserves : model.Preserves := by
  intro o s h
  obtain ⟨r, p, l⟩ := s
  show safe (step o _) = true
  revert h
  cases o with
  | answer c => cases c <;> cases p <;> rcases l with _ | (_ | _ | _ | _ | _ | _ | _) <;> revert r <;> decide
  | retry => cases p <;> rcases l with _ | (_ | _ | _ | _ | _ | _ | _) <;> revert r <;> decide

/-! ## Rules from the spec -/

def failure (c : Code) : Bool := c != .ok

def success : Rule model :=
  { name := "A 200 is a success", plain := "A 200 answer is returned to the caller as a success."
    applies := fun b o => b.phase == .waiting && o == .answer .ok
    holds := fun _ _ a => a.phase == .succeeded
    requirements := [req "FR-001" "67a8e06eaa28e7fc"] }

/-- FR-002, read from a list of codes, so the widened version is one
argument away. Each use records its stamps itself, spelled out, so the
drift hook finds them without building. -/
def retryCodes (codes : List Code) : Rule model :=
  { name := "Transient errors are retried", plain := "A request that failed with a transient gateway error is retried, at most twice."
    applies := fun b o => b.phase == .waiting && b.retries.val < 2 && (match o with | .answer c => codes.contains c | _ => false)
    holds := fun _ _ a => a.phase == .retrying }

def retryTransient : Rule model :=
  { retryCodes [.e502, .e503, .e520, .e524] with
    requirements := [req "FR-002" "6b86eba906ea76f9", req "US1-AS1" "c9248f1854af2b2d"] }

def certificateFinal : Rule model :=
  { name := "A bad certificate is final", plain := "A request that failed with an invalid origin certificate (526) is never retried."
    applies := fun b o => b.phase == .waiting && o == .answer .e526
    holds := fun _ _ a => a.phase != .retrying
    requirements := [req "FR-003" "1fc77df6980a7262", req "US1-AS2" "39c4b22ea4bd6d65"] }

def reportFailure : Rule model :=
  { name := "A failure is reported", plain := "A failure the client won't retry is reported to the caller."
    applies := fun b o => b.phase == .waiting &&
      (match o with | .answer c => failure c && (!transient c || b.retries.val ≥ 2) | _ => false)
    holds := fun _ _ a => a.phase == .reported
    requirements := [req "FR-004" "0a481809702a4979"] }

/-- Not from the spec: a retry sends the request again. -/
def retrySends : Rule model :=
  { name := "A retry sends again", plain := "A scheduled retry sends the request again and counts it."
    applies := fun b o => o == .retry && b.phase == .retrying
    holds := fun b _ a => a.phase == .waiting && a.retries.val == b.retries.val + 1 }

def rules : List (Rule model) := [success, retryTransient, certificateFinal, reportFailure, retrySends]

def bugs : List (Bug model) := [
  { name := "retries every 5xx", step := fun o s => match o with
      | .answer c => if s.phase == .waiting && c != .ok && s.retries.val < 2 then { s with phase := .retrying, last := some c } else step o s
      | _ => step o s },
  { name := "retries without a limit", step := fun o s => match o with
      | .answer c => if s.phase == .waiting && transient c then { s with phase := .retrying, last := some c } else step o s
      | _ => step o s }]

def showCode : Code → String
  | .ok => "200" | .e502 => "502" | .e503 => "503" | .e520 => "520" | .e524 => "524" | .e526 => "526" | .e527 => "527"

def showState (s : State) : String :=
  let phase := match s.phase with
    | .waiting => "waiting" | .retrying => "retry scheduled" | .succeeded => "succeeded" | .reported => "failure reported"
  let last := match s.last with | some c => s!", last answer {showCode c}" | none => ""
  s!"{phase}{last}, {s.retries.val} retries"

def showOp : Op → String
  | .answer c => s!"`answer` {showCode c}"
  | .retry => "`retry`"

def outcomes : List State :=
  [Phase.waiting, .retrying, .succeeded, .reported].map fun p => { phase := p }

def base (rs : List (Rule model)) : Setup model where
  ops := [.answer .ok, .answer .e502, .answer .e503, .answer .e520, .answer .e524, .answer .e526, .answer .e527, .retry]
  start := {}
  depth := 4
  same := (· == ·)
  showState := showState
  showOp := showOp
  outcomes := outcomes
  rules := rs
  bugs := bugs
  text := { start := "a new request", reach := "from a new request" }
  notRules := [notRule "SC-001" "a3e81181112a9519" "a speed target, measured on a running client",
               notRule "FR-009" "261d2acc841244a4" "a scope limit: what the feature leaves out"]

/-- The rules for `../spec.md`. -/
def setup : Setup model := base rules

/-! ## The widened FR-002

`../spec.edited.md` says "520 to 527". Its rule, read again and stamped,
retries 526 and 527 as well. FR-003 says 526 is never retried, and FR-004
says a failure the client won't retry under FR-002 as written is
reported: two conflicts, both first seen on a 526. -/

/-- The stamp of FR-002 in `../spec.edited.md`. Named, not spelled out in
`req`, so the drift hook (which reads `req "ID" "stamp"` in every file)
doesn't take this negative example for a rule of `../spec.md`. -/
def editedStamp : String := "1813d6ba7d02f35c"

def retryWidened : Rule model :=
  { retryCodes [.e502, .e503, .e520, .e524, .e526, .e527] with
    requirements := [req "FR-002" editedStamp, req "US1-AS1" "c9248f1854af2b2d"] }

def widened : Setup model := base [success, retryWidened, certificateFinal, reportFailure, retrySends]

#guard setup.conflicts.isEmpty
#guard widened.conflicts.map (fun c => (c.first.name, c.second.name, showOp c.op)) ==
  [("Transient errors are retried", "A bad certificate is final", "`answer` 526"),
   ("Transient errors are retried", "A failure is reported", "`answer` 526")]

/-! ## The same edit, for a ticket

Spec changes enter through a work item. `widened` records the new text but
no ticket, so the ticket gate (`cards --spec ../spec.edited.md --base
../spec.md`) calls the edit unauthorised (`TR0724`). `ticketed` is the same
edit for the ticket that asked for it, with the text it replaced (`was`):
the gate lets the edit through, but with the conflicts passed in
(`--conflicts`) it still finds FR-003 and FR-004 untouched by that ticket
(`TR0727`), so the "Which wins?" card stays open. Same edit; whether it's
right depends on the ticket. -/

def retryTicketed : Rule model :=
  { retryWidened with
    requirements := [req "FR-002" editedStamp (was := "6b86eba906ea76f9") (ticket := "gh:#42"),
                     req "US1-AS1" "c9248f1854af2b2d"] }

def ticketed : Setup model := base [success, retryTicketed, certificateFinal, reportFailure, retrySends]

end RetryPolicy
