// Joins each claim to the other people involved.
UNWIND $rows AS row
MATCH (c:Claim {id: row.ClaimID})
MERGE (p:Person {id: row.party})
SET p.source_file = $source_file, p.load_id = $load_id
MERGE (c)-[r:INVOLVES]->(p)
SET r.source_file = $source_file, r.load_id = $load_id
