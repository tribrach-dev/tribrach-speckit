import RetryPolicy

/-- `lake exe cards [--widened | --ticketed] [--spec ../spec.md …] | conflicts [widened] …`. -/
def main : List String → IO UInt32
  | "conflicts" :: "widened" :: rest => RetryPolicy.widened.conflictMain "Rule conflicts: FR-002 widened to 527" rest
  | "conflicts" :: rest => RetryPolicy.setup.conflictMain "Rule conflicts: retry policy" rest
  | "--widened" :: args => RetryPolicy.widened.main args
  | "--ticketed" :: args => RetryPolicy.ticketed.main args
  | args => RetryPolicy.setup.main args
