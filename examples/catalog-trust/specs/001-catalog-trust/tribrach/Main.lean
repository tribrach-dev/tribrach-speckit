import CatalogTrust

/-- `lake exe cards [--spec ../spec.md …] | conflicts [optional-checksum] …`. -/
def main : List String → IO UInt32
  | "conflicts" :: "optional-checksum" :: rest =>
    CatalogTrust.optionalChecksum.conflictMain "Rule conflicts: optional checksum" rest
  | "conflicts" :: rest => CatalogTrust.setup.conflictMain "Rule conflicts: catalogue trust" rest
  | args => CatalogTrust.setup.main args
