// For every claim: how many connected claims are checked, and which of those are confirmed.
// Connected means sharing a garage, broker or other person, but not the same policyholder.
// $checked and $confirmed are lists of claim IDs passed in as the query runs. Nothing is saved.
MATCH (c:Claim)
OPTIONAL MATCH (c)-[:REPAIRED_AT|ARRANGED_BY|INVOLVES]->(party)
               <-[:REPAIRED_AT|ARRANGED_BY|INVOLVES]-(other:Claim)
WHERE other.id IN $checked
  AND NOT EXISTS { MATCH (c)<-[:MADE]-(:Policyholder)-[:MADE]->(other) }
WITH c, other, collect({kind: labels(party)[0], id: party.id}) AS through
RETURN c.id AS claim,
       count(other) AS checked,
       collect(CASE WHEN other.id IN $confirmed
               THEN {claim: other.id, through: through} END) AS confirmed
