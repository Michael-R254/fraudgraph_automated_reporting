// Joins a claim to its broker. A claim with no broker has no row here, so it gets no broker.
UNWIND $rows AS row
MATCH (c:Claim {id: row.ClaimID})
MERGE (p:Broker {id: row.party})
SET p.source_file = $source_file, p.load_id = $load_id
MERGE (c)-[r:ARRANGED_BY]->(p)
SET r.source_file = $source_file, r.load_id = $load_id
