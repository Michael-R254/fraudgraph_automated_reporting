// Joins each claim to its garage.
UNWIND $rows AS row
MATCH (c:Claim {id: row.ClaimID})
MERGE (p:Garage {id: row.party})
SET p.source_file = $source_file, p.load_id = $load_id
MERGE (c)-[r:REPAIRED_AT]->(p)
SET r.source_file = $source_file, r.load_id = $load_id
