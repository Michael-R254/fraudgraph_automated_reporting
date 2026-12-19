// For every claim: what it names, and how many other claims it is connected to.
// Connected means sharing a garage, broker or other person, but not the same policyholder.
// A claim connected in two ways counts once in the total. Nothing is saved.
MATCH (c:Claim)
OPTIONAL MATCH (c)-[:REPAIRED_AT|ARRANGED_BY|INVOLVES]->(party)
               <-[:REPAIRED_AT|ARRANGED_BY|INVOLVES]-(other:Claim)
WHERE NOT EXISTS { MATCH (c)<-[:MADE]-(:Policyholder)-[:MADE]->(other) }
WITH c, other,
     collect(labels(party)[0]) AS kinds,
     collect(CASE WHEN party:Person THEN party.id END) AS people
WITH c,
     count(other) AS total,
     count(CASE WHEN 'Garage' IN kinds THEN 1 END) AS through_garage,
     count(CASE WHEN 'Broker' IN kinds THEN 1 END) AS through_broker,
     collect(CASE WHEN size(people) > 0 THEN {claim: other.id, people: people} END)
       AS through_people
RETURN c.id AS claim,
       COUNT { (c)-[:REPAIRED_AT]->() } AS garages,
       COUNT { (c)-[:ARRANGED_BY]->() } AS brokers,
       COUNT { (c)-[:INVOLVES]->() } AS people_named,
       total, through_garage, through_broker, through_people
