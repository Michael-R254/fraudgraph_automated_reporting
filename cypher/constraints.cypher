// One rule for each kind of node: no two may have the same id.
// Each rule also makes finding a node by its id fast. Running this again changes nothing.

CREATE CONSTRAINT claim_id IF NOT EXISTS
FOR (n:Claim) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT policyholder_id IF NOT EXISTS
FOR (n:Policyholder) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT garage_id IF NOT EXISTS
FOR (n:Garage) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT broker_id IF NOT EXISTS
FOR (n:Broker) REQUIRE n.id IS UNIQUE;

CREATE CONSTRAINT person_id IF NOT EXISTS
FOR (n:Person) REQUIRE n.id IS UNIQUE;
