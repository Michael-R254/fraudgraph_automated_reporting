// Joins each policyholder to the claims they made.
UNWIND $rows AS row
MATCH (c:Claim {id: row.ClaimID})
MERGE (p:Policyholder {id: row.party})
SET p.source_file = $source_file, p.load_id = $load_id
MERGE (p)-[r:MADE]->(c)
SET r.source_file = $source_file, r.load_id = $load_id
